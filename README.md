# Alerte Compresseur : détecter une fuite d'air en temps réel

[![Tests](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml)

**Une méthode d'IA détecte-t-elle les pannes plus tôt qu'une règle simple, et avec combien de fausses alertes par semaine ?**

Un train de métro utilise de l'air comprimé, produit par un compresseur. Quand l'air fuit, la pression baisse et le compresseur doit travailler davantage. Le but est d'aider une équipe de maintenance à repérer la fuite avant que la panne ne s'aggrave.

Le projet compare quatre méthodes sur les mêmes données : une règle simple, une carte de contrôle EWMA, un Isolation Forest et un petit autoencodeur.

## Les données

[MetroPT-3](https://doi.org/10.24432/C5VW3R) (licence CC BY 4.0) : 15 capteurs d'un compresseur de métro, de février à août 2020, avec 4 pannes connues. Détails dans [data/README.md](data/README.md).

Les données sont séparées par dates :

| Période | Rôle |
|---|---|
| Février à mi-mars 2020 | Apprendre le fonctionnement normal |
| Mi-mars au 17 avril 2020 | Régler les seuils |
| À partir du 18 avril 2020 | Test final, qui contient les 4 pannes |

Avant d'écrire la moindre méthode, le projet a fixé ce qui compte comme une bonne alerte : au moins 2 heures avant la fin de la panne, avec au plus une fausse alerte toutes les 2 semaines ([cahier des charges](docs/03_cahier_des_charges.md)).

## Limites connues dès le départ

- Quatre pannes, c'est très peu : les résultats seront donnés panne par panne, sans pourcentage.
- Les quatre pannes sont des fuites d'air. Le projet ne dit rien des autres pannes, ni de la durée de vie du compresseur.
- Une alerte donnée pendant la panne est une détection, pas une prédiction.

## Avancement

- [x] 0. Préparation ([détails](docs/00_preparation.md))
- [x] 1. Comprendre le compresseur ([détails](docs/01_comprendre_le_compresseur.md))
- [x] 2. Explorer les données ([détails](docs/02_explorer_les_donnees.md))
- [x] 3. Cahier des charges ([détails](docs/03_cahier_des_charges.md))
- [x] 4. Architecture ([détails](docs/04_architecture.md))
- [x] 5. Signal : les cycles du compresseur ([détails](docs/05_cycles.md))
- [x] 6. Méthodes simples : règle et carte de contrôle EWMA ([détails](docs/06_methodes_simples.md))
- [x] 7. Modèles : Isolation Forest et autoencodeur ([détails](docs/07_modeles.md))
- [x] 8. Évaluation ([détails](docs/08_evaluation.md), [analyse des fausses alertes](docs/08_fausses_alertes.md))
- [ ] 9. Temps réel
- [ ] 10. Fiabilité
- [ ] 11. Démonstration
- [ ] 12. Documentation

La part de travail faite avec une IA est notée dans [docs/usage-ia.md](docs/usage-ia.md).

## Installation (Windows)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python src\verifier_poste.py
.venv\Scripts\python -m pytest -q
```

Pour télécharger les données (208 Mo) et refaire l'exploration :

```powershell
.venv\Scripts\python src\telecharger.py
.venv\Scripts\python src\explorer.py
.venv\Scripts\python src\figure_exploration.py
```

Pour refaire les cycles et le réglage des méthodes simples :

```powershell
.venv\Scripts\python src\analyser_cycles.py
.venv\Scripts\python src\regler_methodes.py
.venv\Scripts\python src\regler_methodes.py --verifier
.venv\Scripts\python src\figure_methodes.py
```

Pour entraîner les modèles d'IA (environ 3 minutes), les rejouer mesure par mesure (environ 4 minutes), puis voir tous les essais dans MLflow :

```powershell
.venv\Scripts\python -m pip install -r requirements-etude.txt
.venv\Scripts\python src\entrainer_modeles.py
.venv\Scripts\python src\entrainer_modeles.py --verifier
.venv\Scripts\python src\figure_modeles.py
.venv\Scripts\mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Pour juger les quatre méthodes sur la période de test, puis les rejouer mesure par mesure :

```powershell
.venv\Scripts\python src\evaluer.py
.venv\Scripts\python src\evaluer.py --verifier
.venv\Scripts\python src\figure_evaluation.py
.venv\Scripts\python src\fiches_fausses_alertes.py
.venv\Scripts\python src\signes_de_fuite.py
```

Pour lancer Kafka, TimescaleDB et Grafana (Docker Desktop doit être démarré) :

```powershell
.venv\Scripts\python src\creer_env.py
docker compose up -d --wait
.venv\Scripts\python src\verifier_services.py
```

Pour tout arrêter sans perdre les données : `docker compose down`.

Projet personnel, sans lien officiel avec les producteurs des données. Code sous [licence MIT](LICENSE).
