# Refaire l'étude

Pour lancer le système complet, une commande suffit : voir le [README](../README.md#lancer-le-projet). Cette page donne le détail, étape par étape, sous Windows. Sous Linux ou macOS, remplacer `.venv\Scripts\python` par `.venv/bin/python`.

Chaque programme réécrit ses résultats dans `docs/resultats` ou `figures`. Avec `git diff`, on voit s'ils ont changé.

## Installer

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-etude.txt
.venv\Scripts\python src\verifier_poste.py
.venv\Scripts\python -m pytest -q
```

Les tests n'ont besoin ni des données, ni de Docker.

## Explorer les données

```powershell
.venv\Scripts\python src\telecharger.py
.venv\Scripts\python src\explorer.py
.venv\Scripts\python src\figure_exploration.py
```

## Régler les méthodes simples

```powershell
.venv\Scripts\python src\analyser_cycles.py
.venv\Scripts\python src\regler_methodes.py
.venv\Scripts\python src\regler_methodes.py --verifier
.venv\Scripts\python src\figure_methodes.py
```

## Entraîner les modèles d'IA

Environ 3 minutes, puis 4 minutes pour les rejouer mesure par mesure. La dernière commande ouvre la liste des essais dans MLflow.

```powershell
.venv\Scripts\python src\entrainer_modeles.py
.venv\Scripts\python src\entrainer_modeles.py --verifier
.venv\Scripts\python src\figure_modeles.py
.venv\Scripts\mlflow ui --backend-store-uri sqlite:///mlflow.db
```

## Juger les quatre méthodes

La période de test a déjà servi. Ces commandes redonnent les résultats publiés, mais il ne faut plus rien régler dessus.

```powershell
.venv\Scripts\python src\evaluer.py
.venv\Scripts\python src\evaluer.py --verifier
.venv\Scripts\python src\figure_evaluation.py
.venv\Scripts\python src\fiches_fausses_alertes.py
.venv\Scripts\python src\signes_de_fuite.py
```

## Lancer le temps réel

Docker doit être démarré, et les modèles entraînés.

```powershell
.venv\Scripts\python src\creer_env.py
docker compose up -d --wait
.venv\Scripts\python src\verifier_services.py
```

| Commande | Ce qu'elle fait | Durée |
|---|---|---|
| `.venv\Scripts\python src\demonstration.py` | Rejoue la panne 3 dans Grafana | 2 min |
| `.venv\Scripts\python src\prouver_fiabilite.py` | Tue les services pendant le flux et vérifie que rien n'est perdu | 2 min |
| `.venv\Scripts\python src\mesurer_direct.py` | Rejoue tout le fichier et compare avec l'étude | 7 min |
| `.venv\Scripts\python src\remettre_a_zero.py --oui` | Efface les résultats du temps réel. À lancer avant la commande précédente. | moins d'une minute |

Pour tout arrêter sans perdre les données : `docker compose down`.

## Refaire la démo et la vidéo

```powershell
.venv\Scripts\python src\preparer_demo.py
.venv\Scripts\streamlit run demo\app.py
.venv\Scripts\python -m pip install -r requirements-video.txt
.venv\Scripts\python src\filmer_demo.py
```

La vidéo demande Windows, le navigateur Edge et les services démarrés.
