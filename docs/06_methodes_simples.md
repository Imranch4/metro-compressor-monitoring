# Les deux méthodes simples

Ces deux méthodes servent de point de comparaison. Un modèle d'IA ne sera recommandé que s'il fait mieux qu'elles.

![Ce que regardent les deux méthodes avant le test](../figures/06_methodes_simples.png)

## Méthode 1 : la règle simple

Elle sonne dans deux cas :

1. **Le compresseur ne s'arrête plus** : un remplissage dure depuis plus de 60 minutes, contre environ 2 d'habitude.
2. **Il se repose trop peu** : ses 5 derniers repos durent tous moins de 11 minutes, contre environ 25 d'habitude.

Le premier signe couvre le piège trouvé à l'étape précédente : une grosse fuite empêche le cycle de se terminer. Le second demande cinq repos courts de suite, donc un seul gros freinage ne suffit pas.

## Méthode 2 : la carte de contrôle EWMA

EWMA veut dire « moyenne mobile à poids exponentiels ». Chaque heure :

1. On calcule la part du temps passée à remplir les réservoirs. Si le compresseur ne s'arrête plus, elle vaut 100 %.
2. On met à jour une moyenne où la dernière heure pèse 30 %. Les heures anciennes s'effacent peu à peu.
3. On compare cette moyenne aux 28 derniers jours. La carte sonne si elle dépasse le milieu de plus de 15 fois l'écart habituel.

Sur la période de réglage, cela revient à sonner quand le compresseur remplit plus de 31,66 % du temps en moyenne, contre environ 9 % d'habitude.

Le poids de 30 % a été fixé avant le réglage. Le [manuel de statistiques du NIST](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm) conseille le plus souvent 20 à 30 %. Le milieu est une médiane, qui résiste à quelques journées anormales.

**Après une interruption**, la carte attend une heure complète avant de juger. Sinon, elle jugerait le matin avec les mesures de la veille.

## Comment les seuils ont été choisis

La façon de choisir vient du [cahier des charges](03_cahier_des_charges.md) : garder le seuil le plus sensible qui ne dépasse pas **une fausse alerte** sur la période de réglage. Un programme essaie les valeurs et applique cette règle, sans intervention.

**Remplissage en cours**

| Seuil | 5 min | 10 min | 20 min | 30 min | **60 min** | 240 min | 300 min |
|---|---|---|---|---|---|---|---|
| Fausses alertes au réglage | 9 | 4 | 3 | 2 | **1** | 1 | 0 |

**Repos**, une fois le premier seuil fixé

| Seuil | 20 min | 18 min | 12 min | **11 min** | 5 min |
|---|---|---|---|---|---|
| Fausses alertes au réglage | 3 | 2 | 2 | **1** | 1 |

**Carte EWMA** : pour chaque référence, la limite la plus sensible permise. On garde la référence qui sonne au niveau le plus bas.

| Référence | Limite, en écarts habituels | Sonne en moyenne au-dessus de |
|---|---|---|
| Février à mi-mars, fixe | 25 | 34,85 % du temps |
| 7 derniers jours | 40 | 58,64 % |
| 14 derniers jours | 40 | 63,98 % |
| **28 derniers jours** | **15** | **31,66 %** |

## Résultat avant le test

| Alertes | Permises | Règle simple | Carte EWMA |
|---|---|---|---|
| Réglage (16 mars au 16 avril) | 1 | 1 | 1 |
| Apprentissage (février à mi-mars) | 2 | **4** | **7** |
| Jours suspects, comptés à part | | 4 | 3 |

- **La seule fausse alerte du réglage** est la même pour les deux : le 27 mars, un remplissage de 4,43 heures. Aucune panne n'est déclarée ce jour-là, elle compte donc comme fausse.
- **Les deux méthodes dépassent la limite sur la période d'apprentissage.** Toutes ces alertes tombent entre le 1er et le 11 mars, quand le compresseur travaillait beaucoup plus. Les seuils n'ont pas été durcis, car le cahier des charges les règle sur une autre période.
- **Conséquence probable :** si une période aussi chargée revient pendant le test, les deux méthodes donneront trop de fausses alertes.

Ces chiffres ne disent pas si les méthodes trouvent les pannes. La période de test n'a pas été lue.

## Vérifications

- **Comme en direct.** Les deux méthodes ont été rejouées une mesure à la fois, sans connaître la suite. Les alertes sont identiques.
- **Un compte corrigé pendant le réglage.** La première version retirait les jours suspects avant de compter. Une alerte encore active à minuit devenait alors une nouvelle alerte le lendemain. Le compte suit maintenant le cahier des charges : une nouvelle alerte au plus toutes les 24 heures, sans coupure.
- **Un défaut corrigé pendant le réglage.** La carte sonnait le 30 mars au matin à cause des mesures de la veille, d'où l'attente d'une heure complète.
- **Une liste allongée.** Les limites essayées pour la carte s'arrêtaient d'abord à 40. Une référence n'y trouvait aucune valeur permise, la liste va donc jusqu'à 200.

## Limites

- **Tout repose sur un seul événement**, celui du 27 mars. Avec 3,47 semaines de réglage, les seuils restent fragiles.
- **La carte juge une fois par heure.** Son alerte peut arriver jusqu'à une heure après le signe.
- **Une référence qui évolue peut s'habituer** à une fuite très lente, étalée sur plusieurs semaines.
- **L'écart habituel est petit**, c'est pourquoi la limite paraît énorme. Les heures ne sont pas indépendantes : les limites classiques des manuels (autour de 3) donneraient 5 fausses alertes au réglage.

Résultats complets : [06_reglage.json](resultats/06_reglage.json), [06_alertes.csv](resultats/06_alertes.csv), [06_heures.csv](resultats/06_heures.csv).
