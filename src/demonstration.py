"""Rejoue le début de la panne 3 dans tout le système, pour la regarder dans Grafana.

Usage (services démarrés) :
    python src/demonstration.py                 prépare, attend la touche Entrée, puis rejoue en une minute environ
    python src/demonstration.py --sans-attendre

Les 28 jours d'avant sont envoyés d'abord : les méthodes en ont besoin pour connaître l'habitude.
"""
import json
import sys
import time
import urllib.request
import webbrowser
from datetime import datetime
from urllib.parse import quote

import pandas as pd

from detection import JOURS_DE_MEMOIRE
from donnees import charger
from rejeu import rejouer
from services import GRAFANA, SERVICE

DEBUT, FIN = pd.Timestamp("2020-06-05 09:15"), pd.Timestamp("2020-06-05 13:00")  # la panne est déclarée à 10 h
VITESSE = 200


def attendre_le_service() -> None:
    """Attend que le service ait traité tous les messages envoyés."""
    vides = 0
    while vides < 2:  # deux réponses de suite, car le compte est mis à jour après chaque paquet
        time.sleep(1)
        with urllib.request.urlopen(f"{SERVICE}/sante", timeout=10) as r:
            vides = vides + 1 if json.load(r)["messages_en_attente"] == 0 else 0


def adresse(train: str) -> str:
    return f"{GRAFANA}/d/alerte-compresseur?var-train={quote(train)}&kiosk"


def preparer() -> str:
    """Envoie les 28 jours d'avant la panne. Renvoie le nom du train, neuf à chaque fois."""
    train = f"demo {datetime.now():%d-%m %Hh%M}"  # une mesure déjà reçue serait ignorée
    avant = charger().loc[DEBUT - pd.Timedelta(days=JOURS_DE_MEMOIRE + 1):DEBUT - pd.Timedelta(seconds=1)]
    print(f"Préparation : envoi de {len(avant)} mesures, du {avant.index[0]:%d/%m/%Y} au {avant.index[-1]:%d/%m/%Y}...", flush=True)
    rejouer(avant, train, vitesse=0)
    attendre_le_service()
    return train


def rejouer_la_panne(train: str) -> int:
    return rejouer(charger().loc[DEBUT:FIN], train, vitesse=VITESSE)


def main() -> None:
    train = preparer()
    print(f"Prêt. Page à regarder : {adresse(train)}", flush=True)
    if "--sans-attendre" not in sys.argv:
        webbrowser.open(adresse(train))
        input("Quand la page est affichée dans le navigateur, appuyer sur Entrée pour lancer le rejeu. ")
    print(f"Terminé : {rejouer_la_panne(train)} mesures rejouées.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
