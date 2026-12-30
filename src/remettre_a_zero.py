"""Efface les résultats du temps réel, pour rejouer les données depuis le début.

Usage : python src/remettre_a_zero.py --oui
Vide les tables et le sujet Kafka. Le fichier de mesures, les modèles et les résultats
publiés dans docs/ ne sont pas touchés.
"""
import subprocess
import sys
import time

from confluent_kafka.admin import AdminClient

from donnees import RACINE
from services import KAFKA, SUJET, connexion_base, creer_sujet

TABLES = "mesures, scores, alertes, heures, refus, reprise"


def compose(*commande: str) -> None:
    subprocess.run(["docker", "compose", *commande], cwd=RACINE, check=True, capture_output=True)


def main() -> None:
    if "--oui" not in sys.argv:
        sys.exit(f"Cette commande vide les tables {TABLES} et le sujet Kafka « {SUJET} ». Pour confirmer, ajouter --oui.")
    compose("stop", "service")  # sinon il garderait en mémoire ce qui vient d'être effacé
    with connexion_base() as cx:
        cx.execute(f"TRUNCATE {TABLES}")
    admin = AdminClient({"bootstrap.servers": KAFKA})
    if SUJET in admin.list_topics(timeout=10).topics:
        admin.delete_topics([SUJET])[SUJET].result(20)
        while SUJET in admin.list_topics(timeout=10).topics:
            time.sleep(0.2)
    creer_sujet()
    compose("up", "-d", "--wait", "service")
    print("Tables et sujet Kafka vidés, service relancé.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
