"""Vérifie le jugement final des méthodes sur des cas inventés, puis les résultats publiés."""
import json

import pandas as pd
import pytest

from donnees import RACINE
from evaluer import bilan, conclure
from fiches_fausses_alertes import regrouper
from regles import (FAUSSE, MANQUEE, NEUTRE, PREDITE, SUITE, TARDIVE, UTILE, charger_regles, classer_alertes,
                    compter_alertes, pannes, recommander)
from signes_de_fuite import VERDICTS, purge_active, ranger, signe_baisse

REGLES = charger_regles()
RESULTATS = RACINE / "docs" / "resultats"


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


def resultats():
    return json.loads((RESULTATS / "08_evaluation.json").read_text(encoding="utf-8"))


def ecrire_delai(heures):
    minutes = round(abs(heures) * 60)
    duree = f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min"
    return f"{duree} {'avant' if heures < 0 else 'après'}"


def test_la_page_reprend_les_resultats():
    texte = (RACINE / "docs" / "08_evaluation.md").read_text(encoding="utf-8").replace("**", "")
    r = resultats()["principal"]
    methodes = list(r["methodes"].values())
    for i in range(4):
        pannes_i = [m["pannes"][i] for m in methodes]
        assert len({p["jugement"] for p in pannes_i}) == 1
        assert f"| {' | '.join(ecrire_delai(p['delai_h']) for p in pannes_i)} | {pannes_i[0]['jugement']} |" in texte
    for cle, forme in (("fausses_alertes", "{}"), ("par_semaine", "{:.2f}"), ("pannes_trouvees_par_hasard", "{:.2f}")):
        assert f"| {' | '.join(forme.format(m[cle]).replace('.', ',') for m in methodes)} |" in texte
    assert f"| Coût total | 40 | {' | '.join(str(m['cout']) for m in methodes)} |" in texte
    assert r["recommandee"] is None and not any(m["limite_respectee"] for m in methodes)


def test_les_alertes_publiees_donnent_les_comptes_publies():
    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    for methode, m in resultats()["principal"]["methodes"].items():
        a = alertes[alertes.methode == methode]
        assert (a.classement == FAUSSE).sum() == m["fausses_alertes"]
        assert classer_alertes(pd.DatetimeIndex(a.alerte), pannes(REGLES)).classement.tolist() == a.classement.tolist()


def test_chaque_fausse_alerte_est_dans_une_fiche():
    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    fausses = alertes[alertes.classement == FAUSSE]
    moments = regrouper(fausses)
    assert moments.alertes.sum() == len(fausses) == 66 and len(moments) == 19
    texte = (RACINE / "docs" / "08_fausses_alertes.md").read_text(encoding="utf-8")
    for fiche in moments.fiche:
        assert (RACINE / "figures" / "08_fiches" / f"{fiche:02d}.png").exists() and f"### Fiche {fiche}\n" in texte


def test_deux_alertes_a_plus_de_25_h_sont_deux_moments():
    f = pd.DataFrame({"alerte": dates("05-01 00:00", "05-02 00:30", "05-03 03:00"), "methode": "règle simple"})
    assert regrouper(f).alertes.tolist() == [2, 1]


def test_chaque_verdict_publie_est_dans_la_page():
    """Chaque fausse alerte a un seul verdict, et la page reprend les verdicts et les comptes."""
    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    fausses = alertes[alertes.classement == FAUSSE]
    verdicts = pd.read_csv(RESULTATS / "08_verdicts.csv", parse_dates=["de", "a"])
    trouves = ranger(fausses, verdicts)
    comptes = pd.crosstab(fausses.methode, trouves)
    texte = (RACINE / "docs" / "08_fausses_alertes.md").read_text(encoding="utf-8").replace("**", "")
    for verdict in VERDICTS:
        ligne = [comptes.loc[m, verdict] for m in resultats()["principal"]["methodes"]]
        assert f"| {verdict.capitalize()} | {' | '.join(map(str, ligne))} | {sum(ligne)} |" in texte
    assert set(verdicts.verdict) == set(VERDICTS)
    for v in verdicts.itertuples():
        n = int(((fausses.alerte >= v.de) & (fausses.alerte <= v.a)).sum())
        assert n and f"| {n} | {v.verdict} | {v.raison} |" in texte


def test_les_alertes_justifiees_ont_un_signe_de_fuite():
    """Chaque verdict « justifiée » s'appuie sur un signe mesuré le jour même ou la veille."""
    jours = pd.read_csv(RESULTATS / "08_signes_par_jour.csv", parse_dates=["jour"], index_col="jour")
    verdicts = pd.read_csv(RESULTATS / "08_verdicts.csv", parse_dates=["de", "a"])
    for v in verdicts[verdicts.verdict == "justifiée"].itertuples():
        autour = jours.loc[v.de.normalize() - pd.Timedelta(days=1):v.a.normalize()]
        assert autour.purge_h.max() >= 0.5 or autour.baisse_rapide_h.sum() >= 8, v.fiche


def test_les_deux_signes_de_fuite():
    df = pd.DataFrame({"DV_eletric": [1, 1, 1, 0], "Motor_current": [5.5, 5.5, 0.0, 3.8], "DV_pressure": [2.0, 0.0, 2.0, 2.0]})
    assert purge_active(df).tolist() == [True, False, False, False]
    fins = pd.date_range("2020-05-01", periods=400, freq="30min")
    cycles = pd.DataFrame({"fin": fins, "baisse_mediane_bar_min": [0.1] * 380 + [0.2] * 20})
    assert signe_baisse(cycles).sum() == 10  # 20 cycles rapides, deux par heure
