"""Calcule les petits fichiers de la démo en ligne : les quatre pannes, minute par minute.

Usage : python src/preparer_demo.py (environ une minute)
Les alertes doivent être celles de l'évaluation, à la seconde près. Sinon, rien n'est écrit.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from detection import JOURS_DE_MEMOIRE, Detecteur, charger_modeles
from donnees import ANALOGIQUES, PANNES, RACINE, charger

SORTIE = RACINE / "demo" / "donnees"
# Ce que la démo montre de chaque panne : un peu avant la première alerte, et un peu après la dernière.
FENETRES = {1: ("2020-04-17 20:00", "2020-04-18 04:00"), 2: ("2020-05-29 20:00", "2020-05-30 04:00"),
            3: ("2020-06-05 06:00", "2020-06-05 14:00"), 4: ("2020-07-14 18:00", "2020-07-15 18:00")}
COLONNES = {"Reservoirs": "reservoir", "DV_pressure": "purge", "DV_eletric": "remplissage"}


def calculer(numero: int) -> tuple[pd.DataFrame, list[dict]]:
    """Une ligne par minute (moyenne des capteurs, dernier score divisé par le seuil), et les alertes."""
    debut, fin = map(pd.Timestamp, FENETRES[numero])
    df = charger().loc[debut - pd.Timedelta(days=JOURS_DE_MEMOIRE + 3):fin]
    detecteur, rapports, lignes, alertes = Detecteur(charger_modeles()), {}, [], []
    for t, a, c in zip(df.index, df[ANALOGIQUES].to_numpy().tolist(), (df.DV_eletric == 1).tolist()):
        r = detecteur.ajouter(t.timestamp(), a, c)
        rapports |= {m: s / seuil if s is not None else None for m, s, seuil, _ in r.scores}
        if t >= debut:
            lignes.append({"date": t.floor("min"), **rapports})
            alertes += [{"methode": m, "date": str(t), "mesures": mesures} for m, _, _, mesures in r.alertes]
    capteurs = df.loc[debut:, list(COLONNES)].rename(columns=COLONNES)
    minutes = capteurs.groupby(capteurs.index.floor("min")).mean().rename_axis("date")
    scores = pd.DataFrame(lignes).groupby("date").last()  # une cellule vide veut dire : pas de score
    return minutes.join(scores).round(4), alertes


def alertes_de_l_etude(numero: int) -> set[tuple[str, str]]:
    a = pd.read_csv(RACINE / "docs" / "resultats" / "08_alertes.csv")
    debut, fin = FENETRES[numero]
    return set(a[(a.alerte >= debut) & (a.alerte <= fin)][["methode", "alerte"]].itertuples(index=False, name=None))


def main() -> None:
    evaluation = json.loads((RACINE / "docs" / "resultats" / "08_evaluation.json").read_text(encoding="utf-8"))["principal"]
    with ProcessPoolExecutor(4) as groupe:
        resultats = dict(zip(FENETRES, groupe.map(calculer, FENETRES)))
    for numero, (_, alertes) in resultats.items():
        trouvees, attendues = {(a["methode"], a["date"]) for a in alertes}, alertes_de_l_etude(numero)
        if trouvees != attendues:
            sys.exit(f"ÉCHEC, panne {numero} : {sorted(trouvees ^ attendues)}")
    SORTIE.mkdir(parents=True, exist_ok=True)
    for numero, (minutes, _) in resultats.items():
        minutes.to_csv(SORTIE / f"panne_{numero}.csv", lineterminator="\n")
    resume = {
        "pannes": {n: {"debut": PANNES[n - 1][0], "fin": PANNES[n - 1][1], "alertes": a} for n, (_, a) in resultats.items()},
        "fausses_alertes": {m: r["fausses_alertes"] for m, r in evaluation["methodes"].items()},
        "fausses_alertes_max": evaluation["fausses_alertes_max"], "semaines_surveillees": evaluation["semaines_surveillees"],
    }
    (SORTIE / "resume.json").write_text(json.dumps(resume, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Mêmes alertes que l'évaluation. Fichiers écrits dans demo/donnees.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
