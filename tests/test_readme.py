"""Vérifie que les deux README disent la même chose que les résultats enregistrés, et que la commande unique est complète."""
import json
import sys

import pytest

from donnees import RACINE

sys.path.insert(0, str(RACINE))
from demarrer import etapes, python_du_projet  # noqa: E402

RESULTATS = RACINE / "docs" / "resultats"
TEXTES = {"fr": (RACINE / "README.md").read_text(encoding="utf-8"), "en": (RACINE / "README.en.md").read_text(encoding="utf-8")}
MOTS = {"fr": ("après", "avant", ","), "en": ("after", "before", ".")}


def lire(nom: str) -> dict:
    return json.loads((RESULTATS / nom).read_text(encoding="utf-8"))


def cellules(texte: str, debut: str) -> list[str]:
    ligne = next(l for l in texte.splitlines() if l.startswith(f"| {debut}"))
    return [c.strip().strip("*") for c in ligne.strip("|").split("|")][1:]


def delai(heures: float, langue: str) -> str:
    minutes = round(abs(heures) * 60)
    duree = f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d}"
    return f"{duree} {MOTS[langue][heures < 0]}"


@pytest.mark.parametrize("langue", TEXTES)
def test_le_tableau_des_resultats(langue):
    texte, methodes = TEXTES[langue], lire("08_evaluation.json")["principal"]["methodes"].values()
    panne, fausses, par_semaine = {"fr": ("Panne", "Fausses alertes, pour 6", "Fausses alertes par semaine"),
                                   "en": ("Failure", "False alarms, 6 allowed", "False alarms per week")}[langue]
    for i in range(4):
        attendus = [m["pannes"][i]["delai_h"] for m in methodes]
        for ecrit, attendu in zip(cellules(texte, f"{panne} {i + 1},"), attendus, strict=True):
            # Les délais sont arrondis au centième d'heure dans le fichier : une minute d'écart est possible.
            assert ecrit in {delai(attendu + e, langue) for e in (-0.01, 0, 0.01)}
    assert cellules(texte, fausses) == [str(m["fausses_alertes"]) for m in methodes]
    assert cellules(texte, par_semaine) == [f"{m['par_semaine']:.2f}".replace(".", MOTS[langue][2]) for m in methodes]


@pytest.mark.parametrize("langue", TEXTES)
def test_le_tableau_des_objectifs(langue):
    texte, virgule = TEXTES[langue], MOTS[langue][2]
    visibles = [a["visible_s"] for a in lire("11_affichage.json")["alertes"].values()]
    assert f"{min(visibles):.1f} {'à' if langue == 'fr' else 'to'} {max(visibles):.1f} s".replace(".", virgule) in texte
    fiabilite, direct = lire("10_fiabilite.json"), lire("09_direct.json")["comparaison"]
    assert fiabilite["tables"]["mesures"]["perdues"] == fiabilite["tables"]["mesures"]["doubles"] == 0 and len(fiabilite["coupures"]) == 5
    for nombre in (fiabilite["mesures_envoyees"], direct["mesures_en_base"]):
        assert f"{nombre:,}".replace(",", " " if langue == "fr" else ",") in texte
    assert f"{max(m['ecart_max'] for m in direct['methodes'].values()):.0e}" == "4e-15" and "4 × 10⁻¹⁵" in texte
    assert texte.count("✅") == 4 and texte.count({"fr": "| Pas encore atteint |", "en": "| Not met yet |"}[langue]) == 1


@pytest.mark.parametrize("langue", TEXTES)
def test_le_perimetre_est_dit(langue):
    titres = {"fr": ("## Périmètre et suite", "aucune n'est recommandée à ce niveau", "Projet personnel, sans lien officiel"),
              "en": ("## Scope and next steps", "none is recommended at that level", "Personal project, with no official link")}
    assert all(t in TEXTES[langue] for t in titres[langue])


def test_la_commande_unique_ne_refait_pas_ce_qui_est_fait(tmp_path):
    assert len(etapes(tmp_path)) == 7
    for fichier in (python_du_projet(tmp_path), tmp_path / ".env", tmp_path / "data/processed/mesures.parquet",
                    tmp_path / "modeles/isolation_forest.joblib", tmp_path / "modeles/autoencodeur.joblib"):
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.touch()
    assert [c[0].split()[0] for c in etapes(tmp_path)] == ["Installer", "Démarrer", "Rejouer"]


def test_la_commande_unique_lance_des_programmes_qui_existent(tmp_path):
    programmes = [c for _, commande in etapes(tmp_path) for c in commande if c.startswith("src/")]
    assert len(programmes) == 4 and all((RACINE / p).exists() for p in programmes)
