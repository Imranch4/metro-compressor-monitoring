"""Dessine le schéma d'architecture du projet.

Usage : python src/figure_architecture.py
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from donnees import RACINE

SORTIE = RACINE / "figures" / "04_architecture.png"
ENCRE, GRIS, BORD = "#191919", "#666666", "#b5b5b5"
BLEU, FOND_BLEU, FOND = "#257de0", "#dbe9fb", "#f3f3f1"
L, H, Y = 16, 12, 16  # largeur, hauteur et bas des boîtes du flux
X = [1, 22, 43, 64, 85]
FLUX = [
    ("Rejeu", "lit le fichier et envoie\nles mesures une par une"),
    ("Kafka", "transporte les mesures\net les garde 7 jours"),
    ("FastAPI", "calcule le score\net décide l'alerte"),
    ("TimescaleDB", "stocke mesures,\nscores et alertes"),
    ("Grafana", "affiche les courbes\net les alertes"),
]


def boite(ax, x, y, largeur, hauteur, titre, texte, fond):
    ax.add_patch(FancyBboxPatch((x, y), largeur, hauteur, boxstyle="round,pad=0,rounding_size=0.9",
                                fc=fond, ec=BORD, lw=1))
    ax.text(x + largeur / 2, y + hauteur * 0.74, titre, ha="center", va="center", fontsize=12.5,
            fontweight="bold", color=ENCRE)
    ax.text(x + largeur / 2, y + hauteur * 0.34, texte, ha="center", va="center", fontsize=9.8, color=ENCRE)


def fleche(ax, depart, arrivee, couleur=ENCRE, style="-", courbe=0.0):
    ax.annotate("", xy=arrivee, xytext=depart, arrowprops=dict(
        arrowstyle="-|>", color=couleur, lw=1.6, ls=style, shrinkA=0, shrinkB=0,
        connectionstyle=f"arc3,rad={courbe}"))


def main() -> None:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(13, 6.2), facecolor="white")
    ax.set(xlim=(0, 102), ylim=(-10, 36))
    ax.axis("off")
    ax.set_title("De la mesure à l'alerte", loc="left", fontsize=15, fontweight="bold", color=ENCRE)

    # Cadre des services lancés par Docker Compose.
    ax.add_patch(FancyBboxPatch((20, 7), 81.7, 26.5, boxstyle="round,pad=0,rounding_size=1.2",
                                fc="none", ec=GRIS, lw=1, ls=(0, (4, 3))))
    ax.text(21.2, 31.6, "Services lancés par Docker Compose, sur un seul PC", fontsize=9.8, color=GRIS, va="center")

    for x, (titre, texte) in zip(X, FLUX):
        boite(ax, x, Y, L, H, titre, texte, FOND_BLEU)
    for a, b in zip(X, X[1:]):
        fleche(ax, (a + L + 0.4, Y + H / 2), (b - 0.4, Y + H / 2))

    # Marque-page : au redémarrage, le calcul reprend là où la base s'est arrêtée.
    fleche(ax, (X[3] + 3, Y - 0.4), (X[2] + L - 3, Y - 0.4), GRIS, (0, (4, 3)), -0.3)
    ax.text((X[2] + L + X[3]) / 2, 10, "marque-page\npour reprendre", ha="center", va="center", fontsize=9, color=GRIS)

    # Le même code sert à l'étude et au temps réel.
    boite(ax, X[2] - 8, -9, L + 16, 10, "Code de détection en Python",
          "utilisé aussi pour l'étude sur tout le fichier :\nles deux scores doivent être identiques", FOND)
    fleche(ax, (X[2] + L / 2 - 4, 1.4), (X[2] + L / 2 - 4, Y - 0.4), BLEU)

    fig.subplots_adjust(left=0.02, right=0.98, top=0.9, bottom=0.02)
    fig.savefig(SORTIE, dpi=120)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
