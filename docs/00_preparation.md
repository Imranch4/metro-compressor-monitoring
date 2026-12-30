# Préparation

| Élément | Choix | Pourquoi |
|---|---|---|
| Données | Jamais sur GitHub, mode d'emploi dans [data/README.md](../data/README.md) | Trop lourdes, et disponibles sur la page officielle |
| Mots de passe | Dans un fichier `.env` qui reste sur le PC | `.env.example` montre les réglages à remplir, sans valeur secrète |
| Python | 3.13, versions fixées dans `requirements.txt` | Même résultat sur un autre ordinateur |
| Services | Kafka, TimescaleDB et Grafana dans Docker | Rien à installer directement dans Windows |
| Tests | `pytest`, lancés par GitHub Actions à chaque envoi | Une erreur se voit tout de suite |
| Licence du code | MIT | Réutilisation libre. Les données gardent leur licence CC BY 4.0 |

- **Kafka** transporte les mesures d'un programme à l'autre, dans l'ordre d'arrivée.
- **TimescaleDB** est une base PostgreSQL adaptée aux mesures datées.
- **Grafana** affiche les courbes et les alertes dans le navigateur.

Le script `src/verifier_poste.py` contrôle le PC, Docker et les bibliothèques.

## La mémoire suffit-elle ?

Oui pour les trois services ensemble, à condition de libérer de la mémoire dans Windows avant de les lancer.

Mesure du 30 décembre 2026 sur un PC portable (Intel Core i5-13420H, 15,7 Go de mémoire, dont 8,2 Go accessibles à Docker). La charge est de 1,5 million de lignes de 15 valeurs tirées au hasard, soit la taille du vrai jeu de données, écrites dans la base pendant que Kafka recevait 1,5 million de messages.

| Service | Version | Limite fixée | Au repos | Maximum relevé en charge |
|---|---|---|---|---|
| Kafka | 4.4.0 | 1 Go | 293 Mo | 384 Mo |
| TimescaleDB | 2.32.3 (PostgreSQL 17) | 1 Go | 48 Mo | 328 Mo |
| Grafana | 13.4.1 | 0,5 Go | 259 Mo | 275 Mo |
| **Total** | | **2,5 Go** | **601 Mo** | **environ 1 Go** |

Aucun service n'a été arrêté par manque de mémoire. L'écriture des 1,5 million de lignes a pris 24 secondes.

Le point fragile est Windows : il ne restait que 0,55 Go libres pendant le test, avec un navigateur et un éditeur de code ouverts. Le navigateur occupait à lui seul 3,7 Go.

Ce que cette mesure ne couvre pas : FastAPI, MLflow, Streamlit et l'apprentissage des modèles n'étaient pas lancés. La mémoire sera mesurée de nouveau avec le système complet.

## Conséquences pour la suite

1. Garder ces limites de mémoire dans Docker Compose, le fichier qui lance tous les services d'un coup.
2. Entraîner les modèles quand Kafka, TimescaleDB et Grafana sont arrêtés.
3. Fermer les onglets du navigateur inutiles avant une démonstration.
4. Utiliser le port 5435 pour la base, car 5432, 5433 et 5434 servent à d'autres projets sur ce PC.
