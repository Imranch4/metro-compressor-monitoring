"""Vérifie que les alertes sont comptées et jugées comme dans le cahier des charges."""
import pandas as pd
import pytest

from donnees import PERIODES
from regles import (MANQUEE, PREDITE, TARDIVE, UTILE, charger_regles, compter_alertes, cout_total, hors_pannes,
                    juger_panne, pannes)

REGLES = charger_regles()
LISTE = pannes(REGLES)


def dates(*textes):
    return pd.DatetimeIndex(textes)


def test_sonner_sans_arret_compte_une_alerte_par_jour():
    instants = pd.date_range("2020-05-01", "2020-05-08", freq="10min", inclusive="left")
    assert len(compter_alertes(instants, REGLES)) == 7


def test_deux_sonneries_proches_font_une_seule_alerte():
    assert len(compter_alertes(dates("2020-05-01 10:00", "2020-05-01 23:00"), REGLES)) == 1
    assert len(compter_alertes(dates("2020-05-01 10:00", "2020-05-02 10:00"), REGLES)) == 2
    assert len(compter_alertes(dates(), REGLES)) == 0


@pytest.mark.parametrize("alerte, jugement, delai", [
    ("2020-07-14 14:00", MANQUEE, None),      # plus de 24 h avant : fausse alerte
    ("2020-07-15 10:30", PREDITE, -4),
    ("2020-07-15 14:30", UTILE, 0),           # au début exact : détection, pas prédiction
    ("2020-07-15 17:00", UTILE, 2.5),
    ("2020-07-15 18:30", TARDIVE, 4),
    ("2020-07-15 20:00", MANQUEE, None),      # après la fin
])
def test_jugement_de_la_panne_4(alerte, jugement, delai):
    r = juger_panne(dates(alerte), LISTE[3])
    assert r["jugement"] == jugement
    assert pd.isna(r["delai_h"]) if delai is None else r["delai_h"] == pytest.approx(delai)


def test_la_premiere_alerte_decide():
    r = juger_panne(dates("2020-07-15 15:00", "2020-07-15 18:59"), LISTE[3])
    assert r["jugement"] == UTILE and r["delai_h"] == 0.5


def test_fausse_alerte_seulement_hors_des_pannes():
    essais = dates("2020-05-10 12:00", "2020-06-05 09:00", "2020-06-08 12:00", "2020-06-08 17:00")
    assert hors_pannes(essais, LISTE).tolist() == [True, False, False, True]


def test_variante_de_maintenance_de_la_panne_1():
    apres = dates("2020-04-25 12:00")
    assert hors_pannes(apres, LISTE).tolist() == [True]
    assert hors_pannes(apres, pannes(REGLES, variante=True)).tolist() == [False]


def test_cout():
    assert cout_total([PREDITE, UTILE, TARDIVE, MANQUEE], fausses=3, regles=REGLES) == 23
    assert cout_total([MANQUEE], fausses=0, regles=REGLES, panne_manquee=50) == 50


def test_ordre_des_dates_de_chaque_panne():
    for p in LISTE:
        assert p.ouverture < p.debut < p.limite < p.fin < p.fin_neutre


def test_jours_suspects_avant_le_test():
    assert all(pd.Timestamp(j) < pd.Timestamp(PERIODES["test"][0]) for j in REGLES["jours_suspects"])
