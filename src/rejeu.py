"""Rejoue le fichier de mesures dans Kafka, comme si le train roulait.

Usage :
    python src/rejeu.py --du "2020-06-05 09:00" --au "2020-06-05 13:00" --vitesse 200
    python src/rejeu.py --vitesse 0         tout le fichier, sans attendre entre deux mesures
"""
import argparse
import json
import sys
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timezone

import pandas as pd
from confluent_kafka import Producer

from donnees import ANALOGIQUES, NUMERIQUES, charger
from services import CLIENT_KAFKA, SUJET, creer_sujet

TROU_MAX_S = 60  # un trou dans les données ne fait pas attendre plus longtemps


def preparer(df: pd.DataFrame, train: str) -> Iterator[tuple[float, dict]]:
    """Chaque mesure sous forme de message, avec le temps écoulé depuis la précédente."""
    dates = [d.isoformat() for d in df.index.tz_localize("UTC")]
    ecarts = df.index.to_series().diff().dt.total_seconds().fillna(0).clip(upper=TROU_MAX_S).tolist()
    analogiques, numeriques = df[ANALOGIQUES].to_numpy().tolist(), df[NUMERIQUES].astype(int).to_numpy().tolist()
    for date, ecart, a, n in zip(dates, ecarts, analogiques, numeriques):
        yield ecart, {"train": train, "ts": date, **dict(zip(ANALOGIQUES, a)), **dict(zip(NUMERIQUES, n))}


def rejouer(df: pd.DataFrame, train: str, vitesse: float, freiner: Callable[[int], None] | None = None) -> int:
    """Envoie les mesures. `vitesse` 200 : 200 fois plus vite qu'en vrai. 0 : sans attendre.

    `freiner` est appelée toutes les 1 000 mesures avec le nombre déjà envoyé. Elle peut faire attendre l'envoi.
    """
    creer_sujet()
    # Avec « enable.idempotence », un envoi répété par le réseau n'est gardé qu'une fois.
    envoi = Producer(CLIENT_KAFKA | {"enable.idempotence": True, "compression.type": "lz4", "linger.ms": 5 if vitesse else 50,
                                     "queue.buffering.max.messages": 200_000})
    echecs, prevu, n = [], time.perf_counter(), 0
    for n, (ecart, message) in enumerate(preparer(df, train), 1):
        if vitesse:
            prevu += ecart / vitesse
            time.sleep(max(0.0, prevu - time.perf_counter()))
        if freiner and n % 1000 == 0:
            freiner(n)
        message["emis_le"] = datetime.now(timezone.utc).isoformat()
        while True:
            try:
                envoi.produce(SUJET, key=train, value=json.dumps(message), on_delivery=lambda e, _: echecs.append(e) if e else None)
                break
            except BufferError:  # Kafka reçoit moins vite que nous n'envoyons
                envoi.poll(0.1)
        envoi.poll(0)
    if envoi.flush(60) or echecs:
        raise RuntimeError(f"Des mesures n'ont pas été envoyées : {echecs[:3]}")
    return n


def main() -> None:
    options = argparse.ArgumentParser(description="Rejoue les mesures dans Kafka.")
    options.add_argument("--du", default="2020-02-01")
    options.add_argument("--au", default="2020-10-01")
    options.add_argument("--vitesse", type=float, default=200, help="200 = 200 fois plus vite, 0 = sans attendre")
    options.add_argument("--train", default="train-1")
    o = options.parse_args()
    df = charger().loc[o.du:o.au]
    debut = time.perf_counter()
    n = rejouer(df, o.train, o.vitesse)
    print(f"{n} mesures envoyées en {time.perf_counter() - debut:.1f} s")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
