"""Vérifie le calcul en direct sur des mesures inventées, sans Kafka ni base."""
import json
from datetime import datetime, timezone

import numpy as np
import pytest

from carte_ewma import CarteEWMA
from detection import INDISPONIBLE, OK, Detecteur
from donnees import ANALOGIQUES, NUMERIQUES, RACINE
from ecriture import Traitement, lire_message
from modeles import AutoEncodeur, Foret, Normaliseur, SuiviModele
from qualite import Surveillance
from regle_simple import SuiviRegle, doit_sonner, score
from regles import charger_reglages, charger_regles
from rejeu import preparer

JOUR = 24 * 3600
N = len(ANALOGIQUES)


def mesures(jours: float, fuite_des: float = 9e9):
    """Un compresseur inventé : 2 min de remplissage puis 20 min de repos. Une fuite l'empêche de s'arrêter."""
    hasard, pression, charge = np.random.default_rng(3), 8.0, True
    for t in range(0, int(jours * JOUR), 10):
        if charge:
            pression += 0.17 if t < fuite_des else 0.0
            charge = pression < 10
        else:
            pression -= 2 / 120
            charge = pression < 8
        a = (hasard.normal(5, 0.05, N) + (3 if charge else 0)).tolist()
        a[ANALOGIQUES.index("Reservoirs")] = pression + hasard.normal(0, 1e-3)
        a[ANALOGIQUES.index("Motor_current")] = 6.0 if charge else 0.04
        yield float(t), a, charge


@pytest.fixture(scope="module")
def modeles():
    """Deux vrais modèles, entraînés sur des heures inventées."""
    hasard = np.random.default_rng(0)
    x, jours = hasard.normal(size=(200, 15)), np.arange(200) // 24
    foret, reseau = Foret(64), AutoEncodeur(2)
    foret.entrainer(x, jours)
    reseau.entrainer(x, jours, passages=5)
    fixe = (np.full(15, 5.0), np.ones(15))
    return {"isolation_forest": {"modele": foret, "normaliseur": Normaliseur(np.ones(15), fixe=fixe)},
            "autoencodeur": {"modele": reseau, "normaliseur": Normaliseur(np.full(15, 0.01), jours=28)}}


@pytest.fixture(scope="module")
def flux():
    return list(mesures(4, fuite_des=3.2 * JOUR))


def jouer(modeles, flux, arrets=()):
    """Passe le flux dans le détecteur. À chaque arrêt, la mémoire part en texte JSON et revient."""
    d, heures, sorties = Detecteur(modeles), [], []
    for i, m in enumerate(flux):
        if i in arrets:
            etat, memoire = json.loads(json.dumps(d.etat())), json.loads(json.dumps(heures))
            d = Detecteur(modeles)
            d.reprendre(etat, memoire)
        r = d.ajouter(*m)
        heures += [r.heure] if r.heure else []
        sorties.append((r.scores, r.alertes))
    return sorties


@pytest.fixture(scope="module")
def sorties(modeles, flux):
    return jouer(modeles, flux)


def test_un_arret_ne_change_rien(modeles, flux, sorties):
    assert jouer(modeles, flux, arrets=set(range(501, len(flux), 1777))) == sorties


def test_memes_scores_que_les_methodes_de_l_etude(modeles, flux, sorties):
    regles, reglages = charger_regles(), charger_reglages()
    carte = reglages["carte_ewma"]
    surveillance, regle, ewma = Surveillance(regles), SuiviRegle(), CarteEWMA(carte)
    g = modeles["autoencodeur"]
    reseau = SuiviModele(g["modele"], Normaliseur(np.full(15, 0.01), jours=28), carte["lissage"], carte["mesures_min_par_heure"])
    en_direct = {}
    for (t, a, charge), (scores, _) in zip(flux, sorties):
        en_direct |= {m: s for m, s, _, _ in scores}
        fiable, m = surveillance.ajouter(t, a), regle.ajouter(t, a, charge)
        attendus = {"règle simple": score(m, reglages["regle_simple"]) if m else None,
                    "carte EWMA": ewma.ajouter(t, charge, fiable), "autoencodeur": reseau.ajouter(t, a, charge, fiable)}
        assert {k: en_direct[k] for k in attendus} == attendus
        assert m is None or doit_sonner(m, reglages["regle_simple"]) == (attendus["règle simple"] > 1)


def test_la_fuite_donne_une_seule_alerte_par_24_h(flux, sorties):
    alertes = [(t, a) for (t, _, _), (_, liste) in zip(flux, sorties) for a in liste if a[0] == "règle simple"]
    assert len(alertes) == 1 and 60 <= (alertes[0][0] - 3.2 * JOUR) / 60 <= 90
    _, _, seuil, responsables = alertes[0][1]
    assert seuil == 1 and responsables[0]["mesure"] == "remplissage en cours (min)" and responsables[0]["repere"] == 60


def test_chaque_alerte_de_modele_montre_trois_mesures(sorties):
    alertes = [a for _, liste in sorties for a in liste if a[0] == "carte EWMA"]
    assert alertes and alertes[0][3][0]["valeur"] > alertes[0][3][0]["repere"]
    assert all(len(a[3]) == 3 for _, liste in sorties for a in liste if a[0] in ("isolation_forest", "autoencodeur"))


def test_une_mesure_en_double_ou_en_retard_est_ignoree(modeles, flux, sorties):
    d = Detecteur(modeles)
    for m in flux[:3000]:
        d.ajouter(*m)
    avant = json.dumps(d.etat())
    for ancien in (flux[2999], flux[100]):
        r = d.ajouter(*ancien)
        assert not r.scores and not r.alertes and r.heure is None
    assert json.dumps(d.etat()) == avant


def test_des_valeurs_figees_rendent_les_scores_indisponibles(modeles, flux):
    d = Detecteur(modeles)
    for m in flux[:3000]:
        d.ajouter(*m)
    t, a, charge = flux[2999]
    statuts = [s[3] for i in range(1, 40) for s in d.ajouter(t + 10 * i, a, charge).scores]
    assert INDISPONIBLE in statuts and statuts[-1] == INDISPONIBLE
    assert d.ajouter(t + 400, flux[3000][1], charge).scores[0][3] != OK  # 30 minutes d'attente après la reprise


def un_message(**change) -> bytes:
    m = {"train": "t", "ts": "2020-06-05T09:00:00+00:00", "emis_le": "2026-12-30T10:00:00+00:00",
         **{c: 1.5 for c in ANALOGIQUES}, **{c: 1 for c in NUMERIQUES}} | change
    return json.dumps({k: v for k, v in m.items() if v is not None}).encode()


def test_lire_un_message():
    m = lire_message(un_message())
    assert m["ts"] == datetime(2020, 6, 5, 9, tzinfo=timezone.utc) and m["analogiques"] == [1.5] * 7 and m["numeriques"] == [1] * 8


@pytest.mark.parametrize("mauvais", [b"pas du json", un_message(TP2=None), un_message(TP2="abc"), un_message(ts="2020-06-05T09:00:00"), b"[1, 2]",
                                     un_message(TP2=float("inf")), un_message(TP2=float("nan")), un_message(COMP=7), un_message(COMP=1e400),
                                     un_message(ts="2027-06-05T09:00:00+00:00"), un_message(train="a'b")])
def test_un_message_abime_est_refuse(mauvais):
    with pytest.raises((ValueError, KeyError, TypeError, OverflowError)):
        lire_message(mauvais)


class FausseBase:
    """Retient les écritures d'une transaction, ou échoue à la demande."""
    def __init__(self):
        self.ecrits, self.en_cours = [], []

    def transaction(self):
        return self

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, erreur, *_):
        if not erreur:
            self.ecrits, self.en_cours = self.ecrits + self.en_cours, []

    def executemany(self, commande, lignes):
        self.en_cours += [(commande.split()[2], ligne) for ligne in lignes]

    def execute(self, commande, valeurs):
        self.en_cours.append((commande.split()[2], valeurs))


def test_un_paquet_est_ecrit_avec_son_marque_page(modeles):
    base, traitement = FausseBase(), Traitement(modeles, "mesures")
    refuses = traitement.traiter([(7, un_message()), (8, b"abime"), (9, un_message(ts="2020-06-05T09:00:10+00:00"))], base)
    assert [r[:3] for r in refuses] == [("mesures", 0, 8)]
    tables = [t for t, _ in base.ecrits]
    assert ("refus", refuses[0]) in base.ecrits  # le refus est gardé dans la même transaction
    assert tables.count("mesures") == 2 and tables[-1] == "reprise"
    assert base.ecrits[-1][1][2] == 10 == traitement.prochain


def test_le_rejeu_garde_les_valeurs_exactes():
    import pandas as pd
    dates = pd.to_datetime(["2020-06-05 09:00:00", "2020-06-05 09:00:10", "2020-06-05 12:00:00"])
    df = pd.DataFrame({**{c: [0.1, 0.2, 1 / 3] for c in ANALOGIQUES}, **{c: [0.0, 1.0, 1.0] for c in NUMERIQUES}}, index=dates)
    ecarts, messages = zip(*preparer(df, "t"))
    assert list(ecarts) == [0, 10, 60]  # le trou de trois heures ne fait attendre qu'une minute
    m = lire_message(json.dumps(messages[2] | {"emis_le": "2026-12-30T10:00:00+00:00"}).encode())
    assert m["analogiques"] == [1 / 3] * 7 and m["ts"].timestamp() == dates[2].timestamp()


def test_la_page_du_temps_reel_reprend_les_mesures():
    texte = (RACINE / "docs" / "09_temps_reel.md").read_text(encoding="utf-8")
    r = json.loads((RACINE / "docs" / "resultats" / "09_direct.json").read_text(encoding="utf-8"))
    limites, delai, comparaison = charger_regles()["objectifs"], r["delai"], r["comparaison"]
    assert comparaison["mesures_en_base"] == comparaison["mesures_du_fichier"] and comparaison["mesures_identiques"]
    assert delai["delai_mesure_s"]["maximum"] < limites["delai_affichage_max_s"]
    chiffres = [*delai["delai_mesure_s"].values(), *delai["delai_alerte_s"].values()]
    assert all(f"{v:.3f} s".replace(".", ",") in texte for v in chiffres)
    for m in comparaison["methodes"].values():
        assert m["alertes_identiques"] and m["mesures_sans_accord"] == 0 and m["ecart_max"] < limites["ecart_score_max"]
        assert f"| {m['mesures_avec_score']:,} |".replace(",", " ") in texte and f"| {m['alertes']} | oui |" in texte
