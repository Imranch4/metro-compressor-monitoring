"""Vérifie que chaque lien de l'architecture fonctionne vraiment.

Usage : python src/verifier_services.py (après docker compose up -d --wait)
Utilise des mesures inventées, et ne laisse rien derrière lui.
"""
import base64
import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
from confluent_kafka import Consumer, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

from donnees import ANALOGIQUES, NUMERIQUES
from services import GRAFANA, INSERER_MESURE, KAFKA, SERVICE, connexion_base

NB = 100


def messages_inventes() -> list[dict]:
    debut = datetime(2000, 1, 1, tzinfo=timezone.utc)
    return [{"train": "verification", "ts": (debut + timedelta(seconds=10 * i)).isoformat(),
             **{c: i + 0.1 for c in ANALOGIQUES}, **{c: i % 2 for c in NUMERIQUES},
             "emis_le": datetime.now(timezone.utc).isoformat()} for i in range(NB)]


def verifier_kafka(messages: list[dict]) -> list[dict]:
    """Envoie les messages dans un sujet temporaire, les relit, puis supprime le sujet."""
    sujet = f"verification-{uuid.uuid4().hex[:8]}"
    admin = AdminClient({"bootstrap.servers": KAFKA})
    admin.create_topics([NewTopic(sujet, num_partitions=1, replication_factor=1)])[sujet].result(20)
    try:
        envoi = Producer({"bootstrap.servers": KAFKA, "enable.idempotence": True})
        for m in messages:
            envoi.produce(sujet, key=m["train"], value=json.dumps(m))
        assert envoi.flush(20) == 0, "des messages n'ont pas été envoyés"
        lecture = Consumer({"bootstrap.servers": KAFKA, "group.id": sujet, "enable.auto.commit": False})
        lecture.assign([TopicPartition(sujet, 0, 0)])
        recus = [json.loads(m.value()) for m in lecture.consume(NB, timeout=20) if not m.error()]
        lecture.close()
    finally:
        admin.delete_topics([sujet])[sujet].result(20)
    assert recus == messages, "messages perdus, en double ou dans le désordre"
    return recus


def verifier_base(messages: list[dict]) -> str:
    """Écrit deux fois les mêmes mesures : la base ne doit en garder qu'une. Puis annule tout."""
    lignes = [tuple(m.values()) for m in messages]
    with connexion_base() as cx:
        version = cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'").fetchone()[0]
        with cx.cursor() as c:
            c.executemany(INSERER_MESURE, lignes)
            c.executemany(INSERER_MESURE, lignes)
            nombre, somme = c.execute(
                "SELECT count(*), sum(tp2) FROM mesures WHERE train = 'verification'").fetchone()
        cx.rollback()
        reste = cx.execute("SELECT count(*) FROM mesures WHERE train = 'verification'").fetchone()[0]
    assert nombre == NB and somme == sum(m["TP2"] for m in messages), "mesures perdues ou comptées deux fois"
    assert reste == 0, "l'annulation n'a pas fonctionné"
    return version


def verifier_lecteur() -> None:
    """Le compte de Grafana doit pouvoir lire, et être refusé s'il essaie d'écrire."""
    with connexion_base("lecteur", os.environ["LECTEUR_PASSWORD"]) as cx:
        cx.execute("SELECT count(*) FROM alertes")
        try:
            cx.execute("DELETE FROM alertes")
        except psycopg.errors.InsufficientPrivilege:
            cx.rollback()
            return
    raise AssertionError("le compte lecteur peut modifier la base")


def verifier_grafana() -> str:
    """Demande à Grafana s'il arrive à lire la base."""
    identite = f"{os.environ['GRAFANA_ADMIN_USER']}:{os.environ['GRAFANA_ADMIN_PASSWORD']}"
    demande = urllib.request.Request(f"{GRAFANA}/api/datasources/uid/timescaledb/health", headers={
        "Authorization": "Basic " + base64.b64encode(identite.encode()).decode()})
    with urllib.request.urlopen(demande, timeout=20) as r:
        reponse = json.load(r)
    assert reponse["status"] == "OK", reponse
    return reponse["message"]


def verifier_service() -> int:
    """Demande au service de calcul s'il lit Kafka et écrit dans la base."""
    with urllib.request.urlopen(f"{SERVICE}/sante", timeout=10) as r:
        return json.load(r)["messages_en_attente"]


def main() -> None:
    recus = verifier_kafka(messages_inventes())
    print(f"OK  Kafka : {len(recus)} messages envoyés puis relus, dans l'ordre")
    print(f"OK  TimescaleDB {verifier_base(recus)} : {2 * NB} écritures, {NB} mesures gardées, puis annulées")
    verifier_lecteur()
    print("OK  Compte lecteur : lit, mais ne peut pas modifier")
    print(f"OK  Grafana lit la base : {verifier_grafana()}")
    print(f"OK  Service de calcul : {verifier_service()} message(s) en attente")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
