# Explorer les données

**Le fonctionnement normal change au fil des mois, et certaines journées dites normales ne le sont pas.** Une méthode réglée seulement sur février sonnerait sans arrêt en été.

![Données disponibles, part du temps en charge et température d'huile](../figures/02_exploration.png)

## Le temps

| Mesure | Résultat |
|---|---|
| Lignes | 1 516 948, du 1er février au 1er septembre 2020 |
| Écart entre deux mesures | 10 secondes (99,98 % des écarts sont entre 9 et 13 s) |
| Trous de plus d'une minute | 331, soit 909,5 heures et 17,8 % du temps |
| Trou le plus long | 48 heures |
| Séquences figées | 9, soit 170,6 heures |
| Valeurs vides, dates en double | aucune |

Une **séquence figée** est une suite de lignes où les 7 capteurs analogiques répètent exactement les mêmes nombres. Les lignes existent, mais elles ne mesurent plus rien. La séparation est nette : ailleurs, une répétition ne dépasse jamais 2 lignes, et la plus courte séquence figée en compte 148.

**Conséquence pour la panne 1.** Les données sont figées du 17 avril à 9 h 20 au 18 avril à 0 h 18, et la panne commence officiellement le 18 avril à 0 h. Aucune méthode ne peut donc donner l'alerte dans les 14 heures et 40 minutes qui la précèdent.

## Le comportement réel du compresseur

Mesuré avant le 18 avril, sans les séquences figées.

| | Valeur des articles | Valeur mesurée (médiane) |
|---|---|---|
| Pression au début du remplissage | 8,2 bar | 8,07 bar |
| Pression à la fin du remplissage | 10,2 bar | 10,12 bar |
| Courant à l'arrêt | 0 A | 0,04 A |
| Courant à vide | 4 A | 3,79 A |
| Courant en charge | 7 A | 5,91 A |

Le compresseur est à l'arrêt 62,7 % du temps, à vide 25,2 % et en charge 12,1 %.

Trois signaux sont à lire avec prudence :

- **`COMP` et `MPG`** sont identiques, et valent 0 en charge. L'ordre de démarrer se lit donc sur le 0, à l'inverse de la description de `MPG`.
- **`Oil_level`** vaut 1 pendant 99,9 % du temps. Selon la fiche, 1 signifie « huile trop basse ». Le sens est sans doute inversé dans le fichier.
- **`LPS`**, l'alarme de pression basse, sonne surtout au redémarrage : 93 % de ses lignes tombent dans les 30 minutes après un trou. L'explication probable est que les réservoirs se vident quand le train est éteint.

## Le fonctionnement normal change-t-il ?

Oui. Médianes des journées de chaque période, loin des pannes :

| Période | Temps en charge | Température d'huile | Remplissages par jour |
|---|---|---|---|
| 1er au 28 février | 6,1 % | 56,3 °C | 42 |
| 1er au 12 mars | 16,3 % | 65,3 °C | 71 |
| 13 mars au 17 avril | 9,5 % | 59,2 °C | 50 |
| 1er au 21 mai | 8,6 % | 57,1 °C | 44 |
| 9 juin au 7 juillet | 12,7 % | 65,5 °C | 71 |
| 17 juillet au 31 août | 12,4 % | 65,3 °C | 66 |

- **Un saut le 1er mars.** Il suit un trou de 28 heures. Au même moment, `Caudal_impulses` passe à 0, et y reste jusqu'au 11 mars. Un article donne le 12 mars 2020 comme début de la collecte : un changement de matériel autour de ces dates est possible, sans preuve.
- **Après les réparations.** Le niveau est plus haut après la maintenance du 8 juin qu'en mai, et ne bouge presque pas après celle du 16 juillet. Rien ne montre que la réparation est la cause : la chaleur de l'été ou un usage différent du train peuvent aussi l'expliquer.

## Des journées suspectes, sans panne déclarée

Avant le 18 avril, le temps en charge dépasse 35 % sur quatre journées, contre une médiane de 6 à 16 % selon la période.

| Jour | Temps en charge | Température d'huile |
|---|---|---|
| 12 mars | 58,1 % | 73,6 °C |
| 28 mars | 37,9 % | 66,0 °C |
| 29 mars | 100 % | 76,4 °C |
| 12 avril | 63,9 % | 74,0 °C |

Ces journées peuvent être des fuites non signalées, des essais ou un usage inhabituel. Les données ne permettent pas de le dire.

## Ce que cela change pour la suite

Quatre questions à trancher dans le cahier des charges :

1. Comment suivre un fonctionnement normal qui change, sans s'habituer à une fuite lente ?
2. Que faire des journées suspectes dans l'apprentissage et le réglage ?
3. Que doit afficher l'outil quand les données manquent ou sont figées ?
4. Comment juger la panne 1, précédée de 14 heures 40 sans mesure utile ?

## Ce qui a été ouvert de la période de test

- La qualité des données (trous et séquences figées), sur tout le fichier.
- Les médianes de trois périodes sans panne, choisies d'après les dates avant de regarder les valeurs : jamais dans les 7 jours avant une panne, ni avant la fin de la maintenance qui la suit.

Pour préparer ces médianes, l'assistant IA a aussi affiché le détail par jour de ces trois périodes. Des journées inhabituelles y existent. Elles ne sont pas décrites ici et ne doivent servir à aucun réglage. Les capteurs pendant les pannes n'ont pas été étudiés.

Résultats complets : [02_exploration.json](resultats/02_exploration.json), [02_jours.csv](resultats/02_jours.csv), [02_blocs.csv](resultats/02_blocs.csv), [02_trous.csv](resultats/02_trous.csv), [02_sequences_figees.csv](resultats/02_sequences_figees.csv), [02_capteurs.csv](resultats/02_capteurs.csv).
