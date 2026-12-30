# Analyse des fausses alertes

Pendant le test, les quatre méthodes ont donné 66 fausses alertes, regroupées ici en 19 moments. « Fausse » veut dire qu'aucune panne n'était déclarée. Mais le compresseur avait peut-être vraiment un problème. La question est donc la même pour chaque alerte : **un technicien aurait-il eu raison de se déplacer ?**

## La réponse courte

| Verdict | Règle simple | Carte EWMA | Isolation Forest | Autoencodeur | Total |
|---|---|---|---|---|---|
| Justifiée | 7 | 8 | 15 | 10 | **40** |
| Non justifiée | 4 | 5 | 8 | 4 | **21** |
| Impossible à dire | 1 | 1 | 2 | 1 | **5** |

- **40 alertes sur 66 ressemblent à une vraie fuite.** La plupart tombent entre le 29 avril et le 3 juin, autour des pannes 1 à 3.
- **Les 21 alertes non justifiées ont trois causes** : le train consomme beaucoup d'air, le compresseur redémarre, ou le signal de remplissage reste à 1 alors que le moteur est arrêté.
- **Le résultat de l'[évaluation](08_evaluation.md) ne change pas.** Les règles fixées avant le test comptent ces 66 alertes comme fausses, et aucune méthode n'est recommandée.

Ces verdicts sont ceux de l'assistant d'IA, à qui l'auteur a confié l'analyse. Aucun rapport de maintenance ne les confirme.

## Comment les verdicts sont donnés

Deux signes ont été relevés pendant les pannes déclarées, puis cherchés partout de la même façon :

- **Signe A, la purge.** Pendant un remplissage normal, `DV_pressure` vaut environ 0. Pendant les pannes 1 à 3, elle reste vers 2 bar : de l'air semble sortir par la purge du sécheur.
- **Signe B, la baisse rapide.** Pendant les repos, la pression baisse au moins 1,5 fois plus vite que d'habitude, comme avant la panne 4.

![Les deux signes, jour par jour](../figures/08_signes_de_fuite.png)

| Verdict | Condition |
|---|---|
| Justifiée | Le signe A dure au moins 30 minutes, ou le signe B au moins 8 heures. Une alerte dans l'heure qui suit la fin d'un signe compte aussi. |
| Non justifiée | Aucun des deux signes, et une autre cause visible |
| Impossible à dire | Les mesures ne suffisent pas pour trancher |

**Ce que montre la figure.** Le signe A est présent le 12 avril, six jours avant la panne 1, puis le 13 mai et du 17 au 23 mai, avant la panne 2. Après la maintenance du 8 juin, il ne revient jamais plus de quelques minutes par jour. Le problème des pannes 1 à 3 a donc peut-être commencé avant les dates déclarées. C'est une hypothèse, pas un résultat.

## Les verdicts

| Fiche | Moment | Alertes | Verdict | Raison |
|---|---|---|---|---|
| [1](#fiche-1) | 29 avril | 3 | justifiée | Signe A : un remplissage de 37 minutes, avec la purge active. Une maintenance est datée du lendemain. |
| [2](#fiche-2) | 13 mai | 4 | justifiée | Signe A : un remplissage de 11,57 heures, la pression reste vers 7,5 bar. |
| [3](#fiche-3) | 17 mai au 21 mai | 16 | justifiée | Signes A et B : la pression baisse deux fois plus vite pendant des jours, puis un remplissage dure 24,70 heures. |
| [4](#fiche-4) | 23 mai | 3 | justifiée | Signes A et B : le même problème continue. |
| [5](#fiche-5) | 25 mai | 2 | justifiée | Signe B : la pression baisse encore 1,6 fois plus vite, quatre jours avant la panne 2. |
| [6](#fiche-6) | 1er juin | 1 | non justifiée | Le train consomme de l'air par à-coups : la courbe descend en marches. |
| [6](#fiche-6) | 1er juin | 2 | justifiée | Signe A : un remplissage de 49 minutes, trois jours après la panne 2. |
| [7](#fiche-7) | 2 juin | 1 | non justifiée | Le signal de remplissage est resté à 1 alors que le moteur était arrêté. |
| [7](#fiche-7) | 3 juin | 2 | justifiée | Signe A : un remplissage d'une heure, deux jours avant la panne 3. |
| [8](#fiche-8) | 12 juin | 1 | non justifiée | Reprise après 15 heures de données figées. La hausse est faible et disparaît le lendemain. |
| [9](#fiche-9) | 18 juin au 19 juin | 3 | justifiée | Signe B : la pression baisse presque deux fois plus vite pendant 25 heures, puis tout redevient normal sans réparation connue. |
| [10](#fiche-10) | 3 juillet | 1 | non justifiée | La vitesse de baisse est normale. Le train consomme de l'air par à-coups. |
| [11](#fiche-11) | 6 juillet | 1 | impossible à dire | La pression baisse plus vite, mais trop peu de temps pour le signe B. |
| [12](#fiche-12) | 8 juillet | 4 | impossible à dire | Les réservoirs se vident jusqu'à 1,2 bar, puis une dizaine de fois à intervalles réguliers : grosse perte d'air ou essai en atelier. |
| [13](#fiche-13) | 10 juillet | 1 | non justifiée | Le train consomme de l'air par à-coups. |
| [14](#fiche-14) | 13 juillet | 3 | justifiée | Signe B : la pression baisse 1,8 fois plus vite pendant 8 heures, deux jours avant la panne 4. |
| [14](#fiche-14) | 14 juillet | 1 | non justifiée | Le signal de remplissage est resté à 1 alors que le moteur était arrêté. |
| [15](#fiche-15) | 16 juillet | 2 | justifiée | Suite de la panne 4 : la pression baisse encore plus vite que d'habitude jusqu'à minuit. La maintenance est datée du même jour. |
| [15](#fiche-15) | 16 juillet | 1 | non justifiée | Le train consomme beaucoup d'air par à-coups. |
| [15](#fiche-15) | 17 juillet | 2 | non justifiée | Remise en marche après un arrêt : le compresseur remplit des réservoirs presque vides. |
| [16](#fiche-16) | 31 juillet | 3 | non justifiée | Le signal de remplissage est resté à 1 alors que le moteur était arrêté. |
| [17](#fiche-17) | 19 août | 3 | non justifiée | Le train consomme beaucoup d'air par à-coups. |
| [18](#fiche-18) | 23 août | 4 | non justifiée | Le train consomme beaucoup d'air par à-coups, après un arrêt de 24 heures. |
| [19](#fiche-19) | 29 août | 2 | non justifiée | Le train consomme de l'air par à-coups. |

## Limites

- **Les signes ont été choisis après l'ouverture du test**, en connaissant les pannes. Il est plus facile de trouver une explication quand on connaît la suite.
- **Celui qui juge a aussi écrit les méthodes.** Un technicien de maintenance pourrait conclure autrement.
- **Le signe B est moins sûr que le signe A.** Il apparaît aussi du 1er au 11 mars et le 2 mai, sans panne déclarée.
- **Ces signes ne peuvent pas améliorer les méthodes ici.** Les ajouter maintenant reviendrait à régler sur le test. Il faudrait de nouvelles données pour les essayer.

## Comment lire une fiche

| Vue | Ce qu'il faut regarder |
|---|---|
| 1. Temps passé à remplir | Monte-t-il un court moment, ou reste-t-il haut pendant des heures ? |
| 2. Vitesse de baisse au repos | Toute la ligne de points monte : l'air part plus vite en continu. Quelques points isolés montent : le train a consommé de l'air par à-coups. |
| 3. Pression | Une courbe lisse et raide, ou en marches d'escalier ? La bande noire montre la purge active, c'est-à-dire le signe A. |

## Deux repères

**Une vraie panne**

![Repère : panne 3](../figures/08_fiches/repere_panne.png)

**Des jours calmes**

![Repère : jours calmes](../figures/08_fiches/repere_calme.png)

## Les 19 fiches

### Fiche 1

![Fiche 1 : 29 avril](../figures/08_fiches/01.png)

### Fiche 2

![Fiche 2 : 13 mai](../figures/08_fiches/02.png)

### Fiche 3

![Fiche 3 : 17 mai au 21 mai](../figures/08_fiches/03.png)

### Fiche 4

![Fiche 4 : 23 mai](../figures/08_fiches/04.png)

### Fiche 5

![Fiche 5 : 25 mai](../figures/08_fiches/05.png)

### Fiche 6

![Fiche 6 : 1er juin](../figures/08_fiches/06.png)

### Fiche 7

![Fiche 7 : 2 juin au 3 juin](../figures/08_fiches/07.png)

### Fiche 8

![Fiche 8 : 12 juin](../figures/08_fiches/08.png)

### Fiche 9

![Fiche 9 : 18 juin au 19 juin](../figures/08_fiches/09.png)

### Fiche 10

![Fiche 10 : 3 juillet](../figures/08_fiches/10.png)

### Fiche 11

![Fiche 11 : 6 juillet](../figures/08_fiches/11.png)

### Fiche 12

![Fiche 12 : 8 juillet](../figures/08_fiches/12.png)

### Fiche 13

![Fiche 13 : 10 juillet](../figures/08_fiches/13.png)

### Fiche 14

![Fiche 14 : 13 juillet au 14 juillet](../figures/08_fiches/14.png)

### Fiche 15

![Fiche 15 : 16 juillet au 17 juillet](../figures/08_fiches/15.png)

### Fiche 16

![Fiche 16 : 31 juillet](../figures/08_fiches/16.png)

### Fiche 17

![Fiche 17 : 19 août](../figures/08_fiches/17.png)

### Fiche 18

![Fiche 18 : 23 août](../figures/08_fiches/18.png)

### Fiche 19

![Fiche 19 : 29 août](../figures/08_fiches/19.png)

Données : [08_verdicts.csv](resultats/08_verdicts.csv), [08_signes_par_jour.csv](resultats/08_signes_par_jour.csv), [08_moments.csv](resultats/08_moments.csv).
