"""Vérifie le suivi des cycles sur un compresseur fabriqué, dont on connaît les durées."""
import json

import pandas as pd
import pytest

from cycles import SuiviCycles, calculer_cycles, secondes
from donnees import ANALOGIQUES


def fabriquer(phases, depart="2020-02-01"):
    """Suite de phases (en_charge, nombre de mesures), une mesure toutes les 10 s.

    La pression monte de 0,2 bar par mesure en charge, et baisse de 0,01 au repos.
    """
    pression, lignes = 9.0, []
    for en_charge, n in phases:
        for _ in range(n):
            pression += 0.2 if en_charge else -0.01
            valeurs = dict.fromkeys(ANALOGIQUES, 1.0) | {"Reservoirs": pression, "Motor_current": 5.9 if en_charge else 0.04}
            lignes.append(valeurs | {"DV_eletric": float(en_charge)})
    return pd.DataFrame(lignes, index=pd.date_range(depart, periods=len(lignes), freq="10s"))


NORMAL = [(False, 20), (True, 10), (False, 100), (True, 10), (False, 100), (True, 10)]


def test_durees_et_vitesse_d_un_cycle_connu():
    cycles, _ = calculer_cycles(fabriquer(NORMAL))
    assert len(cycles) == 2
    c = cycles.iloc[0]
    assert (c.charge_s, c.repos_s, c.coupures) == (100, 1000, 0)
    assert c.part_charge_pct == pytest.approx(100 / 11)
    assert c.baisse_mediane_bar_min == pytest.approx(0.06)
    assert c.baisse_bar_min == pytest.approx(0.99 / 1000 * 60)


def test_un_a_coup_change_la_moyenne_mais_pas_la_mediane():
    df = fabriquer(NORMAL)
    df.iloc[60:, df.columns.get_loc("Reservoirs")] -= 0.5  # coup de frein pendant le premier repos
    c = calculer_cycles(df)[0].iloc[0]
    assert c.baisse_mediane_bar_min == pytest.approx(0.06)
    assert c.baisse_bar_min == pytest.approx(1.49 / 1000 * 60)


def test_une_coupure_courte_ne_finit_pas_le_remplissage():
    cycles, _ = calculer_cycles(fabriquer([(False, 20), (True, 5), (False, 2), (True, 5), (False, 100), (True, 5)]))
    assert len(cycles) == 1
    assert (cycles.charge_s[0], cycles.coupures[0]) == (120, 1)


def test_un_trou_annule_le_cycle_en_cours():
    df = fabriquer(NORMAL)
    cycles, _ = calculer_cycles(df.drop(df.index[60:80]))  # trou pendant le premier repos
    assert cycles.debut.tolist() == [df.index[130]]


def test_des_valeurs_figees_annulent_le_cycle_en_cours():
    df = fabriquer(NORMAL)
    df.iloc[60:100, :len(ANALOGIQUES)] = df.iloc[60, :len(ANALOGIQUES)].to_numpy()
    assert calculer_cycles(df)[0].debut.tolist() == [df.index[130]]


def test_un_compresseur_qui_ne_s_arrete_plus_se_voit_quand_meme():
    cycles, en_cours = calculer_cycles(fabriquer([(False, 20), (True, 720)]))
    assert cycles.empty
    assert en_cours[-1] == 7190 and en_cours[19] == 0


def test_mesures_en_double_ou_en_retard_ignorees():
    df = fabriquer(NORMAL)
    double = pd.concat([df, df.iloc[40:70]]).sort_index(kind="stable")
    pd.testing.assert_frame_equal(calculer_cycles(double)[0], calculer_cycles(df)[0])
    assert SuiviCycles(dernier=100.0).ajouter(90.0, [1.0] * len(ANALOGIQUES), True) is None


@pytest.mark.parametrize("arret", [1, 25, 31, 90, 135, 249])
def test_arret_et_reprise_donnent_les_memes_cycles(arret):
    """La mémoire passe par du JSON, comme dans la base, puis le suivi repart."""
    df = fabriquer(NORMAL)
    lignes = list(zip(secondes(df.index), df[ANALOGIQUES].to_numpy().tolist(), df.DV_eletric == 1))
    suivi, cycles = SuiviCycles(), []
    for i, ligne in enumerate(lignes):
        if i == arret:
            suivi = SuiviCycles(**json.loads(json.dumps(suivi.etat(), allow_nan=False)))
        cycles.append(suivi.ajouter(*ligne))
    sans_arret = SuiviCycles()
    assert cycles == [sans_arret.ajouter(*ligne) for ligne in lignes]
