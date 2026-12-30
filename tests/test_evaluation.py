"""Vérifie le jugement final des méthodes sur des cas inventés."""
import pandas as pd
import pytest

from evaluer import bilan, conclure
from regles import (FAUSSE, MANQUEE, NEUTRE, PREDITE, SUITE, TARDIVE, UTILE, charger_regles, classer_alertes,
                    compter_alertes, pannes, recommander)

REGLES = charger_regles()


def dates(*textes):
    return pd.DatetimeIndex([pd.Timestamp(f"2020-{t}") for t in textes])


def test_classement_des_alertes():
    alertes = dates("05-10 12:00", "05-29 12:00", "05-30 05:00", "05-30 20:00", "05-31 07:00", "06-07 13:00", "06-08 15:00", "06-08 17:00")
    c = classer_alertes(alertes, pannes(REGLES))
    assert c.classement.tolist() == [FAUSSE, PREDITE, SUITE, NEUTRE, FAUSSE, TARDIVE, NEUTRE, FAUSSE]
    assert c.panne.tolist()[1:4] == [2, 2, 2] and c.panne.isna().tolist() == [True, False, False, False, True, False, False, True]


def test_la_variante_du_30_avril_change_seulement_les_fausses_alertes():
    alertes = dates("04-18 05:00", "04-25 12:00", "05-10 12:00")
    assert classer_alertes(alertes, pannes(REGLES)).classement.tolist() == [UTILE, FAUSSE, FAUSSE]
    assert classer_alertes(alertes, pannes(REGLES, variante=True)).classement.tolist() == [UTILE, NEUTRE, FAUSSE]


def test_bilan_d_une_methode():
    """Une panne détectée à temps, trois manquées et deux fausses alertes en 10 semaines."""
    alertes = dates("04-18 05:00", "05-10 12:00", "08-01 00:00")
    b = bilan(alertes, alertes, REGLES, 10, False)
    assert [p["jugement"] for p in b["pannes"]] == [UTILE, MANQUEE, MANQUEE, MANQUEE]
    assert b["utiles"] == {1: 5.0} and b["fausses_alertes"] == 2 and b["par_semaine"] == 0.2
    assert b["couts"] == {5: 17, 10: 32, 20: 62, 50: 152} and b["cout"] == 32
    assert b["limite_respectee"] and not bilan(alertes, alertes, REGLES, 3, False)["limite_respectee"]


def test_le_premier_moment_ou_la_methode_sonne_est_garde():
    """Une alerte donnée avant la fenêtre retarde la suivante de 24 h : le rapport doit le montrer."""
    instants = pd.date_range("2020-05-28 20:00", "2020-05-30 02:00", freq="10s")
    b = bilan(compter_alertes(instants, REGLES), instants, REGLES, 10, False)
    panne_2 = b["pannes"][1]
    assert b["fausses_alertes"] == 1
    assert panne_2["alerte"] == pd.Timestamp("2020-05-29 20:00") and panne_2["sonne_des"] == pd.Timestamp("2020-05-28 23:30")


def methode(utiles, cout=0, permise=True):
    return {"utiles": utiles, "cout": cout, "permise": permise}


@pytest.mark.parametrize("ia, attendue", [
    ({1: 5.0, 3: 6.0}, "règle simple"),  # autant de pannes, pas plus tôt
    ({1: 5.0, 3: 6.0, 4: 1.0}, "autoencodeur"),  # une panne de plus
    ({1: 2.9, 3: 3.9}, "autoencodeur"),  # 2,1 h d'avance sur deux pannes
    ({1: 2.9, 3: 4.5}, "règle simple"),  # l'avance suffit sur une seule panne
    ({1: 0.0}, "règle simple"),  # plus tôt, mais une panne de moins
])
def test_l_ia_doit_faire_mieux_que_la_meilleure_methode_simple(ia, attendue):
    bilans = {"règle simple": methode({1: 5.0, 3: 6.0}, 22), "carte EWMA": methode({1: 5.0}, 30), "autoencodeur": methode(ia, 25)}
    assert recommander(bilans, REGLES) == attendue


def test_une_methode_qui_depasse_la_limite_n_est_pas_recommandee():
    bilans = {"règle simple": methode({1: 5.0, 3: 6.0}, 28, permise=False), "carte EWMA": methode({1: 5.0}, 30), "autoencodeur": methode({1: 5.0}, 30)}
    assert recommander(bilans, REGLES) == "carte EWMA"
    bilans["carte EWMA"]["permise"] = False  # l'IA doit alors battre la meilleure des deux, la règle simple
    assert recommander(bilans, REGLES) is None


def test_mieux_vaut_ne_rien_installer_qu_une_methode_inutile():
    b = bilan(dates("05-10 12:00"), dates("05-10 12:00"), REGLES, 10, False)
    assert conclure({"règle simple": b, "carte EWMA": b}, REGLES, 10) is None
