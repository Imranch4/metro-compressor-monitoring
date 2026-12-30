"""Vérifie que les chiffres publiés respectent les règles du projet."""
import json
from pathlib import Path

import pandas as pd

from donnees import PANNES, PERIODES
from explorer import BLOCS

RACINE = Path(__file__).resolve().parent.parent
RESULTATS = RACINE / "docs" / "resultats"
DEBUT_TEST = pd.Timestamp(PERIODES["test"][0])


def test_le_detail_par_jour_s_arrete_avant_le_test():
    jours = pd.read_csv(RESULTATS / "02_jours.csv", parse_dates=["jour"])
    assert jours.jour.max() < DEBUT_TEST


def test_les_blocs_du_test_evitent_les_pannes():
    """Aucun bloc ne touche une panne, ni les 7 jours qui la précèdent."""
    for debut, fin in BLOCS.values():
        for debut_panne, fin_panne in PANNES:
            depart = max(pd.Timestamp(debut_panne).normalize() - pd.Timedelta(days=7), DEBUT_TEST)
            assert pd.Timestamp(fin) <= depart or pd.Timestamp(debut) > pd.Timestamp(fin_panne)


def test_le_texte_reprend_les_chiffres_calcules():
    texte = (RACINE / "docs" / "02_explorer_les_donnees.md").read_text(encoding="utf-8")
    r = json.loads((RESULTATS / "02_exploration.json").read_text(encoding="utf-8"))
    avant = r["avant_le_test"]
    chiffres = [r["trous_h"], r["trous_part_du_temps_pct"], r["figees_h"], avant["pression_debut_charge_bar"],
                avant["pression_fin_charge_bar"], *avant["courant_a"].values(), *avant["part_du_temps_pct"].values()]
    absents = [c for c in chiffres if str(c).replace(".", ",") not in texte]
    assert not absents, f"Chiffres absents du texte : {absents}"
