"""Filme le tableau de bord pendant un vrai rejeu, et mesure quand chaque alerte devient visible.

Usage (Windows, services démarrés) :
    python -m pip install -r requirements-video.txt
    python src/filmer_demo.py
Utilise le navigateur Edge déjà installé. Écrit la vidéo de 90 secondes et docs/resultats/11_affichage.json.
"""
import base64
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

from demonstration import DEBUT, adresse, preparer, rejouer_la_panne
from donnees import RACINE
from services import connexion_base

VIDEO = RACINE / "demo" / "video" / "alerte_compresseur_90s.mp4"
MESURES = RACINE / "docs" / "resultats" / "11_affichage.json"
REJEU_S = 58
IMAGE_S = 0.2
SOUS_TITRE_MIN_S = 5  # le temps de lire
NOMS = {"règle simple": "Règle simple", "isolation_forest": "Isolation Forest", "autoencodeur": "Autoencodeur", "carte EWMA": "Carte EWMA"}
CARTONS = {  # nom : (secondes, contenu). Un nom de figure entre @ est remplacé par l'image.
    "titre": (7, "<h1>Alerte Compresseur</h1><p>Un train de métro produit son air comprimé avec un compresseur.<br>Quand l'air fuit, il faut le voir vite.</p>"
                 "<p class=q>Une méthode d'IA voit-elle la fuite plus tôt qu'une règle simple ?</p>"),
    "architecture": (8, "@04_architecture.png@<p class=s>Les mesures passent par Kafka. Un service les juge une par une. Grafana montre le résultat.</p>"),
    "bilan": (9, "@08_evaluation.png@<p class=s>Sur toute la période de test : 4 pannes trouvées sur 4, mais 12 à 25 fausses alertes pour 6 permises.</p>"),
    "fin": (8, "<h1>Réponse : non, pas nettement plus tôt.</h1><p>L'IA gagne 15 minutes, sur une seule des quatre pannes.<br>"
               "La règle simple donne le moins de fausses alertes.<br>Aucune méthode n'est recommandée en l'état.</p>"
               "<p class=n>Quatre pannes, toutes des fuites d'air, sur un seul compresseur.<br>"
               "Données : MetroPT-3, licence CC BY 4.0. Projet personnel, sans lien officiel avec les producteurs des données.</p>"),
}
SOUS_TITRES = [  # (heure affichée par le tableau, texte)
    ("00:00", "Panne du 5 juin 2020, rejouée 200 fois plus vite. Le compresseur remplit, puis se repose."),
    ("09:55", "9 h 50 : la pression de purge monte. L'air s'échappe."),
    ("10:20", "Le compresseur remplit sans arrêt, et la pression ne remonte plus."),
    ("10:49", "10 h 48 : la règle simple sonne la première. Elle voit une heure de remplissage."),
    ("11:01", "11 h 00 : les deux modèles d'IA sonnent. Ils désignent la pression de purge."),
    ("11:45", "Chaque alerte est donnée avec les mesures responsables."),
    ("12:01", "12 h 00 : la carte EWMA sonne la dernière."),
]
STYLE = """<meta charset=utf-8><style>body{margin:0;height:900px;background:#fff;color:#191919;font-family:'Segoe UI';display:flex;flex-direction:column;
justify-content:center;align-items:center;text-align:center}h1{font-size:64px;margin:0 0 24px}p{font-size:32px;line-height:1.5;margin:12px 60px}
.q{font-weight:600;color:#1b64be;font-size:36px;margin-top:36px}.n{font-size:20px;color:#666;margin-top:48px}.s{font-size:28px;margin-top:28px;font-weight:600}
img{max-width:1400px;max-height:730px}</style>"""
BANDEAU = """() => {const d = document.createElement('div'); d.id = 'sous-titre'; d.style.cssText = "position:fixed;left:0;right:0;bottom:0;height:108px;z-index:99999;"
+ "background:#111217;color:#fff;font:600 29px 'Segoe UI';display:flex;align-items:center;justify-content:center"; document.body.appendChild(d)}"""


def photographier(page: Page, fichier: Path) -> None:
    page.screenshot(path=fichier, type="jpeg", quality=92)


def filmer_cartons(page: Page, dossier: Path) -> None:
    for nom, (_, contenu) in CARTONS.items():
        page.set_content(STYLE + re.sub(r"@(.+?)@", lambda m: '<img src="data:image/png;base64,'
                                        + base64.b64encode((RACINE / "figures" / m[1]).read_bytes()).decode() + '">', contenu))
        page.wait_for_timeout(500)
        photographier(page, dossier / f"{nom}.jpg")


def filmer_rejeu(page: Page, train: str, dossier: Path) -> tuple[list[tuple[str, float]], dict[str, float]]:
    """Renvoie les images avec leur durée, et l'heure du PC à laquelle chaque alerte est apparue."""
    page.goto(adresse(train))
    page.get_by_text("Isolation Forest").first.wait_for(timeout=60_000)
    page.wait_for_timeout(12_000)  # le tableau finit de se dessiner
    page.evaluate(BANDEAU)
    envoi = threading.Thread(target=rejouer_la_panne, args=(train,))
    envoi.start()
    debut, instants, vues, rang, depuis = time.time(), [], {}, 0, 0.0
    while (t := time.time() - debut) < REJEU_S:
        texte = page.evaluate("() => document.body.innerText")
        affichee = re.search(r"05/06 à (\d\d:\d\d)", texte)
        if rang + 1 < len(SOUS_TITRES) and affichee and affichee[1] >= SOUS_TITRES[rang + 1][0] and t - depuis >= SOUS_TITRE_MIN_S:
            rang, depuis = rang + 1, t
        page.evaluate("t => {document.getElementById('sous-titre').textContent = t}", SOUS_TITRES[rang][1])
        tableau = texte.split("mesures responsables", 1)[-1]
        for methode, nom in NOMS.items():
            if methode not in vues and re.search(rf"05/06 \d\d:\d\d\s+{nom}", tableau):
                vues[methode] = time.time()
        photographier(page, dossier / f"{len(instants):04d}.jpg")
        instants.append(t)
        time.sleep(max(0.0, IMAGE_S - (time.time() - debut - t)))
    envoi.join()
    return [(f"{i:04d}.jpg", b - a) for i, (a, b) in enumerate(zip(instants, [*instants[1:], REJEU_S]))], vues


def monter(images: list[tuple[str, float]], dossier: Path) -> None:
    cartons = [(f"{nom}.jpg", duree) for nom, (duree, _) in CARTONS.items()]
    suite = cartons[:2] + images + cartons[2:]
    (dossier / "liste.txt").write_text("".join(f"file '{n}'\nduration {d:.3f}\n" for n, d in suite) + f"file '{suite[-1][0]}'\n")
    VIDEO.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "concat", "-i", "liste.txt", "-vf",
                    "scale=1600:900:in_range=full:out_range=tv,fps=10,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "24",
                    "-t", str(sum(d for d, _ in CARTONS.values()) + REJEU_S), "-movflags", "+faststart", str(VIDEO)], cwd=dossier, check=True)


def delais(train: str, vues: dict[str, float]) -> dict:
    """Secondes entre l'envoi de la mesure qui déclenche l'alerte, son écriture dans la base et son apparition à l'écran."""
    with connexion_base() as cx:
        lignes = cx.execute("SELECT methode, extract(epoch FROM emis_le)::float, extract(epoch FROM ecrit_le)::float FROM alertes "
                            "WHERE train = %s AND ts >= %s ORDER BY ts, methode", (train, DEBUT.tz_localize("UTC"))).fetchall()
    return {m: {"ecrite_s": round(ecrite - emise, 3), "visible_s": round(vues[m] - emise, 2)} for m, emise, ecrite in lignes}


def main() -> None:
    train = preparer()
    with tempfile.TemporaryDirectory() as nom, sync_playwright() as p:
        dossier, navigateur = Path(nom), p.chromium.launch(channel="msedge", headless=True)
        page = navigateur.new_page(viewport={"width": 1600, "height": 900})
        filmer_cartons(page, dossier)
        images, vues = filmer_rejeu(page, train, dossier)
        navigateur.close()
        monter(images, dossier)
    resultat = {"rafraichissement_s": 5, "alertes": delais(train, vues)}
    MESURES.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=1))
    print(f"Vidéo : {VIDEO.relative_to(RACINE)}, {VIDEO.stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
