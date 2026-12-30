"""Dessine l'état des données et l'évolution du fonctionnement normal.

Usage : python src/figure_exploration.py (après python src/explorer.py)
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

from donnees import PANNES, PERIODES, RACINE

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "02_exploration.png"
ENCRE, GRIS, BORD = "#191919", "#666666", "#b5b5b5"
BLEU, FOND_BLEU, FOND_TEST = "#257de0", "#dbe9fb", "#f3f3f1"
DEBUT, FIN = pd.Timestamp("2020-02-01"), pd.Timestamp("2020-09-01")
MOIS = ["", "janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept."]
SEUIL_ETIQUETTE = 35  # au-delà, le jour est nommé sur la figure (simple aide à la lecture)


def lire(nom, *dates):
    return pd.read_csv(RESULTATS / nom, parse_dates=list(dates))


def bande_disponibilite(ax, trous, figees):
    ax.axvspan(DEBUT, FIN, color=FOND_BLEU, lw=0)
    for couleur, table in (("white", trous), (ENCRE, figees)):
        for debut, fin in zip(table.debut, table.fin):
            ax.axvspan(debut, fin, color=couleur, lw=0)
    ax.set_yticks([])
    ax.set_title("Données disponibles", loc="left", fontsize=12, fontweight="bold", color=ENCRE, pad=26)
    ax.legend(handles=[Patch(fc=FOND_BLEU, label="mesures présentes"), Patch(fc="white", ec=BORD, label="trou"),
                       Patch(fc=ENCRE, label="valeurs figées")],
              loc="lower left", bbox_to_anchor=(-0.008, 0.98), ncols=3, frameon=False, fontsize=9.5, labelcolor=GRIS)


def panneau(ax, jours, blocs, colonne, titre, etiqueter=False):
    debut_test = pd.Timestamp(PERIODES["test"][0])
    ax.axvspan(debut_test, FIN, color=FOND_TEST, lw=0, zorder=0)
    ax.plot(jours.jour + pd.Timedelta(hours=12), jours[colonne], "o", ms=4.5, color=BLEU, alpha=0.55, mew=0)
    for b in blocs.itertuples():
        ax.plot([b.debut, b.fin], [getattr(b, colonne)] * 2, color=ENCRE, lw=2.2, solid_capstyle="butt")
    if etiqueter:
        for j in jours[jours[colonne] > SEUIL_ETIQUETTE].itertuples():
            gauche = debut_test - j.jour < pd.Timedelta(days=10)  # sinon l'étiquette touche le trait de la panne 1
            ax.annotate(f"{j.jour.day} {MOIS[j.jour.month]}", (j.jour + pd.Timedelta(hours=12), getattr(j, colonne)),
                        xytext=(-7 if gauche else 7, 0), textcoords="offset points", va="center",
                        ha="right" if gauche else "left", fontsize=9.5, color=ENCRE)
    ax.set_title(titre, loc="left", fontsize=12, fontweight="bold", color=ENCRE)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)


def main():
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    trous, figees = lire("02_trous.csv", "debut", "fin"), lire("02_sequences_figees.csv", "debut", "fin")
    jours, blocs = lire("02_jours.csv", "jour"), lire("02_blocs.csv", "debut", "fin")

    fig, axes = plt.subplots(3, 1, figsize=(13, 9.4), sharex=True, facecolor="white",
                             gridspec_kw=dict(height_ratios=[0.32, 1.25, 1], hspace=0.3,
                                              left=0.05, right=0.98, top=0.92, bottom=0.09))
    bande_disponibilite(axes[0], trous, figees)
    panneau(axes[1], jours, blocs, "charge_pct", "Part du temps où le compresseur remplit les réservoirs (%)", True)
    panneau(axes[2], jours, blocs, "huile_c", "Température de l'huile (°C, médiane du jour)")
    axes[1].set_ylim(0, 105)
    for ax in axes[1:]:
        for debut, _ in PANNES:
            ax.axvline(pd.Timestamp(debut), color=GRIS, lw=1, ls=(0, (4, 3)))
    for i, (debut, _) in enumerate(PANNES, 1):
        # Les pannes 2 et 3 sont proches : la première est écrite à gauche de son trait.
        gauche = i == 2
        axes[1].annotate(f"panne {i}", (pd.Timestamp(debut), 101), xytext=(-4 if gauche else 4, 0),
                         textcoords="offset points", ha="right" if gauche else "left", va="top", fontsize=9.5, color=GRIS)
    axes[1].text(pd.Timestamp("2020-07-20"), 62, "Période de test : seules les médianes\nloin des pannes sont montrées",
                 fontsize=9.5, color=GRIS, va="center")

    axes[2].set_xlim(DEBUT, FIN)
    axes[2].xaxis.set_major_locator(mdates.MonthLocator())
    axes[2].xaxis.set_major_formatter(lambda x, _: MOIS[mdates.num2date(x).month])
    for ax in axes:
        ax.tick_params(colors=GRIS, labelsize=9.5, length=0)
        for bord in ax.spines.values():
            bord.set_visible(False)
    fig.legend(handles=[plt.Line2D([], [], marker="o", ls="", ms=5, color=BLEU, alpha=0.55, label="un jour"),
                        plt.Line2D([], [], color=ENCRE, lw=2.2, label="médiane de la période")],
               loc="lower left", bbox_to_anchor=(0.04, 0.005), ncols=2, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
