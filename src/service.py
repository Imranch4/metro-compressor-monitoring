"""Le service de calcul : lit les mesures dans Kafka, calcule, écrit dans la base.

Lancement : docker compose up -d --wait (il démarre avec les autres services).
Pages : http://127.0.0.1:8000/docs les présente toutes.
"""
import logging
import threading
import time
from contextlib import asynccontextmanager

import psycopg
from confluent_kafka import Consumer, KafkaException, TopicPartition
from fastapi import FastAPI, HTTPException
from psycopg.rows import dict_row

from detection import charger_modeles
from ecriture import Traitement
from services import KAFKA, SUJET, connexion_base, creer_sujet

PAQUET = 1000  # messages traités ensemble quand il y a du retard ; en direct, un seul à la fois
SILENCE_MAX_S = 30  # sans nouvelle de la boucle pendant ce temps, le service se déclare en panne
journal = logging.getLogger("uvicorn.error")


class Boucle(threading.Thread):
    """Lit Kafka en continu, et se relance seule après une erreur."""

    def __init__(self):
        super().__init__(daemon=True, name="boucle")
        self.arret = threading.Event()
        self.dernier_signe, self.traites, self.refuses, self.retard = 0.0, 0, 0, None

    def run(self) -> None:
        traitement = Traitement(charger_modeles(), SUJET)
        while not self.arret.is_set():
            try:
                self.lire(traitement)
            except (KafkaException, psycopg.Error) as e:
                journal.warning("Interruption, nouvel essai dans 2 s : %s", e)
                self.arret.wait(2)

    def lire(self, traitement: Traitement) -> None:
        """Reprend au marque-page de la base, puis traite les messages jusqu'à l'arrêt ou une erreur."""
        creer_sujet()
        lecture = Consumer({"bootstrap.servers": KAFKA, "group.id": "calcul", "enable.auto.commit": False,
                            "auto.offset.reset": "error"})
        try:
            with connexion_base() as cx:
                depart = traitement.reprendre(cx)
                ou = TopicPartition(SUJET, 0, depart)
                lecture.assign([ou])
                journal.info("Lecture à partir du message %s", depart)
                while not self.arret.is_set():
                    # Le premier message est traité dès son arrivée. S'il y en a d'autres en attente, ils suivent.
                    premier = lecture.poll(0.5)
                    paquet = [premier, *lecture.consume(PAQUET - 1, timeout=0)] if premier else []
                    for m in paquet:
                        if m.error():
                            raise KafkaException(m.error())
                    if paquet:
                        for refus in traitement.traiter([(m.offset(), m.value()) for m in paquet], cx):
                            self.refuses += 1
                            journal.warning("Refusé, %s", refus)
                        self.traites += len(paquet)
                    fin = lecture.get_watermark_offsets(ou, cached=True)[1]
                    self.retard = max(0, fin - traitement.prochain) if fin >= 0 else None
                    self.dernier_signe = time.monotonic()
        finally:
            lecture.close()


@asynccontextmanager
async def vie(app: FastAPI):
    app.state.boucle = Boucle()
    app.state.boucle.start()
    yield
    app.state.boucle.arret.set()
    app.state.boucle.join(timeout=15)  # laisse finir la transaction en cours


app = FastAPI(title="Alerte Compresseur", version="1.0", lifespan=vie)


def interroger(requete: str, valeurs: tuple = ()) -> list[dict]:
    with connexion_base() as cx, cx.cursor(row_factory=dict_row) as c:
        return c.execute(requete, valeurs).fetchall()


@app.get("/sante")
def sante() -> dict:
    """Dit si la lecture de Kafka et l'écriture dans la base fonctionnent."""
    b = app.state.boucle
    if not b.is_alive() or time.monotonic() - b.dernier_signe > SILENCE_MAX_S:
        raise HTTPException(503, "Le calcul est arrêté ou attend Kafka ou la base.")
    return {"etat": "ok", "messages_traites": b.traites, "messages_refuses": b.refuses, "messages_en_attente": b.retard}


@app.get("/trains/{train}")
def dernier_etat(train: str) -> list[dict]:
    """Dernier score de chaque méthode."""
    lignes = interroger("SELECT DISTINCT ON (methode) methode, ts, score, seuil, statut FROM scores WHERE train = %s "
                        "ORDER BY methode, ts DESC", (train,))
    if not lignes:
        raise HTTPException(404, "Train inconnu.")
    return lignes


@app.get("/trains/{train}/alertes")
def alertes(train: str, limite: int = 50) -> list[dict]:
    """Dernières alertes, avec les mesures qui les expliquent."""
    return interroger("SELECT methode, ts, score, seuil, capteurs, emis_le, ecrit_le FROM alertes WHERE train = %s "
                      "ORDER BY ts DESC LIMIT %s", (train, min(max(limite, 1), 500)))
