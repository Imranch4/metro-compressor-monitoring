"""Montre un vrai cycle et l'évolution des cycles avant la période de test.

Usage : python src/figure_cycles.py (après python src/analyser_cycles.py)
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from donnees import RACINE, charger
from regles import charger_regles

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "05_cycles.png"
ENCRE, GRIS, BORD, BLEU, FOND_BLEU, ORANGE = "#191919", "#666666", "#b5b5b5", "#257de0", "#dbe9fb", "#f47230"
EXEMPLE = ("2020-03-20 08:00", "2020-03-20 09:30")
MOIS = {2: "févr.", 3: "mars", 4: "avril"}
PANNEAUX = [("charge_s", 60, "Durée du remplissage (min)", 6), ("repos_s", 60, "Durée du repos (min)", 40),
            ("baisse_mediane_bar_min", 1, "Baisse au repos (bar/min)", 0.2),
            ("plus_long_remplissage_h", 1, "Plus long remplissage (h)", 24)]


def virgule(x, _):
    return f"{x:g}".replace(".", ",")


def nettoyer(ax):
    ax.tick_params(colors=GRIS, labelsize=9.5, length=0)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    for bord in ax.spines.values():
        bord.set_visible(False)


def exemple(ax):
    df = charger(["Reservoirs", "DV_eletric"]).loc[EXEMPLE[0]:EXEMPLE[1]]
    ax.fill_between(df.index, 7.7, 10.6, where=df.DV_eletric == 1, color=FOND_BLEU, lw=0, step="post")
    ax.plot(df.index, df.Reservoirs, color=BLEU, lw=2)
    ax.set(ylim=(7.7, 10.6), xlim=(df.index[0], df.index[-1]))
    ax.set_title("De vrais cycles, le 20 mars 2020 (pression des réservoirs, bar)", loc="left", fontsize=12,
                 fontweight="bold", color=ENCRE)
    ax.xaxis.set_major_formatter(lambda x, _: f"{mdates.num2date(x):%H h %M}")
    ax.yaxis.set_major_formatter(virgule)
    ax.annotate("remplissage", (pd.Timestamp("2020-03-20 08:08"), 7.95), xytext=(12, 0), textcoords="offset points",
                fontsize=10, color=ENCRE, va="center")
    ax.annotate("repos : la pression baisse", (pd.Timestamp("2020-03-20 08:19"), 9.5), xytext=(10, 6),
                textcoords="offset points", fontsize=10, color=ENCRE)
    nettoyer(ax)


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    jours = periode_avant_test()
    suspects = jours.jour.isin(pd.to_datetime(charger_regles()["jours_suspects"]))
    fig = plt.figure(figsize=(13, 8), facecolor="white")
    grille = fig.add_gridspec(2, 4, height_ratios=[1, 1], hspace=0.38, wspace=0.22,
                              left=0.045, right=0.985, top=0.94, bottom=0.11)
    exemple(fig.add_subplot(grille[0, :]))
    for i, (colonne, diviseur, titre, haut) in enumerate(PANNEAUX):
        ax = fig.add_subplot(grille[1, i])
        valeurs = jours[colonne] / diviseur
        ax.plot(jours.jour[~suspects], valeurs[~suspects], "o", ms=4.5, color=BLEU, alpha=0.6, mew=0)
        ax.plot(jours.jour[suspects], valeurs[suspects], "D", ms=6, color=ORANGE, mew=0)
        ax.set(ylim=(0, haut), xlim=(pd.Timestamp("2020-01-30"), pd.Timestamp("2020-04-19")))
        ax.set_title(titre, loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.yaxis.set_major_formatter(virgule)
        ax.xaxis.set_major_formatter(lambda x, _: MOIS.get(mdates.num2date(x).month, ""))
        nettoyer(ax)
    fig.legend(handles=[plt.Line2D([], [], marker="o", ls="", ms=5, color=BLEU, alpha=0.6, label="un jour"),
                        plt.Line2D([], [], marker="D", ls="", ms=6, color=ORANGE, label="jour suspect"),
                        plt.Rectangle((0, 0), 1, 1, fc=FOND_BLEU, label="le compresseur remplit les réservoirs")],
               loc="lower left", bbox_to_anchor=(0.035, 0.005), ncols=3, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


def periode_avant_test() -> pd.DataFrame:
    return pd.read_csv(RESULTATS / "05_cycles_par_jour.csv", parse_dates=["jour"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
