"""Coupe brutalement les services pendant le flux, puis vérifie que le résultat est le même que sans coupure.

Usage (services démarrés) :
    python src/prouver_fiabilite.py              vraies mesures, écrit docs/resultats/10_fiabilite.json
    python src/prouver_fiabilite.py --inventees  mesures inventées, pour GitHub Actions

La référence est un calcul fait à part, dans ce programme, sans Kafka ni base. Chaque mesure,
score, alerte et heure de la base doit lui correspondre, une seule fois.
"""
import json
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone

import pandas as pd
import psycopg
from confluent_kafka import Consumer, KafkaException, Producer, TopicPartition

from donnees import ANALOGIQUES, NUMERIQUES, RACINE, charger
from detection import Detecteur, charger_modeles
from rejeu import rejouer
from services import CLIENT_KAFKA, SERVICE, SUJET, connexion_base

SORTIE = RACINE / "docs" / "resultats" / "10_fiabilite.json"
PERIODE = ("2020-05-05", "2020-06-08")  # 35 jours, dont les pannes 2 et 3
AVANCE_MAX = 5000  # l'envoi attend quand le service a plus de messages de retard : le flux dure donc jusqu'au bout
ARRET_S = 3  # durée d'une coupure, avant la relance
# (part du flux déjà traitée, services tués)
COUPURES = [(0.10, ["service"]), (0.30, ["kafka"]), (0.50, ["base"]), (0.70, ["service"]), (0.85, ["service", "kafka", "base"])]
TABLES = ("mesures", "scores", "alertes", "heures")
CLE = {"mesures": ["ts"], "scores": ["methode", "ts"], "alertes": ["methode", "ts"], "heures": ["ts"]}
ECART_MAX = 1e-9


def compose(*commande: str) -> None:
    subprocess.run(["docker", "compose", *commande], cwd=RACINE, check=True, capture_output=True)


def position() -> int | None:
    """Prochain message à lire selon le marque-page, ou None si la base ne répond pas."""
    try:
        with connexion_base() as cx:
            ligne = cx.execute("SELECT prochain_message FROM reprise WHERE sujet = %s", (SUJET,)).fetchone()
            return ligne[0] if ligne else 0
    except psycopg.OperationalError:
        return None


def fin_du_sujet() -> int | None:
    """Numéro qui suivra le dernier message du sujet, ou None si Kafka ne répond pas."""
    lecture = Consumer(CLIENT_KAFKA | {"group.id": "preuve"})
    try:
        return lecture.get_watermark_offsets(TopicPartition(SUJET, 0), timeout=3)[1]
    except KafkaException:
        return None
    finally:
        lecture.close()


def attendre(condition, delai_s: float, quoi: str) -> float:
    """Attend que la condition soit vraie. Renvoie le temps passé."""
    debut = time.monotonic()
    while not condition():
        if time.monotonic() - debut > delai_s:
            raise TimeoutError(f"Trop long : {quoi}")
        time.sleep(0.1)
    return time.monotonic() - debut


def en_bonne_sante() -> bool:
    try:
        with urllib.request.urlopen(f"{SERVICE}/sante", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def couper(services: list[str]) -> dict:
    """Tue les services sans prévenir : aucun n'a le temps de finir son travail.

    La reprise est finie quand le service a rattrapé tous les messages présents à la relance, plus un.
    Attendre un message quelconque serait trop facile : le service en garde quelques-uns d'avance.
    """
    compose("kill", *services)
    coupe = time.monotonic()
    time.sleep(ARRET_S)
    compose("start", *[s for s in ("base", "kafka", "service") if s in services])
    attendre(lambda: fin_du_sujet() is not None, 60, "Kafka ne revient pas")
    fin = fin_du_sujet()
    attendre(lambda: (position() or 0) > fin, 180, "le calcul ne repart pas")
    return {"services": services, "reprise_s": round(time.monotonic() - coupe, 1)}


def envoyer_messages_abimes(train: str) -> int:
    """Des messages que le service doit refuser sans se bloquer."""
    maintenant = datetime.now(timezone.utc)
    bon = {"train": train, "ts": "2020-01-01T00:00:00+00:00", "emis_le": maintenant.isoformat(),
           **{c: 1.0 for c in ANALOGIQUES}, **{c: 0 for c in NUMERIQUES}}
    mauvais = [b"pas une mesure", json.dumps({k: v for k, v in bon.items() if k != "TP2"}).encode(),
               json.dumps(bon | {"TP2": float("inf")}).encode(), json.dumps(bon | {"COMP": 7}).encode(),
               json.dumps(bon | {"ts": (maintenant + timedelta(days=365)).isoformat()}).encode()]
    envoi = Producer(CLIENT_KAFKA | {"enable.idempotence": True})
    for m in mauvais:
        envoi.produce(SUJET, key=train, value=m)
    assert envoi.flush(60) == 0
    return len(mauvais)


def reference(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Ce que la base doit contenir, calculé d'un seul trait."""
    d, scores, alertes, heures = Detecteur(charger_modeles()), [], [], []
    dates = df.index.tz_localize("UTC")
    for ts, a, c in zip(dates, df[ANALOGIQUES].to_numpy().tolist(), (df.DV_eletric == 1).tolist()):
        r = d.ajouter(ts.timestamp(), a, c)
        scores += [(m, ts, s, statut) for m, s, _, statut in r.scores]
        alertes += [(m, ts, s) for m, s, _, _ in r.alertes]
        heures += [(pd.Timestamp(r.heure[0] * 3600, unit="s", tz="UTC"), *r.heure[1])] if r.heure else []
    mesures = df[ANALOGIQUES + NUMERIQUES].astype(float).set_axis([c.lower() for c in ANALOGIQUES + NUMERIQUES], axis=1)
    return {"mesures": mesures.rename_axis("ts").set_index(dates.rename("ts")).reset_index(),
            "scores": pd.DataFrame(scores, columns=["methode", "ts", "score", "statut"]),
            "alertes": pd.DataFrame(alertes, columns=["methode", "ts", "score"]),
            "heures": pd.DataFrame(heures, columns=["ts", *(f"x{i}" for i in range(15))])}


def lire_base(train: str, depart: int) -> tuple[dict[str, pd.DataFrame], int]:
    """Ce que la base contient vraiment, et le nombre de messages refusés depuis le début de l'essai."""
    capteurs = ", ".join(c.lower() for c in ANALOGIQUES + NUMERIQUES)
    requetes = {"mesures": f"SELECT ts, {capteurs} FROM mesures", "scores": "SELECT methode, ts, score, statut FROM scores",
                "alertes": "SELECT methode, ts, score FROM alertes",
                "heures": "SELECT heure AS ts, " + ", ".join(f"valeurs[{i + 1}] AS x{i}" for i in range(15)) + " FROM heures"}
    with connexion_base() as cx:
        tables = {}
        for nom, requete in requetes.items():
            c = cx.execute(f"{requete} WHERE train = %s", (train,))
            tables[nom] = pd.DataFrame(c.fetchall(), columns=[d.name for d in c.description])
        refuses = cx.execute("SELECT count(*) FROM refus WHERE sujet = %s AND numero >= %s", (SUJET, depart)).fetchone()[0]
    return tables, refuses


def comparer(attendu: pd.DataFrame, trouve: pd.DataFrame, cle: list[str]) -> dict:
    """Lignes perdues, en trop, comptées deux fois ou différentes."""
    doubles = int(trouve.duplicated(cle).sum())
    t = trouve.drop_duplicates(cle).assign(ts=lambda x: pd.to_datetime(x.ts, utc=True).astype("datetime64[ns, UTC]"))
    a = attendu.assign(ts=attendu.ts.astype("datetime64[ns, UTC]"))
    ensemble = a.merge(t, on=cle, how="outer", suffixes=("", "_base"), indicator=True)
    communes = ensemble[ensemble._merge == "both"]
    differentes = pd.Series(False, index=communes.index)
    for colonne in attendu.columns.difference(cle):
        x, y = communes[colonne], communes[f"{colonne}_base"]
        if colonne == "statut":
            differentes |= x != y
        else:
            x, y = x.astype(float), y.astype(float)
            differentes |= (x.isna() != y.isna()) | ((x - y).abs() > ECART_MAX)
    return {"attendues": len(attendu), "en_base": len(trouve), "perdues": int((ensemble._merge == "left_only").sum()),
            "en_trop": int((ensemble._merge == "right_only").sum()), "doubles": doubles, "differentes": int(differentes.sum())}


def main() -> None:
    inventees = "--inventees" in sys.argv
    if inventees:
        from donnees_inventees import inventer
        df = inventer(12)
    else:
        df = charger().loc[PERIODE[0]:PERIODE[1]]
    train = f"preuve {uuid.uuid4().hex[:6]}"
    attendre(en_bonne_sante, 60, "le service n'est pas prêt")
    depart, coupures, erreurs = position(), [], []

    def freiner(envoyees: int) -> None:
        attendre(lambda: envoyees - ((position() or 0) - depart) < AVANCE_MAX, 300, "le service ne suit plus")

    def envoyer() -> None:
        try:
            rejouer(df, train, vitesse=0, freiner=freiner)
        except Exception as e:
            erreurs.append(e)

    debut = time.monotonic()
    with ProcessPoolExecutor(1) as groupe:
        calcul = groupe.submit(reference, df)
        flux = threading.Thread(target=envoyer)
        flux.start()
        for part, services in COUPURES:
            attendre(lambda: (position() or 0) - depart >= part * len(df), 300, "le flux n'avance pas")
            coupures.append({"part_du_flux": part} | couper(services))
            print(f"Coupure de {', '.join(services)} à {100 * part:.0f} % : reprise en {coupures[-1]['reprise_s']} s", flush=True)
        flux.join()
        assert not erreurs, erreurs
        abimes = envoyer_messages_abimes(train)
        # Le même morceau est envoyé une seconde fois : la base ne doit pas changer.
        renvoyees = rejouer(df.iloc[len(df) // 2:len(df) // 2 + 5000], train, vitesse=0)
        fin = fin_du_sujet()
        attendre(lambda: position() == fin, 300, "le service n'a pas fini")
        duree = time.monotonic() - debut
        attendu = calcul.result()

    tables, refuses = lire_base(train, depart)
    resultat = {
        "mesures_envoyees": len(df), "duree_s": round(duree), "coupures": coupures,
        "messages_abimes": abimes, "messages_refuses": refuses, "mesures_renvoyees": renvoyees,
        "messages_kafka": fin - depart, "tables": {t: comparer(attendu[t], tables[t], CLE[t]) for t in TABLES},
        "alertes_par_methode": tables["alertes"].methode.value_counts().sort_index().to_dict(),
    }
    print(json.dumps(resultat, ensure_ascii=False, indent=1))
    fautes = [t for t, r in resultat["tables"].items() if r["perdues"] or r["en_trop"] or r["doubles"] or r["differentes"]]
    if fautes or refuses != abimes or attendu["alertes"].empty:
        sys.exit(f"ÉCHEC : {fautes or 'messages refusés, ou aucune alerte à comparer'}")
    if not inventees:
        SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("OK : rien de perdu, rien en double, mêmes résultats que sans coupure.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
