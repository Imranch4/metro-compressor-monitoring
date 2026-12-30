"""Mesure le délai d'une alerte en direct, puis compare chaque score au calcul classique.

Usage (services démarrés, base vide : python src/remettre_a_zero.py --oui) :
    python src/mesurer_direct.py             rejoue tout le fichier et écrit docs/resultats/09_direct.json
    python src/mesurer_direct.py --comparer  compare seulement ce qui est déjà dans la base

Le délai est mesuré avec une seule horloge, celle de ce PC : entre l'envoi d'une mesure dans
Kafka et le moment où Grafana peut l'afficher.
"""
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from cycles import secondes
from donnees import ANALOGIQUES, NUMERIQUES, RACINE, charger
from evaluer import suivre_modeles, suivre_simples
from regles import charger_regles, compter_alertes
from rejeu import rejouer
from services import GRAFANA, connexion_base

SORTIE = RACINE / "docs" / "resultats" / "09_direct.json"
TRAIN = "train-1"
# Les quatre heures autour du début de la panne 3 : les quatre méthodes y donnent une alerte.
CHRONO = pd.Timestamp("2020-06-05 09:00"), pd.Timestamp("2020-06-05 13:00")
VITESSE = 200
DERNIERE_MESURE = f"SELECT max(ts) AS ts FROM mesures WHERE train = '{TRAIN}'"
ALERTES_VUES = f"SELECT methode, ts FROM alertes WHERE train = '{TRAIN}' AND ts >= '{CHRONO[0]}+00'"


def demander_a_grafana(*requetes: str) -> list[list]:
    """Pose des questions SQL à Grafana, comme le ferait un tableau de bord. Renvoie les colonnes de chaque réponse."""
    corps = {"from": "0", "to": "now", "queries": [
        {"refId": str(i), "datasource": {"uid": "timescaledb"}, "rawSql": r, "format": "table"} for i, r in enumerate(requetes)]}
    demande = urllib.request.Request(f"{GRAFANA}/api/ds/query", json.dumps(corps).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(demande, timeout=10) as r:
        reponses = json.load(r)["results"]
    return [reponses[str(i)]["frames"][0]["data"]["values"] for i in range(len(requetes))]


def attendre(derniere: pd.Timestamp, attente_s: float = 900) -> None:
    """Attend que la mesure datée `derniere` soit dans la base."""
    fin = time.monotonic() + attente_s
    with connexion_base() as cx:
        cx.autocommit = True
        while time.monotonic() < fin:
            if cx.execute("SELECT max(ts) FROM mesures WHERE train = %s", (TRAIN,)).fetchone()[0] == derniere.tz_localize("UTC"):
                return
            time.sleep(0.5)
    raise TimeoutError("Le service n'a pas fini.")


def chronometrer(df: pd.DataFrame) -> dict:
    """Rejoue quatre heures à vitesse accélérée, et note quand Grafana voit chaque mesure et chaque alerte."""
    vues, alertes, arret = [], {}, threading.Event()

    def regarder() -> None:
        while not arret.is_set():
            mesures, trouvees = demander_a_grafana(DERNIERE_MESURE, ALERTES_VUES)
            maintenant = datetime.now(timezone.utc)
            if mesures and mesures[0][0]:
                vues.append((mesures[0][0], maintenant))
            for methode, ts in zip(*(trouvees or ([], []))):
                alertes.setdefault((methode, ts), maintenant)
            arret.wait(0.05)

    observateur = threading.Thread(target=regarder, daemon=True)
    observateur.start()
    debut = time.perf_counter()
    n = rejouer(df, TRAIN, VITESSE)
    duree = time.perf_counter() - debut
    time.sleep(3)
    arret.set()
    observateur.join()

    with connexion_base() as cx:
        envois = pd.DataFrame(cx.execute("SELECT ts, emis_le FROM mesures WHERE train = %s AND ts >= %s AND ts <= %s ORDER BY ts",
                                         (TRAIN, f"{df.index[0]}+00", f"{df.index[-1]}+00")).fetchall(), columns=["ts", "emis_le"])
    ms = (envois.ts - pd.Timestamp(0, tz="UTC")) / pd.Timedelta(milliseconds=1)
    premiere_vue = np.searchsorted([v for v, _ in vues], ms)  # première fois où Grafana montre cette mesure, ou une plus récente
    delais = [(vues[i][1] - e).total_seconds() for i, e in zip(premiere_vue, envois.emis_le)]
    emis = dict(zip(ms.round().astype("int64"), envois.emis_le))
    return {
        "vitesse": VITESSE, "mesures": n, "mesures_par_seconde": round(n / duree, 1), "duree_s": round(duree, 1),
        "delai_mesure_s": {"mediane": round(float(np.median(delais)), 3), "95_pct": round(float(np.quantile(delais, 0.95)), 3),
                           "maximum": round(max(delais), 3)},
        "delai_alerte_s": {m: round((vu - emis[int(ts)]).total_seconds(), 3) for (m, ts), vu in sorted(alertes.items(), key=lambda a: a[0][1])},
    }


def comparer(df: pd.DataFrame) -> dict:
    """Compare la base au calcul classique : mesures, scores et alertes."""
    with ThreadPoolExecutor(1) as groupe, connexion_base() as cx:
        classique = groupe.submit(lambda: (suivre_simples(False), suivre_modeles(False)))
        colonnes = ", ".join(f"sum({c})" for c in (ANALOGIQUES + NUMERIQUES))
        jours = pd.DataFrame(cx.execute(f"SELECT (ts AT TIME ZONE 'UTC')::date, count(*), {colonnes} FROM mesures WHERE train = %s "
                                        "GROUP BY 1 ORDER BY 1", (TRAIN,)).fetchall()).set_index(0).astype(float)
        scores = pd.DataFrame(cx.execute("SELECT methode, ts, score, statut FROM scores WHERE train = %s ORDER BY ts", (TRAIN,)).fetchall(),
                              columns=["methode", "ts", "score", "statut"])
        alertes = pd.DataFrame(cx.execute("SELECT methode, ts FROM alertes WHERE train = %s ORDER BY ts", (TRAIN,)).fetchall(),
                               columns=["methode", "ts"])
        simples, modeles = classique.result()
    par_jour = df[ANALOGIQUES + NUMERIQUES].groupby(df.index.date)
    attendu = pd.concat([par_jour.size(), par_jour.sum()], axis=1).to_numpy(dtype=float)
    memes_mesures = jours.shape == attendu.shape and bool((jours[1].to_numpy() == attendu[:, 0]).all()) and bool(
        np.allclose(jours.to_numpy(), attendu, rtol=1e-9, atol=1e-6))

    fiable, regles, t, resultat = simples["fiable"], charger_regles(), secondes(df.index), {}
    sonneries = simples["sonne"] | modeles["sonne"]
    for methode, calcul in (simples["scores"] | modeles["scores"]).items():
        direct = scores[scores.methode == methode]
        dates = ((direct.ts - pd.Timestamp(0, tz="UTC")) / pd.Timedelta(seconds=1)).to_numpy()
        # La base n'a une ligne que si le score change : entre deux lignes, il garde sa valeur.
        en_direct = np.where(direct.statut == "ok", direct.score.astype(float), np.nan)[np.searchsorted(dates, t, side="right") - 1]
        calcul = np.where(fiable, calcul, np.nan)
        memes_trous = np.isnan(en_direct) == np.isnan(calcul)
        prevues = compter_alertes(df.index[sonneries[methode] & fiable], regles).tz_localize("UTC")
        resultat[methode] = {
            "lignes_en_base": len(direct), "mesures_avec_score": int((~np.isnan(calcul)).sum()),
            "mesures_sans_accord": int((~memes_trous).sum()), "ecart_max": float(np.nanmax(np.abs(en_direct - calcul))),
            "alertes": len(prevues), "alertes_identiques": prevues.tolist() == alertes[alertes.methode == methode].ts.tolist(),
        }
    return {"mesures_du_fichier": len(df), "mesures_en_base": int(jours[1].sum()), "mesures_identiques": memes_mesures, "methodes": resultat}


def main() -> None:
    df = charger()
    resultat = json.loads(SORTIE.read_text(encoding="utf-8")) if "--comparer" in sys.argv else {}
    if not resultat:
        with connexion_base() as cx:
            if cx.execute("SELECT EXISTS (SELECT 1 FROM mesures WHERE train = %s)", (TRAIN,)).fetchone()[0]:
                sys.exit("La base contient déjà ce train : lancer d'abord python src/remettre_a_zero.py --oui")
        debut = time.perf_counter()
        avant = df[df.index < CHRONO[0]]
        n = rejouer(avant, TRAIN, 0)
        attendre(avant.index[-1])
        resultat["debit"] = {"mesures": n, "mesures_par_seconde": round(n / (time.perf_counter() - debut))}
        print("Débit :", resultat["debit"], flush=True)
        resultat["delai"] = chronometrer(df[(df.index >= CHRONO[0]) & (df.index < CHRONO[1])])
        print("Délai :", resultat["delai"], flush=True)
        rejouer(df[df.index >= CHRONO[1]], TRAIN, 0)
        attendre(df.index[-1])
    resultat["comparaison"] = comparer(df)
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
