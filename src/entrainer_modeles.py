"""Entraîne les deux modèles d'IA et choisit leur seuil, sans jamais lire la période de test.

Usage :
    python src/entrainer_modeles.py             entraîne, compare et écrit docs/resultats/07_*
    python src/entrainer_modeles.py --verifier  rejoue les modèles gardés, une mesure à la fois

Si MLflow est installé (requirements-etude.txt), les essais sont enregistrés sur ce PC :
    mlflow ui --backend-store-uri sqlite:///mlflow.db

Choix fixés à l'avance :
- le seuil est le plus sensible qui respecte la limite de fausses alertes au réglage ;
- la variante gardée est celle qui sonne pour la plus petite fuite simulée.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import joblib
import numpy as np
import pandas as pd

from carte_ewma import HEURE_S, lisser
from cycles import secondes
from donnees import PERIODES, RACINE
from modeles import GRAINE, AutoEncodeur, Foret, Normaliseur, SuiviModele, milieu_et_ecart
from qualite import Surveillance
from regler_methodes import BUDGET, Compteur, charger_reglages, lignes, lire_avant_le_test
from regles import charger_regles, pannes
from resume_heure import ResumeParHeure, caracteristiques

SORTIE = RACINE / "docs" / "resultats"
DOSSIER = RACINE / "modeles"  # jamais envoyé sur GitHub
METHODES = {"isolation_forest": (Foret, "heures_par_arbre", [64, 256]),
            "autoencodeur": (AutoEncodeur, "nombres_au_centre", [2, 4])}
REFERENCES = ["fixe", 28]
PARTS = np.arange(5, 101) / 100
GRAINES = range(5)
EN_PARALLELE = 3  # essais lancés en même temps


class Heures:
    """Toutes les heures finies avant le test, avec leur résumé."""

    def __init__(self, df: pd.DataFrame, regles: dict, minimum: int):
        surveillance, resume = Surveillance(regles), ResumeParHeure(minimum)
        fiable, fins, numeros, resumes = [], [], [], []
        for i, (t, analogiques, en_charge) in enumerate(lignes(df)):
            fiable.append(surveillance.ajouter(t, analogiques))
            finie = resume.ajouter(t, analogiques, en_charge, fiable[-1])
            if finie:
                fins.append(i)
                numeros.append(finie[0])
                resumes.append(finie[1])
        self.dates, self.fiable = df.index, np.array(fiable)
        self.fins, self.numeros, self.resumes = fins, np.array(numeros), np.array(resumes)
        self.numero_ligne = secondes(df.index) // HEURE_S
        self.x = caracteristiques(self.resumes)
        self.debuts = pd.to_datetime(self.numeros * HEURE_S, unit="s")
        suspect = self.debuts.normalize().isin(pd.to_datetime(regles["jours_suspects"]))
        self.apprentissage = ~suspect & (self.debuts < PERIODES["apprentissage"][1])
        self.reglage = ~suspect & (self.debuts >= PERIODES["réglage"][0]) & (self.debuts < pannes(regles)[0].ouverture)

    def niveaux(self, reference) -> tuple[Normaliseur, np.ndarray]:
        """Milieu et écart de la référence à chaque heure, NaN tant qu'elle n'est pas prête."""
        plancher = np.maximum(0.1 * self.x[self.apprentissage].std(axis=0), 1e-6)
        fixe = milieu_et_ecart(self.x[self.apprentissage], plancher)
        jours = None if reference == "fixe" else reference
        n, niveaux = Normaliseur(plancher, jours, fixe), np.full((len(self.x), 2, self.x.shape[1]), np.nan)
        for i, (heure, x) in enumerate(zip(self.numeros, self.x)):
            niveau = n.niveau(heure)
            if niveau:
                niveaux[i] = niveau
            n.retenir(heure, x)
        return Normaliseur(plancher, jours, fixe), niveaux

    def etaler(self, scores: np.ndarray) -> np.ndarray:
        """Donne à chaque mesure le score de l'heure précédente, NaN si elle n'est pas complète."""
        resultat = np.full(len(self.dates), np.nan)
        for debut, fin, numero, score in zip(self.fins, [*self.fins[1:], len(self.dates)], self.numeros, scores):
            resultat[debut:fin] = np.where(self.numero_ligne[debut:fin] == numero + 1, score, np.nan)
        return resultat


def lisser_tout(numeros: np.ndarray, bruts: np.ndarray, lissage: float) -> np.ndarray:
    lisses, avant = np.full(len(bruts), np.nan), None
    for i, (numero, brut) in enumerate(zip(numeros, bruts)):
        if not np.isnan(brut):
            lisses[i] = brut if avant is None else lisser(lisses[avant], brut, lissage, numero - numeros[avant])
            avant = i
    return lisses


def choisir_seuil(scores: np.ndarray, par_ligne: np.ndarray, compteur: Compteur) -> float:
    """Baisse le seuil, score après score, tant que la limite de fausses alertes est respectée."""
    seuil = None
    for candidat in np.sort(scores)[::-1]:
        candidat = np.ceil(candidat * 1e4) / 1e4
        if len(compteur.alertes(par_ligne > candidat)["réglage"]) > BUDGET["réglage"]["fausses_alertes_max"]:
            break
        seuil = candidat
    return float(seuil)


def plus_petite_fuite(modele, heures: Heures, niveaux: np.ndarray, seuil: float) -> float | None:
    """Part du temps en charge à partir de laquelle le modèle sonne, sur des fuites simulées.

    Chaque heure du réglage est recalculée comme si le compresseur remplissait plus
    longtemps, avec ses vraies mesures. Une fuite installée donne, une fois lissée, le
    score moyen de ces heures.
    """
    deux_phases = (heures.resumes[..., 0] > 0).all(axis=1)
    choix = heures.reglage & deux_phases
    milieu, ecart = niveaux[choix, 0], niveaux[choix, 1]
    fuites = np.concatenate([(caracteristiques(heures.resumes[choix], p) - milieu) / ecart for p in PARTS])
    muettes = np.flatnonzero(modele.score(fuites).reshape(len(PARTS), -1).mean(axis=1) <= seuil)
    premiere = 0 if len(muettes) == 0 else muettes[-1] + 1  # au-delà, il sonne toujours
    return None if premiere == len(PARTS) else round(100 * float(PARTS[premiere]), 1)


def partager(*contexte) -> None:
    """Donne les données à chaque processus une seule fois, à son démarrage."""
    global CONTEXTE
    CONTEXTE = contexte


def essayer(essai: tuple) -> dict:
    """Entraîne et règle une variante : (méthode, valeur du réglage, référence, graine)."""
    methode, valeur, reference, graine = essai
    heures, compteur, lissage = CONTEXTE
    classe, nom, _ = METHODES[methode]
    normaliseur, niveaux = heures.niveaux(reference)
    pret = ~np.isnan(niveaux[:, 0, 0])
    z = (heures.x - niveaux[:, 0]) / niveaux[:, 1]
    appris = heures.apprentissage & pret
    modele = classe(valeur, graine)
    suivi = modele.entrainer(z[appris], heures.debuts[appris].dayofyear.to_numpy())
    bruts = np.full(len(z), np.nan)
    bruts[pret] = modele.score(z[pret])
    scores = lisser_tout(heures.numeros, bruts, lissage)
    par_ligne = heures.etaler(scores)
    seuil = choisir_seuil(scores[heures.reglage], par_ligne, compteur)
    alertes = compteur.alertes(par_ligne > seuil)
    return {"parametres": {nom: valeur, "jours_reference": reference, "graine": graine, "heures_apprises": int(appris.sum())},
            "seuil": seuil, "sonne_des_pct": plus_petite_fuite(modele, heures, niveaux, seuil),
            "alertes": {k: len(v) for k, v in alertes.items()}, "suivi": suivi,
            "_garder": (modele, normaliseur, scores, alertes)}


def publier(essai: dict) -> dict:
    return {k: v for k, v in essai.items() if not k.startswith("_")}


def noter(mlflow, methode: str, essai: dict, role: str) -> None:
    with mlflow.start_run(run_name=methode):
        mlflow.set_tags({"methode": methode, "role": role})
        mlflow.log_params(essai["parametres"])
        mlflow.log_metrics({"seuil": essai["seuil"], "sonne_des_pct": essai["sonne_des_pct"] or 101,
                            **{f"alertes_{k.replace('é', 'e').replace(' ', '_')}": v for k, v in essai["alertes"].items()},
                            **essai["suivi"]})


def main() -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"  # aucune statistique d'usage n'est envoyée
    try:
        import mlflow
        mlflow.set_tracking_uri(f"sqlite:///{(RACINE / 'mlflow.db').as_posix()}")
        mlflow.set_experiment("alerte-compresseur")
    except ModuleNotFoundError:
        mlflow = None
        print("MLflow n'est pas installé : les essais ne seront pas enregistrés, les modèles sont les mêmes.")
    regles, reglages = charger_regles(), charger_reglages()["carte_ewma"]
    heures = Heures(lire_avant_le_test(), regles, reglages["mesures_min_par_heure"])
    compteur, lissage = Compteur(heures.dates, heures.fiable, regles), reglages["lissage"]
    DOSSIER.mkdir(exist_ok=True)

    resultat, tableau, par_heure = {}, [], pd.DataFrame(index=heures.debuts)
    with ProcessPoolExecutor(EN_PARALLELE, initializer=partager, initargs=(heures, compteur, lissage)) as groupe:
        variantes = {m: [groupe.submit(essayer, (m, v, r, GRAINE)) for r in REFERENCES for v in valeurs]
                     for m, (_, _, valeurs) in METHODES.items()}
        variantes = {m: [f.result() for f in essais] for m, essais in variantes.items()}
        choisis = {m: min(essais, key=lambda e: e["sonne_des_pct"] or 101) for m, essais in variantes.items()}
        graines = {m: [groupe.submit(essayer, (m, c["parametres"][METHODES[m][1]], c["parametres"]["jours_reference"], g))
                       for g in GRAINES if g != GRAINE] for m, c in choisis.items()}
        graines = {m: [f.result() for f in essais] for m, essais in graines.items()}

    for methode, choisi in choisis.items():
        essais, autres = variantes[methode], graines[methode]
        for role, liste in (("variante", essais), ("autre graine", autres)):
            for e in liste if mlflow else ():
                noter(mlflow, methode, e, role)
        modele, normaliseur, scores, alertes = choisi["_garder"]
        joblib.dump({"modele": modele, "normaliseur": normaliseur}, DOSSIER / f"{methode}.joblib")
        par_heure[methode] = scores.round(4)
        tableau += [{"methode": methode, "periode": k, "alerte": d} for k, dates in alertes.items() for d in dates]
        resultat[methode] = {"choisi": publier(choisi), "variantes": [publier(e) for e in essais],
                             "autres_graines": [publier(e) for e in autres]}

    pd.DataFrame(tableau).to_csv(SORTIE / "07_alertes.csv", index=False)
    par_heure.to_csv(SORTIE / "07_heures.csv", index_label="heure")
    (SORTIE / "07_modeles.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for methode, r in resultat.items():
        print(f"\n{methode}")
        for titre, essais in (("variante", r["variantes"]), ("graine", r["autres_graines"]), ("GARDÉ", [r["choisi"]])):
            for e in essais:
                print(f"  {titre:9}{e['parametres']}  seuil {e['seuil']}, sonne dès {e['sonne_des_pct']} %, {e['alertes']}, {e['suivi']}")
    print(pd.DataFrame(tableau).to_string(index=False))


def rejouer(methode: str) -> list[tuple[str, int, bool]]:
    """Applique un modèle gardé, une mesure à la fois, et compare ses alertes à celles du réglage."""
    regles, reglages = charger_regles(), charger_reglages()
    carte, garde = reglages["carte_ewma"], joblib.load(DOSSIER / f"{methode}.joblib")
    suivi = SuiviModele(garde["modele"], garde["normaliseur"], carte["lissage"], carte["mesures_min_par_heure"])
    df = lire_avant_le_test()
    surveillance, fiable, sonne = Surveillance(regles), [], []
    for t, analogiques, en_charge in lignes(df):
        fiable.append(surveillance.ajouter(t, analogiques))
        score = suivi.ajouter(t, analogiques, en_charge, fiable[-1])
        sonne.append(score is not None and score > reglages[methode]["seuil"])
    publiees = pd.read_csv(SORTIE / "07_alertes.csv", parse_dates=["alerte"])
    publiees = publiees[publiees.methode == methode]
    alertes = Compteur(df.index, np.array(fiable), regles).alertes(np.array(sonne))
    return [(nom, len(dates), dates.tolist() == publiees[publiees.periode == nom].alerte.tolist()) for nom, dates in alertes.items()]


def verifier() -> None:
    """Rejoue les deux modèles comme en temps réel, chacun dans son processus."""
    with ProcessPoolExecutor(len(METHODES)) as groupe:
        resultats = dict(zip(METHODES, groupe.map(rejouer, METHODES)))
    for methode, lignes_ in resultats.items():
        for nom, n, identiques in lignes_:
            print(f"{methode}, {nom} : {n} alerte(s), {'identiques' if identiques else 'DIFFÉRENTES'}")
    sys.exit(not all(ok for lignes_ in resultats.values() for *_, ok in lignes_))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    verifier() if "--verifier" in sys.argv else main()
