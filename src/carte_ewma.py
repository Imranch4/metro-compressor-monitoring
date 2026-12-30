"""Deuxième méthode : la carte de contrôle EWMA.

Chaque heure, elle calcule la part du temps passée à remplir les réservoirs. EWMA
veut dire « moyenne mobile à poids exponentiels » : la dernière heure pèse le plus,
les anciennes s'effacent peu à peu. La carte sonne quand cette moyenne s'éloigne
trop de la référence, vers le haut.

Cette mesure existe même si le compresseur ne s'arrête plus : elle vaut alors 100 %.
"""
from math import sqrt
from statistics import median

HEURE_S = 3600
HEURES_REFERENCE_MIN = 48  # pas de score avant deux jours de mesures
ECART_MIN = 0.005  # évite de diviser par presque zéro


def reference(parts: list[float]) -> tuple[float, float]:
    """Milieu et écart habituel. La médiane résiste à quelques journées anormales."""
    milieu = median(parts)
    # 1,4826 transforme l'écart médian en écart-type, pour des valeurs en forme de cloche.
    return milieu, max(1.4826 * median(abs(p - milieu) for p in parts), ECART_MIN)


def lisser(avant: float, valeur: float, lissage: float, heures: int = 1) -> float:
    """Moyenne EWMA. L'ancien s'efface selon le temps écoulé, même s'il manque des heures."""
    garde = (1 - lissage) ** heures
    return (1 - garde) * valeur + garde * avant


class PartParHeure:
    """Calcule la part du temps en charge, heure par heure, une mesure à la fois."""

    def __init__(self, minimum: int):
        self.minimum = minimum
        self.heure, self.n, self.n_charge = None, 0, 0

    def ajouter(self, t: float, en_charge: bool, fiable: bool) -> tuple[int, float] | None:
        """Renvoie (heure, part) quand cette mesure ouvre une nouvelle heure et que la
        précédente avait assez de mesures fiables."""
        finie, heure = None, int(t // HEURE_S)
        if heure != self.heure:
            if self.n >= self.minimum:
                finie = self.heure, self.n_charge / self.n
            self.heure, self.n, self.n_charge = heure, 0, 0
        if fiable:
            self.n += 1
            self.n_charge += en_charge
        return finie


class CarteEWMA:
    """Mémoire de la carte. `fixe` donne une référence figée, sinon elle suit les derniers jours."""

    def __init__(self, reglages: dict, fixe: tuple[float, float] | None = None):
        self.lissage, self.jours, self.fixe = reglages["lissage"], reglages["jours_reference"], fixe
        self.parts = PartParHeure(reglages["mesures_min_par_heure"])
        self.moyenne, self.score, self.milieu, self.ecart = None, None, None, None
        self.jugee = None  # dernière heure finie qui avait assez de mesures
        self.historique = []  # [numéro de l'heure, part du temps en charge]

    def ajouter(self, t: float, en_charge: bool, fiable: bool) -> float | None:
        """Ajoute une mesure et renvoie le score de l'heure précédente.

        Une heure est jugée quand elle est finie, à la première mesure suivante. Sans
        heure précédente complète, il n'y a pas de score : après une interruption, la
        carte ne juge donc jamais avec les mesures de la veille.
        """
        finie = self.parts.ajouter(t, en_charge, fiable)
        if finie:
            self.ajouter_heure(*finie)
        return self.score_valable(self.parts.heure)

    def score_valable(self, heure_en_cours: int) -> float | None:
        return self.score if self.jugee == heure_en_cours - 1 else None

    def ajouter_heure(self, heure: int, part: float) -> float | None:
        """Compare l'heure finie à la référence, qui ne contient que des heures passées."""
        if self.jours:
            self.historique = [h for h in self.historique if h[0] >= heure - 24 * self.jours]
        if self.fixe:
            self.milieu, self.ecart = self.fixe
        elif len(self.historique) >= HEURES_REFERENCE_MIN:
            self.milieu, self.ecart = reference([p for _, p in self.historique])
        if self.milieu is not None:
            avant = self.milieu if self.moyenne is None else self.moyenne
            self.moyenne = lisser(avant, part, self.lissage, 1 if self.jugee is None else heure - self.jugee)
            self.score = (self.moyenne - self.milieu) / self.ecart_moyenne()
        self.jugee = heure
        if not self.fixe:
            self.historique.append([heure, part])
        return self.score

    def ecart_moyenne(self) -> float:
        """Écart habituel de la moyenne lissée, plus petit que celui d'une seule heure."""
        return self.ecart * sqrt(self.lissage / (2 - self.lissage))
