"""Applique les règles du cahier des charges : compter et juger les alertes.

Une méthode donne la liste des instants où elle sonne. Ce module en fait des
alertes, puis dit pour chaque panne si l'alerte était utile.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml

from donnees import PANNES, RACINE

FICHIER = RACINE / "config" / "regles.yaml"
REGLAGES = RACINE / "config" / "methodes.yaml"

PREDITE, UTILE, TARDIVE, MANQUEE = "prédite", "détectée à temps", "détectée trop tard", "manquée"
SUITE, NEUTRE, FAUSSE = "suite de la panne", "neutre", "fausse alerte"
SIMPLES = ("règle simple", "carte EWMA")


def charger_regles() -> dict:
    return yaml.safe_load(FICHIER.read_text(encoding="utf-8"))


def charger_reglages() -> dict:
    """Réglages des quatre méthodes."""
    return yaml.safe_load(REGLAGES.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Panne:
    """Les dates qui servent à juger une panne."""
    numero: int
    ouverture: pd.Timestamp  # à partir d'ici, une alerte compte comme une prédiction
    debut: pd.Timestamp
    limite: pd.Timestamp  # après, l'alerte arrive trop tard pour servir
    fin: pd.Timestamp
    fin_neutre: pd.Timestamp  # jusqu'ici, une alerte n'est ni bonne ni fausse


def pannes(regles: dict, variante: bool = False) -> list[Panne]:
    """Dates de chaque panne. `variante` utilise aussi la maintenance incertaine du 30 avril."""
    maintenances = dict(regles["maintenances"])
    if variante:
        maintenances |= regles["maintenance_variante"]
    heures = {cle: pd.Timedelta(hours=valeur) for cle, valeur in regles["delai"].items()}
    liste = []
    for numero, (debut, fin) in enumerate(PANNES, 1):
        debut, fin = pd.Timestamp(debut), pd.Timestamp(fin)
        maintenance = maintenances.get(numero)
        liste.append(Panne(
            numero=numero,
            ouverture=debut - heures["prediction_max_h"],
            debut=debut,
            limite=fin - heures["utile_avant_fin_h"],
            fin=fin,
            fin_neutre=pd.Timestamp(maintenance) if maintenance else fin + heures["neutre_apres_fin_h"],
        ))
    return liste


def compter_alertes(instants: pd.DatetimeIndex, regles: dict) -> pd.DatetimeIndex:
    """Transforme les instants où la méthode sonne en alertes, espacées d'au moins 24 h.

    Une méthode qui sonne sans arrêt compte donc une alerte par jour, pas une seule.
    """
    intervalle = pd.Timedelta(hours=regles["alerte"]["intervalle_min_h"])
    alertes, i = [], 0
    instants = pd.DatetimeIndex(instants).sort_values()
    while i < len(instants):
        alertes.append(instants[i])
        i = instants.searchsorted(instants[i] + intervalle, side="left")
    return pd.DatetimeIndex(alertes)


def juger_panne(alertes: pd.DatetimeIndex, panne: Panne) -> dict:
    """Première alerte liée à la panne, son jugement et son délai par rapport au début.

    Un délai négatif veut dire que l'alerte est arrivée avant le début déclaré.
    """
    liees = alertes[(alertes >= panne.ouverture) & (alertes <= panne.fin)]
    if liees.empty:
        return {"panne": panne.numero, "jugement": MANQUEE, "alerte": pd.NaT, "delai_h": np.nan}
    premiere = liees[0]
    if premiere < panne.debut:
        jugement = PREDITE
    elif premiere <= panne.limite:
        jugement = UTILE
    else:
        jugement = TARDIVE
    delai = (premiere - panne.debut) / pd.Timedelta(hours=1)
    return {"panne": panne.numero, "jugement": jugement, "alerte": premiere, "delai_h": delai}


def hors_pannes(dates: pd.DatetimeIndex, liste: list[Panne]) -> np.ndarray:
    """Vrai pour les dates où une alerte serait une fausse alerte."""
    libre = np.ones(len(dates), dtype=bool)
    for p in liste:
        libre &= ~((dates >= p.ouverture) & (dates <= p.fin_neutre))
    return libre


def cout_total(jugements: list[str], fausses: int, regles: dict, panne_manquee: float | None = None) -> float:
    """Coût en « déplacements inutiles ». Une alerte trop tardive coûte autant qu'une panne manquée."""
    c = regles["couts"]
    prix = c["panne_manquee"] if panne_manquee is None else panne_manquee
    perdues = sum(j in (TARDIVE, MANQUEE) for j in jugements)
    return perdues * prix + fausses * c["deplacement_inutile"]


def classer_alertes(alertes: pd.DatetimeIndex, liste: list[Panne]) -> pd.DataFrame:
    """Une ligne par alerte. La première liée à une panne porte le jugement de la panne."""
    lignes, vues = [], set()
    for alerte in alertes:
        p = next((p for p in liste if p.ouverture <= alerte <= p.fin_neutre), None)
        if p is None:
            classement = FAUSSE
        elif alerte > p.fin:
            classement = NEUTRE
        elif p.numero in vues:
            classement = SUITE
        else:
            classement = juger_panne(alertes, p)["jugement"]
            vues.add(p.numero)
        lignes.append({"alerte": alerte, "classement": classement, "panne": p.numero if p else None})
    return pd.DataFrame(lignes, columns=["alerte", "classement", "panne"]).astype({"panne": "Int64"})


def recommander(bilans: dict[str, dict], regles: dict) -> str | None:
    """Méthode recommandée par le cahier des charges, ou None si aucune ne convient.

    Chaque bilan contient `utiles` (numéro de panne : délai en heures), `cout` et
    `permise` (limite de fausses alertes respectée, et mieux que ne rien installer).
    """
    def rang(m: str) -> tuple:
        return -len(bilans[m]["utiles"]), bilans[m]["cout"]

    simples = [m for m in bilans if m in SIMPLES]
    simple = min([m for m in simples if bilans[m]["permise"]] or simples, key=rang)
    a_battre = bilans[simple]["utiles"]

    def fait_mieux(m: str) -> bool:
        utiles = bilans[m]["utiles"]
        plus_tot = sum(a_battre[p] - delai >= regles["decision"]["gain_min_h"] for p, delai in utiles.items() if p in a_battre)
        return len(utiles) > len(a_battre) or (
            len(utiles) == len(a_battre) and plus_tot >= regles["decision"]["gain_sur_pannes_min"])

    ia = [m for m in bilans if m not in SIMPLES and bilans[m]["permise"] and fait_mieux(m)]
    if ia:
        return min(ia, key=rang)
    return simple if bilans[simple]["permise"] else None
