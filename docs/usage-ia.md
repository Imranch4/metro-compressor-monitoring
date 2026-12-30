# Usage de l'IA

Ce projet est réalisé avec un assistant de programmation par IA. Ce journal dit, étape par étape, qui a fait quoi.

Trois parties sont réservées à l'auteur du projet : écrire la règle simple de détection, choisir et justifier les seuils, analyser à la main les fausses alertes. L'assistant y donne le but et des indices, puis corrige.

| Étape | Fait par l'assistant | Fait par l'auteur |
|---|---|---|
| 0. Préparation | Dossiers, fichiers de configuration, tests, mesure de la mémoire, textes, commit | Sujet, question, choix des données et des outils, règles d'évaluation, création du dépôt GitHub |
| 1. Comprendre le compresseur | Recherche et lecture des sources, page d'explication, schéma, tests, commit | Choix de l'article de référence (Davari et al., 2021) |
| 2. Explorer les données | Téléchargement, programmes d'exploration, figure, tests, texte, commit | Question posée aux données : le fonctionnement normal change-t-il au fil des mois ou après une réparation ? Séparation par dates |
| 3. Cahier des charges | Proposition des règles, code qui juge les alertes, tests, schéma, texte, commit | Choix de la limite de fausses alertes, du coût d'une panne manquée et du sort des jours suspects |
| 4. Architecture | Schéma, Docker Compose, tables de la base, vérification des services, tests, texte, commit | Choix des outils et du rôle de chacun : Kafka transporte, TimescaleDB stocke, FastAPI calcule, Grafana affiche |
| 5. Signal | Suivi des cycles, contrôle avec SciPy, figure, tests, texte, commit | Choix des trois mesures à suivre : durée des cycles, temps de marche, vitesse de baisse de la pression |
