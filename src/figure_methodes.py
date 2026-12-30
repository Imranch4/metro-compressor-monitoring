"""Montre ce que regardent les deux méthodes simples, et quand elles sonnent, avant le test.

Usage : python src/figure_methodes.py (après python src/regler_methodes.py)
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from donnees import PERIODES, RACINE
from figure_cycles import BLEU, ENCRE, GRIS, ORANGE, nettoyer
from regler_methodes import charger_reglages
from regles import charger_regles

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "06_methodes_simples.png"
MOIS = {2: "févr.", 3: "mars", 4: "avril"}
REGLAGE = pd.Timestamp(PERIODES["réglage"][0])


def points(ax, valeurs: pd.Series, depasse: pd.Series, seuil: float, titre: str) -> None:
    ax.plot(valeurs.index[~depasse], valeurs[~depasse], "o", ms=2.6, color=BLEU, alpha=0.5, mew=0)
    ax.plot(valeurs.index[depasse], valeurs[depasse], "o", ms=3.6, color=ORANGE, mew=0)
    ax.axhline(seuil, color=ENCRE, lw=1.4, ls=(0, (5, 3)))
    ax.set_title(titre, loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    h = pd.read_csv(RESULTATS / "06_heures.csv", parse_dates=["heure"], index_col="heure")
    alertes = pd.read_csv(RESULTATS / "06_alertes.csv", parse_dates=["alerte"])
    seuils = charger_reglages()["regle_simple"]
    fig, axes = plt.subplots(4, 1, figsize=(13, 10), sharex=True, facecolor="white",
                             gridspec_kw={"height_ratios": [0.62, 1, 1, 1.15], "hspace": 0.34})
    fig.subplots_adjust(left=0.085, right=0.985, top=0.95, bottom=0.075)

    ax = axes[0]
    for y, methode in ((1, "règle simple"), (0, "carte EWMA")):
        dates = alertes[alertes.methode == methode].alerte
        ax.plot(dates, [y] * len(dates), "v", ms=10, color=ORANGE, mec="white", mew=1)
    ax.set(ylim=(-0.6, 1.6), yticks=[1, 0], yticklabels=["Règle simple", "Carte EWMA"])
    ax.set_title("Les alertes : un triangle = un déplacement", loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)

    seuil = seuils["remplissage_en_cours_max_min"]
    en_cours = h.remplissage_en_cours_max_min[h.remplissage_en_cours_max_min > 0]
    points(axes[1], en_cours, en_cours > seuil, seuil, f"Règle, signe 1 : un remplissage dure plus de {seuil} minutes")
    axes[1].set(yscale="log", ylim=(0.3, 2500), yticks=[1, 10, 60, 600], yticklabels=["1 min", "10 min", "1 h", "10 h"])
    axes[1].minorticks_off()

    seuil = seuils["repos_min_min"]
    repos = h.plus_long_des_5_repos_min.dropna()
    points(axes[2], repos, repos < seuil, seuil, f"Règle, signe 2 : le plus long des 5 derniers repos passe sous {seuil} minutes")
    axes[2].set(ylim=(0, 50), yticks=[0, 11, 25, 50])

    ax = axes[3]
    m = h[["moyenne_pct", "limite_pct"]].asfreq("h")  # une heure absente coupe le trait
    ax.plot(m.index, m.moyenne_pct, color=BLEU, lw=1.6)
    ax.plot(m.index, m.moyenne_pct.where(m.moyenne_pct > m.limite_pct), color=ORANGE, lw=2.4, marker="o", ms=2.6, mew=0)
    ax.plot(h.index, h.limite_pct, color=ENCRE, lw=1.4, ls=(0, (5, 3)))
    ax.set(ylim=(0, 104), yticks=[0, 25, 50, 75, 100])
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:g} %")
    ax.set_title("Carte EWMA : la moyenne du temps passé à remplir dépasse la limite, qui suit les 28 derniers jours",
                 loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)

    for ax in axes:
        nettoyer(ax)
        for jour in pd.to_datetime(charger_regles()["jours_suspects"]):
            ax.axvspan(jour, jour + pd.Timedelta(days=1), color="#ececec", lw=0, zorder=0)
        ax.axvline(REGLAGE, color=GRIS, lw=1)
    axes[0].grid(False)
    axes[0].tick_params(axis="y", labelsize=10.5, labelcolor=ENCRE)
    for texte, dx, cote in (("apprentissage", -6, "right"), ("réglage", 6, "left")):
        axes[0].annotate(texte, (REGLAGE, 1.6), xytext=(dx, 5), textcoords="offset points", ha=cote, fontsize=10, color=GRIS)
    axes[3].set_xlim(pd.Timestamp("2020-01-31 12:00"), pd.Timestamp("2020-04-18"))
    axes[3].xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 15]))
    axes[3].xaxis.set_major_formatter(lambda x, _: f"{mdates.num2date(x).day} {MOIS[mdates.num2date(x).month]}".replace("1 ", "1er ", 1)
                                      if mdates.num2date(x).day == 1 else f"{mdates.num2date(x).day} {MOIS[mdates.num2date(x).month]}")
    fig.legend(handles=[plt.Line2D([], [], marker="o", ls="", ms=5, color=BLEU, label="une heure sans alerte"),
                        plt.Line2D([], [], marker="o", ls="", ms=5, color=ORANGE, label="la méthode sonne"),
                        plt.Line2D([], [], color=ENCRE, lw=1.4, ls=(0, (5, 3)), label="seuil"),
                        plt.Rectangle((0, 0), 1, 1, fc="#ececec", label="jour suspect")],
               loc="lower left", bbox_to_anchor=(0.075, 0.0), ncols=4, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
