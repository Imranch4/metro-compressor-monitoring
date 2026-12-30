"""Montre les alertes des quatre méthodes pendant la période de test.

Usage : python src/figure_evaluation.py (après python src/evaluer.py)
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from donnees import RACINE
from figure_cycles import BLEU, ENCRE, GRIS, ORANGE, nettoyer
from regles import FAUSSE, NEUTRE, PREDITE, SUITE, UTILE, charger_regles, pannes

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "08_evaluation.png"
NOMS = {"règle simple": "Règle simple", "carte EWMA": "Carte EWMA",
        "isolation_forest": "Isolation Forest", "autoencodeur": "Autoencodeur"}
MOIS = {3: "mars", 4: "avril", 5: "mai", 6: "juin", 7: "juil.", 8: "août", 9: "sept."}
FOND_PANNE = "#e4e4e4"


def jour_mois(date: pd.Timestamp) -> str:
    return f"{'1er' if date.day == 1 else date.day} {MOIS[date.month]}"


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    principal = json.loads((RESULTATS / "08_evaluation.json").read_text(encoding="utf-8"))["principal"]
    fig, (ax, bas) = plt.subplots(2, 1, figsize=(13, 7.4), facecolor="white", gridspec_kw={"height_ratios": [1.35, 1], "hspace": 0.42})
    fig.subplots_adjust(left=0.105, right=0.975, top=0.865, bottom=0.06)
    ordre = list(reversed(NOMS))

    for p in pannes(charger_regles()):
        # Au moins un jour de large, sinon une panne de 5 heures serait invisible à cette échelle.
        milieu, largeur = p.debut + (p.fin - p.debut) / 2, max(p.fin - p.debut, pd.Timedelta(days=1))
        ax.axvspan(milieu - largeur / 2, milieu + largeur / 2, color=FOND_PANNE, lw=0, zorder=0)
        cote, decalage = ("right", 8) if p.numero == 2 else ("left", -8)
        ax.annotate(f"panne {p.numero}", (milieu, 3.6), xytext=(decalage, 5), textcoords="offset points", ha=cote, fontsize=10, color=ENCRE)
    styles = (((SUITE, NEUTRE), dict(marker="o", ms=5, color="#9a9a9a", mec="white", mew=0.8)),
              ((FAUSSE,), dict(marker="v", ms=9, color=ORANGE, mec="white", mew=1)),
              ((PREDITE, UTILE), dict(marker="o", ms=11, color=BLEU, mec="white", mew=1.2)))
    for y, methode in enumerate(ordre):
        for classements, style in styles:
            dates = alertes[(alertes.methode == methode) & alertes.classement.isin(classements)].alerte
            ax.plot(dates, [y] * len(dates), ls="", **style)
    ax.set(ylim=(-0.6, 3.6), yticks=range(4), yticklabels=[NOMS[m] for m in ordre],
           xlim=(pd.Timestamp("2020-04-15"), pd.Timestamp("2020-09-02")))
    ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 15]))
    ax.xaxis.set_major_formatter(lambda x, _: jour_mois(mdates.num2date(x)))
    fig.text(0.105, 0.955, "Les quatre méthodes trouvent les 4 pannes, mais donnent trop de fausses alertes", fontsize=14,
             fontweight="bold", color=ENCRE)
    fig.legend(handles=[plt.Line2D([], [], ls="", marker="o", ms=9, color=BLEU, label="alerte utile"),
                        plt.Line2D([], [], ls="", marker="v", ms=8, color=ORANGE, label="fausse alerte"),
                        plt.Line2D([], [], ls="", marker="o", ms=5, color="#9a9a9a", label="suite de la panne ou période neutre"),
                        plt.Rectangle((0, 0), 1, 1, fc=FOND_PANNE, label="panne déclarée")],
               loc="upper left", bbox_to_anchor=(0.097, 0.95), ncols=4, frameon=False, fontsize=10, labelcolor=ENCRE)

    fausses = [principal["methodes"][m]["fausses_alertes"] for m in ordre]
    bas.barh([NOMS[m] for m in ordre], fausses, height=0.55, color=ORANGE)
    for y, n in enumerate(fausses):
        bas.annotate(str(n), (n, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=10.5, color=ENCRE)
    limite = principal["fausses_alertes_max"]
    bas.axvline(limite, color=ENCRE, lw=1.4, ls=(0, (5, 3)))
    bas.annotate(f"limite : {limite}", (limite, 3.55), xytext=(5, 0), textcoords="offset points", fontsize=10, color=ENCRE, va="center")
    bas.set(xlim=(0, 28), ylim=(-0.5, 3.8), xticks=[0, 5, 10, 15, 20, 25])
    semaines = f"{principal['semaines_surveillees']:.2f}".replace(".", ",")
    bas.set_title(f"Fausses alertes en {semaines} semaines surveillées", loc="left", fontsize=11.5, fontweight="bold", color=ENCRE)
    for a in (ax, bas):
        nettoyer(a)
        a.grid(False)
        a.tick_params(axis="y", labelsize=10.5, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
