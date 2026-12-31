"""Vérifie le tableau de bord Grafana, les données de la démo en ligne et la page Streamlit."""
import json
import re

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from donnees import PANNES, RACINE
from preparer_demo import FENETRES, alertes_de_l_etude
from regles import charger_regles

TABLEAU = json.loads((RACINE / "grafana" / "provisioning" / "dashboards" / "alerte-compresseur.json").read_text(encoding="utf-8"))
DEMO = RACINE / "demo"
RESUME = json.loads((DEMO / "donnees" / "resume.json").read_text(encoding="utf-8"))
EVALUATION = json.loads((RACINE / "docs" / "resultats" / "08_evaluation.json").read_text(encoding="utf-8"))["principal"]


def test_le_tableau_montre_les_vraies_pannes():
    requete = next(a["target"]["rawSql"] for a in TABLEAU["annotations"]["list"] if a["name"] == "Pannes déclarées")
    assert re.findall(r"\((\d), timestamptz '(.+?)\+00', timestamptz '(.+?)\+00'\)", requete) == [(str(i), d, f) for i, (d, f) in enumerate(PANNES, 1)]


def test_le_tableau_montre_les_mesures_responsables_du_train_choisi():
    assert TABLEAU["refresh"] == "5s" and TABLEAU["timezone"] == "utc"
    requetes = [c["rawSql"] for p in TABLEAU["panels"] for c in p["targets"]]
    assert requetes and all("train = '$train'" in r for r in requetes)
    assert any("jsonb_array_elements(capteurs)" in r for r in requetes)
    assert {p["datasource"]["uid"] for p in TABLEAU["panels"]} == {"timescaledb"}


@pytest.mark.parametrize("numero", FENETRES)
def test_les_donnees_de_la_demo_sont_celles_de_l_etude(numero):
    panne, minutes = RESUME["pannes"][str(numero)], pd.read_csv(DEMO / "donnees" / f"panne_{numero}.csv", parse_dates=["date"])
    assert (panne["debut"], panne["fin"]) == PANNES[numero - 1]
    assert {(a["methode"], a["date"]) for a in panne["alertes"]} == alertes_de_l_etude(numero)
    for a in panne["alertes"]:  # à la minute de l'alerte, le score a dépassé le seuil
        assert minutes.set_index("date").loc[pd.Timestamp(a["date"]).floor("min"), a["methode"]] >= 1
        assert a["mesures"]


def test_le_bilan_de_la_demo_est_celui_de_l_evaluation():
    assert RESUME["fausses_alertes"] == {m: r["fausses_alertes"] for m, r in EVALUATION["methodes"].items()}
    assert all(len(r["utiles"]) == 4 for r in EVALUATION["methodes"].values())  # « 4 sur 4 » est écrit dans la page
    assert RESUME["fausses_alertes_max"] == EVALUATION["fausses_alertes_max"]


def textes(page) -> str:
    assert not page.exception
    return "\n".join(e.value for e in [*page.markdown, *page.caption])


@pytest.fixture(scope="module")
def page():
    return AppTest.from_file(str(DEMO / "app.py"), default_timeout=90).run()


def test_la_page_montre_la_panne_3_en_entier(page):
    t = textes(page)
    assert t.count("⚠ Alerte à") == 4 and "Alerte à 10 h 48" in t and "49 min après le début déclaré" in t


def test_au_debut_de_la_panne_rien_ne_sonne(page):
    page.slider[0].set_value(pd.Timestamp("2020-06-05 09:00").to_pydatetime()).run()
    t = textes(page)
    assert "⚠ Alerte à" not in t and t.count("✓ Rien à signaler") == 4 and "Aucune alerte à cette heure" in t


def test_la_panne_4_est_predite(page):
    page.segmented_control[0].set_value(4).run()
    t = textes(page)
    assert t.count("avant le début déclaré") == 4 and "15 h 14 avant" in t


def test_la_page_de_demonstration_reprend_les_mesures():
    texte = (RACINE / "docs" / "11_demonstration.md").read_text(encoding="utf-8")
    alertes = json.loads((RACINE / "docs" / "resultats" / "11_affichage.json").read_text(encoding="utf-8"))["alertes"]
    assert len(alertes) == 4 and all(a["visible_s"] < charger_regles()["objectifs"]["delai_affichage_max_s"] for a in alertes.values())
    assert all(f"| {a['visible_s']:.1f} s |".replace(".", ",") in texte for a in alertes.values())
