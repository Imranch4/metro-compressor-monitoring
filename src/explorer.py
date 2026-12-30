"""Explore les données : trous, fréquence, valeurs étranges, évolution du normal.

Usage : python src/explorer.py
Écrit docs/resultats/02_*.csv et 02_exploration.json.

La période de test reste fermée autant que possible : après le 17 avril, on ne
regarde que la qualité des données et trois médianes, loin des pannes.
"""
import json
import sys

import numpy as np
import pandas as pd

from donnees import ANALOGIQUES, NUMERIQUES, PERIODES, RACINE, charger
from qualite import lignes_figees, trouver_figees, trouver_trous

SORTIE = RACINE / "docs" / "resultats"
DEBUT_TEST = pd.Timestamp(PERIODES["test"][0])
# Blocs choisis d'après les dates des pannes, avant de regarder les valeurs. Dans
# la période de test : jamais dans les 7 jours avant une panne, ni avant la fin du
# jour de maintenance qui la suit (30 avril retenu pour la panne 1).
BLOCS = {
    "1er au 28 février": ("2020-02-01", "2020-03-01"),
    "1er au 12 mars": ("2020-03-01", "2020-03-13"),
    "13 mars au 17 avril": ("2020-03-13", "2020-04-18"),
    "1er au 21 mai": ("2020-05-01", "2020-05-22"),
    "9 juin au 7 juillet": ("2020-06-09", "2020-07-08"),
    "17 juillet au 31 août": ("2020-07-17", "2020-09-01"),
}


def par_jour(df: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par jour : part du temps en charge, température d'huile, etc."""
    jour = df.index.normalize()
    charge = df["DV_eletric"] == 1
    demarre = charge & ~charge.shift(fill_value=False)
    g = df.groupby(jour)
    return pd.DataFrame({
        "lignes": g.size(),
        "charge_pct": g["DV_eletric"].mean() * 100,
        "huile_c": g["Oil_temperature"].median(),
        "pression_bar": g["Reservoirs"].median(),
        "mises_en_charge": demarre.groupby(jour).sum(),
        "caudal_impulses": g["Caudal_impulses"].mean(),
    }).rename_axis("jour")


def minutes_depuis_trou(dates: pd.DatetimeIndex, trous: pd.DataFrame) -> np.ndarray:
    """Temps écoulé depuis la reprise après le dernier trou (infini avant le premier)."""
    i = np.searchsorted(trous["fin"].to_numpy(), dates.to_numpy(), side="right") - 1
    ecart = (dates.to_numpy() - trous["fin"].to_numpy()[np.maximum(i, 0)]) / np.timedelta64(1, "m")
    return np.where(i >= 0, ecart, np.inf)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    df = charger()
    ecarts = pd.Series(np.diff(df.index) / np.timedelta64(1, "s"))
    trous, figees = trouver_trous(df.index), trouver_figees(df)
    trous.round({"heures": 2}).to_csv(SORTIE / "02_trous.csv", index=False)
    figees.round({"heures": 2}).to_csv(SORTIE / "02_sequences_figees.csv", index=False)

    duree_h = (df.index[-1] - df.index[0]) / pd.Timedelta(hours=1)
    resultats = {
        "lignes": len(df),
        "debut": str(df.index[0]),
        "fin": str(df.index[-1]),
        "duree_h": round(duree_h, 1),
        "ecart_median_s": float(ecarts.median()),
        "part_ecarts_9_a_13_s_pct": round(float(ecarts.between(9, 13).mean() * 100), 3),
        "trous": len(trous),
        "trous_h": round(float(trous.heures.sum()), 1),
        "trous_part_du_temps_pct": round(float(trous.heures.sum() / duree_h * 100), 1),
        "trou_le_plus_long_h": round(float(trous.heures.max()), 1),
        "sequences_figees": len(figees),
        "figees_h": round(float(figees.heures.sum()), 1),
        "valeurs_vides": int(df.isna().sum().sum()),
        "dates_en_double": int(df.index.duplicated().sum()),
        "numeriques_hors_0_1": int((~df[NUMERIQUES].isin([0, 1])).sum().sum()),
    }

    # À partir d'ici, on retire les séquences figées : elles ne mesurent rien.
    valides = df[~lignes_figees(df)]
    avant = valides[valides.index < DEBUT_TEST]

    # Comportement réel du compresseur, avant la période de test.
    charge = avant["DV_eletric"] == 1
    continu = pd.Series(avant.index, index=avant.index).diff().dt.total_seconds() <= 15
    debut_charge = charge & ~charge.shift(fill_value=False) & continu
    fin_charge = ~charge & charge.shift(fill_value=False) & continu
    a_vide = ~charge & (avant["Motor_current"] > 1)
    arret = ~charge & (avant["Motor_current"] <= 1)
    alarme = avant["LPS"] == 1
    depuis = minutes_depuis_trou(avant.index, trous)
    resultats["avant_le_test"] = {
        "lignes": len(avant),
        "mises_en_charge": int(debut_charge.sum()),
        "pression_debut_charge_bar": round(float(avant.Reservoirs[debut_charge].median()), 2),
        "pression_fin_charge_bar": round(float(avant.Reservoirs[fin_charge].median()), 2),
        "courant_a": {
            "arret": round(float(avant.Motor_current[arret].median()), 2),
            "a_vide": round(float(avant.Motor_current[a_vide].median()), 2),
            "en_charge": round(float(avant.Motor_current[charge].median()), 2),
        },
        "part_du_temps_pct": {
            "arret": round(float(arret.mean() * 100), 1),
            "a_vide": round(float(a_vide.mean() * 100), 1),
            "en_charge": round(float(charge.mean() * 100), 1),
        },
        "COMP_egal_MPG_pct": round(float((avant.COMP == avant.MPG).mean() * 100), 2),
        "part_de_1_en_charge_pct": {c: round(float(avant[c][charge].mean() * 100), 1) for c in NUMERIQUES},
        "part_de_1_hors_charge_pct": {c: round(float(avant[c][~charge].mean() * 100), 1) for c in NUMERIQUES},
        "LPS_lignes": int(alarme.sum()),
        "LPS_dans_les_30_min_apres_un_trou_pct": round(float((depuis[alarme] <= 30).mean() * 100), 1),
        "ecart_TP3_Reservoirs_max_bar": round(float((avant.TP3 - avant.Reservoirs).abs().max()), 3),
    }

    capteurs = avant[ANALOGIQUES].describe(percentiles=[0.01, 0.5, 0.99]).T[["min", "1%", "50%", "99%", "max"]]
    capteurs.round(3).rename_axis("capteur").to_csv(SORTIE / "02_capteurs.csv")

    # Détail par jour avant le test, simples médianes par bloc ensuite.
    par_jour(avant).round(2).to_csv(SORTIE / "02_jours.csv")
    lignes = []
    for nom, (debut, fin) in BLOCS.items():
        j = par_jour(valides[(valides.index >= debut) & (valides.index < fin)])
        lignes.append({
            "bloc": nom, "debut": debut, "fin": fin, "jours": len(j),
            "charge_pct": j.charge_pct.median(), "huile_c": j.huile_c.median(),
            "pression_bar": j.pression_bar.median(), "mises_en_charge": j.mises_en_charge.median(),
        })
    blocs = pd.DataFrame(lignes).round(2)
    blocs.to_csv(SORTIE / "02_blocs.csv", index=False)

    (SORTIE / "02_exploration.json").write_text(
        json.dumps(resultats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultats, ensure_ascii=False, indent=2))
    print(figees.round({"heures": 1}).to_string(index=False))
    print(blocs.to_string(index=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
