"""Vérifie que les courbes simulées du schéma montrent bien l'effet décrit."""
import numpy as np

from schema_compresseur import P_ALARME, simuler


def durees(marche, etat):
    """Longueur des périodes complètes passées dans un état (marche ou repos)."""
    bornes = np.flatnonzero(np.diff(marche.astype(int))) + 1
    morceaux = np.split(marche, bornes)[1:-1]  # le premier et le dernier sont coupés
    return [len(m) for m in morceaux if m[0] == etat]


def test_une_fuite_raccourcit_le_repos_et_allonge_la_marche():
    _, _, normal = simuler(1.0, 0.0)
    _, _, fuite = simuler(1.0, 1.5)
    assert np.mean(durees(fuite, False)) < np.mean(durees(normal, False))
    assert np.mean(durees(fuite, True)) > np.mean(durees(normal, True))


def test_seule_la_grosse_fuite_declenche_l_alarme():
    assert simuler(1.0, 1.5)[1].min() > P_ALARME
    assert simuler(1.0, 4.5)[1].min() < P_ALARME
