# Usage de l'IA

Ce projet est réalisé avec un assistant de programmation par IA. Ce journal dit, étape par étape, qui a fait quoi.

Au départ, trois parties étaient réservées à l'auteur du projet : écrire la règle simple de détection, choisir et justifier les seuils, analyser à la main les fausses alertes. Les trois ont finalement été confiées à l'assistant, à la demande de l'auteur.

| Étape | Fait par l'assistant | Fait par l'auteur |
|---|---|---|
| 0. Préparation | Dossiers, fichiers de configuration, tests, mesure de la mémoire, textes, commit | Sujet, question, choix des données et des outils, règles d'évaluation, création du dépôt GitHub |
| 1. Comprendre le compresseur | Recherche et lecture des sources, page d'explication, schéma, tests, commit | Choix de l'article de référence (Davari et al., 2021) |
| 2. Explorer les données | Téléchargement, programmes d'exploration, figure, tests, texte, commit | Question posée aux données : le fonctionnement normal change-t-il au fil des mois ou après une réparation ? Séparation par dates |
| 3. Cahier des charges | Proposition des règles, code qui juge les alertes, tests, schéma, texte, commit | Choix de la limite de fausses alertes, du coût d'une panne manquée et du sort des jours suspects |
| 4. Architecture | Schéma, Docker Compose, tables de la base, vérification des services, tests, texte, commit | Choix des outils et du rôle de chacun : Kafka transporte, TimescaleDB stocke, FastAPI calcule, Grafana affiche |
| 5. Signal | Suivi des cycles, contrôle avec SciPy, figure, tests, texte, commit | Choix des trois mesures à suivre : durée des cycles, temps de marche, vitesse de baisse de la pression |
| 6. Méthodes simples | Règle simple, carte EWMA, choix des seuils par une procédure automatique, tests, figure, texte, commit | Choix des deux méthodes, limite de fausses alertes et coûts qui guident le réglage, décision de confier la règle à l'assistant |
| 7. Modèles d'IA | Résumé par heure, entraînement des deux modèles, fuite simulée, suivi des essais avec MLflow, tests, figure, texte, commit | Choix des deux modèles et de MLflow, décision d'ajouter les modèles avant d'ouvrir la période de test |
| 8. Évaluation | Programme d'évaluation écrit avant l'ouverture du test, calcul des résultats, figures, analyse et verdicts des 66 fausses alertes, tests, texte, commit | Décision d'ouvrir le test, décision de confier l'analyse des fausses alertes à l'assistant |
| 9. Temps réel | Rejeu dans Kafka, service FastAPI, conteneur, mémoire enregistrée, mesure du délai, comparaison avec l'étude, tests, texte, commit | Choix du rejeu accéléré, et des deux preuves demandées : délai d'une alerte et scores identiques |
| 10. Fiabilité | Essai qui tue les services, comparaison ligne par ligne, contrôle des messages, test dans GitHub Actions, texte, commit | Choix de la preuve demandée : arrêter un service pendant le flux, et montrer qu'aucune mesure n'est perdue ni comptée deux fois |
| 11. Démonstration | Tableau de bord Grafana, démo Streamlit, vidéo filmée et sous-titrée par un programme, mesure du délai jusqu'à l'écran, tests, texte, commit | Choix des trois supports : tableau de bord avec les capteurs responsables, vidéo de 90 secondes, démo en ligne avec des résultats déjà calculés |
| 12. Documentation | README en français et en anglais, commande unique de lancement et son essai sur une copie neuve, page « Refaire l'étude », tests, texte, commit | Choix du contenu : résultats, objectifs atteints ou non, limites, lancement en une commande, usage de l'IA. Décision de rendre le dépôt public |
