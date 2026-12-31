# Temps réel

Les 1 516 948 mesures du fichier ont été rejouées dans Kafka, comme si le train roulait. Un service les a lues une par une, a calculé les scores des quatre méthodes et a écrit les alertes dans la base.

## Les résultats

| Objectif du [cahier des charges](03_cahier_des_charges.md) | Limite | Mesuré |
|---|---|---|
| Temps entre une mesure et son alerte dans Grafana | moins de 10 s | **0,19 s au maximum**, 0,07 s en médiane |
| Écart entre le score en direct et le calcul classique | moins de 0,000000001 | **0,000000000000004 au maximum** |
| Mesures perdues ou comptées deux fois | 0 | **0**, sans panne de service |

Les pannes de service sont testées dans la page [Fiabilité](10_fiabilite.md).

## Le chemin d'une mesure

1. **`src/rejeu.py`** envoie les mesures dans Kafka, à la vitesse choisie. Un trou dans les données ne fait pas attendre plus d'une minute.
2. **`src/service.py`**, le service FastAPI, lit les messages. Quand il est à jour, il traite chaque mesure dès son arrivée. S'il a du retard, il les traite par paquets de 1 000 au plus.
3. **`src/detection.py`** calcule les scores avec le code de l'étude.
4. **`src/ecriture.py`** enregistre tout dans une seule transaction : mesures, scores, alertes, mémoire et numéro du prochain message.

Un message abîmé est refusé et noté dans la table `refus`, sans arrêter le service. Une mesure déjà reçue est ignorée.

## Le délai d'une alerte

Mesuré sur les quatre heures autour du début de la panne 3, rejouées 200 fois plus vite : 1 453 mesures, soit environ 20 par seconde. En vrai, il y en a une toutes les 10 secondes.

| | Délai |
|---|---|
| Une mesure, en médiane | 0,068 s |
| Une mesure, dans 95 % des cas | moins de 0,109 s |
| Une mesure, au maximum | 0,185 s |
| Alerte de la règle simple | 0,098 s |
| Alerte de la carte EWMA | 0,075 s |
| Alerte de l'Isolation Forest | 0,041 s |
| Alerte de l'autoencodeur | 0,041 s |

**Ce que ce délai contient.** Il va de l'envoi dans Kafka jusqu'au moment où Grafana reçoit la réponse de la base. Une seule horloge est utilisée, celle du PC. Il faut y ajouter l'attente du rafraîchissement du tableau de bord : la page [Démonstration](11_demonstration.md) mesure le délai jusqu'à l'écran.

**Ce qu'il ne contient pas.** C'est le temps de calcul et de transport, pas le temps de détection. La règle attend toujours une heure de remplissage avant de sonner, et les trois autres méthodes jugent une fois par heure. Les vrais délais de détection sont dans l'[évaluation](08_evaluation.md).

## Le même résultat que l'étude

Chaque score écrit en direct a été comparé au calcul fait sur tout le fichier :

| Méthode | Mesures avec un score | Écart maximal | Alertes en direct | Identiques à l'étude |
|---|---|---|---|---|
| Règle simple | 1 429 871 | 0 | 29 | oui |
| Carte EWMA | 1 360 201 | 4 × 10⁻¹⁵ | 33 | oui |
| Isolation Forest | 1 377 096 | 1 × 10⁻¹⁶ | 46 | oui |
| Autoencodeur | 1 360 201 | 8 × 10⁻¹⁶ | 29 | oui |

Les écarts viennent des arrondis de l'ordinateur : l'étude tourne sous Windows, le service sous Linux. Le nombre d'alertes comprend celles d'avant la période de test.

## Pourquoi cette alerte ?

Chaque alerte est enregistrée avec les mesures qui l'expliquent, et un repère pour comparer. Pour la panne 3, le 5 juin :

| Méthode | Mesure | Valeur | Repère |
|---|---|---|---|
| Règle simple | remplissage en cours | 60,1 min | 60 min (seuil) |
| Carte EWMA | part du temps en charge, moyenne | 59 % | 12 % d'habitude |
| Isolation Forest | `DV_pressure`, moyenne | 2,11 bar | -0,02 bar d'habitude |
| Autoencodeur | `DV_pressure`, moyenne | 2,11 bar | -0,02 bar d'habitude |

Les deux modèles désignent la pression de purge, le signe retrouvé dans l'[analyse des fausses alertes](08_fausses_alertes.md). L'Isolation Forest ne dit pas quelle mesure l'a alerté : le service montre les plus éloignées de l'habitude.

## Le débit

Sans attente entre les mesures, le service en a traité 5 890 par seconde, avec environ 400 Mo de mémoire. C'est beaucoup plus que nécessaire pour un train. Avec plusieurs trains, chacun aurait son détecteur.

## Un calcul accéléré

L'Isolation Forest prenait 48 ms pour juger une seule heure, à cause des vérifications répétées par scikit-learn pour chacun des 300 arbres. Le même calcul, sans ces vérifications, prend 4,5 ms. Les scores sont exactement les mêmes, et un test le vérifie.

## Limites

- **Les données sont rejouées**, elles ne viennent pas d'un train en circulation. Un vrai réseau ajouterait du délai et des coupures.
- **Tout tourne sur un seul PC**, sans secours.
- **Le délai d'alerte repose sur quatre alertes**, une par méthode. Le délai des mesures repose sur 1 453 valeurs.

Résultats complets : [09_direct.json](resultats/09_direct.json).
