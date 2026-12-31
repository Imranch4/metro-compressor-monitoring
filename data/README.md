# Les données : MetroPT-3

Mesures prises sur le compresseur d'air d'un train de métro, de février à août 2020.

| | |
|---|---|
| Source | [UCI Machine Learning Repository, jeu n° 791](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) |
| DOI | [10.24432/C5VW3R](https://doi.org/10.24432/C5VW3R) |
| Auteurs | Narjes Davari, Bruno Veloso, Rita Ribeiro, João Gama |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr) : réutilisation libre si on cite les auteurs |
| Taille annoncée | environ 208 Mo, 1 516 948 lignes, 15 capteurs |

Les données ne sont pas sur GitHub, seulement ce mode d'emploi. Le programme de téléchargement les range dans `data/raw/`.

## Les pannes annoncées par la fiche

| Panne | Début | Fin | Type | Maintenance notée |
|---|---|---|---|---|
| 1 | 18/04/2020 00:00 | 18/04/2020 23:59 | Fuite d'air | aucune |
| 2 | 29/05/2020 23:30 | 30/05/2020 06:00 | Fuite d'air | « 30Apr at 12:00 » |
| 3 | 05/06/2020 10:00 | 07/06/2020 14:30 | Fuite d'air | 08/06 à 16:00 |
| 4 | 15/07/2020 14:30 | 15/07/2020 19:00 | Fuite d'air | 16/07 à 00:00 |

## Télécharger

```powershell
.venv\Scripts\python src\telecharger.py
```

Le programme vérifie l'empreinte du fichier (une suite de caractères qui change si un seul octet change), puis écrit `data/processed/mesures.parquet`, plus rapide à lire.

## Trois points de la fiche, vérifiés dans les données

1. **La fréquence.** La fiche annonce 1 Hz (une mesure par seconde) à un endroit et 0,1 Hz (une toutes les 10 secondes) à un autre. Le fichier publié contient **une mesure toutes les 10 secondes**. La notice jointe parle de 15 169 480 lignes à 1 Hz, et les numéros de ligne du fichier avancent de 10 en 10 : une ligne sur dix a été gardée.
2. **La maintenance de la panne 2.** Elle est datée du 30 avril, un mois avant la panne. Les données s'arrêtent bien le 30 avril de 10 h 35 à 13 h 52, autour de l'heure notée (12 h), et aucun arrêt n'entoure midi le 30 mai. Cette maintenance suit donc plutôt la panne 1. C'est un indice, pas une preuve.
3. **La numérotation.** La panne 2 porte le numéro 1 dans la fiche. Le tableau ci-dessus suit l'ordre des dates.
