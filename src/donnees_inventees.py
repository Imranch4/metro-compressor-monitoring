"""Des mesures inventées, pour tester le projet là où les vraies données n'existent pas (GitHub Actions).

Usage : python src/donnees_inventees.py
Crée deux petits modèles entraînés sur ces mesures. Refuse d'écraser de vrais modèles.
"""
import sys

import joblib
import numpy as np
import pandas as pd

from detection import MODELES, Detecteur
from donnees import ANALOGIQUES, NUMERIQUES, RACINE
from modeles import AutoEncodeur, Foret, Normaliseur, milieu_et_ecart

DEBUT = pd.Timestamp("2020-01-01")
PAR_JOUR = 24 * 360  # une mesure toutes les 10 secondes


def inventer(jours: float, fuite_h: float = 8, graine: int = 0) -> pd.DataFrame:
    """Un compresseur qui remplit 2 minutes puis se repose environ 20 minutes.

    Le dernier jour, une fuite l'empêche de s'arrêter pendant `fuite_h` heures. Les données ont
    aussi un trou de 3 heures et une heure de valeurs figées, comme les vraies.
    """
    n, hasard = int(jours * PAR_JOUR), np.random.default_rng(graine)
    fuite = range(n - PAR_JOUR, n - PAR_JOUR + int(fuite_h * 360))
    pression, charge = np.empty(n), np.empty(n, dtype=bool)
    p, c, repos = 8.0, True, 0.017
    for i in range(n):
        if c:
            p += 0.0 if i in fuite and p > 8.5 else 0.17
            c = p < 10
            repos = 0.017 * hasard.uniform(0.8, 1.2)
        else:
            p -= repos
            c = p < 8
        pression[i], charge[i] = p, c
    valeurs = hasard.normal(5, 0.05, (n, len(ANALOGIQUES))) + 3 * charge[:, None]
    valeurs[:, ANALOGIQUES.index("Reservoirs")] = pression + hasard.normal(0, 1e-3, n)
    valeurs[:, ANALOGIQUES.index("Motor_current")] = np.where(charge, 6.0, 0.04) + hasard.normal(0, 1e-3, n)
    df = pd.DataFrame(valeurs, columns=ANALOGIQUES, index=pd.date_range(DEBUT, periods=n, freq="10s"))
    for capteur in NUMERIQUES:
        df[capteur] = (charge if capteur == "DV_eletric" else ~charge).astype(float)
    milieu = n // 2
    df.iloc[milieu:milieu + 360] = df.iloc[milieu].to_numpy()  # valeurs figées
    return df.drop(df.index[milieu + 5000:milieu + 5000 + 3 * 360])  # trou


def heures_resumees(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Les 15 nombres de chaque heure, et le numéro du jour."""
    d, numeros, x = Detecteur({}), [], []
    dates = ((df.index - pd.Timestamp(0)) / pd.Timedelta(seconds=1)).tolist()
    for t, a, c in zip(dates, df[ANALOGIQUES].to_numpy().tolist(), (df.DV_eletric == 1).tolist()):
        r = d.ajouter(t, a, c)
        if r.heure:
            numeros.append(r.heure[0])
            x.append(r.heure[1])
    return np.array(x), np.array(numeros) // 24


def main() -> None:
    dossier = RACINE / "modeles"
    if any((dossier / f"{m}.joblib").exists() for m in MODELES):
        sys.exit("Des modèles existent déjà dans modeles/ : rien n'est changé.")
    dossier.mkdir(exist_ok=True)
    x, jours = heures_resumees(inventer(12, fuite_h=0))
    plancher = np.maximum(0.1 * x.std(axis=0), 1e-6)
    fixe = milieu_et_ecart(x, plancher)
    z = (x - fixe[0]) / fixe[1]
    for nom, modele, memoire in (("isolation_forest", Foret(64), None), ("autoencodeur", AutoEncodeur(2), 28)):
        modele.entrainer(z, jours)
        joblib.dump({"modele": modele, "normaliseur": Normaliseur(plancher, memoire, fixe)}, dossier / f"{nom}.joblib")
    print(f"Deux modèles de test créés, avec {len(x)} heures inventées.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
