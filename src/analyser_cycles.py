"""Calcule tous les cycles, les compare aux pics de pression, et décrit leur évolution.

Usage : python src/analyser_cycles.py
Écrit data/processed/cycles.parquet (sur ce PC) et docs/resultats/05_*.
Rien n'est affiché ni publié sur la période de test.
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from cycles import calculer_cycles
from donnees import ANALOGIQUES, PERIODES, RACINE, charger
from explorer import BLOCS

CYCLES = RACINE / "data" / "processed" / "cycles.parquet"
SORTIE = RACINE / "docs" / "resultats"
DEBUT_TEST = pd.Timestamp(PERIODES["test"][0])
MESURES = ["charge_s", "repos_s", "part_charge_pct", "baisse_bar_min", "baisse_mediane_bar_min", "a_vide_s"]
HAUTEUR_PIC_BAR = 1.0  # un cycle normal monte d'environ 2 bar
TOLERANCE_S = 60


def ecart_au_plus_proche(dates: np.ndarray, reperes: np.ndarray) -> np.ndarray:
    """Pour chaque date, distance en secondes au repère le plus proche."""
    reperes = np.sort(reperes)
    i = np.clip(np.searchsorted(reperes, dates), 1, len(reperes) - 1)
    return np.minimum(np.abs(dates - reperes[i - 1]), np.abs(reperes[i] - dates)) / np.timedelta64(1, "s")


def main() -> None:
    df = charger([*ANALOGIQUES, "DV_eletric"])
    tous, en_cours = calculer_cycles(df)
    tous.to_parquet(CYCLES, index=False)

    avant = tous[tous.fin < DEBUT_TEST]
    garder = df.index < DEBUT_TEST
    pression, dates = df.Reservoirs.to_numpy()[garder], df.index[garder]

    # Contrôle avec SciPy : un pic est un sommet qui dépasse ses voisins d'au moins
    # 1 bar. On n'utilise ici que la pression, jamais le signal électrique.
    pics = dates[find_peaks(pression, prominence=HAUTEUR_PIC_BAR)[0]]
    ecarts = ecart_au_plus_proche(avant.fin_charge.to_numpy(), pics.to_numpy())

    longueur = pd.Series(en_cours[garder] / 3600, index=dates)
    plus_longues = longueur.groupby(dates.normalize()).max()
    jours_longs = plus_longues[plus_longues >= 1].round(2)
    finis = avant.groupby(avant.fin.dt.normalize()).size()

    resultat = {
        "cycles_avant_le_test": len(avant),
        "pics_scipy": len(pics),
        "cycles_avec_un_pic_a_moins_de_60_s_pct": round(float((ecarts <= TOLERANCE_S).mean() * 100), 2),
        "cycles_avec_coupure_pct": round(float((avant.coupures > 0).mean() * 100), 1),
        "a_vide_median_s": float(avant.a_vide_s.median()),
        "jours_avec_un_remplissage_de_plus_d_une_heure": {
            str(j.date()): {"heures": float(h), "cycles_termines": int(finis.get(j, 0))} for j, h in jours_longs.items()},
    }
    lignes = []
    for nom, (debut, fin) in BLOCS.items():
        if pd.Timestamp(debut) < DEBUT_TEST:
            c = avant[(avant.debut >= debut) & (avant.debut < fin)]
            lignes.append({"bloc": nom, "cycles": len(c), **c[MESURES].median().to_dict()})
    blocs = pd.DataFrame(lignes)
    blocs.round(4).to_csv(SORTIE / "05_cycles_par_bloc.csv", index=False)

    jours = avant.groupby(avant.debut.dt.normalize().rename("jour"))[MESURES].median()
    # Un jour sans cycle terminé garde sa ligne : c'est justement un jour à regarder.
    jours = jours.join(plus_longues.rename("plus_long_remplissage_h").rename_axis("jour"), how="outer")
    jours.insert(0, "cycles", avant.groupby(avant.debut.dt.normalize()).size())
    jours["cycles"] = jours.cycles.fillna(0).astype(int)
    jours.round(4).to_csv(SORTIE / "05_cycles_par_jour.csv")
    (SORTIE / "05_cycles.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    print(blocs.round(3).to_string(index=False))
    print(f"Cycles écrits dans {CYCLES.relative_to(RACINE)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
