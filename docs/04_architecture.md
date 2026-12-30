# Architecture

![De la mesure à l'alerte](../figures/04_architecture.png)

## Le chemin d'une mesure

1. **Le rejeu** lit le fichier et envoie les mesures une par une, comme si le train roulait. Il peut accélérer le temps.
2. **Kafka** les transporte dans l'ordre et les garde 7 jours. Si le calcul s'arrête, les mesures l'attendent.
3. **FastAPI**, une bibliothèque pour créer un service web en Python, lit chaque mesure, calcule le score et décide s'il faut une alerte.
4. **TimescaleDB** stocke les mesures, les scores et les alertes.
5. **Grafana** lit la base et affiche les courbes et les alertes.

Les quatre services démarrent avec [docker-compose.yml](../docker-compose.yml). Le rejeu et le service de calcul sont décrits dans la page [Temps réel](09_temps_reel.md).

## Les choix importants

### Aucune mesure perdue ni comptée deux fois

Un service peut s'arrêter entre la lecture d'une mesure et son écriture. Deux protections se complètent :

- **Un marque-page dans la base.** Le service écrit la mesure, le score, l'alerte et le numéro du prochain message dans une seule **transaction** : tout est enregistré, ou rien. Au redémarrage, il reprend au numéro noté.
- **Une clé unique.** Une mesure est identifiée par le train et sa date. Si elle arrive deux fois, la base ignore la seconde.

La page [Fiabilité](10_fiabilite.md) le vérifie, en tuant les services pendant le flux.

La mémoire des méthodes est enregistrée dans la même transaction : la mémoire courte (par exemple la moyenne en cours) avec le marque-page, et les 28 derniers jours dans la table `heures`. Sans elle, le calcul repartirait de zéro et les scores seraient différents.

### Le même code pour l'étude et le temps réel

Les fonctions de détection sont écrites une seule fois. L'étude sur tout le fichier et le service en direct les appellent toutes les deux. La page [Temps réel](09_temps_reel.md) vérifie que les scores sont identiques.

### Un seul couloir dans Kafka

Kafka garantit l'ordre à l'intérieur d'une **partition**, un couloir de messages. Avec un seul train, une seule partition suffit. Avec plusieurs trains, chacun aurait la sienne.

### La sécurité

- Les mots de passe sont tirés au hasard par `src/creer_env.py`, et restent dans `.env` sur le PC.
- Les services ne sont ouverts que sur ce PC (`127.0.0.1`).
- Grafana utilise un compte qui peut lire la base, mais pas la modifier.

## Les tables

| Table | Contenu | Clé unique |
|---|---|---|
| `mesures` | Les 15 capteurs, l'heure d'envoi et l'heure d'écriture | train, date |
| `scores` | Score, seuil et statut de chaque méthode, écrits seulement quand ils changent | train, méthode, date |
| `alertes` | Les alertes et les capteurs responsables | train, méthode, date |
| `heures` | Chaque heure résumée en 15 nombres | train, heure |
| `refus` | Les messages impossibles, avec la raison du refus | sujet, partition, numéro |
| `reprise` | Le marque-page et la mémoire des méthodes | sujet, partition |

`mesures` et `scores` sont des **hypertables** : TimescaleDB les découpe en morceaux de 7 jours pour lire vite une période. Le fichier d'origine ne donne pas de fuseau horaire : ses dates sont rangées en UTC, l'heure de référence mondiale.

## Ce qui a été vérifié

Le 30 décembre 2026, avec des mesures inventées (`src/verifier_services.py`) :

| Vérification | Résultat |
|---|---|
| Kafka | 100 messages envoyés puis relus, dans l'ordre |
| TimescaleDB | 200 écritures des mêmes 100 mesures, 100 gardées |
| Compte de Grafana | Lit la base, est refusé quand il essaie de modifier |
| Grafana | Arrive à lire la base |
| Arrêt complet puis redémarrage | Le sujet Kafka et le marque-page sont toujours là |

Mémoire utilisée au repos : 358 Mo pour Kafka, 341 Mo pour Grafana et 85 Mo pour TimescaleDB.

## Ce que cette architecture n'est pas

- **Kafka n'est pas nécessaire pour un seul train.** Une mesure toutes les 10 secondes, c'est très peu. Il sert ici à rejouer les données et à supporter une panne de service, comme avec toute une flotte.
- **Un seul PC, donc pas de secours.** Si le PC tombe en panne, tout s'arrête. Une entreprise utiliserait plusieurs serveurs.
- **Les données sont rejouées**, elles ne viennent pas d'un train en circulation.
