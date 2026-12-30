"""Vérifie les deux méthodes simples sur des cas inventés, dont on connaît la réponse."""
import json

import numpy as np
import pandas as pd
import pytest

from carte_ewma import HEURE_S, CarteEWMA
from cycles import secondes
from donnees import ANALOGIQUES, PERIODES, RACINE
from qualite import Surveillance, lignes_figees, lignes_surveillees
from regle_simple import Mesures, SuiviRegle, doit_sonner
from regler_methodes import Compteur, charger_reglages
from regles import charger_regles

REGLES, REGLAGES = charger_regles(), charger_reglages()
CARTE = REGLAGES["carte_ewma"]
RESULTATS = RACINE / "docs" / "resultats"


@pytest.mark.parametrize("en_cours, repos, attendu", [
    (0, [24.0] * 5, False),                       # compresseur normal au repos
    (2, [24.0] * 5, False),                       # remplissage normal
    (0, [24.0, 24.0, 24.0, 24.0, 3.0], False),    # un seul gros freinage
    (1200, [24.0] * 5, True),                     # le compresseur ne s'arrête plus
    (0, [3.0] * 5, True),                         # cinq repos très courts de suite
])
def test_regle_simple(en_cours, repos, attendu):
    assert doit_sonner(Mesures(en_cours, repos), REGLAGES["regle_simple"]) is attendu


def test_la_regle_attend_cinq_cycles():
    regle, t, reponses = SuiviRegle(), 0, []
    for _ in range(7):
        for en_charge in [True] * 12 + [False] * 60:
            t += 10
            reponses.append(regle.ajouter(t, [9.0 + t / 1e6] * len(ANALOGIQUES), en_charge))
    connues = [r for r in reponses if r]
    assert reponses.index(connues[0]) == 6 * 72  # le premier cycle, coupé au départ, ne compte pas
    assert connues[0].repos == [10.0] * 5


def test_surveillance_en_direct_comme_en_differe():
    """Même réponse que le calcul sur tout le tableau, sauf au début d'une séquence figée."""
    n = 3000
    df = pd.DataFrame({c: np.arange(n, dtype=float) for c in ANALOGIQUES}, index=pd.date_range("2020-02-01", periods=n, freq="10s"))
    df.iloc[800:1000] = df.iloc[800].to_numpy()
    df = df.drop(df.index[1800:1900])  # trou de 17 minutes
    df = df.drop(df.index[2300:2310])  # trou court, sans attente
    direct = Surveillance(REGLES)
    reponses = np.array([direct.ajouter(t, a) for t, a in zip(secondes(df.index).tolist(), df.to_numpy().tolist())])
    differentes = np.flatnonzero(reponses != lignes_surveillees(df, REGLES))
    assert differentes.tolist() == list(range(800, 829))
    assert lignes_figees(df)[differentes].all()


def carte_apres(parts, **reglages):
    carte = CarteEWMA(CARTE | reglages)
    for heure, part in enumerate(parts):
        carte.ajouter_heure(heure, part)
    return carte


NORMAL = [0.08, 0.10, 0.12] * 100


def test_carte_calme_en_temps_normal():
    assert abs(carte_apres(NORMAL).score) < 3


def test_carte_sonne_si_le_compresseur_ne_s_arrete_plus():
    assert carte_apres(NORMAL + [1.0] * 2).score > CARTE["limite"]


def test_calcul_de_la_moyenne_a_la_main():
    carte = CarteEWMA(CARTE, fixe=(0.10, 0.02))
    carte.ajouter_heure(0, 0.20)
    assert carte.moyenne == pytest.approx(0.3 * 0.20 + 0.7 * 0.10)
    assert carte.score == pytest.approx(0.03 / (0.02 * np.sqrt(0.3 / 1.7)))
    carte.ajouter_heure(3, 0.10)  # deux heures manquent : l'ancien pèse 0,7 puissance 3
    assert carte.moyenne == pytest.approx(0.343 * 0.13 + 0.657 * 0.10)


def test_la_reference_ne_connait_que_le_passe():
    carte = carte_apres(NORMAL)
    carte.ajouter_heure(len(NORMAL), 1.0)
    assert carte.milieu == pytest.approx(0.10)
    assert carte.historique[-1] == [len(NORMAL), 1.0]


def test_la_reference_oublie_les_jours_trop_anciens():
    carte = carte_apres([0.05] * 24 * 10 + [0.10, 0.12] * 12 * 8, jours_reference=7)
    assert carte.milieu == pytest.approx(0.11)
    assert len(carte.historique) == 7 * 24 + 1  # sept jours, plus l'heure qui vient d'être jugée


def test_pas_de_score_apres_une_interruption_avant_une_heure_complete():
    carte = carte_apres(NORMAL)
    depart = (len(NORMAL) + 10) * HEURE_S  # dix heures sans aucune mesure
    scores = [carte.ajouter(depart + s, False, True) for s in range(0, 2 * HEURE_S, 10)]
    assert scores[:360] == [None] * 360
    assert all(s is not None for s in scores[360:])


def test_une_alerte_encore_active_a_minuit_ne_compte_qu_une_fois():
    """La règle sonne du 29 mars 20 h (jour suspect) au 30 mars 4 h : un seul déplacement."""
    dates = pd.date_range("2020-03-29 12:00", "2020-03-30 12:00", freq="1min")
    sonne = (dates >= "2020-03-29 20:00") & (dates < "2020-03-30 04:00")
    alertes = Compteur(dates, np.ones(len(dates), dtype=bool), REGLES).alertes(sonne)
    assert {nom: len(a) for nom, a in alertes.items()} == {"apprentissage": 0, "réglage": 0, "jours suspects": 1}


def test_les_seuils_inscrits_sont_ceux_du_reglage():
    r = json.loads((RESULTATS / "06_reglage.json").read_text(encoding="utf-8"))
    assert REGLAGES["regle_simple"] == {c: r["regle_simple"][c] for c in REGLAGES["regle_simple"]}
    assert (CARTE["jours_reference"], CARTE["limite"]) == (r["carte_ewma"]["jours_reference"], r["carte_ewma"]["limite"])
    for methode in r["alertes"].values():
        assert methode["réglage"] <= r["permises"]["réglage"]


def test_rien_n_est_publie_sur_la_periode_de_test():
    debut = pd.Timestamp(PERIODES["test"][0])
    assert pd.read_csv(RESULTATS / "06_alertes.csv", parse_dates=["alerte"]).alerte.max() < debut
    assert pd.read_csv(RESULTATS / "06_heures.csv", parse_dates=["heure"]).heure.max() < debut
