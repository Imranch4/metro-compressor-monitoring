"""Vérifie que le PC a tout ce qu'il faut pour le projet.

Usage : python src/verifier_poste.py
"""
import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIERS = ["data", "docs", "figures", "notebooks", "src", "tests"]
# Somme des limites données aux trois services : Kafka 1 Go, TimescaleDB 1 Go,
# Grafana 0,5 Go (voir docs/00_preparation.md).
MEMOIRE_DOCKER_MIN_GO = 2.5
# Données, images Docker et bibliothèques Python, avec une large marge.
DISQUE_MIN_GO = 20


def lancer(*commande: str) -> str:
    """Renvoie le texte affiché par la commande, ou "" si elle échoue."""
    try:
        r = subprocess.run(commande, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def bibliotheques_attendues() -> dict[str, str]:
    """Lit requirements.txt et renvoie {nom: version}."""
    lignes = (RACINE / "requirements.txt").read_text(encoding="utf-8").splitlines()
    return dict(l.strip().split("==") for l in lignes if "==" in l and not l.startswith("#"))


def version_installee(nom: str) -> str:
    try:
        return version(nom)
    except PackageNotFoundError:
        return "absente"


def memoire_docker_go() -> float:
    """Mémoire que Docker peut utiliser, ou 0 si Docker Desktop est arrêté."""
    texte = lancer("docker", "info", "--format", "{{.MemTotal}}")
    return int(texte) / 1e9 if texte.isdigit() else 0.0


def main() -> int:
    libre = shutil.disk_usage(RACINE).free / 1e9
    manquants = [d for d in DOSSIERS if not (RACINE / d).is_dir()]
    git = lancer("git", "--version")
    docker = memoire_docker_go()
    controles = {
        "Python 3.13": (sys.version_info[:2] == (3, 13), sys.version.split()[0]),
        "Git": (bool(git), git),
        "Docker Desktop": (docker > 0, "démarré" if docker else "à démarrer"),
        f"Mémoire Docker : {MEMOIRE_DOCKER_MIN_GO} Go": (docker >= MEMOIRE_DOCKER_MIN_GO, f"{docker:.1f} Go"),
        f"Disque : {DISQUE_MIN_GO} Go libres": (libre >= DISQUE_MIN_GO, f"{libre:.0f} Go"),
        "Dossiers du projet": (not manquants, "manque : " + ", ".join(manquants) if manquants else ""),
    }
    for nom, attendue in bibliotheques_attendues().items():
        installee = version_installee(nom)
        controles[nom] = (installee == attendue, installee)

    for nom, (ok, detail) in controles.items():
        print(f"{'OK    ' if ok else 'MANQUE'}  {nom}  {detail}")
    return 0 if all(ok for ok, _ in controles.values()) else 1


if __name__ == "__main__":
    # La console Windows n'est pas toujours en UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
