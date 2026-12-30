"""Montre les scores des deux modèles d'IA avant le test, et compare les quatre méthodes
sur une fuite simulée.

Usage : python src/figure_modeles.py (après python src/entrainer_modeles.py)
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from donnees import PERIODES, RACINE
from figure_cycles import BLEU, ENCRE, GRIS, ORANGE, nettoyer, virgule
from regler_methodes import charger_reglages
from regles import charger_regles

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "07_modeles.png"
MOIS = {2: "févr.", 3: "mars", 4: "avril"}
REGLAGE = pd.Timestamp(PERIODES["réglage"][0])
NOMS = {"règle simple": "Règle simple", "carte EWMA": "Carte EWMA",
        "isolation_forest": "Isolation Forest", "autoencodeur": "Autoencodeur"}


def lire(nom: str) -> dict:
    return json.loads((RESULTATS / nom).read_text(encoding="utf-8"))


def sonne_des() -> dict[str, float]:
    """Part du temps en charge à partir de laquelle chaque méthode sonne, au réglage."""
    cycles = pd.read_csv(RESULTATS / "05_cycles_par_bloc.csv", index_col="bloc").loc["13 mars au 17 avril"]
    repos_s = charger_reglages()["regle_simple"]["repos_min_min"] * 60
    carte, modeles = lire("06_reglage.json")["carte_ewma"], lire("07_modeles.json")
    choisie = next(e for e in carte["essais"] if e["reference"] == carte["jours_reference"])
    return {
        # Des repos tous égaux au seuil, avec la durée habituelle de remplissage.
        "règle simple": round(float(100 * cycles.charge_s / (cycles.charge_s + repos_s)), 1),
        "carte EWMA": round(choisie["sonne_au_dessus_de_pct"], 1),
        **{m: modeles[m]["choisi"]["sonne_des_pct"] for m in ("isolation_forest", "autoencodeur")},
    }


def jour_mois(x, _) -> str:
    d = mdates.num2date(x)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month]}"


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    h = pd.read_csv(RESULTATS / "07_heures.csv", parse_dates=["heure"], index_col="heure").asfreq("h")
    alertes = pd.concat([pd.read_csv(RESULTATS / f, parse_dates=["alerte"]) for f in ("06_alertes.csv", "07_alertes.csv")])
    reglages = charger_reglages()
    fig = plt.figure(figsize=(13, 10.5), facecolor="white")
    grille = fig.add_gridspec(4, 1, height_ratios=[0.95, 1, 1, 0.85], hspace=0.42, left=0.105, right=0.975, top=0.95, bottom=0.06)
    axes = [fig.add_subplot(grille[0])]
    axes += [fig.add_subplot(grille[i], sharex=axes[0]) for i in (1, 2)]

    for y, methode in enumerate(reversed(NOMS)):
        dates = alertes[alertes.methode == methode].alerte
        axes[0].plot(dates, [y] * len(dates), "v", ms=9, color=ORANGE, mec="white", mew=1)
    axes[0].set(ylim=(-0.6, 3.6), yticks=range(4), yticklabels=list(reversed(NOMS.values())))
    axes[0].set_title("Les alertes : un triangle = un déplacement", loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)

    for ax, methode, titre in ((axes[1], "isolation_forest", "Isolation Forest : score d'anomalie de chaque heure, lissé"),
                               (axes[2], "autoencodeur", "Autoencodeur : erreur de recopie de chaque heure, lissée (échelle logarithmique)")):
        score, seuil = h[methode], reglages[methode]["seuil"]
        ax.plot(score.index, score, color=BLEU, lw=1.5)
        ax.plot(score.index, score.where(score > seuil), color=ORANGE, lw=2.4, marker="o", ms=2.6, mew=0)
        ax.axhline(seuil, color=ENCRE, lw=1.4, ls=(0, (5, 3)))
        ax.yaxis.set_major_formatter(virgule)
        ax.set_title(titre, loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)

    for ax in axes:
        nettoyer(ax)
        for jour in pd.to_datetime(charger_regles()["jours_suspects"]):
            ax.axvspan(jour, jour + pd.Timedelta(days=1), color="#ececec", lw=0, zorder=0)
        ax.axvline(REGLAGE, color=GRIS, lw=1)
        ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 15]))
        ax.xaxis.set_major_formatter(jour_mois)
    axes[0].grid(False)
    axes[0].tick_params(axis="y", labelsize=10.5, labelcolor=ENCRE)
    for ax in axes[:2]:
        ax.tick_params(axis="x", labelbottom=False)
    axes[0].set_xlim(pd.Timestamp("2020-01-31 12:00"), pd.Timestamp("2020-04-18"))
    for texte, dx, cote in (("apprentissage", -6, "right"), ("réglage", 6, "left")):
        axes[0].annotate(texte, (REGLAGE, 3.6), xytext=(dx, 5), textcoords="offset points", ha=cote, fontsize=10, color=GRIS)
    axes[1].legend(handles=[plt.Line2D([], [], color=BLEU, lw=2, label="score"),
                            plt.Line2D([], [], color=ORANGE, lw=2.4, marker="o", ms=4, label="le modèle sonne"),
                            plt.Line2D([], [], color=ENCRE, lw=1.4, ls=(0, (5, 3)), label="seuil"),
                            plt.Rectangle((0, 0), 1, 1, fc="#ececec", label="jour suspect")],
                   loc="upper left", ncols=4, frameon=False, fontsize=9.5, labelcolor=ENCRE, borderaxespad=0.1)

    ax = fig.add_subplot(grille[3])
    valeurs = sonne_des()
    noms = sorted(valeurs, key=valeurs.get, reverse=True)
    ax.barh([NOMS[n] for n in noms], [valeurs[n] for n in noms], height=0.55, color=BLEU)
    for y, n in enumerate(noms):
        ax.annotate(f"{valeurs[n]:.0f} %", (valeurs[n], y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=10.5, color=ENCRE)
    normal = pd.read_csv(RESULTATS / "05_cycles_par_bloc.csv", index_col="bloc").part_charge_pct["13 mars au 17 avril"]
    ax.axvline(normal, color=ENCRE, lw=1.4, ls=(0, (2, 2)))
    ax.annotate(f"d'habitude : {normal:.0f} %", (normal, 3.5), xytext=(5, 0), textcoords="offset points", fontsize=10, color=ENCRE, va="center")
    ax.set(xlim=(0, 50), ylim=(-0.5, 3.8))
    ax.set_title("Fuite simulée : la méthode sonne quand le compresseur remplit plus de… (plus court = plus sensible)",
                 loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)
    nettoyer(ax)
    ax.grid(False)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:g} %")
    ax.tick_params(axis="y", labelsize=10.5, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name, valeurs)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
