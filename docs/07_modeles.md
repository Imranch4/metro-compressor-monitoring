# Les deux modèles d'IA

Ces modèles apprennent le fonctionnement normal, puis donnent un **score d'anomalie** : plus il est haut, plus l'heure est étrange. Aucun ne connaît les pannes.

![Scores des deux modèles avant le test, et fuite simulée](../figures/07_modeles.png)

## Ce que les modèles reçoivent

Chaque heure est résumée en 15 nombres : la moyenne et la variation des 7 capteurs analogiques, et la part du temps passée à remplir les réservoirs. Les capteurs analogiques sont ceux qui révèlent les fuites d'air ([source 5](01_comprendre_le_compresseur.md)).

Pour une comparaison juste, tout le reste est identique à la [carte EWMA](06_methodes_simples.md) : mêmes heures, même lissage, même attente après une interruption, même limite de fausses alertes.

## Les deux modèles

| | Isolation Forest | Autoencodeur |
|---|---|---|
| Idée | Des arbres coupent les données au hasard. Une heure étrange se retrouve vite seule. | Un petit réseau apprend à recopier les heures normales. Il recopie mal une heure étrange. |
| Taille | 300 arbres | 15 nombres en entrée, 8, puis 2 au centre, 8, puis 15 en sortie |
| Outil | scikit-learn | PyTorch |
| Apprentissage | 852 heures, de février à mi-mars | 804 heures, les deux premiers jours servant de référence |

L'autoencodeur s'arrête d'apprendre quand il ne progresse plus sur des jours mis de côté, un jour sur cinq.

## Choisir sans regarder les pannes

**Le seuil** suit la même règle que les méthodes simples : le plus sensible qui ne dépasse pas une fausse alerte au réglage.

**La variante** est choisie avec une **fuite simulée**. On reprend les vraies heures du réglage, et on les recalcule comme si le compresseur remplissait plus longtemps. On garde la variante qui sonne pour la plus petite augmentation.

| Modèle | Référence | Réglage du modèle | Sonne quand le compresseur remplit plus de |
|---|---|---|---|
| **Isolation Forest** | **février à mi-mars, fixe** | **64 heures par arbre** | **19 % du temps** |
| Isolation Forest | février à mi-mars, fixe | 256 heures par arbre | 21 % |
| Isolation Forest | 28 derniers jours | 64 heures par arbre | 26 % |
| Isolation Forest | 28 derniers jours | 256 heures par arbre | 32 % |
| Autoencodeur | février à mi-mars, fixe | 2 nombres au centre | 37 % |
| Autoencodeur | février à mi-mars, fixe | 4 nombres au centre | 39 % |
| **Autoencodeur** | **28 derniers jours** | **2 nombres au centre** | **35 %** |
| Autoencodeur | 28 derniers jours | 4 nombres au centre | 37 % |

Les huit essais, et huit autres avec des tirages au hasard différents, sont enregistrés avec **MLflow**, un journal qui garde les réglages et les résultats de chaque essai. Avec cinq tirages, le niveau varie peu : de 19 à 21 % pour l'Isolation Forest, de 33 à 35 % pour l'autoencodeur.

## Résultat avant le test

| Alertes | Permises | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur |
|---|---|---|---|---|---|
| Réglage | 1 | 1 | 1 | 1 | 1 |
| Apprentissage | 2 | 4 | 7 | 8 | 2 |
| Jours suspects, comptés à part | | 4 | 3 | 4 | 3 |
| Sonne au-dessus de | | 17,4 % | 31,7 % | 19 % | 35 % |

- **Aucune méthode ne gagne sur les deux tableaux.** Les plus sensibles, la règle simple et l'Isolation Forest, dépassent la limite sur la période d'apprentissage. L'autoencodeur la respecte, mais demande une fuite plus forte pour sonner.
- **La fausse alerte du réglage est la même pour les quatre méthodes** : le 27 mars et son remplissage de 4,43 heures.
- **L'Isolation Forest donne 8 fausses alertes sur des jours qu'il a lui-même appris.** Il trouve étrange le début de mars, très chargé.

Ce tableau ne dit pas quelle méthode trouve les pannes. La période de test n'a pas été lue.

## Vérifications

- **Comme en direct.** Les deux modèles ont été rejoués une mesure à la fois. Les alertes sont identiques.
- **Reproductible.** Avec le même tirage, l'entraînement redonne les mêmes scores.
- **Un défaut corrigé.** L'autoencodeur s'arrêtait à 200 passages sans avoir fini d'apprendre. Il va maintenant jusqu'à 600. La variante choisie est restée la même.

## Limites

- **Peu de données** : environ 850 heures, soit cinq semaines d'un seul compresseur.
- **La fuite simulée est simplifiée.** Elle change le temps de remplissage, pas la pression ni la température. Pour la règle simple, le niveau suppose des repos réguliers.
- **Les seuils des modèles sont réglés plus finement** que celui de la carte EWMA, qui avance par paliers. Cela donne un léger avantage aux modèles.
- **Un score d'anomalie n'est pas un diagnostic.** Une heure étrange n'est pas forcément une fuite.

Résultats complets : [07_modeles.json](resultats/07_modeles.json), [07_alertes.csv](resultats/07_alertes.csv), [07_heures.csv](resultats/07_heures.csv).
