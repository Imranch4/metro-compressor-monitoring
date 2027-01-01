# Périmètre et suite

Ce que le projet couvre, comment lire ses résultats, et ce qui vient ensuite.

## Ce que le projet couvre

- **Un compresseur réel**, suivi pendant sept mois, avec quatre pannes déclarées, toutes des fuites d'air. Un autre train pourrait donner un autre classement des méthodes.
- **Des mesures rejouées comme en direct**, sur un seul PC et avec une seule copie des messages. Un vrai réseau ajouterait du délai et des coupures. Une entreprise garderait trois copies, sur trois machines.
- **Une démo web** qui montre des résultats déjà calculés, avec la panne 3, brutale et facile à voir.

## Comment lire les résultats

| Sujet | À savoir |
|---|---|
| Dates des pannes | Elles viennent des rapports de maintenance. Une fuite a pu commencer avant le début déclaré. La maintenance de la panne 4 est datée du 16 juillet, sans heure : deux alertes de cette nuit-là comptent comme fausses. |
| Réglage | Il dure 3,47 semaines et contient un seul événement, celui du 27 mars. Les modèles ont appris sur environ 850 heures. |
| Comparaison des méthodes | Les seuils des modèles sont réglés plus finement que celui de la carte EWMA, ce qui leur donne un léger avantage. La carte juge une fois par heure et peut s'habituer à une fuite très lente. |
| Fuite simulée | Elle change le temps de remplissage, pas la pression ni la température. |
| Score d'anomalie | Une heure étrange n'est pas forcément une fuite. |
| Analyse des fausses alertes | Les signes ont été choisis après l'ouverture du test, sans l'avis d'un technicien. Le signe B apparaît aussi du 1er au 11 mars et le 2 mai, sans panne déclarée. |
| Précision des durées | Une mesure toutes les 10 secondes, soit 8 % d'un remplissage de 2 minutes. La pression est arrondie à 0,002 bar. |
| Délai d'alerte | Il repose sur quatre alertes par essai. Le délai des mesures repose sur 1 453 valeurs. |
| Essai de coupures | Cinq programmes arrêtés, à cinq moments. La coupure de courant et le disque cassé ne sont pas essayés. Kafka efface ses messages après 7 jours. |

## La suite

1. Régler les méthodes sur une période plus longue, pour réduire les fausses alertes.
2. Essayer la pression de purge comme signe de fuite.
3. Juger la nouvelle version sur d'autres données : la période de test a déjà servi.
