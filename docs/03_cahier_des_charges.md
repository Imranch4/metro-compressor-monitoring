# Cahier des charges

Ces règles sont fixées le 30 décembre 2026, avant de créer la moindre méthode. Elles sont écrites dans [config/regles.yaml](../config/regles.yaml), que tous les programmes lisent. Les quatre méthodes suivent exactement les mêmes.

## Pour qui, et pour quoi faire

L'outil s'adresse à une équipe de maintenance. Quand il donne une alerte, un technicien se déplace pour chercher une fuite d'air. L'outil ne dit pas quelle pièce est en cause, et ne surveille pas les autres types de panne.

## Ce qu'est une alerte

- **Une alerte = un déplacement.** Si la méthode continue de sonner, on compte une nouvelle alerte au plus toutes les 24 heures. Une méthode qui sonne sans arrêt compte donc sept fausses alertes par semaine, pas une seule.
- **Seulement avec le passé.** À un instant donné, la méthode n'utilise que les mesures déjà reçues.
- **Pas d'alerte sans mesure fiable.** Si les données manquent ou sont figées, l'outil affiche « données indisponibles ». Après un trou de plus de 10 minutes ou une séquence figée, il attend 30 minutes : au redémarrage, la pression est souvent basse sans qu'il y ait de fuite.

## Ce qu'est une bonne alerte

![Jugement d'une alerte selon son heure d'arrivée](../figures/03_jugement_des_alertes.png)

| Moment de la première alerte | Jugement |
|---|---|
| Dans les 24 h avant le début déclaré | **Prédite** |
| Pendant la panne, au moins 2 h avant la fin | **Détectée à temps** |
| Pendant la panne, moins de 2 h avant la fin | Détectée trop tard |
| Aucune alerte | Manquée |

Une alerte est **utile** dans les deux premiers cas. Une prédiction et une détection sont toujours comptées séparément.

Le délai de 2 heures vient du besoin exprimé par le métro de Porto : être prévenu au moins deux heures avant que le train ne puisse plus rouler ([Veloso et al., 2022](https://doi.org/10.1038/s41597-022-01877-3)). L'heure exacte de ce moment n'est pas publiée. Nous prenons la fin déclarée de la panne, ce qui est une approximation.

Après une panne, une période **neutre** va jusqu'à la maintenance si sa date est connue (pannes 3 et 4), sinon pendant 24 heures. La maintenance du 30 avril pourrait suivre la panne 1, sans certitude : le résultat sera aussi donné avec cette variante.

## Les fausses alertes

**Limite : une fausse alerte toutes les 2 semaines.** Une fausse alerte est une alerte hors des périodes du schéma, même si la journée paraît anormale.

| Période | Semaines surveillées | Fausses alertes permises |
|---|---|---|
| Réglage | 3,47 | 1 |
| Test | 13,35 | 6 |

Les semaines surveillées ne comptent que les moments où une alerte est possible, hors pannes et jours suspects. Une semaine vaut 168 heures.

**Règle de réglage :** pour chaque méthode, on garde le seuil le plus sensible qui respecte la limite sur la période de réglage.

**Ce que cette limite ne garantit pas.** 3,47 semaines, c'est court. Même avec zéro alerte au réglage, le vrai rythme peut encore atteindre 0,86 par semaine (au niveau de confiance de 95 %). Une méthode bien réglée peut donc dépasser la limite pendant le test.

**Le jeu du hasard.** Une méthode qui sonne au hasard, à la limite permise, trouverait en moyenne 0,48 panne sur 4. Trouver une seule panne ne prouve donc presque rien.

## Les coûts

Aucun coût réel n'est publié. On compte donc en « déplacements inutiles » :

| Événement | Coût |
|---|---|
| Fausse alerte | 1 |
| Panne manquée ou détectée trop tard | 10 |

Ne rien installer coûterait 40 (4 pannes manquées). Six fausses alertes coûtent 6, moins qu'une seule panne manquée. Le coût de 10 est une hypothèse : le classement des méthodes sera refait avec 5, 20 et 50, pour voir s'il change.

## Les données particulières

| Cas | Règle |
|---|---|
| Jours suspects (12, 28 et 29 mars, 12 avril) | Écartés de l'apprentissage et du réglage. Leurs alertes sont listées à part. |
| Jours étranges pendant le test | Rien n'est écarté : une alerte y compte comme fausse. L'analyse à la main dira ensuite si elle semblait justifiée. |
| 17 avril | Écarté du réglage : il tombe dans les 24 h avant la panne 1. |
| Panne 1 | Jugée comme les autres. Les données sont figées de 9 h 20 la veille à 0 h 18 : une prédiction n'était possible qu'avant. |
| Fonctionnement normal qui change | La référence peut suivre l'évolution, avec les mesures passées seulement. Sa vitesse se choisit sur la période de réglage, jamais sur le test. |

## Comment choisir la méthode recommandée

1. Une méthode qui dépasse la limite de fausses alertes sur le test n'est pas recommandée.
2. Entre les deux méthodes simples, la meilleure est celle qui a le plus de pannes utiles, puis le coût le plus bas.
3. Une méthode d'IA n'est recommandée que si elle fait mieux que cette méthode simple : au moins une panne utile de plus, ou le même nombre avec au moins 2 heures d'avance sur 2 pannes ou plus.
4. Sinon, la méthode simple est recommandée, et c'est écrit clairement.

Les résultats sont donnés panne par panne, sans pourcentage.

## Les objectifs

| Objectif | Valeur |
|---|---|
| Pannes avec une alerte utile | au moins 3 sur 4 |
| Fausses alertes sur le test | au plus 0,5 par semaine |
| Temps entre une mesure et son alerte à l'écran | moins de 10 secondes, l'écart entre deux mesures |
| Mesures perdues ou comptées deux fois | 0 |
| Écart entre le score en temps réel et le calcul classique | moins de 0,000000001 |

Un objectif manqué sera écrit comme tel dans le README.

## Ce que nous savions déjà en fixant ces règles

L'exploration a montré que le fonctionnement normal change en été, donc dans la période de test. C'est la raison pour laquelle une référence qui évolue est autorisée. Aucun capteur n'a été étudié pendant les pannes.

## Modifications

Aucune règle n'a été modifiée. Deux précisions ont été ajoutées le 30 décembre 2026, avant l'ouverture de la période de test, pour des cas non prévus dans le choix de la méthode recommandée :

| Cas | Précision |
|---|---|
| Les deux méthodes simples dépassent la limite de fausses alertes | L'IA doit quand même battre la meilleure des deux. Sinon, aucune méthode n'est recommandée. |
| Une méthode coûte autant ou plus que ne rien installer | Elle n'est pas recommandée. |
