# Fiabilité

**Que se passe-t-il si un service s'arrête brutalement pendant que les mesures arrivent ?** Cinq coupures ont été provoquées pendant un flux de 242 779 vraies mesures. Aucune mesure n'est perdue, aucune n'est comptée deux fois, et les alertes sont les mêmes que sans coupure.

## L'essai

`src/prouver_fiabilite.py` envoie dans Kafka les mesures du 5 mai au 8 juin 2020, qui contiennent les pannes 2 et 3. Pendant l'envoi, il tue des services avec `docker compose kill` : le programme s'arrête net, sans finir son travail. Il les relance 3 secondes plus tard.

| Moment de la coupure | Service tué | Retard rattrapé après |
|---|---|---|
| 10 % du flux | Service de calcul | 9,1 s |
| 30 % du flux | Kafka | 17,8 s |
| 50 % du flux | Base de données | 9,0 s |
| 70 % du flux | Service de calcul | 7,7 s |
| 85 % du flux | Les trois en même temps | 23,3 s |

Le temps va de la coupure au moment où le service a traité tous les messages en attente. Il comprend les 3 secondes d'arrêt.

L'essai ajoute deux pièges : 5 000 mesures envoyées une seconde fois, et 5 messages abîmés.

## Le résultat

La base est comparée, ligne par ligne, à un calcul fait à part, sans Kafka, sans base et sans coupure :

| Table | Lignes attendues | Lignes en base | Perdues | En double | Différentes |
|---|---|---|---|---|---|
| Mesures | 242 779 | 242 779 | 0 | 0 | 0 |
| Scores | 33 496 | 33 496 | 0 | 0 | 0 |
| Alertes | 51 | 51 | 0 | 0 | 0 |
| Heures résumées | 619 | 619 | 0 | 0 | 0 |

Les 5 messages abîmés ont été refusés, sans bloquer les suivants. Les 5 000 mesures répétées n'ont rien changé.

Compter les mesures ne suffirait pas : un service qui oublie sa mémoire peut garder toutes les mesures et donner de mauvais scores. C'est pourquoi les scores et les alertes sont comparés aussi.

## Pourquoi ça marche

1. **Tout ou rien.** Les mesures, les scores, les alertes, la mémoire des méthodes et le numéro du prochain message sont écrits dans une seule transaction. Si le service meurt au milieu, la base annule tout.
2. **Le marque-page est dans la base.** Au redémarrage, le service demande à la base où il en était, puis relit Kafka à partir de là.
3. **Une clé unique par mesure.** Une mesure qui arrive deux fois est ignorée.
4. **Kafka garde les messages 7 jours.** Pendant un arrêt du service, ils attendent.

## Ce qui a été ajouté

- **Les messages impossibles sont refusés** : valeur infinie, capteur « tout ou rien » différent de 0 et 1, date dans le futur, nom de train étrange. Chacun est gardé dans la table `refus`, avec la raison.
- **Le service signale une panne même quand rien n'arrive.** Toutes les 5 secondes, il vérifie que Kafka et la base répondent. Sa page `/sante` a signalé l'arrêt de Kafka en 11 secondes, et celui de la base en 14 secondes.
- **Le service redémarre seul** si son programme s'arrête sur une erreur, mais pas après un arrêt voulu.

## Un test à chaque modification

GitHub Actions refait l'essai à chaque proposition de modification, avec Kafka, la base et le service. Les vraies données ne sont pas dans le dépôt : l'essai utilise 12 jours de mesures inventées (`src/donnees_inventees.py`), avec une fuite, un trou et des valeurs figées. Il échoue si une seule ligne est perdue, en double ou différente.

## Limites

- **Cinq coupures, à cinq moments.** L'essai ne couvre pas tous les instants possibles. La transaction, elle, protège chaque instant.
- **Un programme tué n'est pas une panne de courant.** Le PC est resté allumé. Avec une vraie panne de courant ou un disque cassé, Kafka pourrait perdre ses derniers messages, car il n'y a qu'une seule copie. Une entreprise en garderait trois, sur trois machines.
- **L'envoi n'a pas été coupé.** Pendant l'arrêt de Kafka, le programme de rejeu garde ses messages en mémoire. Dans un vrai train, l'appareil qui envoie les mesures devrait les garder lui aussi.
- **Un arrêt de plus de 7 jours ferait perdre des messages** : Kafka les efface après ce délai.

Résultats complets : [10_fiabilite.json](resultats/10_fiabilite.json).
