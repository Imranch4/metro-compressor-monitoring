"""Dessine comment une alerte est jugée selon le moment où elle arrive.

Usage : python src/figure_regles.py
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import pandas as pd

from donnees import RACINE
from regles import charger_regles, pannes

SORTIE = RACINE / "figures" / "03_jugement_des_alertes.png"
ENCRE, GRIS, BORD = "#191919", "#666666", "#b5b5b5"
# Du plus utile (foncé) au moins utile (clair), puis le neutre en gris.
ZONES = [("prédite", "#1d63b3", "white"), ("à temps", "#6faaf0", ENCRE), ("trop tard", "#f47230", ENCRE),
         ("neutre", "#e4e4e1", ENCRE)]


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    liste = pannes(charger_regles())
    fig, ax = plt.subplots(figsize=(13, 5), facecolor="white")
    h = pd.Timedelta(hours=1)
    for ligne, p in enumerate(liste):
        bornes = [(x - p.debut) / h for x in (p.ouverture, p.debut, p.limite, p.fin, p.fin_neutre)]
        for (nom, couleur, encre), a, b in zip(ZONES, bornes, bornes[1:]):
            ax.barh(ligne, b - a, left=a, height=0.5, color=couleur, edgecolor="white", lw=1.5)
            if b - a >= 6:  # sinon le mot ne tient pas, la légende suffit
                ax.text((a + b) / 2, ligne, nom, ha="center", va="center", fontsize=10, color=encre)
    ax.axvline(0, color=ENCRE, lw=1.2, ls=(0, (4, 3)))
    ax.text(0.8, -0.52, "début déclaré de la panne", ha="left", va="bottom", fontsize=10, color=ENCRE)
    ax.set(yticks=range(4), yticklabels=[f"Panne {p.numero}\n{p.debut:%d/%m, %H h %M}" for p in liste],
           xlim=(-30, 80), ylim=(3.6, -0.9), xticks=range(-24, 80, 12))
    ax.set_xticklabels([f"{x:+d} h" if x else "0" for x in range(-24, 80, 12)])
    ax.set_title("Comment une alerte est jugée selon son heure d'arrivée", loc="left", fontsize=14,
                 fontweight="bold", color=ENCRE, pad=12)
    ax.tick_params(colors=GRIS, labelsize=10, length=0)
    for bord in ("top", "right", "left"):
        ax.spines[bord].set_visible(False)
    ax.spines["bottom"].set_color(BORD)
    noms = {"trop tard": "trop tard (moins de 2 h avant la fin)", "neutre": "neutre (ni bonne ni fausse)"}
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c, label=noms.get(n, n)) for n, c, _ in ZONES]
               + [plt.Rectangle((0, 0), 1, 1, fc="white", ec=BORD, label="ailleurs : fausse alerte")],
               loc="lower left", bbox_to_anchor=(0.07, 0.0), ncols=5, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.88, bottom=0.17)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
