"""Tout ce que les autres programmes doivent savoir sur les données.

`charger()` renvoie le tableau des mesures, trié par date.
"""
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
PARQUET = RACINE / "data" / "processed" / "mesures.parquet"

ANALOGIQUES = ["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"]
NUMERIQUES = ["COMP", "DV_eletric", "Towers", "MPG", "LPS", "Pressure_switch", "Oil_level", "Caudal_impulses"]

# Séparation par dates : le début est inclus, la fin est exclue.
PERIODES = {
    "apprentissage": ("2020-02-01", "2020-03-16"),
    "réglage": ("2020-03-16", "2020-04-18"),
    "test": ("2020-04-18", "2020-10-01"),
}

# Pannes de la fiche UCI, numérotées dans l'ordre des dates.
PANNES = [
    ("2020-04-18 00:00", "2020-04-18 23:59"),
    ("2020-05-29 23:30", "2020-05-30 06:00"),
    ("2020-06-05 10:00", "2020-06-07 14:30"),
    ("2020-07-15 14:30", "2020-07-15 19:00"),
]


def charger(colonnes: list[str] | None = None) -> pd.DataFrame:
    """Mesures avec la date en index. `colonnes` limite la lecture à certains capteurs."""
    if not PARQUET.exists():
        raise FileNotFoundError("Données absentes : lancer d'abord python src/telecharger.py")
    df = pd.read_parquet(PARQUET, columns=None if colonnes is None else ["timestamp", *colonnes])
    return df.set_index("timestamp")


def periode(df: pd.DataFrame, nom: str) -> pd.DataFrame:
    """Lignes d'une période : "apprentissage", "réglage" ou "test"."""
    debut, fin = (pd.Timestamp(d) for d in PERIODES[nom])
    return df[(df.index >= debut) & (df.index < fin)]
