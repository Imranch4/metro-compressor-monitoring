# Alerte Compresseur : détecter une fuite d'air en temps réel

[![Tests](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml) · [English version](README.en.md) · [**Vidéo de 90 secondes**](demo/video/alerte_compresseur_90s.mp4)

**Une méthode d'IA détecte-t-elle les pannes plus tôt qu'une règle simple, et avec combien de fausses alertes par semaine ?**

Un train de métro produit son air comprimé avec un compresseur. Quand l'air fuit, le compresseur remplit sans arrêt. Le but est de prévenir l'équipe de maintenance avant que le train ne puisse plus rouler. Ce projet compare quatre méthodes sur sept mois de mesures réelles, puis les fait tourner en temps réel.

![Tableau de bord pendant la panne du 5 juin 2020](figures/11_tableau_grafana.png)

*La panne du 5 juin 2020, rejouée dans le système. En rouge, les alertes. En gris, la panne déclarée par la maintenance.*

## La réponse

**Non, pas nettement plus tôt. Les quatre méthodes trouvent les 4 pannes, mais toutes donnent trop de fausses alertes. Aucune n'est recommandée en l'état.**

| | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur |
|---|---|---|---|---|
| Panne 1, 18 avril | **1 h 24 après** | 2 h 00 après | 2 h 00 après | 2 h 00 après |
| Panne 2, 29 mai | 45 min après | 1 h 30 après | **30 min après** | **30 min après** |
| Panne 3, 5 juin | **49 min après** | 2 h 00 après | 1 h 00 après | 1 h 00 après |
| Panne 4, 15 juillet | **15 h 14 avant** | 11 h 30 avant | 13 h 30 avant | 13 h 30 avant |
| Fausses alertes, pour 6 permises | **12** | 14 | 25 | 15 |
| Fausses alertes par semaine, pour 0,5 permise | **0,90** | 1,05 | 1,87 | 1,12 |

Les heures sont comptées à partir du début déclaré par la maintenance. Une alerte donnée pendant la panne est une **détection**. Seule la panne 4 a été **prédite**.

- **La règle simple** sonne quand un remplissage dure plus d'une heure, ou quand les cinq derniers repos sont tous très courts.
- **La carte EWMA** suit la part du temps passée à remplir, et sonne quand sa moyenne s'éloigne trop de l'habitude.
- **L'Isolation Forest et l'autoencodeur** apprennent le fonctionnement normal, puis signalent les heures étranges.

Une équipe qui accepterait environ une fausse alerte par semaine devrait prendre la règle simple : elle en donne le moins, et l'IA ne gagne que 15 minutes, sur une seule panne.

## Les objectifs

Ils ont été [fixés avant de créer les méthodes](docs/03_cahier_des_charges.md).

| Objectif | Limite | Résultat | |
|---|---|---|---|
| Pannes avec une alerte utile (au moins 2 h avant la fin) | au moins 3 sur 4 | 4 sur 4, pour chaque méthode | ✅ Atteint |
| Fausses alertes pendant le test | au plus 0,5 par semaine | 0,90 à 1,87 par semaine | ❌ **Manqué** |
| Temps entre une mesure et son alerte à l'écran | moins de 10 s | 0,7 à 4,1 s | ✅ Atteint |
| Mesures perdues ou comptées deux fois, malgré 5 coupures | 0 | 0 sur 242 779 | ✅ Atteint |
| Écart entre le score en direct et celui de l'étude | moins de 10⁻⁹ | 4 × 10⁻¹⁵ | ✅ Atteint |

## Ce qu'on a appris

![Alertes des quatre méthodes pendant la période de test](figures/08_evaluation.png)

- **Le réglage était trop court.** Chaque méthode y donnait une seule fausse alerte, mais il ne durait que trois semaines et demie. Le test en a duré treize.
- **Les fausses alertes tombent aux mêmes moments.** Les 66 alertes se regroupent en 19 moments. Dans l'[analyse](docs/08_fausses_alertes.md), 40 ressemblent à de vraies fuites. Aucun rapport de maintenance ne le confirme, donc elles restent comptées comme fausses.
- **Un signe à vérifier.** Pendant les pannes 1 à 3, la pression de purge reste vers 2 bar au lieu de 0. Ce signe a été choisi après avoir vu le test : c'est une piste pour d'autres données, pas un résultat.

## Comment ça marche

```mermaid
flowchart LR
  R["Rejeu<br/>envoie les mesures"] --> K["Kafka<br/>transporte"] --> S["Service FastAPI<br/>juge chaque mesure"]
  S --> B[("TimescaleDB<br/>stocke")] --> G["Grafana<br/>affiche"]
  B -. "marque-page" .-> S
```

1. **Les données sont séparées par dates.** Apprentissage de février à mi-mars 2020, réglage jusqu'au 17 avril, puis test. La période de test n'a été ouverte qu'une fois, avec un programme [enregistré avant](https://github.com/Imranch4/metro-compressor-monitoring/commit/4807dc3).
2. **Le même code sert à l'étude et au direct.** Les 1 516 948 mesures ont été rejouées : les alertes sont [identiques](docs/09_temps_reel.md).
3. **Rien ne se perd.** Mesures, alertes et marque-page sont écrits ensemble, ou pas du tout. Un [essai](docs/10_fiabilite.md) tue Kafka, la base et le service pendant le flux, et GitHub Actions le refait à chaque modification.
4. **Chaque alerte s'explique.** Elle est enregistrée avec les mesures responsables et leur valeur habituelle.

**Outils :** Python, SciPy, scikit-learn, PyTorch, MLflow, Kafka, TimescaleDB, FastAPI, Grafana, Streamlit, Docker Compose, pytest, GitHub Actions.

## Lancer le projet

**Le système complet, en une commande.** Il faut [Python 3.13](https://www.python.org/downloads/), Docker démarré et 20 Go de disque.

```powershell
git clone https://github.com/Imranch4/metro-compressor-monitoring
cd metro-compressor-monitoring
py -3.13 demarrer.py
```

Sous Linux ou macOS : `python3.13 demarrer.py`.

Le programme installe les bibliothèques, télécharge les données (208 Mo), entraîne les modèles, démarre les services, puis rejoue la panne du 5 juin dans Grafana. Aucun compte n'est demandé. Sur un PC portable, il faut environ 8 minutes la première fois, sans compter le téléchargement des images Docker, puis 3 minutes les fois suivantes.

**La démo web seule**, sans Docker ni données à télécharger :

```powershell
py -3.13 -m pip install -r demo/requirements.txt
py -3.13 -m streamlit run demo/app.py
```

Les commandes de chaque partie de l'étude sont dans [Refaire l'étude](docs/12_refaire_l_etude.md).

## Limites

- **Quatre pannes, un seul compresseur.** C'est trop peu pour un pourcentage, ou pour dire quelle méthode serait la meilleure ailleurs.
- **Les quatre pannes sont des fuites d'air.** Le projet ne dit rien des autres pannes, ni de la durée de vie du compresseur.
- **Les dates viennent des rapports de maintenance.** Une fuite a pu commencer avant le début déclaré.
- **Les données sont rejouées**, elles ne viennent pas d'un train en circulation. Tout tourne sur un seul PC, avec une seule copie des messages.
- **La période de test ne peut plus servir.** Une nouvelle version devra être jugée sur d'autres données.

## Usage de l'IA

Ce projet a été réalisé avec un assistant de programmation par IA.

- **L'assistant** a écrit le code, les tests et les textes. À la demande de l'auteur, il a aussi écrit la règle simple, choisi les seuils et analysé les fausses alertes.
- **L'auteur** a choisi le sujet, la question, les données, les outils et les règles d'évaluation, dont la limite de fausses alertes et le coût d'une panne manquée. Il a décidé quand ouvrir la période de test.

Le [journal détaillé](docs/usage-ia.md) dit qui a fait quoi, étape par étape.

## Documentation

| Étude | Temps réel |
|---|---|
| [Préparation](docs/00_preparation.md) | [Architecture](docs/04_architecture.md) |
| [Comprendre le compresseur](docs/01_comprendre_le_compresseur.md) | [Temps réel](docs/09_temps_reel.md) |
| [Explorer les données](docs/02_explorer_les_donnees.md) | [Fiabilité](docs/10_fiabilite.md) |
| [Cahier des charges](docs/03_cahier_des_charges.md) | [Démonstration](docs/11_demonstration.md) |
| [Cycles du compresseur](docs/05_cycles.md) | |
| [Méthodes simples](docs/06_methodes_simples.md) | |
| [Modèles d'IA](docs/07_modeles.md) | |
| [Évaluation](docs/08_evaluation.md) et [fausses alertes](docs/08_fausses_alertes.md) | |

## Données et licence

[MetroPT-3](https://doi.org/10.24432/C5VW3R), de N. Davari, B. Veloso, R. Ribeiro et J. Gama, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Détails dans [data/README.md](data/README.md).

Projet personnel, sans lien officiel avec les producteurs des données. Code sous [licence MIT](LICENSE).
