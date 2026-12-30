"""Suit les cycles du compresseur, mesure par mesure.

Un cycle commence quand le compresseur se met à remplir les réservoirs, et finit
au remplissage suivant : une phase de charge, puis une phase de repos.

`SuiviCycles` reçoit une mesure à la fois, comme en temps réel. L'étude sur tout
le fichier utilise la même classe : les résultats sont donc les mêmes.
"""
from dataclasses import asdict, dataclass, field
from statistics import median

import numpy as np
import pandas as pd

from donnees import ANALOGIQUES
from qualite import FIGE_MIN_LIGNES, TROU_MIN_S

# Un repos plus court est une simple coupure pendant le remplissage. Avant le test,
# ces coupures durent 10 à 40 s, et presque tous les vrais repos plus de 10 minutes.
REPOS_MIN_S = 60
COURANT_MARCHE_A = 1.0  # le moteur consomme 0,04 A à l'arrêt et 3,8 A à vide


@dataclass
class SuiviCycles:
    """Mémoire du suivi. Tout tient dans des nombres et des listes, enregistrables en JSON."""
    dernier: float | None = None  # date de la mesure précédente, en secondes
    pression: float | None = None  # pression précédente
    phase: str | None = None  # "charge", "repos", ou None si on ne sait pas encore
    debut_charge: float | None = None  # None si le début a eu lieu pendant un trou
    fin_charge: float | None = None
    depuis: float | None = None  # début de la charge en cours, ou de ce qu'on en a vu
    p_debut: float | None = None
    p_haut: float | None = None
    coupures: int = 0
    a_vide_s: float = 0.0
    baisses: list = field(default_factory=list)  # vitesse de baisse entre deux mesures, en bar/min
    valeurs: list = field(default_factory=list)  # capteurs analogiques de la mesure précédente
    repetitions: int = 1

    def oublier(self) -> None:
        """Après un trou ou des valeurs figées, le cycle en cours n'est plus fiable."""
        self.phase = self.debut_charge = self.fin_charge = self.depuis = None
        self.coupures, self.a_vide_s, self.baisses = 0, 0.0, []

    def ajouter(self, t: float, analogiques: list, en_charge: bool) -> dict | None:
        """Ajoute une mesure. Renvoie un cycle si cette mesure en termine un.

        `t` est en secondes, `analogiques` suit l'ordre de la liste ANALOGIQUES.
        Une mesure déjà reçue, ou plus ancienne que la précédente, est ignorée.
        """
        if self.dernier is not None and t <= self.dernier:
            return None
        pression, courant = analogiques[I_PRESSION], analogiques[I_COURANT]
        self.repetitions = self.repetitions + 1 if analogiques == self.valeurs else 1
        self.valeurs = analogiques
        ecart = 0.0 if self.dernier is None else t - self.dernier
        self.dernier, p_avant, self.pression = t, self.pression, pression
        if ecart > TROU_MIN_S:
            self.oublier()
        if self.repetitions >= FIGE_MIN_LIGNES:
            self.oublier()
            return None

        cycle = None
        if self.phase is None:
            self.phase = "charge" if en_charge else "repos"
            if en_charge:
                self.depuis = t
            else:
                self.fin_charge = t
        elif self.phase == "charge" and not en_charge:
            self.phase, self.fin_charge, self.p_haut = "repos", t, pression
            self.baisses, self.a_vide_s = [], 0.0
        elif self.phase == "repos":
            if en_charge and t - self.fin_charge < REPOS_MIN_S:
                self.phase = "charge"  # simple coupure : le remplissage continue
                self.coupures += 1
                self.depuis = t if self.depuis is None else self.depuis
            elif en_charge:
                if self.debut_charge is not None:
                    cycle = self._terminer(t, p_avant)
                self.phase, self.debut_charge, self.depuis = "charge", t, t
                self.p_debut, self.coupures = pression, 0
            else:
                self.baisses.append((p_avant - pression) / ecart * 60)
                self.a_vide_s += ecart if courant > COURANT_MARCHE_A else 0.0
        return cycle

    def _terminer(self, fin: float, p_fin: float) -> dict:
        charge_s, repos_s = self.fin_charge - self.debut_charge, fin - self.fin_charge
        return {
            "debut": self.debut_charge, "fin_charge": self.fin_charge, "fin": fin,
            "charge_s": charge_s, "repos_s": repos_s,
            "part_charge_pct": 100 * charge_s / (charge_s + repos_s),
            "p_debut": self.p_debut, "p_haut": self.p_haut, "p_fin": p_fin,
            # Vitesse moyenne : tout l'air consommé, à-coups compris.
            "baisse_bar_min": (self.p_haut - p_fin) / repos_s * 60,
            # Vitesse médiane : la baisse de fond, sans les à-coups (freins, suspension).
            "baisse_mediane_bar_min": median(self.baisses),
            "a_vide_s": self.a_vide_s, "coupures": self.coupures,
        }

    def charge_en_cours_s(self) -> float:
        """Durée du remplissage en cours, 0 pendant un repos.

        Indispensable : si le compresseur ne s'arrête plus, aucun cycle ne se termine.
        """
        if self.phase != "charge" or self.depuis is None:
            return 0.0
        return self.dernier - self.depuis

    def etat(self) -> dict:
        """Mémoire à enregistrer avec le marque-page."""
        return asdict(self)


I_PRESSION, I_COURANT = ANALOGIQUES.index("Reservoirs"), ANALOGIQUES.index("Motor_current")


def secondes(dates: pd.DatetimeIndex) -> np.ndarray:
    """Dates en secondes depuis 1970."""
    return ((dates - pd.Timestamp(0)) / pd.Timedelta(seconds=1)).to_numpy()


def calculer_cycles(df: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Cycles complets de tout un tableau, et durée du remplissage en cours à chaque mesure."""
    suivi, cycles, en_cours = SuiviCycles(), [], np.empty(len(df))
    lignes = zip(secondes(df.index).tolist(), df[ANALOGIQUES].to_numpy().tolist(), (df["DV_eletric"] == 1).tolist())
    for i, (t, analogiques, en_charge) in enumerate(lignes):
        cycle = suivi.ajouter(t, analogiques, en_charge)
        if cycle:
            cycles.append(cycle)
        en_cours[i] = suivi.charge_en_cours_s()
    tableau = pd.DataFrame(cycles)
    for colonne in ("debut", "fin_charge", "fin") if cycles else ():
        tableau[colonne] = pd.to_datetime(tableau[colonne], unit="s")
    return tableau, en_cours
