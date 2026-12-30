"""Juge les quatre méthodes sur la période de test, avec les règles du cahier des charges.

Usage :
    python src/evaluer.py --repetition  répétition générale, sans lire la période de test
    python src/evaluer.py               juge les méthodes et écrit docs/resultats/08_*
    python src/evaluer.py --verifier    rejoue les méthodes une mesure à la fois et compare

Rien n'est réglé ici : les seuils sont ceux de config/methodes.yaml, et les modèles ceux
de src/entrainer_modeles.py. Le programme s'arrête si les alertes d'avant le test ne sont
pas exactement celles déjà publiées.
"""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import joblib
import numpy as np
import pandas as pd

from budget_alertes import SEMAINE_H
from carte_ewma import CarteEWMA
from donnees import ANALOGIQUES, PERIODES, RACINE, charger
from entrainer_modeles import DOSSIER, METHODES, Heures, lisser_tout
from modeles import SuiviModele
from qualite import Surveillance, heures, lignes_surveillees
from regle_simple import SuiviRegle, doit_sonner
from regler_methodes import BUDGET, Compteur, charger_reglages, lignes, observer, suivre_carte
from regles import (FAUSSE, PREDITE, UTILE, charger_regles, classer_alertes, compter_alertes, cout_total,
                    hors_pannes, juger_panne, pannes, recommander)

SORTIE = RACINE / "docs" / "resultats"
DEBUT_TEST = pd.Timestamp(PERIODES["test"][0])
MODELES = tuple(METHODES)


def lire(repetition: bool) -> pd.DataFrame:
    df = charger([*ANALOGIQUES, "DV_eletric"])
    return df[df.index < DEBUT_TEST] if repetition else df


def suivre_simples(repetition: bool) -> dict:
    """Règle simple et carte EWMA sur tout le fichier."""
    regles, reglages = charger_regles(), charger_reglages()
    df, seuils, carte = lire(repetition), reglages["regle_simple"], reglages["carte_ewma"]
    vu, finies = observer(df, regles, carte["mesures_min_par_heure"])
    score, _ = suivre_carte(finies, df.index, carte, None)
    remplissage_long = vu.en_cours > seuils["remplissage_en_cours_max_min"]
    repos_courts = vu.plus_long_repos < seuils["repos_min_min"]
    repos = vu.plus_long_repos.replace(np.inf, np.nan)  # pas de score avant 5 cycles complets
    regle = np.maximum(vu.en_cours / seuils["remplissage_en_cours_max_min"], seuils["repos_min_min"] / repos)
    fins = [i for i, *_ in finies]
    par_heure = pd.DataFrame({"part_en_charge_pct": [100 * p for *_, p in finies], "carte EWMA": score[fins]},
                             index=pd.to_datetime([h * 3600 for _, h, _ in finies], unit="s"))
    return {"fiable": vu.fiable.to_numpy(), "par_heure": par_heure,
            "scores": {"règle simple": regle.to_numpy(), "carte EWMA": score},
            "sonne": {"règle simple": (remplissage_long | repos_courts).to_numpy(), "carte EWMA": score > carte["limite"]}}


def suivre_modeles(repetition: bool) -> dict:
    """Isolation Forest et autoencodeur sur tout le fichier."""
    regles, reglages = charger_regles(), charger_reglages()
    carte = reglages["carte_ewma"]
    h = Heures(lire(repetition), regles, carte["mesures_min_par_heure"])
    sonne, scores, par_heure = {}, {}, pd.DataFrame(index=h.debuts)
    for methode in MODELES:
        garde = joblib.load(DOSSIER / f"{methode}.joblib")
        normaliseur, niveaux = h.niveaux(reglages[methode]["jours_reference"])
        assert (normaliseur.plancher == garde["normaliseur"].plancher).all(), "Le modèle ne correspond pas aux données."
        pret = ~np.isnan(niveaux[:, 0, 0])
        bruts = np.full(len(h.x), np.nan)
        bruts[pret] = garde["modele"].score((h.x[pret] - niveaux[pret, 0]) / niveaux[pret, 1])
        par_heure[methode] = lisser_tout(h.numeros, bruts, carte["lissage"])
        scores[methode] = h.etaler(par_heure[methode].to_numpy())
        sonne[methode] = scores[methode] > reglages[methode]["seuil"]
    return {"sonne": sonne, "scores": scores, "par_heure": par_heure}


def suivre(repetition: bool) -> tuple[np.ndarray, dict, pd.DataFrame]:
    """Mesures fiables, moments où chaque méthode sonne, et scores par heure."""
    with ProcessPoolExecutor(2) as groupe:
        simples, modeles = groupe.submit(suivre_simples, repetition), groupe.submit(suivre_modeles, repetition)
        simples, modeles = simples.result(), modeles.result()
    return simples["fiable"], simples["sonne"] | modeles["sonne"], simples["par_heure"].join(modeles["par_heure"])


def comparer_avant_le_test(dates: pd.DatetimeIndex, fiable: np.ndarray, sonne: dict, regles: dict) -> None:
    """Les alertes d'avant le test doivent être celles publiées lors du réglage."""
    publiees = pd.concat([pd.read_csv(SORTIE / f, parse_dates=["alerte"]) for f in ("06_alertes.csv", "07_alertes.csv")])
    compteur = Compteur(dates, fiable, regles)
    for methode, s in sonne.items():
        trouvees = {(nom, date) for nom, liste in compteur.alertes(s).items() for date in liste}
        p = publiees[publiees.methode == methode]
        if trouvees != set(zip(p.periode, p.alerte)):
            sys.exit(f"{methode} : les alertes d'avant le test ont changé, l'évaluation s'arrête.")
        print(f"{methode} : {len(trouvees)} alertes avant le test, identiques à celles publiées")


def semaines_surveillees(df: pd.DataFrame, regles: dict, variante: bool) -> float:
    """Durée pendant laquelle une fausse alerte est possible, sur la période de test."""
    garder = lignes_surveillees(df, regles) & (df.index >= DEBUT_TEST) & hors_pannes(df.index, pannes(regles, variante))
    return heures(df, garder) / SEMAINE_H


def bilan(alertes: pd.DatetimeIndex, instants: pd.DatetimeIndex, regles: dict, semaines: float, variante: bool) -> dict:
    """Résultat complet d'une méthode, panne par panne."""
    liste, limite = pannes(regles, variante), regles["fausses_alertes"]["max_par_semaine"]
    jugees = []
    for p in liste:
        j = juger_panne(alertes, p)
        pendant = instants[(instants >= p.ouverture) & (instants <= p.fin)]
        # Une alerte donnée peu avant retarde la suivante de 24 h : on garde aussi le premier moment où la méthode sonne.
        jugees.append(j | {"sonne_des": pendant[0] if len(pendant) else pd.NaT})
    classees = classer_alertes(alertes, liste)
    fausses = int(((classees.classement == FAUSSE) & (classees.alerte >= DEBUT_TEST)).sum())
    jugements = [j["jugement"] for j in jugees]
    utiles = {j["panne"]: j["delai_h"] for j in jugees if j["jugement"] in (PREDITE, UTILE)}
    couts = {prix: cout_total(jugements, fausses, regles, prix) for prix in regles["couts"]["panne_manquee_variantes"]}
    prix = regles["couts"]["panne_manquee"]
    fenetres_h = [(p.limite - p.ouverture) / pd.Timedelta(hours=1) for p in liste]
    return {
        "pannes": jugees, "utiles": utiles, "fausses_alertes": fausses, "par_semaine": fausses / semaines,
        "limite_respectee": fausses <= math.floor(limite * semaines), "cout": couts[prix], "couts": couts,
        # Une méthode qui sonne au hasard, au même rythme, trouverait en moyenne ce nombre de pannes.
        "pannes_trouvees_par_hasard": sum(1 - math.exp(-fausses / semaines * f / SEMAINE_H) for f in fenetres_h),
    }


def conclure(bilans: dict, regles: dict, prix: float) -> str | None:
    """Méthode recommandée si une panne manquée coûte `prix` déplacements inutiles."""
    rien = prix * len(pannes(regles))  # ne rien installer : toutes les pannes sont manquées
    return recommander({m: {"utiles": b["utiles"], "cout": b["couts"][prix],
                            "permise": b["limite_respectee"] and b["couts"][prix] < rien} for m, b in bilans.items()}, regles)


def ecrire_json(resultat: dict) -> None:
    def simple(x):
        if x is None or x is pd.NaT or (isinstance(x, float) and math.isnan(x)):
            return None
        if isinstance(x, dict):
            return {str(k): simple(v) for k, v in x.items()}
        if isinstance(x, list):
            return [simple(v) for v in x]
        return str(x) if isinstance(x, pd.Timestamp) else round(x, 2) if isinstance(x, float) else x

    texte = json.dumps(simple(resultat), ensure_ascii=False, indent=2)
    (SORTIE / "08_evaluation.json").write_text(texte + "\n", encoding="utf-8")
    print(texte)


def main(repetition: bool) -> None:
    regles, df = charger_regles(), lire(repetition)
    fiable, sonne, par_heure = suivre(repetition)
    comparer_avant_le_test(df.index, fiable, sonne, regles)
    if repetition:
        print("Répétition réussie. La période de test n'a pas été lue.")
        return

    instants = {m: df.index[s & fiable] for m, s in sonne.items()}
    # Le compte se fait sur tout le fichier : une alerte encore active à l'ouverture du test n'est pas comptée deux fois.
    alertes = {m: compter_alertes(i, regles) for m, i in instants.items()}
    resultat = {}
    for nom, variante in (("principal", False), ("maintenance_du_30_avril", True)):
        semaines = semaines_surveillees(df, regles, variante)
        bilans = {m: bilan(a, instants[m], regles, semaines, variante) for m, a in alertes.items()}
        resultat[nom] = {
            "semaines_surveillees": semaines,
            "fausses_alertes_max": math.floor(regles["fausses_alertes"]["max_par_semaine"] * semaines),
            "methodes": bilans,
            "recommandee_selon_le_cout": {p: conclure(bilans, regles, p) for p in regles["couts"]["panne_manquee_variantes"]},
        }
    principal = resultat["principal"]
    assert round(principal["semaines_surveillees"], 2) == BUDGET["test"]["semaines_surveillees"]
    principal["recommandee"] = principal["recommandee_selon_le_cout"][regles["couts"]["panne_manquee"]]

    liste, ok = pannes(regles), lignes_surveillees(df, regles)
    resultat["mesures_disponibles"] = [{
        "panne": p.numero, "fenetre_h": (p.limite - p.ouverture) / pd.Timedelta(hours=1),
        "mesurees_h": heures(df, ok & (df.index >= p.ouverture) & (df.index <= p.limite))} for p in liste]

    tableau = pd.concat([classer_alertes(a[a >= liste[0].ouverture], liste).assign(methode=m) for m, a in alertes.items()])
    tableau[["methode", "alerte", "classement", "panne"]].to_csv(SORTIE / "08_alertes.csv", index=False)
    par_heure[par_heure.index >= liste[0].ouverture].round(4).to_csv(SORTIE / "08_heures.csv", index_label="heure")
    ecrire_json(resultat)
    print(tableau.to_string(index=False))


def rejouer(methode: str) -> list[pd.Timestamp]:
    """Alertes d'une méthode qui reçoit tout le fichier une mesure à la fois, comme en direct."""
    regles, reglages, df = charger_regles(), charger_reglages(), lire(False)
    carte, surveillance = reglages["carte_ewma"], Surveillance(regles)
    if methode in MODELES:
        garde = joblib.load(DOSSIER / f"{methode}.joblib")
        suivi = SuiviModele(garde["modele"], garde["normaliseur"], carte["lissage"], carte["mesures_min_par_heure"])
        seuil = reglages[methode]["seuil"]
    else:
        suivi, seuil = SuiviRegle() if methode == "règle simple" else CarteEWMA(carte), carte["limite"]
    sonne = []
    for t, analogiques, en_charge in lignes(df):
        fiable = surveillance.ajouter(t, analogiques)
        if methode == "règle simple":
            m = suivi.ajouter(t, analogiques, en_charge)
            alarme = m is not None and doit_sonner(m, reglages["regle_simple"])
        else:
            score = suivi.ajouter(t, en_charge, fiable) if methode == "carte EWMA" else suivi.ajouter(t, analogiques, en_charge, fiable)
            alarme = score is not None and score > seuil
        sonne.append(fiable and alarme)
    alertes = compter_alertes(df.index[np.array(sonne)], regles)
    return alertes[alertes >= pannes(regles)[0].ouverture].tolist()


def verifier() -> None:
    publiees = pd.read_csv(SORTIE / "08_alertes.csv", parse_dates=["alerte"])
    methodes, differentes = ["isolation_forest", "autoencodeur", "règle simple", "carte EWMA"], 0
    with ProcessPoolExecutor(len(methodes)) as groupe:
        for methode, alertes in zip(methodes, groupe.map(rejouer, methodes)):
            identiques = alertes == publiees[publiees.methode == methode].alerte.tolist()
            differentes += not identiques
            print(f"{methode} : {len(alertes)} alerte(s), {'identiques' if identiques else 'DIFFÉRENTES'}")
    sys.exit(differentes > 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    verifier() if "--verifier" in sys.argv else main("--repetition" in sys.argv)
