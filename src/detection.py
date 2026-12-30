"""La détection en direct : une mesure entre, les scores et les alertes des quatre méthodes sortent.

Les calculs sont ceux de l'étude : mêmes classes, mêmes seuils. Ce module y ajoute une
mémoire qui s'enregistre, pour reprendre exactement au même point après un arrêt.
"""
import copy
from dataclasses import asdict, dataclass, field

import joblib
import numpy as np

from carte_ewma import HEURE_S, CarteEWMA
from cycles import SuiviCycles
from donnees import RACINE
from modeles import SuiviModele
from qualite import FIGE_MIN_LIGNES, Surveillance
from regle_simple import SuiviRegle, doit_sonner, score
from regles import charger_reglages, charger_regles
from resume_heure import ResumeParHeure, caracteristiques

MODELES = ("isolation_forest", "autoencodeur")
JOURS_DE_MEMOIRE = 28
OK, ATTENTE, INDISPONIBLE = "ok", "attente", "indisponible"

# Ce qu'il faut retenir de chaque objet pour reprendre après un arrêt.
CHAMPS = {
    "surveillance": ("dernier", "reprise", "valeurs", "repetitions"),
    "resume": ("heure", "n", "sommes", "carres"),
    "carte": ("moyenne", "score", "milieu", "ecart", "jugee"),
}
CHAMPS_MODELE = ("jugee", "score", "responsables")


@dataclass
class Resultat:
    """Ce qu'une mesure produit. Vide si rien n'a changé."""
    scores: list = field(default_factory=list)  # (méthode, score, seuil, statut)
    alertes: list = field(default_factory=list)  # (méthode, score, seuil, mesures responsables)
    heure: tuple | None = None  # (numéro de l'heure finie, ses 15 nombres)


def charger_modeles() -> dict:
    """Modèles entraînés par src/entrainer_modeles.py : modèle et référence de chacun.

    Sans modèle entraîné, le détecteur fonctionne avec les deux méthodes simples.
    """
    fichiers = {m: RACINE / "modeles" / f"{m}.joblib" for m in MODELES}
    return {m: joblib.load(f) for m, f in fichiers.items() if f.exists()}


class Detecteur:
    """Suit un train, une mesure à la fois."""

    def __init__(self, modeles: dict):
        regles, self.reglages = charger_regles(), charger_reglages()
        carte = self.reglages["carte_ewma"]
        self.intervalle_s = regles["alerte"]["intervalle_min_h"] * HEURE_S
        self.surveillance, self.regle = Surveillance(regles), SuiviRegle()
        self.resume, self.carte = ResumeParHeure(carte["mesures_min_par_heure"]), CarteEWMA(carte)
        self.modeles = {m: SuiviModele(g["modele"], copy.deepcopy(g["normaliseur"]), carte["lissage"], carte["mesures_min_par_heure"])
                        for m, g in modeles.items()}
        self.seuils = {"règle simple": 1.0, "carte EWMA": carte["limite"], **{m: self.reglages[m]["seuil"] for m in modeles}}
        self.derniere_alerte, self.ecrits = {}, {}

    def ajouter(self, t: float, analogiques: list, en_charge: bool) -> Resultat:
        """Ajoute une mesure. Une mesure déjà vue, ou plus ancienne que la précédente, est ignorée."""
        if self.surveillance.dernier is not None and t <= self.surveillance.dernier:
            return Resultat()
        fiable = self.surveillance.ajouter(t, analogiques)
        mesures = self.regle.ajouter(t, analogiques, en_charge)
        finie = self.resume.ajouter(t, analogiques, en_charge, fiable)
        resultat = Resultat()
        if finie:
            heure, x = finie[0], caracteristiques(finie[1])
            self.carte.ajouter_heure(heure, float(x[-1]))
            for suivi in self.modeles.values():
                suivi.ajouter_heure(heure, x)
            resultat.heure = heure, x.tolist()

        scores = {"règle simple": score(mesures, self.reglages["regle_simple"]) if mesures else None,
                  "carte EWMA": self.carte.score_valable(self.resume.heure),
                  **{m: s.score_valable(self.resume.heure) for m, s in self.modeles.items()}}
        en_panne_de_mesures = self.surveillance.repetitions >= FIGE_MIN_LIGNES
        for methode, valeur in scores.items():
            if fiable and valeur is not None:
                statut = OK
            else:
                valeur, statut = None, INDISPONIBLE if en_panne_de_mesures else ATTENTE
            if self.ecrits.get(methode) != [valeur, statut]:
                self.ecrits[methode] = [valeur, statut]
                resultat.scores.append((methode, valeur, self.seuils[methode], statut))
            if statut == OK and self._sonne(methode, valeur, mesures) and self._assez_loin(methode, t):
                self.derniere_alerte[methode] = t
                resultat.alertes.append((methode, valeur, self.seuils[methode], self._responsables(methode, mesures)))
        return resultat

    def _sonne(self, methode: str, valeur: float, mesures) -> bool:
        if methode == "règle simple":
            return doit_sonner(mesures, self.reglages["regle_simple"])
        return valeur > self.seuils[methode]

    def _assez_loin(self, methode: str, t: float) -> bool:
        """Au plus une alerte par 24 h et par méthode, comme dans le cahier des charges."""
        derniere = self.derniere_alerte.get(methode)
        return derniere is None or t - derniere >= self.intervalle_s

    def _responsables(self, methode: str, mesures) -> list[dict]:
        """Les mesures qui expliquent l'alerte, chacune avec un repère : le seuil ou l'habitude."""
        if methode in self.modeles:
            return self.modeles[methode].responsables
        if methode == "carte EWMA":
            return [{"mesure": "part du temps en charge, moyenne", "valeur": round(self.carte.moyenne, 4), "repere": round(self.carte.milieu, 4)}]
        seuils = self.reglages["regle_simple"]
        if mesures.remplissage_en_cours > seuils["remplissage_en_cours_max_min"]:
            return [{"mesure": "remplissage en cours (min)", "valeur": round(mesures.remplissage_en_cours, 1), "repere": seuils["remplissage_en_cours_max_min"]}]
        return [{"mesure": "plus long des 5 derniers repos (min)", "valeur": round(max(mesures.repos), 1), "repere": seuils["repos_min_min"]}]

    def etat(self) -> dict:
        """Mémoire courte, à enregistrer avec le marque-page. La mémoire longue est dans la table des heures."""
        return {
            **{nom: {c: getattr(getattr(self, nom), c) for c in champs} for nom, champs in CHAMPS.items()},
            "cycles": asdict(self.regle.suivi), "repos": self.regle.repos,
            "modeles": {m: {c: getattr(s, c) for c in CHAMPS_MODELE} for m, s in self.modeles.items()},
            "derniere_alerte": self.derniere_alerte, "ecrits": self.ecrits,
        }

    def reprendre(self, etat: dict, heures: list[tuple[int, list]]) -> None:
        """Remet la mémoire dans l'état enregistré. `heures` contient les 28 derniers jours."""
        for nom, champs in CHAMPS.items():
            for c in champs:
                setattr(getattr(self, nom), c, etat[nom][c])
        self.regle.suivi, self.regle.repos = SuiviCycles(**etat["cycles"]), etat["repos"]
        self.carte.historique = [[h, x[-1]] for h, x in heures]
        for m, suivi in self.modeles.items():
            for c in CHAMPS_MODELE if m in etat["modeles"] else ():  # un modèle ajouté depuis part de zéro
                setattr(suivi, c, etat["modeles"][m][c])
            suivi.normaliseur.historique = [[h, np.array(x)] for h, x in heures] if suivi.normaliseur.jours else []
        self.derniere_alerte, self.ecrits = etat["derniere_alerte"], etat["ecrits"]
