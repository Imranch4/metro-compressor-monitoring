"""Prépare une fiche par moment où au moins une méthode a donné une fausse alerte.

Usage : python src/fiches_fausses_alertes.py (après python src/evaluer.py)
Écrit figures/08_fiches/*.png et docs/resultats/08_moments.csv.

Les fiches montrent les mesures, sans conclure. Les verdicts sont dans docs/resultats/08_verdicts.csv.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import matplotlib

matplotlib.use("Agg")  # dessine dans un fichier, sans ouvrir de fenêtre
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from donnees import RACINE, charger
from figure_cycles import BLEU, ENCRE, FOND_BLEU, GRIS, ORANGE, nettoyer, virgule
from figure_evaluation import NOMS, jour_mois
from regles import FAUSSE, charger_regles, pannes
from signes_de_fuite import purge_active

RESULTATS = RACINE / "docs" / "resultats"
DOSSIER = RACINE / "figures" / "08_fiches"
MEME_MOMENT = pd.Timedelta(hours=25)  # une méthode qui sonne sans arrêt redonne une alerte toutes les 24 h
AUTOUR, ZOOM_AVANT, ZOOM_APRES = pd.Timedelta(days=3), pd.Timedelta(hours=6), pd.Timedelta(hours=3)
COULEUR_PANNE = "#e4e4e4"


def regrouper(fausses: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par moment : des alertes, toutes méthodes confondues, qui se suivent à moins de 25 h."""
    f = fausses.sort_values("alerte")
    groupe = (f.alerte.diff() > MEME_MOMENT).cumsum() + 1
    moments = f.groupby(groupe).agg(debut=("alerte", "min"), fin=("alerte", "max"), alertes=("alerte", "size"))
    comptes = f.groupby([groupe, "methode"]).size().unstack(fill_value=0).reindex(columns=list(NOMS), fill_value=0)
    return moments.join(comptes).rename_axis("fiche").reset_index()


def dessiner(titre: str, sous_titre: str, debut: pd.Timestamp, fin: pd.Timestamp, instants: list, sortie: str) -> str:
    """Trois vues : temps passé à remplir, vitesse de baisse de la pression, puis pression autour de la première alerte."""
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    parts = pd.concat([pd.read_csv(RESULTATS / f, parse_dates=["heure"], index_col="heure").part_en_charge_pct
                       for f in ("06_heures.csv", "08_heures.csv")])
    parts = parts[~parts.index.duplicated()].asfreq("h")
    cycles = pd.read_parquet(RACINE / "data" / "processed" / "cycles.parquet")
    a, b = debut - AUTOUR, fin + AUTOUR
    avant = (debut - pd.Timedelta(days=28), debut)

    fig, axes = plt.subplots(3, 1, figsize=(11, 8), facecolor="white", gridspec_kw={"hspace": 0.5, "height_ratios": [1, 1, 1.15]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.86, bottom=0.05)
    fig.text(0.06, 0.955, titre, fontsize=14, fontweight="bold", color=ENCRE)
    fig.text(0.06, 0.92, sous_titre, fontsize=10.5, color=GRIS)

    milieux = parts.index + pd.Timedelta(minutes=30)
    axes[0].plot(milieux, parts, color=BLEU, lw=1.4, marker="o", ms=3, mew=0)
    axes[0].set(ylim=(0, 104), yticks=[0, 25, 50, 75, 100])
    axes[0].yaxis.set_major_formatter(lambda y, _: f"{y:g} %")
    axes[0].set_title("1. Part du temps passée à remplir, heure par heure", loc="left", fontsize=11, fontweight="bold", color=ENCRE)
    c = cycles[(cycles.debut >= a) & (cycles.fin <= b)]
    axes[1].plot(c.fin_charge, c.baisse_mediane_bar_min, "o", ms=3.4, color=BLEU, alpha=0.7, mew=0)
    axes[1].set(ylim=(0, 0.4), yticks=[0, 0.1, 0.2, 0.3, 0.4])
    axes[1].yaxis.set_major_formatter(virgule)
    trop_haut = int((c.baisse_mediane_bar_min > 0.4).sum())
    axes[1].set_title("2. Vitesse à laquelle la pression baisse pendant chaque repos (bar/min)"
                      + (f" : {trop_haut} point{'s' if trop_haut > 1 else ''} au-dessus du cadre" if trop_haut else ""),
                      loc="left", fontsize=11, fontweight="bold", color=ENCRE)
    habitudes = (parts[(parts.index >= avant[0]) & (parts.index < avant[1])].median(),
                 cycles[(cycles.debut >= avant[0]) & (cycles.fin < avant[1])].baisse_mediane_bar_min.median())
    for ax, habitude in zip(axes, habitudes):
        ax.axhline(habitude, color=ENCRE, lw=1.2, ls=(0, (2, 2)))
        ax.set_xlim(a, b)
        ax.xaxis.set_major_locator(mdates.DayLocator())
        ax.xaxis.set_major_formatter(lambda x, _: jour_mois(mdates.num2date(x)))
        for p in pannes(charger_regles()):
            ax.axvspan(p.debut, p.fin, color=COULEUR_PANNE, lw=0, zorder=0)

    ax, z = axes[2], (debut - ZOOM_AVANT, debut + ZOOM_APRES)
    df = charger(["Reservoirs", "DV_eletric", "Motor_current", "DV_pressure"]).loc[z[0]:z[1]]
    df = df.resample("10s").first()  # un trou devient une coupure du trait
    ax.fill_between(df.index, 6, 11, where=df.DV_eletric == 1, color=FOND_BLEU, lw=0, step="post")
    ax.fill_between(df.index, 6, 6.35, where=purge_active(df), color=ENCRE, lw=0, step="post")
    ax.plot(df.index, df.Reservoirs, color=BLEU, lw=1.4)
    ax.set(ylim=(6, 11), xlim=z)
    ax.xaxis.set_major_locator(mdates.HourLocator())
    ax.xaxis.set_major_formatter(lambda x, _: f"{mdates.num2date(x):%H h}")
    ax.set_title(f"3. Pression des réservoirs{' autour de la première alerte' if instants else ''}, le {jour_mois(debut)} (bar)",
                 loc="left", fontsize=11, fontweight="bold", color=ENCRE)
    for ax in axes:
        nettoyer(ax)
        for t in instants:
            ax.axvline(t, color=ORANGE, lw=1.6)
    fig.legend(handles=[plt.Line2D([], [], color=ORANGE, lw=1.6, label="alerte"),
                        plt.Line2D([], [], color=ENCRE, lw=1.2, ls=(0, (2, 2)), label="d'habitude (28 jours avant)"),
                        plt.Rectangle((0, 0), 1, 1, fc=FOND_BLEU, label="le compresseur remplit"),
                        plt.Rectangle((0, 0), 1, 1, fc=COULEUR_PANNE, label="panne déclarée"),
                        plt.Rectangle((0, 0), 1, 1, fc=ENCRE, label="purge active (vue 3)")],
               loc="upper right", bbox_to_anchor=(0.985, 0.995), ncols=2, frameon=False, fontsize=9.5, labelcolor=ENCRE)
    fig.savefig(DOSSIER / sortie, dpi=85)
    plt.close(fig)
    return sortie


def main() -> None:
    DOSSIER.mkdir(exist_ok=True)
    alertes = pd.read_csv(RESULTATS / "08_alertes.csv", parse_dates=["alerte"])
    fausses = alertes[alertes.classement == FAUSSE]
    moments, liste = regrouper(fausses), pannes(charger_regles())
    moments.to_csv(RESULTATS / "08_moments.csv", index=False)
    taches = []
    for m in moments.itertuples():
        dedans = fausses[(fausses.alerte >= m.debut) & (fausses.alerte <= m.fin)]
        noms = ", ".join(NOMS[x] for x in NOMS if x in set(dedans.methode))
        taches.append((f"Fiche {m.fiche} : {jour_mois(m.debut)}" + (f" au {jour_mois(m.fin)}" if m.fin.date() != m.debut.date() else ""),
                       f"Ont sonné : {noms}", m.debut, m.fin, dedans.alerte.tolist(), f"{m.fiche:02d}.png"))
    # Deux repères pour comparer : une vraie panne et des jours calmes.
    utile = alertes[(alertes.panne == 3) & (alertes.methode == "règle simple")].alerte.min()
    taches.append(("Repère : une vraie panne", "Panne 3, une fuite d'air déclarée", utile, liste[2].fin, [utile], "repere_panne.png"))
    calme = pd.Timestamp("2020-03-20 12:00")
    taches.append(("Repère : des jours calmes", "Aucune méthode n'a sonné", calme, calme, [], "repere_calme.png"))
    with ProcessPoolExecutor(4) as groupe:
        for f in [groupe.submit(dessiner, *t) for t in taches]:
            f.result()
    print(moments.to_string(index=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
