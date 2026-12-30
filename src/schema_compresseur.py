"""Dessine le circuit d'air avec ses capteurs, puis l'effet d'une fuite d'air.

Le bas de la figure est simulé pour expliquer l'idée : ce ne sont pas des
mesures, et le temps n'a pas d'unité.
Usage : python src/schema_compresseur.py
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Patch

SORTIE = Path(__file__).resolve().parent.parent / "figures" / "01_circuit_et_fuite.png"
ENCRE, GRIS, BORD, FOND_BLOC = "#191919", "#666666", "#b5b5b5", "#f3f3f1"
BLEU, FOND_BLEU = "#257de0", "#dbe9fb"

# Pressions citées par les articles (voir docs/01_comprendre_le_compresseur.md).
P_DEMARRAGE, P_ARRET, P_ALARME = 8.2, 10.2, 7.0

# (titre, rôle, capteurs) de chaque bloc, dans le sens de l'air.
BLOCS = [
    ("Compresseur", "un moteur\naspire et comprime l'air", "Motor_current\nOil_temperature\nOil_level\nTP2"),
    ("Filtre cyclonique", "retire l'eau\net l'huile", "H1"),
    ("Sécheur à 2 tours", "une tour sèche l'air,\nl'autre se vide de son eau", "Towers\nDV_pressure\nPressure_switch"),
    ("Réservoirs", "gardent l'air\nsous pression", "Caudal_impulses\nTP3\nReservoirs"),
    ("Utilisateurs", "freins, suspension,\nsable, huile", "aucun capteur"),
]


def simuler(consommation: float, fuite: float, production: float = 5.0, duree: float = 9.0, pas: float = 0.005):
    """Pression d'un réservoir : le compresseur démarre en bas et s'arrête en haut.

    Renvoie (temps, pression, en_marche). Unités arbitraires pour les débits.
    """
    temps = np.arange(0, duree, pas)
    pression, marche = np.empty(len(temps)), np.empty(len(temps), dtype=bool)
    p, en_marche = P_ARRET, False
    for i in range(len(temps)):
        if p <= P_DEMARRAGE:
            en_marche = True
        elif p >= P_ARRET:
            en_marche = False
        pression[i], marche[i] = p, en_marche
        p += ((production if en_marche else 0.0) - consommation - fuite) * pas
    return temps, pression, marche


def dessiner_circuit(ax):
    ax.set(xlim=(0, 100.4), ylim=(5, 32))
    ax.axis("off")
    ax.set_title("Le chemin de l'air et la place des capteurs", loc="left", fontsize=14, fontweight="bold", color=ENCRE)
    largeur, ecart = 16.4, 4.4
    for i, (titre, role, capteurs) in enumerate(BLOCS):
        x = 0.4 + i * (largeur + ecart)
        milieu = x + largeur / 2
        ax.add_patch(FancyBboxPatch((x, 15), largeur, 11, boxstyle="round,pad=0,rounding_size=0.8",
                                    fc=FOND_BLOC, ec=BORD, lw=1))
        ax.text(milieu, 23.2, titre, ha="center", va="center", fontsize=11.5, fontweight="bold", color=ENCRE)
        ax.text(milieu, 18.6, role, ha="center", va="center", fontsize=9.5, color=ENCRE)
        ax.text(milieu, 13.4, capteurs, ha="center", va="top", fontsize=10, color=GRIS, linespacing=1.35)
        if i:
            ax.annotate("", xy=(x - 0.3, 20.5), xytext=(x - ecart + 0.3, 20.5),
                        arrowprops=dict(arrowstyle="-|>", color=ENCRE, lw=1.6))
    ax.text(0.4, 30.3, "Unité de commande : COMP, DV_eletric, MPG et LPS (ordres aux vannes et alarme de pression basse)",
            fontsize=10, color=GRIS, va="center")


def dessiner_pression(ax, titre, sous_titre, fuite):
    t, p, marche = simuler(consommation=1.0, fuite=fuite)
    ax.fill_between(t, 5.5, 11, where=marche, color=FOND_BLEU, lw=0, step="post")
    ax.plot(t, p, color=BLEU, lw=2)
    ax.axhline(P_ALARME, color=GRIS, lw=1, ls=(0, (4, 3)))
    ax.set(xlim=(0, t[-1]), ylim=(5.5, 11), xticks=[], yticks=[P_ALARME, P_DEMARRAGE, P_ARRET],
           yticklabels=["7", "8,2", "10,2"])
    ax.set_title(f"{titre}\n", loc="left", fontsize=12, fontweight="bold", color=ENCRE)
    ax.text(0, 1.03, sous_titre, transform=ax.transAxes, fontsize=9.5, color=GRIS)
    ax.set_xlabel("temps (sans échelle)", fontsize=9.5, color=GRIS)
    ax.tick_params(colors=GRIS, labelsize=9.5, length=0)
    for cote in ("top", "right", "left"):
        ax.spines[cote].set_visible(False)
    ax.spines["bottom"].set_color(BORD)


def main():
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig = plt.figure(figsize=(13, 8), facecolor="white")
    grille = fig.add_gridspec(2, 3, height_ratios=[0.95, 1], hspace=0.28, wspace=0.16,
                              left=0.05, right=0.98, top=0.95, bottom=0.10)
    dessiner_circuit(fig.add_subplot(grille[0, :]))
    cas = [
        ("Sans fuite", "Longs repos, remplissages courts", 0.0),
        ("Fuite moyenne", "Repos plus courts, remplissages plus longs", 1.5),
        ("Grosse fuite", "La pression baisse même en marche", 4.5),
    ]
    for i, (titre, sous_titre, fuite) in enumerate(cas):
        ax = fig.add_subplot(grille[1, i])
        dessiner_pression(ax, titre, sous_titre, fuite)
        if i == 0:
            ax.set_ylabel("pression des réservoirs (bar)", fontsize=9.5, color=GRIS)
            ax.text(0.1, P_ALARME - 0.12, "alarme de pression basse", fontsize=9, color=GRIS, va="top")
    fig.legend(handles=[Patch(color=FOND_BLEU, label="compresseur en marche"),
                        plt.Line2D([], [], color=BLEU, lw=2, label="pression")],
               loc="lower left", bbox_to_anchor=(0.045, 0.005), ncols=2, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.text(0.98, 0.022, "Courbes simulées pour expliquer l'idée, pas des mesures.", ha="right", fontsize=10, color=GRIS)
    SORTIE.parent.mkdir(exist_ok=True)
    fig.savefig(SORTIE, dpi=130)
    print("Figure écrite :", SORTIE.name)


if __name__ == "__main__":
    # La console Windows n'est pas toujours en UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    main()
