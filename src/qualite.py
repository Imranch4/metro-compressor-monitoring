"""Repère les moments où les données manquent ou ne sont pas fiables.

- Trou : aucune ligne n'est enregistrée pendant plus d'une minute.
- Séquence figée : les 7 capteurs analogiques répètent exactement les mêmes
  valeurs. Les lignes existent, mais elles ne mesurent plus rien.
"""
import numpy as np
import pandas as pd

from donnees import ANALOGIQUES

TROU_MIN_S = 60
# 30 lignes, soit 5 minutes. Dans le fichier, une répétition normale ne dépasse
# jamais 2 lignes et la plus courte séquence figée en compte 148 : toute valeur
# entre les deux donne le même résultat.
FIGE_MIN_LIGNES = 30


def trouver_trous(dates: pd.DatetimeIndex, minimum_s: float = TROU_MIN_S) -> pd.DataFrame:
    """Un trou par ligne : dernière mesure avant, première mesure après, durée en heures."""
    ecarts = np.diff(dates) / np.timedelta64(1, "s")
    i = np.flatnonzero(ecarts > minimum_s)
    return pd.DataFrame({"debut": dates[i], "fin": dates[i + 1], "heures": ecarts[i] / 3600})


def lignes_figees(df: pd.DataFrame, minimum: int = FIGE_MIN_LIGNES) -> np.ndarray:
    """Vrai pour chaque ligne qui appartient à une séquence figée."""
    a = df[ANALOGIQUES].to_numpy()
    nouvelle = np.r_[True, (a[1:] != a[:-1]).any(axis=1)]  # vrai quand au moins un capteur bouge
    suite = np.cumsum(nouvelle) - 1  # numéro de la suite de lignes identiques
    return np.bincount(suite)[suite] >= minimum


def trouver_figees(df: pd.DataFrame, minimum: int = FIGE_MIN_LIGNES) -> pd.DataFrame:
    """Une séquence figée par ligne : début, fin, nombre de lignes, durée en heures."""
    f = lignes_figees(df, minimum)
    bornes = np.flatnonzero(np.diff(np.r_[0, f.astype(int), 0]))
    debut, fin = bornes[::2], bornes[1::2] - 1
    heures = (df.index[fin] - df.index[debut]) / pd.Timedelta(hours=1)
    return pd.DataFrame({"debut": df.index[debut], "fin": df.index[fin], "lignes": fin - debut + 1, "heures": heures})


def lignes_surveillees(df: pd.DataFrame, regles: dict) -> np.ndarray:
    """Vrai quand une alerte est autorisée : mesure fiable, et assez loin d'une reprise.

    Une reprise est la première mesure après un trou long ou une séquence figée.
    """
    figee = lignes_figees(df)
    dates = df.index.to_numpy()
    ecart_min = np.r_[0, np.diff(dates) / np.timedelta64(1, "m")]
    apres_figee = np.r_[False, figee[:-1] & ~figee[1:]]
    reprise = (ecart_min > regles["alerte"]["trou_long_min"]) | apres_figee
    # Pour chaque ligne, date de la dernière reprise (la première ligne n'en est pas une).
    derniere = np.maximum.accumulate(np.where(reprise, np.arange(len(df)), -1))
    depuis_min = (dates - dates[np.maximum(derniere, 0)]) / np.timedelta64(1, "m")
    en_attente = (derniere >= 0) & (depuis_min < regles["alerte"]["attente_apres_reprise_min"])
    return ~figee & ~en_attente


def heures(df: pd.DataFrame, garder: np.ndarray) -> float:
    """Durée couverte par les lignes gardées, sans compter les trous."""
    duree_s = np.r_[np.diff(df.index) / np.timedelta64(1, "s"), 0]
    return float(np.where(garder & (duree_s <= TROU_MIN_S), duree_s, 0).sum() / 3600)
