"""Choisit les seuils des deux méthodes simples, sans jamais lire la période de test.

Usage :
    python src/regler_methodes.py             choisit les seuils et écrit docs/resultats/06_*
    python src/regler_methodes.py --verifier  rejoue tout avec les seuils inscrits dans
                                              config/methodes.yaml, une mesure à la fois

La façon de choisir est fixée à l'avance : pour chaque seuil, on garde la valeur la
plus sensible qui respecte la limite de fausses alertes sur la période de réglage.
"""
import json
import sys

import numpy as np
import pandas as pd
import yaml

from carte_ewma import HEURE_S, CarteEWMA, PartParHeure, reference
from cycles import secondes
from donnees import ANALOGIQUES, PERIODES, RACINE, charger
from qualite import Surveillance
from regle_simple import SuiviRegle, doit_sonner
from regles import charger_regles, compter_alertes, hors_pannes, pannes

REGLAGES = RACINE / "config" / "methodes.yaml"
SORTIE = RACINE / "docs" / "resultats"
BUDGET = json.loads((SORTIE / "03_budget_alertes.json").read_text(encoding="utf-8"))["periodes"]

# Valeurs essayées, de la plus sensible à la moins sensible.
REMPLISSAGES_MIN = [5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 300]
REPOS_MIN = list(range(20, 0, -1))
REFERENCES = ["fixe", 7, 14, 28]  # février à mi-mars, ou les derniers jours
LIMITES = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150, 200]


def charger_reglages() -> dict:
    return yaml.safe_load(REGLAGES.read_text(encoding="utf-8"))


def lire_avant_le_test() -> pd.DataFrame:
    df = charger([*ANALOGIQUES, "DV_eletric"])
    return df[df.index < PERIODES["test"][0]]


def lignes(df: pd.DataFrame):
    """Chaque mesure : date en secondes, capteurs analogiques, compresseur en charge ou non."""
    return zip(secondes(df.index).tolist(), df[ANALOGIQUES].to_numpy().tolist(), (df["DV_eletric"] == 1).tolist())


def observer(df: pd.DataFrame, regles: dict, minimum: int) -> tuple[pd.DataFrame, list]:
    """Passe une fois sur les mesures. Garde ce dont les seuils ont besoin, et chaque heure finie."""
    surveillance, regle, parts = Surveillance(regles), SuiviRegle(), PartParHeure(minimum)
    fiable, en_cours, plus_long_repos, heures = [], [], [], []
    for i, (t, analogiques, en_charge) in enumerate(lignes(df)):
        ok, m = surveillance.ajouter(t, analogiques), regle.ajouter(t, analogiques, en_charge)
        fiable.append(ok)
        en_cours.append(m.remplissage_en_cours if m else 0.0)
        plus_long_repos.append(max(m.repos) if m else np.inf)
        finie = parts.ajouter(t, en_charge, ok)
        if finie:
            heures.append((i, *finie))
    return pd.DataFrame({"fiable": fiable, "en_cours": en_cours, "plus_long_repos": plus_long_repos}, index=df.index), heures


def suivre_carte(heures: list, dates: pd.DatetimeIndex, reglages: dict, fixe) -> tuple[np.ndarray, np.ndarray]:
    """Score à chaque mesure, et niveau (milieu, écart) de la référence à chaque mesure."""
    carte, n = CarteEWMA(reglages, fixe), len(dates)
    numero = secondes(dates) // HEURE_S
    score, niveau = np.full(n, np.nan), np.full((n, 2), np.nan)
    bornes = [i for i, *_ in heures[1:]] + [n]
    for (i, heure, part), fin in zip(heures, bornes):
        if carte.ajouter_heure(heure, part) is not None:
            niveau[i:fin] = carte.milieu, carte.ecart_moyenne()
            score[i:fin] = np.where(numero[i:fin] == heure + 1, carte.score, np.nan)
    return score, niveau


class Compteur:
    """Compte les alertes comme le demande le cahier des charges.

    Le compte se fait sur la suite complète des jours, puis chaque alerte est rangée
    selon sa date. Retirer les jours suspects avant de compter serait faux : une alerte
    encore active à minuit deviendrait une nouvelle alerte le lendemain.
    """

    def __init__(self, dates: pd.DatetimeIndex, fiable: np.ndarray, regles: dict):
        self.dates, self.fiable, self.regles = dates, fiable, regles
        self.suspects = pd.to_datetime(regles["jours_suspects"])

    def alertes(self, sonne: np.ndarray) -> dict[str, pd.DatetimeIndex]:
        toutes = compter_alertes(self.dates[sonne & self.fiable], self.regles)
        toutes = toutes[hors_pannes(toutes, pannes(self.regles))]
        suspect = toutes.normalize().isin(self.suspects)
        rangees = {nom: toutes[~suspect & (toutes >= PERIODES[nom][0]) & (toutes < PERIODES[nom][1])]
                   for nom in ("apprentissage", "réglage")}
        return rangees | {"jours suspects": toutes[suspect]}


def plus_sensible(valeurs: list, sonne, compteur: Compteur) -> tuple[float, dict]:
    """Première valeur qui respecte la limite, et nombre d'alertes au réglage pour chaque valeur."""
    essais = {v: len(compteur.alertes(sonne(v))["réglage"]) for v in valeurs}
    permises = [v for v, n in essais.items() if n <= BUDGET["réglage"]["fausses_alertes_max"]]
    return permises[0], essais


def decrire_heures(vu: pd.DataFrame, heures: list, score, niveau, limite: float) -> pd.DataFrame:
    """Une ligne par heure finie, pour la figure : ce que chaque méthode regardait."""
    lignes_fin = [i for i, *_ in heures]
    debut = pd.to_datetime([h * HEURE_S for _, h, _ in heures], unit="s")
    milieu, ecart = niveau[lignes_fin].T
    tableau = pd.DataFrame({
        "part_en_charge_pct": [100 * p for *_, p in heures],
        "moyenne_pct": 100 * (milieu + score[lignes_fin] * ecart),
        "limite_pct": 100 * (milieu + limite * ecart),
    }, index=debut)
    fiables = vu[vu.fiable]
    par_heure = fiables.groupby(fiables.index.floor("h"))
    tableau["remplissage_en_cours_max_min"] = par_heure.en_cours.max()
    tableau["plus_long_des_5_repos_min"] = par_heure.plus_long_repos.min()
    return tableau.replace(np.inf, np.nan).round(2)


def verifier() -> None:
    """Rejoue les méthodes comme en temps réel et compare les alertes à celles du réglage."""
    regles, reglages = charger_regles(), charger_reglages()
    assert reglages["carte_ewma"]["jours_reference"] != "fixe"
    df = lire_avant_le_test()
    surveillance, regle, carte = Surveillance(regles), SuiviRegle(), CarteEWMA(reglages["carte_ewma"])
    fiable, sonne = [], {"règle simple": [], "carte EWMA": []}
    for t, analogiques, en_charge in lignes(df):
        ok, m = surveillance.ajouter(t, analogiques), regle.ajouter(t, analogiques, en_charge)
        score = carte.ajouter(t, en_charge, ok)
        fiable.append(ok)
        sonne["règle simple"].append(m is not None and doit_sonner(m, reglages["regle_simple"]))
        sonne["carte EWMA"].append(score is not None and score > reglages["carte_ewma"]["limite"])
    compteur = Compteur(df.index, np.array(fiable), regles)
    publiees = pd.read_csv(SORTIE / "06_alertes.csv", parse_dates=["alerte"])
    for methode, s in sonne.items():
        for nom, dates in compteur.alertes(np.array(s)).items():
            attendues = publiees[(publiees.methode == methode) & (publiees.periode == nom)].alerte.tolist()
            print(f"{methode}, {nom} : {len(dates)} alerte(s), {'identiques' if dates.tolist() == attendues else 'DIFFÉRENTES'}")
            if dates.tolist() != attendues:
                sys.exit(1)


def main() -> None:
    regles, reglages = charger_regles(), charger_reglages()
    df = lire_avant_le_test()
    vu, heures = observer(df, regles, reglages["carte_ewma"]["mesures_min_par_heure"])
    compteur = Compteur(df.index, vu.fiable.to_numpy(), regles)

    # Règle simple : d'abord le signe le plus direct, puis le second avec la limite qui reste.
    en_cours, repos = vu.en_cours.to_numpy(), vu.plus_long_repos.to_numpy()
    remplissage, essais_remplissage = plus_sensible(REMPLISSAGES_MIN, lambda v: en_cours > v, compteur)
    repos_min, essais_repos = plus_sensible(REPOS_MIN, lambda v: (en_cours > remplissage) | (repos < v), compteur)

    # Carte EWMA : la limite la plus sensible pour chaque référence, puis la référence
    # qui sonne au niveau le plus bas, en moyenne, sur la période de réglage.
    suspects = pd.to_datetime(regles["jours_suspects"])
    debut, fin = PERIODES["apprentissage"]
    parts = [p for i, _, p in heures if debut <= str(df.index[i]) < fin and df.index[i].normalize() not in suspects]
    fixe = reference(parts)
    essais_carte, scores = [], {}
    for ref in REFERENCES:
        r = reglages["carte_ewma"] | {"jours_reference": None if ref == "fixe" else ref}
        score, niveau = suivre_carte(heures, df.index, r, fixe if ref == "fixe" else None)
        limite, essais = plus_sensible(LIMITES, lambda v: score > v, compteur)
        n = (df.index >= PERIODES["réglage"][0]) & ~np.isnan(score)
        essais_carte.append({"reference": ref, "limite": limite, "alertes_au_reglage": essais,
                             "sonne_au_dessus_de_pct": round(100 * float(np.nanmean(niveau[n, 0] + limite * niveau[n, 1])), 2)})
        scores[ref] = (score, niveau, limite)
    choisie = min(essais_carte, key=lambda e: e["sonne_au_dessus_de_pct"])

    score, niveau, limite = scores[choisie["reference"]]
    sonneries = {"règle simple": (en_cours > remplissage) | (repos < repos_min), "carte EWMA": score > limite}
    alertes = {m: compteur.alertes(s) for m, s in sonneries.items()}
    tableau = [{"methode": m, "periode": nom, "alerte": date} for m, a in alertes.items() for nom, dates in a.items() for date in dates]
    comptes = {m: {nom: len(dates) for nom, dates in a.items()} for m, a in alertes.items()}
    resultat = {
        "regle_simple": {"remplissage_en_cours_max_min": remplissage, "repos_min_min": repos_min,
                         "essais_remplissage": essais_remplissage, "essais_repos": essais_repos},
        "carte_ewma": {"jours_reference": choisie["reference"], "limite": limite,
                       "reference_fixe_pct": [round(100 * x, 2) for x in fixe], "essais": essais_carte},
        "alertes": comptes,
        "permises": {nom: BUDGET[nom]["fausses_alertes_max"] for nom in ("apprentissage", "réglage")},
    }
    pd.DataFrame(tableau).to_csv(SORTIE / "06_alertes.csv", index=False)
    decrire_heures(vu, heures, score, niveau, limite).to_csv(SORTIE / "06_heures.csv", index_label="heure")
    (SORTIE / "06_reglage.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=1))
    print(pd.DataFrame(tableau).to_string(index=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    verifier() if "--verifier" in sys.argv else main()
