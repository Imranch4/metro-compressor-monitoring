"""Traite un paquet de messages Kafka : calcule, puis écrit tout dans une seule transaction.

La transaction contient les mesures, les scores, les alertes, la mémoire des méthodes et
le numéro du prochain message. Tout est enregistré, ou rien : après un arrêt, le service
reprend donc exactement là où il s'était arrêté.
"""
import json
import math
import re
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.types.json import Jsonb

from carte_ewma import HEURE_S
from detection import JOURS_DE_MEMOIRE, Detecteur
from donnees import ANALOGIQUES, NUMERIQUES
from services import INSERER_MESURE

INSERER_SCORE = ("INSERT INTO scores (train, ts, methode, score, seuil, statut) VALUES (%s, %s, %s, %s, %s, %s) "
                 "ON CONFLICT (train, methode, ts) DO NOTHING")
INSERER_ALERTE = ("INSERT INTO alertes (train, ts, emis_le, methode, score, seuil, capteurs) VALUES (%s, %s, %s, %s, %s, %s, %s) "
                  "ON CONFLICT (train, methode, ts) DO NOTHING")
INSERER_HEURE = "INSERT INTO heures (train, heure, valeurs) VALUES (%s, %s, %s) ON CONFLICT (train, heure) DO NOTHING"
INSERER_REFUS = ("INSERT INTO refus (sujet, partition, numero, raison, contenu) VALUES (%s, %s, %s, %s, %s) "
                 "ON CONFLICT (sujet, partition, numero) DO NOTHING")
MARQUE_PAGE = ("INSERT INTO reprise (sujet, partition, prochain_message, etat) VALUES (%s, %s, %s, %s) ON CONFLICT (sujet, partition) "
               "DO UPDATE SET prochain_message = excluded.prochain_message, etat = excluded.etat")


def lire_message(valeur: bytes) -> dict:
    """Vérifie qu'un message contient une mesure complète et possible. Lève une erreur sinon.

    Ces contrôles protègent la suite : une valeur infinie serait refusée par la base à chaque
    essai, et une date dans le futur ferait ignorer toutes les vraies mesures suivantes.
    """
    m = json.loads(valeur)
    date, emis_le = datetime.fromisoformat(m["ts"]), datetime.fromisoformat(m["emis_le"])
    if date.tzinfo is None or emis_le.tzinfo is None:
        raise ValueError("date sans fuseau horaire")
    if date > emis_le + timedelta(hours=1):
        raise ValueError("mesure datée du futur")
    if not re.fullmatch(r"[\w .-]{1,50}", m["train"]):
        raise ValueError("nom de train impossible")
    analogiques, numeriques = [float(m[c]) for c in ANALOGIQUES], [int(m[c]) for c in NUMERIQUES]
    if not all(map(math.isfinite, analogiques)) or not set(numeriques) <= {0, 1}:
        raise ValueError("valeur de capteur impossible")
    return {"train": m["train"], "ts": date, "emis_le": emis_le, "analogiques": analogiques, "numeriques": numeriques}


def heure_en_date(heure: int) -> datetime:
    return datetime.fromtimestamp(heure * HEURE_S, timezone.utc)


class Traitement:
    """Un détecteur par train, et la position dans Kafka."""

    def __init__(self, modeles: dict, sujet: str, partition: int = 0):
        self.modeles, self.sujet, self.partition = modeles, sujet, partition
        self.detecteurs, self.prochain = {}, 0

    def reprendre(self, cx: psycopg.Connection) -> int:
        """Relit la mémoire dans la base. Renvoie le numéro du prochain message à lire."""
        self.detecteurs, self.prochain = {}, 0
        ligne = cx.execute("SELECT prochain_message, etat FROM reprise WHERE sujet = %s AND partition = %s",
                           (self.sujet, self.partition)).fetchone()
        if ligne:
            self.prochain, etats = ligne
            for train, etat in etats.items():
                derniere = datetime.fromtimestamp(etat["surveillance"]["dernier"], timezone.utc)
                heures = cx.execute("SELECT heure, valeurs FROM heures WHERE train = %s AND heure >= %s ORDER BY heure",
                                    (train, derniere - timedelta(days=JOURS_DE_MEMOIRE + 1))).fetchall()
                self.detecteurs[train] = Detecteur(self.modeles)
                self.detecteurs[train].reprendre(etat, [(int(h.timestamp() // HEURE_S), v) for h, v in heures])
        cx.commit()
        return self.prochain

    def traiter(self, messages: list[tuple[int, bytes]], cx: psycopg.Connection) -> list[tuple]:
        """Calcule puis enregistre un paquet de (numéro, contenu). Renvoie les refus, déjà notés dans la base.

        En cas d'erreur, rien n'est écrit : il faut alors appeler `reprendre`, car la
        mémoire en cours est en avance sur la base.
        """
        mesures, scores, alertes, heures, refuses = [], [], [], [], []
        for numero, valeur in messages:
            try:
                m = lire_message(valeur)
            except (ValueError, KeyError, TypeError, OverflowError) as e:
                contenu = (valeur or b"").decode("utf-8", "replace").replace("\0", "")[:1000]
                refuses.append((self.sujet, self.partition, numero, f"{type(e).__name__} {e}", contenu))
                continue
            train, ts = m["train"], m["ts"]
            if train not in self.detecteurs:
                self.detecteurs[train] = Detecteur(self.modeles)
            r = self.detecteurs[train].ajouter(ts.timestamp(), m["analogiques"], m["numeriques"][1] == 1)
            mesures.append((train, ts, *m["analogiques"], *m["numeriques"], m["emis_le"]))
            scores += [(train, ts, *s) for s in r.scores]
            alertes += [(train, ts, m["emis_le"], *a[:3], Jsonb(a[3])) for a in r.alertes]
            if r.heure:
                heures.append((train, heure_en_date(r.heure[0]), r.heure[1]))
        prochain = messages[-1][0] + 1
        with cx.transaction(), cx.cursor() as c:
            for commande, lignes in ((INSERER_MESURE, mesures), (INSERER_SCORE, scores), (INSERER_ALERTE, alertes),
                                     (INSERER_HEURE, heures), (INSERER_REFUS, refuses)):
                if lignes:
                    c.executemany(commande, lignes)
            etats = {train: d.etat() for train, d in self.detecteurs.items() if d.surveillance.dernier is not None}
            c.execute(MARQUE_PAGE, (self.sujet, self.partition, prochain, Jsonb(etats)))
        self.prochain = prochain
        return refuses


assert NUMERIQUES[1] == "DV_eletric"
