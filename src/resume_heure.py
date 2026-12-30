"""Résume chaque heure en 15 nombres, pour les modèles d'IA.

Pour chacun des 7 capteurs analogiques : la moyenne et l'écart-type. Le quinzième
nombre est la part du temps en charge.

Les mesures sont cumulées à part pendant le remplissage et pendant le repos. On peut
ainsi recalculer la même heure avec un compresseur qui remplit plus longtemps : c'est
la fuite simulée, qui aide à comparer les modèles sans regarder les vraies pannes.
"""
import numpy as np

from carte_ewma import HEURE_S
from donnees import ANALOGIQUES

N = len(ANALOGIQUES)
NOMS = [*(f"{c}, moyenne" for c in ANALOGIQUES), *(f"{c}, variation" for c in ANALOGIQUES), "part du temps en charge"]


class ResumeParHeure:
    """Cumule les mesures de l'heure en cours, une à la fois."""

    def __init__(self, minimum: int):
        self.minimum, self.heure = minimum, None
        self.vider()

    def vider(self) -> None:
        # Une liste par phase (repos, charge) : nombre de mesures, sommes, sommes des carrés.
        self.n, self.sommes, self.carres = [0, 0], [[0.0] * N, [0.0] * N], [[0.0] * N, [0.0] * N]

    def ajouter(self, t: float, analogiques: list, en_charge: bool, fiable: bool) -> tuple[int, np.ndarray] | None:
        """Renvoie (heure, résumé) quand cette mesure ouvre une nouvelle heure et que la
        précédente avait assez de mesures fiables."""
        finie, heure = None, int(t // HEURE_S)
        if heure != self.heure:
            if sum(self.n) >= self.minimum:
                finie = self.heure, np.array([[self.n[p], *self.sommes[p], *self.carres[p]] for p in (0, 1)])
            self.heure = heure
            self.vider()
        if fiable:
            self.n[en_charge] += 1
            sommes, carres = self.sommes[en_charge], self.carres[en_charge]
            for k, v in enumerate(analogiques):
                sommes[k] += v
                carres[k] += v * v
        return finie


def caracteristiques(resumes: np.ndarray, part: float | None = None) -> np.ndarray:
    """Les 15 nombres de chaque heure. `part` impose une autre part du temps en charge."""
    n = resumes[..., 0]
    p = n[..., 1] / n.sum(axis=-1) if part is None else np.full(n.shape[:-1], part)
    poids = np.stack([1 - p, p], axis=-1)[..., None]
    par_phase = resumes[..., 1:] / np.maximum(n, 1)[..., None]  # moyennes et carrés moyens de chaque phase
    melange = (poids * par_phase).sum(axis=-2)
    moyennes, carres = melange[..., :N], melange[..., N:]
    variations = np.sqrt(np.maximum(carres - moyennes**2, 0))
    return np.concatenate([moyennes, variations, p[..., None]], axis=-1)
