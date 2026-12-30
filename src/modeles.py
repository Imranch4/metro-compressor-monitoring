"""Troisième et quatrième méthodes : l'Isolation Forest et l'autoencodeur.

Les deux reçoivent les mêmes 15 nombres par heure et donnent un score : plus il est
haut, plus l'heure est anormale. Le score est ensuite lissé comme la carte EWMA.
"""
from functools import cached_property

import numpy as np
import torch
from sklearn.ensemble import IsolationForest
from torch import nn

from carte_ewma import HEURES_REFERENCE_MIN, lisser
from resume_heure import NOMS, ResumeParHeure, caracteristiques

GRAINE = 0
torch.set_num_threads(1)  # réseau minuscule : se partager le travail coûterait plus qu'il ne rapporte


class Normaliseur:
    """Exprime chaque nombre en écarts habituels, par rapport à une référence.

    `jours` donne une référence qui suit les derniers jours, None une référence figée.
    `plancher` évite de diviser par presque zéro quand un capteur ne bouge pas.
    """

    def __init__(self, plancher: np.ndarray, jours: int | None = None, fixe: tuple | None = None):
        self.plancher, self.jours, self.fixe = plancher, jours, fixe
        self.historique = []  # [numéro de l'heure, les 15 nombres]

    def niveau(self, heure: int) -> tuple[np.ndarray, np.ndarray] | None:
        """Milieu et écart habituel, avec les heures passées seulement."""
        if not self.jours:
            return self.fixe
        self.historique = [h for h in self.historique if h[0] >= heure - 24 * self.jours]
        if len(self.historique) < HEURES_REFERENCE_MIN:
            return None
        return milieu_et_ecart(np.array([x for _, x in self.historique]), self.plancher)

    def retenir(self, heure: int, x: np.ndarray) -> None:
        if self.jours:
            self.historique.append([heure, x])


def milieu_et_ecart(x: np.ndarray, plancher: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    milieu = np.median(x, axis=0)
    return milieu, np.maximum(1.4826 * np.median(np.abs(x - milieu), axis=0), plancher)


def profondeur_moyenne(n: np.ndarray) -> np.ndarray:
    """Nombre moyen de coupes pour isoler une heure parmi n (Liu et al., 2008)."""
    n = np.asarray(n, dtype=float)
    grand = np.maximum(n, 3)
    return np.where(n <= 1, 0.0, np.where(n == 2, 1.0, 2 * (np.log(grand - 1) + np.euler_gamma) - 2 * (grand - 1) / grand))


class Foret:
    """Isolation Forest : des arbres coupent les données au hasard. Une heure anormale
    se retrouve seule après peu de coupes."""

    def __init__(self, heures_par_arbre: int, graine: int = GRAINE):
        self.modele = IsolationForest(n_estimators=300, max_samples=heures_par_arbre, random_state=graine)

    def entrainer(self, x: np.ndarray, jours: np.ndarray) -> dict:
        self.modele.fit(x)
        return {}

    def __getstate__(self) -> dict:
        return {"modele": self.modele}  # `_arbres` se recalcule, inutile de l'enregistrer

    @cached_property
    def _arbres(self) -> list[tuple]:
        """Chaque arbre, avec la profondeur à laquelle il isole une heure dans chacune de ses feuilles."""
        arbres = []
        for arbre in (e.tree_ for e in self.modele.estimators_):
            arbres.append((arbre, arbre.compute_node_depths() + profondeur_moyenne(arbre.n_node_samples) - 1.0))
        return arbres

    def score(self, x: np.ndarray) -> np.ndarray:
        """Même calcul que `-score_samples` de scikit-learn, sans ses vérifications répétées pour chaque
        arbre : une heure seule est jugée bien plus vite. Un test compare les deux."""
        x = np.asarray(x, dtype=np.float32)
        profondeur = sum(valeurs[arbre.apply(x)] for arbre, valeurs in self._arbres)
        return 2 ** (-profondeur / (len(self._arbres) * profondeur_moyenne(np.array([self.modele.max_samples_]))[0]))

    def erreurs(self, x: np.ndarray) -> np.ndarray:
        """La forêt ne dit pas quel nombre l'a alertée : on montre les plus éloignés de l'habitude."""
        return np.atleast_2d(x) ** 2


class AutoEncodeur:
    """Petit réseau qui apprend à recopier les heures normales en passant par très peu de
    nombres. Il recopie mal une heure qui ne ressemble pas à ce qu'il a appris."""

    def __init__(self, nombres_au_centre: int, graine: int = GRAINE):
        self.graine = graine
        torch.manual_seed(graine)
        e, c = len(NOMS), nombres_au_centre
        self.reseau = nn.Sequential(nn.Linear(e, 8), nn.Tanh(), nn.Linear(8, c), nn.Tanh(),
                                    nn.Linear(c, 8), nn.Tanh(), nn.Linear(8, e)).double()

    def entrainer(self, x: np.ndarray, jours: np.ndarray, passages: int = 600, patience: int = 50) -> dict:
        """S'arrête quand l'erreur ne baisse plus sur un jour sur cinq, jamais vu pendant l'apprentissage."""
        hasard = torch.Generator().manual_seed(self.graine)
        a_part = jours % 5 == 0
        appris, controle = torch.from_numpy(x[~a_part]), torch.from_numpy(x[a_part])
        # Erreur de Huber : une heure extrême ne domine pas l'apprentissage.
        erreur, pas = nn.SmoothL1Loss(), torch.optim.Adam(self.reseau.parameters(), lr=0.01, fused=True)
        meilleure, garde, depuis = np.inf, None, 0
        for passage in range(1, passages + 1):
            for lot in torch.randperm(len(appris), generator=hasard).split(128):
                pas.zero_grad()
                erreur(self.reseau(appris[lot]), appris[lot]).backward()
                pas.step()
            with torch.no_grad():
                e = float(erreur(self.reseau(controle), controle))
            depuis += 1
            if e < meilleure:
                meilleure, depuis = e, 0
                garde = {k: v.clone() for k, v in self.reseau.state_dict().items()}
            if depuis >= patience:
                break
        self.reseau.load_state_dict(garde)
        return {"erreur_controle": meilleure, "passages": passage}

    def erreurs(self, x: np.ndarray) -> np.ndarray:
        """Erreur au carré pour chacun des 15 nombres : les plus grandes désignent les capteurs responsables."""
        with torch.no_grad():
            t = torch.from_numpy(np.atleast_2d(x))
            return ((self.reseau(t) - t) ** 2).numpy()

    def score(self, x: np.ndarray) -> np.ndarray:
        # Le logarithme évite qu'une seule heure extrême pèse pendant des jours dans le lissage.
        return np.log10(self.erreurs(x).mean(axis=1) + 1e-12)


class SuiviModele:
    """Applique un modèle déjà entraîné, une mesure à la fois, comme en temps réel."""

    def __init__(self, modele, normaliseur: Normaliseur, lissage: float, minimum: int):
        self.modele, self.normaliseur, self.lissage = modele, normaliseur, lissage
        self.resume = ResumeParHeure(minimum)
        self.jugee, self.score = None, None
        self.responsables = []  # les nombres les plus anormaux de la dernière heure jugée

    def ajouter(self, t: float, analogiques: list, en_charge: bool, fiable: bool) -> float | None:
        """Score de l'heure précédente, ou None si elle n'est pas complète."""
        finie = self.resume.ajouter(t, analogiques, en_charge, fiable)
        if finie:
            self.ajouter_heure(finie[0], caracteristiques(finie[1]))
        return self.score_valable(self.resume.heure)

    def ajouter_heure(self, heure: int, x: np.ndarray) -> None:
        """Juge une heure finie, déjà résumée en 15 nombres."""
        niveau = self.normaliseur.niveau(heure)
        if niveau:
            z = (x - niveau[0]) / niveau[1]
            brut = float(self.modele.score(z[None])[0])
            self.score = brut if self.score is None else lisser(self.score, brut, self.lissage, heure - self.jugee)
            self.jugee = heure
            pires = np.argsort(self.modele.erreurs(z)[0])[::-1][:3]
            self.responsables = [{"mesure": NOMS[k], "valeur": round(float(x[k]), 4), "repere": round(float(niveau[0][k]), 4)} for k in pires]
        self.normaliseur.retenir(heure, x)

    def score_valable(self, heure_en_cours: int) -> float | None:
        return self.score if self.jugee is not None and self.jugee == heure_en_cours - 1 else None
