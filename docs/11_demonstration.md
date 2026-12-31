# Démonstration

Trois façons de voir le projet :

| | Ce qu'on y voit | Ce qu'il faut |
|---|---|---|
| [Vidéo de 90 secondes](../demo/video/alerte_compresseur_90s.mp4) | La panne 3 dans le vrai système, puis le bilan | Rien |
| Démo Streamlit | Les quatre pannes, à rejouer dans une page web | Un navigateur |
| Tableau de bord Grafana | Le système complet, en direct | Docker, les données et les modèles |

## Le tableau de bord Grafana

![Tableau de bord Grafana pendant la panne 3](../figures/11_tableau_grafana.png)

Il s'installe tout seul au démarrage de Grafana, et se rafraîchit toutes les 5 secondes.

- **En haut**, l'état de chaque méthode. Vert : normal. Rouge : le score dépasse le seuil.
- **Au milieu**, deux pressions. La zone grise est la panne déclarée par la maintenance, les traits rouges sont les alertes.
- **En bas**, les scores, et la liste des alertes avec les **mesures responsables**. Le repère est le seuil pour la règle simple, et la valeur habituelle pour les autres méthodes.

Pour le voir, services démarrés :

```powershell
.venv\Scripts\python src\demonstration.py
```

Le programme envoie d'abord les 28 jours d'avant la panne, car les méthodes comparent à cette période. Il donne ensuite l'adresse à ouvrir, puis rejoue la panne 200 fois plus vite.

## Le délai jusqu'à l'écran

Le [temps réel](09_temps_reel.md) mesurait le délai jusqu'à la réponse de la base. Ici, la mesure va de l'envoi dans Kafka jusqu'à l'apparition de l'alerte dans la page :

| Alerte | Visible après |
|---|---|
| Règle simple | 4,1 s |
| Isolation Forest | 0,7 s |
| Autoencodeur | 0,7 s |
| Carte EWMA | 2,6 s |

L'objectif était de 10 secondes au maximum : il est atteint. Dans deux essais précédents, le plus long délai était de 5,1 s. Presque tout ce temps est l'attente du prochain rafraîchissement.

## La démo Streamlit

![Démo Streamlit, panne 3](../figures/11_demo_en_ligne.png)

Elle rejoue les quatre pannes, minute par minute, avec un bouton et un curseur. Elle ne calcule rien : `src/preparer_demo.py` a préparé les résultats. Ce programme refuse d'écrire ses fichiers si les alertes ne sont pas celles de l'[évaluation](08_evaluation.md), à la seconde près.

```powershell
.venv\Scripts\streamlit run demo\app.py
```

La page montre aussi le bilan complet, avec les fausses alertes : une démo qui ne montrerait que les pannes réussies serait trompeuse.

## La vidéo

`src/filmer_demo.py` filme le tableau de bord pendant un vrai rejeu, ajoute les sous-titres et mesure les délais ci-dessus. Les images ne sont ni accélérées ni retouchées : seules les données sont rejouées 200 fois plus vite.

## Limites

- **La panne 3 est un cas favorable** : la fuite est brutale et facile à voir. Le bilan sur toute la période est moins bon.
- **La démo Streamlit n'est pas du temps réel.** Elle montre des résultats déjà calculés.
- **Le délai repose sur quatre alertes par essai**, avec un seul navigateur, sur le même PC que les services.

Résultats complets : [11_affichage.json](resultats/11_affichage.json).
