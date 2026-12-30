"""Adresses et connexions des services lancés par Docker Compose."""
import os

import psycopg
from dotenv import load_dotenv

from donnees import ANALOGIQUES, NUMERIQUES, RACINE

load_dotenv(RACINE / ".env")

KAFKA = os.getenv("KAFKA_SERVEUR", "127.0.0.1:9092")
GRAFANA = "http://127.0.0.1:3000"
COLONNES = ["train", "ts", *(c.lower() for c in ANALOGIQUES + NUMERIQUES), "emis_le"]

# Si la mesure est déjà là, la base l'ignore : elle n'est jamais comptée deux fois.
INSERER_MESURE = (f"INSERT INTO mesures ({', '.join(COLONNES)}) VALUES ({', '.join(['%s'] * len(COLONNES))}) "
                  "ON CONFLICT (train, ts) DO NOTHING")


def connexion_base(utilisateur: str | None = None, mot_de_passe: str | None = None) -> psycopg.Connection:
    """Connexion à TimescaleDB, avec le compte principal par défaut."""
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"], dbname=os.environ["POSTGRES_DB"],
        user=utilisateur or os.environ["POSTGRES_USER"], password=mot_de_passe or os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )
