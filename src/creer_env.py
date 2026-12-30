"""Crée le fichier .env avec des mots de passe tirés au hasard.

Usage : python src/creer_env.py
Les mots de passe ne sont jamais affichés. Un fichier .env existant n'est pas modifié.
"""
import re
import secrets
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def remplir(modele: str) -> str:
    """Ajoute un mot de passe après chaque ligne « ..._PASSWORD= » vide."""
    return re.sub(r"^(\w+_PASSWORD)=$", lambda m: f"{m[1]}={secrets.token_urlsafe(24)}", modele, flags=re.M)


def main() -> int:
    cible = RACINE / ".env"
    if cible.exists():
        print(".env existe déjà : rien n'est changé.")
        return 0
    modele = (RACINE / ".env.example").read_text(encoding="utf-8")
    cible.write_text(remplir(modele), encoding="utf-8", newline="\n")
    print(".env créé, avec des mots de passe au hasard. Il reste sur ce PC.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
