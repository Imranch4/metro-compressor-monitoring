"""Vérifie que ni secret, ni donnée, ni modèle lourd ne peut partir sur GitHub."""
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
TAILLE_MAX_MO = 5


def est_ignore(chemin: str) -> bool:
    r = subprocess.run(["git", "check-ignore", "-q", "--no-index", chemin], cwd=RACINE)
    assert r.returncode in (0, 1), "git check-ignore n'a pas fonctionné"
    return r.returncode == 0


@pytest.mark.parametrize(
    "chemin",
    [".env", ".env.local", "data/raw/MetroPT3.csv", "data/metropt3.zip", "data/processed/cycles.parquet",
     "mlruns/0/meta.yaml", "mlflow.db", "modeles/autoencodeur.pt", "src/isolation_forest.joblib"],
)
def test_fichier_bloque(chemin):
    assert est_ignore(chemin)


@pytest.mark.parametrize(
    "chemin",
    [".env.example", "README.md", "data/README.md", "src/verifier_poste.py", "figures/exemple.png",
     "docs/resultats/pannes.csv"],
)
def test_fichier_autorise(chemin):
    assert not est_ignore(chemin)


def test_modele_env_sans_secret():
    """Dans .env.example, les lignes de mot de passe doivent rester vides."""
    lignes = (RACINE / ".env.example").read_text(encoding="utf-8").splitlines()
    secrets = [l for l in lignes if not l.startswith("#") and "PASSWORD" in l]
    assert secrets, "aucune ligne de mot de passe trouvée"
    assert all(l.endswith("=") for l in secrets)


def test_aucun_fichier_lourd():
    suivis = subprocess.run(
        ["git", "ls-files", "-z"], cwd=RACINE, capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout.split("\0")
    lourds = [f for f in suivis if f and (RACINE / f).is_file() and (RACINE / f).stat().st_size > TAILLE_MAX_MO * 1e6]
    assert not lourds, f"Fichiers de plus de {TAILLE_MAX_MO} Mo : {lourds}"
