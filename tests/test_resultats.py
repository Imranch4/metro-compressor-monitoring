"""Vérifie que les chiffres publiés respectent les règles du projet."""
import json
from pathlib import Path

import pandas as pd

from donnees import PANNES, PERIODES
from explorer import BLOCS
from figure_modeles import sonne_des
from regles import charger_regles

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


def test_le_cahier_des_charges_reprend_les_regles():
    texte = (RACINE / "docs" / "03_cahier_des_charges.md").read_text(encoding="utf-8")
    b = json.loads((RESULTATS / "03_budget_alertes.json").read_text(encoding="utf-8"))
    assert b["max_par_semaine"] == charger_regles()["fausses_alertes"]["max_par_semaine"]
    for nom, ligne in (("réglage", "Réglage"), ("test", "Test")):
        p = b["periodes"][nom]
        semaines = str(p["semaines_surveillees"]).replace(".", ",")
        assert f"| {ligne} | {semaines} | {p['fausses_alertes_max']} |" in texte
    for chiffre in (b["pannes_trouvees_par_hasard"], b["rythme_max_si_zero_alerte_au_reglage"]):
        assert str(chiffre).replace(".", ",") in texte


def test_les_cycles_publies_s_arretent_avant_le_test():
    jours = pd.read_csv(RESULTATS / "05_cycles_par_jour.csv", parse_dates=["jour"])
    assert jours.jour.max() < DEBUT_TEST
    blocs = pd.read_csv(RESULTATS / "05_cycles_par_bloc.csv")
    assert all(pd.Timestamp(BLOCS[b][0]) < DEBUT_TEST for b in blocs.bloc)


def test_la_page_des_cycles_reprend_les_chiffres():
    texte = (RACINE / "docs" / "05_cycles.md").read_text(encoding="utf-8")
    r = json.loads((RESULTATS / "05_cycles.json").read_text(encoding="utf-8"))
    for jour in r["jours_avec_un_remplissage_de_plus_d_une_heure"].values():
        assert f"| {jour['heures']} h | {jour['cycles_termines']} |".replace(".", ",") in texte
    assert str(r["cycles_avec_un_pic_a_moins_de_60_s_pct"]).replace(".", ",") in texte


def test_la_page_des_methodes_reprend_les_chiffres():
    texte = (RACINE / "docs" / "06_methodes_simples.md").read_text(encoding="utf-8")
    r = json.loads((RESULTATS / "06_reglage.json").read_text(encoding="utf-8"))
    for nom, ligne in (("réglage", "Réglage (16 mars au 16 avril)"), ("apprentissage", "Apprentissage (février à mi-mars)")):
        regle, carte = (r["alertes"][m][nom] for m in ("règle simple", "carte EWMA"))
        assert f"| {ligne} | {r['permises'][nom]} | {regle} | {carte} |" in texte.replace("**", "")
    for essai in r["carte_ewma"]["essais"]:
        assert f"{essai['sonne_au_dessus_de_pct']:.2f} %".replace(".", ",") in texte


def test_la_page_des_modeles_reprend_les_chiffres():
    texte = (RACINE / "docs" / "07_modeles.md").read_text(encoding="utf-8").replace("**", "")
    r = json.loads((RESULTATS / "07_modeles.json").read_text(encoding="utf-8"))
    simples = json.loads((RESULTATS / "06_reglage.json").read_text(encoding="utf-8"))["alertes"].values()
    for nom, ligne in (("réglage", "| Réglage | 1 |"), ("apprentissage", "| Apprentissage | 2 |"),
                       ("jours suspects", "| Jours suspects, comptés à part | |")):
        comptes = [s[nom] for s in simples] + [r[m]["choisi"]["alertes"][nom] for m in ("isolation_forest", "autoencodeur")]
        assert f"{ligne} {' | '.join(map(str, comptes))} |" in texte
    niveaux = [f"{v:g} %".replace(".", ",") for v in sonne_des().values()]
    assert f"| Sonne au-dessus de | | {' | '.join(niveaux)} |" in texte
    for methode, nom, reglage in (("isolation_forest", "Isolation Forest", "{} heures par arbre"),
                                  ("autoencodeur", "Autoencodeur", "{} nombres au centre")):
        for v in r[methode]["variantes"]:
            valeur, jours, _, heures = v["parametres"].values()
            reference = "février à mi-mars, fixe" if jours == "fixe" else f"{jours} derniers jours"
            assert f"| {nom} | {reference} | {reglage.format(valeur)} | {v['sonne_des_pct']:g} %" in texte
        assert f"{r[methode]['choisi']['parametres']['heures_apprises']} heures" in texte
