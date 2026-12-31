"""Vérifie les liens des documents et la page sur le compresseur."""
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
DOCUMENTS = [RACINE / "README.md", RACINE / "README.en.md", RACINE / "data" / "README.md", *sorted((RACINE / "docs").glob("*.md"))]


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda d: d.name if d.parent != RACINE / "data" else "data")
def test_liens_internes(document):
    liens = re.findall(r"\]\(([^)#]+)", document.read_text(encoding="utf-8"))
    casses = [l for l in liens if not l.startswith("http") and not (document.parent / l).exists()]
    assert not casses, f"Liens cassés : {casses}"


def test_les_15_capteurs_sont_expliques():
    texte = (RACINE / "docs" / "01_comprendre_le_compresseur.md").read_text(encoding="utf-8")
    capteurs = re.findall(r"^\| `(\w+)` \| (?:analogique|numérique) \|", texte, flags=re.M)
    assert len(capteurs) == len(set(capteurs)) == 15


def test_chaque_source_citee_existe():
    texte = (RACINE / "docs" / "01_comprendre_le_compresseur.md").read_text(encoding="utf-8")
    corps, sources = texte.split("## Sources")
    citees = {int(n) for groupe in re.findall(r"\[(\d(?:, \d)*)\]", corps) for n in groupe.split(", ")}
    listees = {int(n) for n in re.findall(r"^(\d)\. ", sources, flags=re.M)}
    assert citees == listees
