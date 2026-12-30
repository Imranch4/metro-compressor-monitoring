"""Vérifie la recherche des trous et des séquences figées, sur de petites données fabriquées."""
import numpy as np
import pandas as pd
import pytest

from donnees import ANALOGIQUES, NUMERIQUES, PANNES, PERIODES, periode
from explorer import minutes_depuis_trou, par_jour
from qualite import lignes_figees, trouver_figees, trouver_trous


@pytest.fixture
def mesures():
    """200 lignes, une toutes les 10 s, avec des valeurs toutes différentes."""
    dates = pd.date_range("2020-02-01", periods=200, freq="10s")
    df = pd.DataFrame({c: np.arange(200.0) + i for i, c in enumerate(ANALOGIQUES)}, index=dates)
    return df.assign(**{c: 0.0 for c in NUMERIQUES})


def test_un_trou_est_trouve_avec_sa_duree(mesures):
    troue = mesures.drop(mesures.index[50:122])  # 72 lignes retirées
    trous = trouver_trous(troue.index)
    assert len(trous) == 1
    assert trous.debut[0] == mesures.index[49] and trous.fin[0] == mesures.index[122]
    assert trous.heures[0] == pytest.approx(730 / 3600)


def test_un_petit_retard_n_est_pas_un_trou(mesures):
    assert trouver_trous(mesures.drop(mesures.index[50]).index).empty


def test_une_sequence_figee_est_trouvee(mesures):
    mesures.iloc[60:100, :len(ANALOGIQUES)] = mesures.iloc[60, :len(ANALOGIQUES)].to_numpy()
    figees = trouver_figees(mesures)
    assert figees.lignes.tolist() == [40]
    assert figees.debut[0] == mesures.index[60] and figees.fin[0] == mesures.index[99]
    assert lignes_figees(mesures).sum() == 40


def test_un_seul_capteur_qui_bouge_suffit(mesures):
    """Un capteur constant ne veut pas dire que toute la ligne est figée."""
    mesures[ANALOGIQUES[1:]] = 5.0
    assert not lignes_figees(mesures).any()


def test_part_du_temps_en_charge(mesures):
    mesures.iloc[50:100, mesures.columns.get_loc("DV_eletric")] = 1.0
    jour = par_jour(mesures).iloc[0]
    assert jour.charge_pct == 25 and jour.mises_en_charge == 1


def test_minutes_depuis_le_dernier_trou(mesures):
    troue = mesures.drop(mesures.index[50:122])
    minutes = minutes_depuis_trou(troue.index, trouver_trous(troue.index))
    assert np.isinf(minutes[:50]).all()
    assert minutes[50] == 0 and minutes[56] == pytest.approx(1)


def test_periodes_sans_chevauchement_et_pannes_dans_le_test():
    bornes = [pd.Timestamp(d) for p in PERIODES.values() for d in p]
    assert bornes == sorted(bornes)
    assert bornes[1] == bornes[2] and bornes[3] == bornes[4]
    assert all(pd.Timestamp(debut) >= bornes[4] for debut, _ in PANNES)


def test_periode_exclut_la_date_de_fin():
    dates = pd.to_datetime(["2020-03-15 23:59:50", "2020-03-16 00:00:00", "2020-04-17 23:59:50", "2020-04-18 00:00:00"])
    df = pd.DataFrame({"x": range(4)}, index=dates)
    assert periode(df, "réglage").x.tolist() == [1, 2]
