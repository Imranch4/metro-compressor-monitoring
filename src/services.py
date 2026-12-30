"""Adresses et connexions des services lancés par Docker Compose."""
import os

import psycopg
from confluent_kafka import KafkaError, KafkaException
from confluent_kafka.admin import AdminClient, NewTopic
from dotenv import load_dotenv

from donnees import ANALOGIQUES, NUMERIQUES, RACINE

load_dotenv(RACINE / ".env")

KAFKA = os.getenv("KAFKA_SERVEUR", "127.0.0.1:9092")
GRAFANA = "http://127.0.0.1:3000"
SERVICE = "http://127.0.0.1:8000"
SUJET = "mesures"  # le sujet Kafka où passent les mesures
# Les programmes signalent eux-mêmes les erreurs de Kafka : sans ce réglage, une coupure remplit le journal.
CLIENT_KAFKA = {"bootstrap.servers": KAFKA, "log_level": 2}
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


def creer_sujet(nom: str = SUJET) -> None:
    """Crée le sujet Kafka s'il n'existe pas. Une seule partition : l'ordre des mesures est garanti."""
    admin = AdminClient(CLIENT_KAFKA)  # à garder jusqu'à la réponse, sinon la demande est annulée
    demande = admin.create_topics([NewTopic(nom, num_partitions=1, replication_factor=1)])
    try:
        demande[nom].result(20)
    except KafkaException as e:
        if e.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
            raise
