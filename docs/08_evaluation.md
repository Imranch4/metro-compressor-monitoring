# Évaluation finale

Les quatre méthodes ont été jugées sur la période du 18 avril au 31 août 2020, qui contient les 4 pannes. Le programme d'évaluation a été [enregistré avant](https://github.com/Imranch4/metro-compressor-monitoring/commit/4807dc3) d'ouvrir cette période. Les seuils et les modèles n'ont pas changé depuis.

![Alertes des quatre méthodes pendant la période de test](../figures/08_evaluation.png)

## La réponse courte

- **Les quatre méthodes trouvent les 4 pannes** : trois pendant la panne, une avant.
- **Aucune ne respecte la limite de fausses alertes** : 12 à 25, pour 6 permises. L'objectif est manqué.
- **L'IA ne détecte pas plus tôt que la règle simple**, sauf 15 minutes gagnées sur la panne 2.
- **Aucune méthode n'est donc recommandée en l'état**, selon les règles fixées dans le [cahier des charges](03_cahier_des_charges.md).

## Panne par panne

Temps entre le début déclaré de la panne et la première alerte :

| Panne | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur | Jugement |
|---|---|---|---|---|---|
| 1 (18 avril) | **1 h 24 après** | 2 h 00 après | 2 h 00 après | 2 h 00 après | détectée à temps |
| 2 (29 mai) | 45 min après | 1 h 30 après | **30 min après** | **30 min après** | détectée à temps |
| 3 (5 juin) | **49 min après** | 2 h 00 après | 1 h 00 après | 1 h 00 après | détectée à temps |
| 4 (15 juillet) | **15 h 14 avant** | 11 h 30 avant | 13 h 30 avant | 13 h 30 avant | prédite |

- **Pannes 2 et 3 : la fuite est brutale.** Le compresseur remplit 7 à 19 % du temps pendant la journée d'avant, puis 100 % en une ou deux heures. Ces méthodes ne pouvaient que la détecter, pas la prédire.
- **Panne 4 : la fuite grandit lentement.** Le compresseur passe à 36 % du temps dès minuit, puis à 65 % juste avant le début déclaré, à 14 h 30. C'est la seule prédiction du projet.
- **Panne 1 : les données sont figées** jusqu'à 0 h 18. Une alerte n'était de nouveau possible qu'une demi-heure plus tard.
- **L'avance de la règle vient en partie de son rythme.** Elle juge toutes les 10 secondes, les trois autres méthodes une fois par heure.

## Les fausses alertes

| | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur |
|---|---|---|---|---|
| Fausses alertes, pour 6 permises | **12** | 14 | 25 | 15 |
| Par semaine, pour 0,5 permise | **0,90** | 1,05 | 1,87 | 1,12 |
| Pannes qu'une méthode au hasard trouverait au même rythme | 0,82 | 0,94 | 1,49 | 0,99 |

- **Les 66 fausses alertes tombent sur 19 moments seulement.** Pour 12 d'entre eux, qui regroupent 55 alertes, au moins trois méthodes sur quatre sonnent. Le problème semble donc venir surtout de moments inhabituels, pas d'une méthode en particulier.
- **Le réglage était trop court.** Toutes les méthodes donnaient une seule fausse alerte en 3,47 semaines. Ce risque était noté [avant le test](06_methodes_simples.md).
- **Trouver 4 pannes sur 4 n'est pas un hasard** : même au rythme de la méthode qui sonne le plus, le hasard en trouverait 1 ou 2.

**Certaines étaient peut-être justifiées.** L'[analyse des fausses alertes](08_fausses_alertes.md) trouve des signes de fuite pour 40 alertes sur 66, surtout autour des pannes 1 à 3. Aucun rapport de maintenance ne le confirme, et les comptes ci-dessus ne changent pas.

## Les coûts

| En déplacements inutiles | Ne rien installer | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur |
|---|---|---|---|---|---|
| Coût total | 40 | **12** | 14 | 25 | 15 |

Aucune panne n'est manquée, donc ce classement reste le même si une panne manquée coûte 5, 20 ou 50.

**Que faire de ce résultat ?** Une équipe qui accepterait environ une fausse alerte par semaine devrait prendre la règle simple : elle en donne le moins, et l'IA n'atteint pas le gain demandé (une panne de plus, ou 2 heures d'avance sur 2 pannes). Avec la limite choisie, il faudrait d'abord réduire les fausses alertes, puis refaire un test sur de nouvelles données.

## Vérifications

- **Rien n'a été réglé après l'ouverture.** Le programme refuse de continuer si les alertes d'avant le test ne sont pas exactement celles déjà publiées.
- **Comme en direct.** Les quatre méthodes ont été rejouées une mesure à la fois sur tout le fichier. Les alertes sont identiques.
- **Avec la maintenance du 30 avril** : si elle suit la panne 1, trois méthodes ont une fausse alerte de moins (13, 24 et 14). La règle simple reste à 12, et la conclusion ne change pas.

## Limites

- **Quatre pannes, un seul compresseur.** Un autre train pourrait donner un autre classement.
- **Les dates des pannes viennent des rapports de maintenance.** Le vrai début d'une fuite peut être plus ancien que le début déclaré.
- **La fin de la période neutre est approximative.** La maintenance de la panne 4 est datée du 16 juillet, sans heure. Deux alertes données cette nuit-là, à 0 h 09 et à 1 h 00, comptent comme fausses.
- **La période de test ne peut plus servir.** Toute nouvelle version des méthodes devra être jugée sur d'autres données.

Résultats complets : [08_evaluation.json](resultats/08_evaluation.json), [08_alertes.csv](resultats/08_alertes.csv), [08_heures.csv](resultats/08_heures.csv), [08_moments.csv](resultats/08_moments.csv).
