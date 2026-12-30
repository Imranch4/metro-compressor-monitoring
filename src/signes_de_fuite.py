"""Mesure, jour par jour, deux signes de fuite observés pendant les pannes déclarées.

Usage : python src/signes_de_fuite.py (après python src/evaluer.py)
Écrit docs/resultats/08_signes_par_jour.csv, docs/resultats/08_verdicts_par_methode.csv
et figures/08_signes_de_fuite.png.

Ces signes ont été choisis après l'ouverture du test. Ils servent seulement à relire les
fausses alertes. Aucune méthode de détection ne les utilise.
"""
import sys

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from cycles import COURANT_MARCHE_A
from donnees import RACINE, charger
from figure_cycles import BLEU, ENCRE, GRIS, ORANGE, nettoyer
from figure_evaluation import FOND_PANNE, NOMS
from regles import FAUSSE, charger_regles, pannes

RESULTATS = RACINE / "docs" / "resultats"
SORTIE = RACINE / "figures" / "08_signes_de_fuite.png"
MOIS = {2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin", 7: "juillet", 8: "août"}
VERDICTS = ("justifiée", "non justifiée", "impossible à dire")
PURGE_BAR = 1.0  # DV_pressure vaut environ 0 pendant un remplissage normal
MESURES_PAR_HEURE = 360
BAISSE_RAPIDE = 1.5  # fois la médiane des 28 jours précédents


def purge_active(df: pd.DataFrame) -> pd.Series:
    """Signe A : le compresseur remplit, moteur en marche, et la pression de purge ne reste pas à 0."""
    return (df.DV_eletric == 1) & (df.Motor_current > COURANT_MARCHE_A) & (df.DV_pressure > PURGE_BAR)


def signe_purge(df: pd.DataFrame) -> pd.Series:
    """Heures par jour avec le signe A."""
    return purge_active(df).groupby(df.index.normalize()).sum() / MESURES_PAR_HEURE


def signe_baisse(cycles: pd.DataFrame) -> pd.Series:
    """Signe B, en heures par jour : au repos, la pression baisse au moins 1,5 fois plus vite que d'habitude."""
    baisse = cycles.set_index("fin").baisse_mediane_bar_min
    rapide = (baisse / baisse.rolling("28D").median()).resample("h").median().dropna() >= BAISSE_RAPIDE
    return rapide.groupby(rapide.index.normalize()).sum()


def ranger(fausses: pd.DataFrame, verdicts: pd.DataFrame) -> pd.Series:
    """Verdict de chaque fausse alerte. Chaque verdict couvre une période, bornes comprises."""
    trouves = []
    for alerte in fausses.alerte:
        v = verdicts[(verdicts.de <= alerte) & (verdicts.a >= alerte)]
        assert len(v) == 1, f"{alerte} a {len(v)} verdict(s)"
        trouves.append(v.verdict.iloc[0])
    return pd.Series(trouves, index=fausses.index)


def main() -> None:
    df = charger(["DV_eletric", "Motor_current", "DV_pressure"])
    cycles = pd.read_parquet(RACINE / "data" / "processed" / "cycles.parquet")
    jours = pd.DataFrame({"purge_h": signe_purge(df).round(2), "baisse_rapide_h": signe_baisse(cycles)}).fillna(0)
    jours.astype({"baisse_rapide_h": int}).to_csv(RESULTATS / "08_signes_par_jour.csv", index_label="jour")

    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    fausses = alertes[alertes.classement == FAUSSE]
    verdicts = pd.read_csv(RESULTATS / "08_verdicts.csv", parse_dates=["de", "a"])
    comptes = pd.crosstab(fausses.methode, ranger(fausses, verdicts)).reindex(list(NOMS))[list(VERDICTS)]
    comptes.to_csv(RESULTATS / "08_verdicts_par_methode.csv")
    print(comptes)

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig, axes = plt.subplots(2, 1, figsize=(13, 6.6), sharex=True, facecolor="white", gridspec_kw={"hspace": 0.34})
    fig.subplots_adjust(left=0.05, right=0.985, top=0.835, bottom=0.055)
    fig.text(0.05, 0.95, "Deux signes de fuite, au-delà des pannes déclarées", fontsize=14, fontweight="bold", color=ENCRE)
    titres = ("A. Heures par jour où la purge est active pendant un remplissage",
              "B. Heures par jour où la pression baisse au moins 1,5 fois plus vite que d'habitude")
    jours_alerte = fausses.alerte.dt.normalize().unique()
    for ax, colonne, titre in zip(axes, jours, titres):
        ax.bar(jours.index + pd.Timedelta(hours=12), jours[colonne], width=0.85, color=BLEU)
        ax.plot(jours_alerte + pd.Timedelta(hours=12), [-1.4] * len(jours_alerte), "^", ms=6, color=ORANGE, mew=0, clip_on=False)
        for p in pannes(charger_regles()):
            ax.axvspan(p.debut.normalize(), p.fin.normalize() + pd.Timedelta(days=1), color=FOND_PANNE, lw=0, zorder=0)
            ax.annotate(str(p.numero), (p.debut + (p.fin - p.debut) / 2, 24), xytext=(0, 1), textcoords="offset points",
                        ha="center", va="bottom", fontsize=9.5, color=GRIS)
        ax.set(ylim=(-2.2, 24), yticks=[0, 6, 12, 18, 24], xlim=(pd.Timestamp("2020-01-31"), pd.Timestamp("2020-09-02")))
        ax.set_title(titre, loc="left", fontsize=11.5, fontweight="bold", color=ENCRE, pad=16)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(lambda x, _: MOIS.get(mdates.num2date(x).month, ""))
        nettoyer(ax)
        ax.tick_params(axis="x", labelbottom=True)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, fc=FOND_PANNE, label="panne déclarée, avec son numéro"),
                        plt.Line2D([], [], ls="", marker="^", ms=6, color=ORANGE, label="jour avec au moins une fausse alerte (période de test)")],
               loc="upper left", bbox_to_anchor=(0.043, 0.945), ncols=2, frameon=False, fontsize=10, labelcolor=ENCRE)
    fig.savefig(SORTIE, dpi=120)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
