"""Vérifie les fichiers de configuration des services, sans avoir besoin de Docker."""
import re
from pathlib import Path

import pytest
import yaml

from creer_env import remplir
from donnees import ANALOGIQUES, NUMERIQUES
from services import COLONNES, INSERER_MESURE

RACINE = Path(__file__).resolve().parent.parent
COMPOSE = yaml.safe_load((RACINE / "docker-compose.yml").read_text(encoding="utf-8"))
MODELE = (RACINE / ".env.example").read_text(encoding="utf-8")
SQL = (RACINE / "sql" / "01_tables.sql").read_text(encoding="utf-8")


@pytest.mark.parametrize("nom", COMPOSE["services"])
def test_chaque_service_est_limite_et_surveille(nom):
    service = COMPOSE["services"][nom]
    assert "mem_limit" in service and "healthcheck" in service
    assert not service["image"].endswith("latest") and ":" in service["image"]
    assert all(port.startswith("127.0.0.1:") for port in service["ports"]), "port ouvert à tout le réseau"


def mot_de_passe_en_clair(ligne: str) -> bool:
    """Vrai si la ligne donne un mot de passe sans passer par une variable (${...} ou :'...')."""
    m = re.search(r"password\w*['\"]?\s*[:=]\s*(.*)", ligne, flags=re.I)
    return bool(m) and not m[1].startswith("${") and ":'mot_de_passe'" not in ligne


def test_aucun_mot_de_passe_ecrit_dans_les_fichiers():
    for fichier in ("docker-compose.yml", "grafana/provisioning/datasources/base.yml", "sql/02_lecteur.sql"):
        fautes = [l.strip() for l in (RACINE / fichier).read_text(encoding="utf-8").splitlines() if mot_de_passe_en_clair(l)]
        assert not fautes, f"{fichier} : {fautes}"


def test_un_mot_de_passe_en_clair_serait_vu():
    assert mot_de_passe_en_clair("POSTGRES_PASSWORD: secret123")
    assert not mot_de_passe_en_clair("POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}")


def test_le_modele_contient_toutes_les_variables():
    utilisees = set(re.findall(r"\$\{(\w+)", (RACINE / "docker-compose.yml").read_text(encoding="utf-8")))
    assert utilisees <= set(re.findall(r"^(\w+)=", MODELE, flags=re.M))


def test_creer_env_remplit_chaque_mot_de_passe_differemment():
    mots = re.findall(r"^\w+_PASSWORD=(.*)$", remplir(MODELE), flags=re.M)
    assert len(mots) == 3 == len(set(mots))
    assert all(len(m) >= 24 for m in mots)


def test_la_table_contient_les_15_capteurs():
    table = SQL.split("CREATE TABLE mesures")[1].split(");")[0]
    colonnes = re.findall(r"^    (\w+) +(?:text|timestamptz|double|smallint)", table, flags=re.M)
    assert colonnes == [*COLONNES, "ecrit_le"]
    assert {c.lower() for c in ANALOGIQUES + NUMERIQUES} <= set(colonnes)


def test_l_insertion_ignore_les_doublons():
    assert INSERER_MESURE.count("%s") == len(COLONNES) == 18
    assert INSERER_MESURE.endswith("ON CONFLICT (train, ts) DO NOTHING")


def test_un_arret_voulu_est_respecte():
    """Avec « on-failure » ou « always », Docker relancerait à son réveil un service arrêté exprès."""
    assert all(s.get("restart", "no") in ("no", "unless-stopped") for s in COMPOSE["services"].values())
