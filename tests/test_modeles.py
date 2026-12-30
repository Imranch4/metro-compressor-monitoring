"""Vérifie le résumé par heure et les deux modèles sur des cas inventés."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from carte_ewma import HEURE_S
from donnees import ANALOGIQUES, PERIODES, RACINE
from entrainer_modeles import choisir_seuil, plus_petite_fuite
from modeles import AutoEncodeur, Foret, Normaliseur, SuiviModele, milieu_et_ecart
from regler_methodes import Compteur, charger_reglages
from regles import charger_regles
from resume_heure import NOMS, ResumeParHeure, caracteristiques

RESULTATS = RACINE / "docs" / "resultats"
MODELES = {"foret": lambda: Foret(64), "autoencodeur": lambda: AutoEncodeur(2)}


def heure_de_mesures(n_charge, n_repos, depart=0):
    """Une heure : d'abord la charge (valeurs vers 10), puis le repos (vers 8)."""
    hasard = np.random.default_rng(depart)
    for i in range(n_charge + n_repos):
        charge = i < n_charge
        yield depart + 10 * i, (hasard.normal(10 if charge else 8, 0.1, len(ANALOGIQUES))).tolist(), charge


def resumer(mesures):
    resume, x = ResumeParHeure(180), []
    for t, a, charge in mesures:
        x.append([*a, charge])
        assert resume.ajouter(t, a, charge, True) is None
    return resume.ajouter(HEURE_S, [0.0] * len(ANALOGIQUES), False, True), np.array(x)


def test_resume_identique_au_calcul_direct():
    (heure, resume), x = resumer(heure_de_mesures(60, 300))
    c = caracteristiques(resume)
    assert heure == 0 and len(c) == len(NOMS) == 15
    assert c[:7] == pytest.approx(x[:, :7].mean(axis=0))
    assert c[7:14] == pytest.approx(x[:, :7].std(axis=0))
    assert c[14] == pytest.approx(60 / 360)


def test_fuite_simulee():
    """Imposer 50 % de charge revient à avoir autant de mesures en charge qu'au repos."""
    (_, resume), x = resumer(heure_de_mesures(60, 300))
    charge, repos = x[x[:, 7] == 1, :7], x[x[:, 7] == 0, :7]
    c = caracteristiques(resume, 0.5)
    assert c[:7] == pytest.approx((charge.mean(axis=0) + repos.mean(axis=0)) / 2)
    assert c[14] == 0.5
    assert caracteristiques(resume, 60 / 360) == pytest.approx(caracteristiques(resume))


def test_une_heure_trop_courte_est_ignoree():
    resume = ResumeParHeure(180)
    for t, a, charge in heure_de_mesures(30, 149):
        resume.ajouter(t, a, charge, True)
    assert resume.ajouter(HEURE_S, [0.0] * 7, False, True) is None


def test_la_reference_mobile_ne_connait_que_le_passe():
    n = Normaliseur(np.full(15, 0.1), jours=28)
    for heure in range(48):
        assert n.niveau(heure) is None
        n.retenir(heure, np.full(15, 5.0))
    milieu, ecart = n.niveau(48)
    assert (milieu == 5).all() and (ecart == 0.1).all()


@pytest.fixture(scope="module")
def normal():
    """600 heures normales : 15 nombres qui dépendent tous de 2 causes."""
    hasard = np.random.default_rng(1)
    return hasard.normal(size=(600, 2)) @ hasard.normal(size=(2, 15)) + hasard.normal(0, 0.1, (600, 15))


@pytest.fixture(scope="module")
def entraines(normal):
    modeles = {nom: creer() for nom, creer in MODELES.items()}
    for modele in modeles.values():
        modele.entrainer(normal, np.arange(600) // 24)
    return modeles


@pytest.mark.parametrize("nom", MODELES)
def test_une_heure_anormale_a_un_score_plus_haut(nom, normal, entraines):
    modele = entraines[nom]
    assert modele.score(np.full((1, 15), 8.0))[0] > np.quantile(modele.score(normal), 0.99)


@pytest.mark.parametrize("nom", MODELES)
def test_meme_graine_meme_resultat(nom, normal):
    scores = []
    for _ in range(2):
        modele = MODELES[nom]()
        modele.entrainer(normal[:200], np.arange(200) // 24, *([5] if nom == "autoencodeur" else []))
        scores.append(modele.score(normal[:20]))
    assert (scores[0] == scores[1]).all()


def test_la_foret_donne_les_scores_de_scikit_learn(normal, entraines):
    foret, x = entraines["foret"], np.random.default_rng(2).normal(size=(500, 15)) * 3
    assert (foret.score(x) == -foret.modele.score_samples(x)).all()
    assert foret.score(x[7:8])[0] == foret.score(x)[7]


def test_l_autoencodeur_designe_le_capteur_responsable(normal, entraines):
    x = normal[0].copy()
    x[4] += 10
    assert entraines["autoencodeur"].erreurs(x)[0].argmax() == 4


class FauxModele:
    """Rend la part du temps en charge, en écarts habituels."""
    def score(self, x):
        return x[:, 14]

    def erreurs(self, x):
        return np.atleast_2d(x) ** 2


def test_suivi_lisse_et_se_tait_apres_un_trou():
    fixe = (np.zeros(15), np.ones(15))
    suivi = SuiviModele(FauxModele(), Normaliseur(np.ones(15), fixe=fixe), 0.3, 180)
    a, vus = [1.0] * 7, {}
    for heure, charge in ((0, False), (1, True), (2, True), (9, True), (10, True)):
        for s in range(0, HEURE_S, 10):
            vus[heure, s] = suivi.ajouter(heure * HEURE_S + s, a, charge, True)
    assert vus[0, 0] is None and vus[1, 0] == 0
    assert vus[2, 0] == pytest.approx(0.3)
    assert vus[9, 0] is None and vus[9, 3590] is None  # six heures sans mesure
    # L'heure 2 donne 0,51, puis l'heure 9 arrive sept heures plus tard.
    assert vus[10, 0] == pytest.approx(1 - 0.49 * 0.7**7)


def test_le_seuil_laisse_passer_une_seule_alerte():
    dates = pd.date_range("2020-04-01", "2020-04-08", freq="10min")
    scores = np.zeros(len(dates))
    for jour, hauteur in ((1, 5.0), (3, 4.0), (5, 3.0)):  # trois journées de plus en plus calmes
        scores[(dates.day == jour + 1) & (dates.hour < 3)] = hauteur
    compteur = Compteur(dates, np.ones(len(dates), dtype=bool), charger_regles())
    assert choisir_seuil(scores, scores, compteur) == 4.0


def test_plus_petite_fuite_simulee():
    """Un modèle qui lit la part du temps en charge et sonne au-dessus de 30 % : la réponse est 31 %."""
    (_, resume), _ = resumer(heure_de_mesures(60, 300))
    heures = SimpleNamespace(resumes=np.array([resume] * 4), reglage=np.array([True, True, True, False]))
    niveaux = np.tile(np.stack([np.zeros(15), np.ones(15)]), (4, 1, 1))
    assert plus_petite_fuite(FauxModele(), heures, niveaux, 0.30) == 31.0
    assert plus_petite_fuite(FauxModele(), heures, niveaux, 1.0) is None


def test_les_seuils_inscrits_sont_ceux_de_l_entrainement():
    r, reglages = json.loads((RESULTATS / "07_modeles.json").read_text(encoding="utf-8")), charger_reglages()
    for methode, essais in r.items():
        choisi = essais["choisi"]
        assert reglages[methode]["seuil"] == choisi["seuil"]
        assert reglages[methode]["jours_reference"] == choisi["parametres"]["jours_reference"]
        assert choisi["alertes"]["réglage"] <= 1
        assert (choisi["sonne_des_pct"] or 101) == min(v["sonne_des_pct"] or 101 for v in essais["variantes"])


def test_rien_n_est_publie_sur_la_periode_de_test():
    debut = pd.Timestamp(PERIODES["test"][0])
    assert pd.read_csv(RESULTATS / "07_alertes.csv", parse_dates=["alerte"]).alerte.max() < debut
    assert pd.read_csv(RESULTATS / "07_heures.csv", parse_dates=["heure"]).heure.max() < debut


def test_milieu_et_ecart_resistent_a_une_valeur_folle():
    x = np.tile(np.arange(9.0)[:, None], (1, 15))
    x[8] = 1e6
    milieu, ecart = milieu_et_ecart(x, np.full(15, 0.01))
    assert (milieu == 4).all() and ecart == pytest.approx(np.full(15, 1.4826 * 2))
