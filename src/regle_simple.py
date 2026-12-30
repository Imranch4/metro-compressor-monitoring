"""Première méthode : la règle simple.

Elle sonne dans deux cas : le compresseur n'arrive plus à s'arrêter, ou ses cinq
derniers repos sont tous trop courts.
"""
from dataclasses import dataclass

from cycles import SuiviCycles

CYCLES_GARDES = 5


@dataclass(slots=True)
class Mesures:
    """Ce que la règle sait à un instant donné, en minutes."""
    remplissage_en_cours: float  # depuis combien de temps le compresseur remplit, 0 pendant un repos
    repos: list[float]  # les 5 derniers repos terminés, du plus ancien au plus récent


def doit_sonner(m: Mesures, seuils: dict) -> bool:
    """Renvoie True s'il faut envoyer un technicien."""
    ne_s_arrete_plus = m.remplissage_en_cours > seuils["remplissage_en_cours_max_min"]
    # Si même le plus long des cinq repos est trop court, les cinq le sont : un seul
    # gros freinage ne suffit donc pas à faire sonner la règle.
    repos_trop_courts = max(m.repos) < seuils["repos_min_min"]
    return ne_s_arrete_plus or repos_trop_courts


def score(m: Mesures, seuils: dict) -> float:
    """À quelle distance du seuil se trouve le signe le plus fort : la règle sonne au-dessus de 1."""
    return max(m.remplissage_en_cours / seuils["remplissage_en_cours_max_min"], seuils["repos_min_min"] / max(m.repos))


class SuiviRegle:
    """Prépare les mesures de la règle, une ligne à la fois, comme en temps réel."""

    def __init__(self):
        self.suivi, self.repos = SuiviCycles(), []

    def ajouter(self, t: float, analogiques: list, en_charge: bool) -> Mesures | None:
        """Renvoie None tant que 5 cycles ne sont pas terminés."""
        cycle = self.suivi.ajouter(t, analogiques, en_charge)
        if cycle:
            self.repos = [*self.repos, cycle["repos_s"] / 60][-CYCLES_GARDES:]
        if len(self.repos) < CYCLES_GARDES:
            return None
        return Mesures(self.suivi.charge_en_cours_s() / 60, self.repos)
