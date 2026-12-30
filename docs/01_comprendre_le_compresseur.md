# Comprendre le compresseur

## À quoi il sert

Dans un métro, l'air comprimé actionne les freins et la suspension [1]. Il vient d'une seule machine, l'unité de production d'air (APU en anglais), et le train n'en a pas de secours : si elle tombe en panne, il ne peut plus rouler [2].

![Circuit d'air, place des capteurs et effet d'une fuite](../figures/01_circuit_et_fuite.png)

Le compresseur travaille par **cycles**. Quand la pression passe sous 8,2 bar, il remplit les réservoirs. Vers 10,2 bar, il arrête de les remplir, et le train consomme l'air stocké jusqu'au cycle suivant [1]. Le **bar** est l'unité de pression : 1 bar est à peu près la pression de l'air autour de nous.

## Le rôle des 15 capteurs

Un capteur **analogique** donne une valeur qui varie, comme une pression. Un capteur **numérique** ne donne que 0 ou 1.

| Capteur | Type | Ce qu'il dit [1, 3] |
|---|---|---|
| `TP2` | analogique | Pression à la sortie du compresseur |
| `TP3` | analogique | Pression au panneau pneumatique, qui distribue l'air |
| `H1` | analogique | Pression liée à la vidange du filtre cyclonique |
| `DV_pressure` | analogique | Pression quand les tours du sécheur se vident ; 0 si le compresseur est en charge |
| `Reservoirs` | analogique | Pression dans les réservoirs, normalement proche de `TP3` |
| `Oil_temperature` | analogique | Température de l'huile du compresseur |
| `Motor_current` | analogique | Courant du moteur : environ 0 A à l'arrêt, 4 A à vide, 7 A en charge, 9 A au démarrage |
| `COMP` | numérique | Vanne d'entrée d'air ; 1 si l'air n'entre pas (arrêt ou marche à vide) |
| `DV_eletric` | numérique | Vanne de sortie ; 1 si le compresseur est en charge |
| `Towers` | numérique | Tour qui sèche l'air : 0 pour la première, 1 pour la seconde |
| `MPG` | numérique | Ordre de démarrer en charge quand la pression passe sous 8,2 bar |
| `LPS` | numérique | Alarme de pression basse, sous 7 bar |
| `Pressure_switch` | numérique | Détecte la vidange des tours du sécheur |
| `Oil_level` | numérique | 1 si le niveau d'huile est trop bas |
| `Caudal_impulses` | numérique | Impulsions du débitmètre, qui mesure l'air envoyé aux réservoirs |

**En charge**, le moteur tourne et comprime l'air. **À vide**, il tourne sans remplir les réservoirs.

## L'effet d'une fuite d'air

L'air qui fuit s'ajoute à l'air consommé par le train. Les courbes du schéma montrent la suite logique :

1. Pendant le repos, la pression baisse plus vite, donc le repos raccourcit.
2. Pendant le remplissage, une partie de l'air s'échappe, donc le remplissage s'allonge.
3. Si la fuite dépasse ce que le compresseur produit, la pression baisse même en marche, jusqu'à l'alarme `LPS`.

Une étude sur des trains néerlandais utilise cette idée : un repos plus court que le temps de marche signale une fuite possible. La plupart des fuites y sont repérées une à quatre semaines avant la panne de freins [4]. Ce résultat concerne d'autres trains et ne promet rien pour le nôtre.

**Le piège :** un freinage ou un arrêt en station consomme aussi de l'air. Un seul repos court ne prouve donc pas une fuite, c'est sa répétition qui compte [4].

## Ce que disent les travaux sur ce compresseur

- **Davari et al., 2021 [5]** (résumé seulement, l'article complet est payant). Un autoencodeur, un réseau qui apprend à recopier le fonctionnement normal et se trompe devant une anomalie, surveille ce compresseur. Les capteurs analogiques révèlent les fuites d'air, les capteurs numériques les autres pannes, avec un meilleur score au total pour les numériques. L'alerte vient d'une suite de mesures anormales, pas d'une seule.
- **Jakobs et al., 2025 [2].** Sur un enregistrement de 2022, un seul capteur, le débitmètre, suffit à repérer les deux pannes. MetroPT-3 n'a pas cette mesure de débit, et leur autoencodeur y donne beaucoup de fausses alertes dans leurs premiers essais.
- **Besoin de l'exploitant [1].** Le métro de Porto veut être prévenu au moins deux heures avant que le train ne puisse plus rouler. Ce délai servira de base au cahier des charges.

## À vérifier dans les données

1. **Date de début.** L'article [1] annonce un début de collecte le 12 mars 2020, la fiche UCI [3] parle de février. Cela touche directement notre période d'apprentissage, de février à mi-mars.
2. **Sens de `COMP`.** Les sources disent que `COMP` vaut 1 quand l'air n'entre pas, mais aussi qu'il suit `MPG`, qui lance le remplissage. Les deux semblent se contredire.
3. **Sens de `H1` et de `Pressure_switch`.** Les définitions de [1] et [3] diffèrent.
4. **Seuils réels.** Les valeurs 7, 8,2 et 10,2 bar viennent des articles, et sont à comparer aux mesures.

## Sources

L'article [1] décrit un enregistrement de 2022 du même système. Ses descriptions de capteurs sont reprises dans la fiche de MetroPT-3 [3], sauf les différences notées plus haut.

1. Veloso, Ribeiro, Gama et Pereira, 2022. *The MetroPT dataset for predictive maintenance*. [10.1038/s41597-022-01877-3](https://doi.org/10.1038/s41597-022-01877-3)
2. Jakobs, Veloso et Gama, 2025. *Interpretable Rules for Online Failure Prediction: A Case Study on the Metro do Porto dataset*. [arXiv 2502.07394](https://arxiv.org/abs/2502.07394)
3. Davari, Veloso, Ribeiro et Gama, 2021. *MetroPT-3 Dataset*, UCI. [10.24432/C5VW3R](https://doi.org/10.24432/C5VW3R)
4. Lee, 2017. *Anomaly Detection and Severity Prediction of Air Leakage in Train Braking Pipes*. [10.36001/ijphm.2017.v8i3.2662](https://doi.org/10.36001/ijphm.2017.v8i3.2662)
5. Davari, Veloso, Ribeiro, Pereira et Gama, 2021. *Predictive maintenance based on anomaly detection using deep learning for air production unit in the railway industry*. [10.1109/DSAA53316.2021.9564181](https://doi.org/10.1109/DSAA53316.2021.9564181)
