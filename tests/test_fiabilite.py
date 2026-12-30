"""Vérifie les outils de la preuve de fiabilité, sans Kafka ni base."""
import json

import numpy as np
import pandas as pd
import pytest

from detection import Detecteur
from donnees import ANALOGIQUES, NUMERIQUES, RACINE
from donnees_inventees import PAR_JOUR, inventer
from prouver_fiabilite import CLE, COUPURES, comparer, reference

BON = {"perdues": 0, "en_trop": 0, "doubles": 0, "differentes": 0}


@pytest.fixture
def scores():
    dates = pd.date_range("2020-06-05", periods=4, freq="h", tz="UTC")
    return pd.DataFrame({"methode": "règle simple", "ts": dates, "score": [0.5, np.nan, 1.2, 0.3], "statut": ["ok", "attente", "ok", "ok"]})


def ecarts(attendu, trouve):
    r = comparer(attendu, trouve, CLE["scores"])
    return {k: r[k] for k in BON}


def test_deux_tables_egales(scores):
    assert ecarts(scores, scores.sample(frac=1, random_state=0)) == BON


def test_chaque_faute_est_vue(scores):
    autre = scores.assign(ts=scores.ts + pd.Timedelta("1D"))
    assert ecarts(scores, scores.drop(index=2)) == BON | {"perdues": 1}
    assert ecarts(scores, pd.concat([scores, scores.iloc[[2]]])) == BON | {"doubles": 1}
    assert ecarts(scores, pd.concat([scores, autre.iloc[[0]]])) == BON | {"en_trop": 1}
    assert ecarts(scores, scores.assign(score=[0.5, np.nan, 1.21, 0.3])) == BON | {"differentes": 1}
    assert ecarts(scores, scores.assign(score=[0.5, 0.0, 1.2, 0.3])) == BON | {"differentes": 1}
    assert ecarts(scores, scores.assign(statut="ok")) == BON | {"differentes": 1}


def test_les_mesures_inventees_ressemblent_aux_vraies():
    df = inventer(4)
    assert list(df.columns) == ANALOGIQUES + NUMERIQUES and df.index.is_monotonic_increasing and df.index.is_unique
    assert df.index.to_series().diff().max() > pd.Timedelta("3h")  # le trou
    assert (df[ANALOGIQUES].diff().iloc[1:] == 0).all(axis=1).sum() == 359  # les valeurs figées
    assert set(np.unique(df[NUMERIQUES])) == {0, 1} and not df.isna().any().any()
    fuite, avant = df.iloc[-PAR_JOUR:-PAR_JOUR + 2880], df.iloc[:PAR_JOUR // 2]
    assert fuite.DV_eletric.mean() > 0.9 > 0.3 > avant.DV_eletric.mean()


def test_le_detecteur_marche_sans_modele():
    d = Detecteur({})
    df = inventer(0.2, fuite_h=0)
    dates = ((df.index - pd.Timestamp(0)) / pd.Timedelta(seconds=1)).tolist()
    methodes = {s[0] for t, a, c in zip(dates, df[ANALOGIQUES].to_numpy().tolist(), (df.DV_eletric == 1).tolist())
                for s in d.ajouter(t, a, c).scores}
    assert methodes == {"règle simple", "carte EWMA"}


def test_chaque_service_est_coupe():
    assert {s for _, services in COUPURES for s in services} == {"service", "kafka", "base"}


def test_une_memoire_perdue_serait_vue():
    """Un service qui repart de zéro après une coupure donnerait d'autres scores : la preuve doit le voir."""
    df = inventer(1, fuite_h=0)
    entier, avant, apres = reference(df), reference(df.iloc[:4000]), reference(df.iloc[4000:])
    r = comparer(entier["scores"], pd.concat([avant["scores"], apres["scores"]]), CLE["scores"])
    assert r["perdues"] + r["en_trop"] + r["differentes"] > 0
    assert comparer(entier["mesures"], pd.concat([avant["mesures"], apres["mesures"]]), CLE["mesures"])["differentes"] == 0


def test_la_page_de_fiabilite_reprend_les_mesures():
    texte = (RACINE / "docs" / "10_fiabilite.md").read_text(encoding="utf-8")
    r = json.loads((RACINE / "docs" / "resultats" / "10_fiabilite.json").read_text(encoding="utf-8"))
    noms = {"mesures": "Mesures", "scores": "Scores", "alertes": "Alertes", "heures": "Heures résumées"}
    for table, t in r["tables"].items():
        attendues, en_base = (f"{t[k]:,}".replace(",", " ") for k in ("attendues", "en_base"))
        assert f"| {noms[table]} | {attendues} | {en_base} | {t['perdues']} | {t['doubles']} | {t['differentes']} |" in texte
        assert t["en_trop"] == 0
    for c in r["coupures"]:
        ligne = next(l for l in texte.splitlines() if l.startswith(f"| {100 * c['part_du_flux']:.0f} % du flux"))
        assert ligne.endswith(f"| {c['reprise_s']} s |".replace(".", ","))
    assert r["messages_refuses"] == r["messages_abimes"] == 5 and r["mesures_renvoyees"] == 5000
