"""Télécharge MetroPT-3, vérifie le fichier et le prépare pour les autres programmes.

Usage : python src/telecharger.py
Le téléchargement (208 Mo) n'est fait que si le fichier manque ou est abîmé.
"""
import hashlib
import sys
import urllib.request
import zipfile

import pandas as pd

from donnees import ANALOGIQUES, NUMERIQUES, PARQUET, RACINE

URL = "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip"
ZIP = RACINE / "data" / "raw" / "metropt3.zip"
# Empreinte du fichier reçu le 30 décembre 2026 : si un seul octet change, elle change.
SHA256 = "aab991a970e58210de853bb8078ce0e63abb4d9412fdc5c79792dae3d8e1721a"


def empreinte(chemin) -> str:
    with open(chemin, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def telecharger() -> None:
    """Écrit dans un fichier .part, renommé seulement si tout est arrivé intact."""
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    partiel = ZIP.with_suffix(".part")
    with urllib.request.urlopen(URL, timeout=60) as reponse, open(partiel, "wb") as f:
        while bloc := reponse.read(1 << 20):
            f.write(bloc)
            print(f"\r{f.tell() / 1e6:.0f} Mo", end="", flush=True)
    print()
    if empreinte(partiel) != SHA256:
        raise SystemExit("Fichier incomplet ou modifié : relancer le programme.")
    partiel.replace(ZIP)


def preparer() -> pd.DataFrame:
    """Lit le CSV dans le zip, trie par date et enregistre un fichier plus léger."""
    with zipfile.ZipFile(ZIP) as z:
        nom = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nom) as f:
            df = pd.read_csv(f, parse_dates=["timestamp"], usecols=["timestamp", *ANALOGIQUES, *NUMERIQUES])
    df = df[["timestamp", *ANALOGIQUES, *NUMERIQUES]]
    # Tri stable : deux lignes de même date gardent leur ordre du fichier.
    df = df.sort_values("timestamp", kind="stable", ignore_index=True)
    PARQUET.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PARQUET, index=False)
    return df


def main() -> None:
    if not ZIP.exists() or empreinte(ZIP) != SHA256:
        telecharger()
    df = preparer()
    print(f"{len(df)} lignes, du {df.timestamp.min()} au {df.timestamp.max()}")
    print(f"Écrit : {PARQUET.relative_to(RACINE)} ({PARQUET.stat().st_size / 1e6:.0f} Mo)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
