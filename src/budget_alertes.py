"""Traduit la limite de fausses alertes en nombres concrets, avant toute méthode.

Usage : python src/budget_alertes.py
Écrit docs/resultats/03_budget_alertes.json. Aucune valeur de capteur n'est
étudiée ici : seulement les dates et la qualité des mesures.
"""
import json
import math
import sys

import pandas as pd

from donnees import ANALOGIQUES, PERIODES, RACINE, charger
from qualite import heures, lignes_surveillees
from regles import charger_regles, hors_pannes, pannes

SORTIE = RACINE / "docs" / "resultats" / "03_budget_alertes.json"
SEMAINE_H = 168


def main() -> None:
    regles = charger_regles()
    limite = regles["fausses_alertes"]["max_par_semaine"]
    liste = pannes(regles)
    df = charger(ANALOGIQUES)
    ok = lignes_surveillees(df, regles)
    suspect = df.index.normalize().isin(pd.to_datetime(regles["jours_suspects"]))
    libre = hors_pannes(df.index, liste)

    periodes = {}
    for nom, (debut, fin) in PERIODES.items():
        dedans = (df.index >= debut) & (df.index < fin)
        semaines = heures(df, ok & dedans & libre & ~suspect) / SEMAINE_H
        periodes[nom] = {
            "semaines_surveillees": round(semaines, 2),
            "fausses_alertes_max": math.floor(limite * semaines),
        }

    # Chance qu'une méthode qui sonne au hasard, à la limite permise, tombe au bon
    # moment (loi de Poisson : des événements indépendants, à un rythme constant).
    hasard = {}
    for p in liste:
        fenetre_h = (p.limite - p.ouverture) / pd.Timedelta(hours=1)
        hasard[f"panne_{p.numero}"] = round(1 - math.exp(-limite * fenetre_h / SEMAINE_H), 3)

    reglage = heures(df, ok & libre & ~suspect & (df.index >= PERIODES["réglage"][0])
                     & (df.index < PERIODES["réglage"][1])) / SEMAINE_H
    resultat = {
        "max_par_semaine": limite,
        "periodes": periodes,
        "chance_par_hasard": hasard,
        "pannes_trouvees_par_hasard": round(sum(hasard.values()), 2),
        # Zéro alerte observée reste compatible, à 95 %, avec un rythme de 3 / durée.
        "rythme_max_si_zero_alerte_au_reglage": round(3 / reglage, 2),
    }
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
