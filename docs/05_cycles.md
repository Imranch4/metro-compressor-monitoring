# Les cycles du compresseur

![De vrais cycles et leur évolution](../figures/05_cycles.png)

## Un cycle, deux phases

1. **Le remplissage.** Le compresseur envoie de l'air, et la pression monte de 8,07 à 10,12 bar.
2. **Le repos.** Le train consomme l'air, et la pression redescend. Pendant les 406 premières secondes, en médiane, le moteur tourne encore à vide, puis il s'arrête.

Un cycle va du début d'un remplissage au début du suivant.

## Ce qui est mesuré sur chaque cycle

| Mesure | Ce qu'elle raconte |
|---|---|
| Durée du remplissage | Le temps de marche utile. Il s'allonge si une partie de l'air s'échappe. |
| Durée du repos | Elle raccourcit si l'air part plus vite. |
| Part du temps en charge | Le remplissage divisé par le cycle entier |
| Vitesse moyenne de baisse | Tout l'air consommé pendant le repos |
| Vitesse médiane de baisse | La baisse de fond, sans les à-coups des freins ou de la suspension |
| Remplissage en cours | Depuis combien de temps le compresseur remplit, même si le cycle n'est pas fini |

## Comment les cycles sont repérés

Le signal `DV_eletric` dit quand le compresseur remplit les réservoirs. Trois précautions :

- **Les coupures.** Dans 7 % des cycles, le remplissage s'interrompt quelques secondes puis reprend. Un repos de moins de 60 secondes est donc compté comme une coupure, pas comme un vrai repos.
- **Les trous et les valeurs figées.** Le cycle en cours est abandonné, car sa durée serait fausse.
- **Les doubles.** Une mesure déjà reçue est ignorée.

**Le contrôle avec SciPy.** SciPy est une bibliothèque de calcul scientifique. Sa fonction `find_peaks` cherche les sommets de la pression, sans regarder le signal électrique. Les deux façons de faire sont donc indépendantes. Avant le 18 avril, 99,94 % des 3 240 cycles finissent leur remplissage à moins de 60 secondes d'un sommet. SciPy trouve 3 384 sommets, un peu plus que de cycles, car les cycles coupés par un trou ne sont pas gardés.

**Le même code en direct.** Le programme reçoit les mesures une par une, comme en temps réel. Sa mémoire peut être enregistrée puis relue, sans changer le résultat.

## Ce que montrent les cycles avant le test

Médianes par période :

| Période | Cycles | Remplissage | Repos | Vitesse médiane de baisse |
|---|---|---|---|---|
| 1er au 28 février | 1 133 | 109 s | 1 734 s | 0,048 bar/min |
| 1er au 12 mars | 726 | 139 s | 961 s | 0,096 bar/min |
| 13 mars au 17 avril | 1 381 | 139 s | 1 457 s | 0,072 bar/min |

Le saut du 1er mars se voit partout : la pression baisse deux fois plus vite et les repos sont presque deux fois plus courts. Ce changement ressemble à une petite fuite, mais aucune panne n'est déclarée, et un usage différent du train donnerait la même image.

## Le piège des cycles terminés

Un remplissage dure d'habitude environ 2 minutes. Certains jours, l'un d'eux dure des heures :

| Jour | Plus long remplissage | Cycles terminés dans la journée |
|---|---|---|
| 6 mars | 1,29 h | 73 |
| 12 mars (suspect) | 11,56 h | 20 |
| 27 mars | 4,43 h | 44 |
| 28 mars (suspect) | 1,45 h | 16 |
| 29 mars (suspect) | 20,73 h | 0 |
| 12 avril (suspect) | 11,76 h | 17 |

Le 29 mars, le compresseur ne s'arrête jamais : aucun cycle ne se termine. Le 12 mars et le 12 avril, la médiane des cycles terminés reste normale, alors qu'un remplissage a duré plus de 11 heures. **Une méthode qui attend la fin du cycle ne verrait donc rien, ou trop tard.** C'est la raison du « remplissage en cours ».

Le 27 mars a un remplissage de 4,43 heures, mais il ne fait pas partie des jours suspects fixés dans le cahier des charges. La liste n'est pas modifiée : elle a été décidée avant.

## Limites

- **Une mesure toutes les 10 secondes.** Une durée est connue à environ 10 secondes près, soit 8 % d'un remplissage de 2 minutes.
- **La vitesse médiane avance par petits paliers** d'environ 0,012 bar/min, car la pression est arrondie à 0,002 bar.
- **Les cycles de la période de test** sont calculés sur le PC, mais ni affichés ni étudiés.

Résultats complets : [05_cycles.json](resultats/05_cycles.json), [05_cycles_par_bloc.csv](resultats/05_cycles_par_bloc.csv), [05_cycles_par_jour.csv](resultats/05_cycles_par_jour.csv).
