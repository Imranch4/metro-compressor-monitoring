"""Lance tout le projet en une commande, puis rejoue une panne dans Grafana.

Usage, avec Python 3.13 et Docker démarré :
    Windows        : py -3.13 demarrer.py
    Linux ou macOS : python3.13 demarrer.py

Ce qui est déjà fait (bibliothèques, données, modèles) n'est pas refait. Aucun compte ni mot de passe n'est demandé.
"""
import os
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent


def python_du_projet(racine: Path) -> Path:
    return racine / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def etapes(racine: Path, options: list[str] = []) -> list[tuple[str, list[str]]]:
    """Les étapes encore à faire, dans l'ordre : titre et commande."""
    python, faites = str(python_du_projet(racine)), []
    if not python_du_projet(racine).exists():
        faites.append(("Créer l'environnement Python", [sys.executable, "-m", "venv", str(racine / ".venv")]))
    faites.append(("Installer les bibliothèques", [python, "-m", "pip", "install", "--quiet", "--no-compile", "--disable-pip-version-check", "-r", "requirements.txt"]))
    if not (racine / ".env").exists():
        faites.append(("Tirer les mots de passe au hasard", [python, "src/creer_env.py"]))
    if not (racine / "data" / "processed" / "mesures.parquet").exists():
        faites.append(("Télécharger les données (208 Mo)", [python, "src/telecharger.py"]))
    if any(not (racine / "modeles" / f"{m}.joblib").exists() for m in ("isolation_forest", "autoencodeur")):
        faites.append(("Entraîner les deux modèles d'IA (quelques minutes)", [python, "src/entrainer_modeles.py"]))
    faites.append(("Démarrer Kafka, la base, le service et Grafana", ["docker", "compose", "up", "-d", "--build", "--wait"]))
    faites.append(("Rejouer la panne du 5 juin 2020", [python, "src/demonstration.py", *options]))
    return faites


def main() -> None:
    if sys.version_info[:2] != (3, 13):
        sys.exit(f"Ce projet demande Python 3.13. Version utilisée : {sys.version.split()[0]}.")
    try:
        subprocess.run(["docker", "info"], check=True, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        sys.exit("Docker ne répond pas : l'installer, ou démarrer Docker Desktop, puis relancer cette commande.")
    a_faire = etapes(RACINE, sys.argv[1:])
    for i, (titre, commande) in enumerate(a_faire, 1):
        print(f"\n[{i}/{len(a_faire)}] {titre}", flush=True)
        if subprocess.run(commande, cwd=RACINE).returncode:
            sys.exit(f"Arrêt : l'étape « {titre} » a échoué. Le message d'erreur est juste au-dessus.")
    print("\nPour tout arrêter sans perdre les données : docker compose down")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
