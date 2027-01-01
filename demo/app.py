"""Démo en ligne : rejoue une panne avec des résultats déjà calculés.

Lancement : streamlit run demo/app.py
Aucun calcul de détection ici : les fichiers de demo/donnees viennent de src/preparer_demo.py.
"""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DONNEES = Path(__file__).resolve().parent / "donnees"
DEPOT = "https://github.com/Imranch4/metro-compressor-monitoring"
METHODES = {"règle simple": ("Règle simple", "#257de0"), "carte EWMA": ("Carte EWMA", "#f47230"),
            "isolation_forest": ("Isolation Forest", "#00b894"), "autoencodeur": ("Autoencodeur", "#f2a600")}
NOMS = {m: n for m, (n, _) in METHODES.items()}
MOIS = {4: "avril", 5: "mai", 6: "juin", 7: "juillet"}
IMAGES = 60  # nombre d'étapes d'un rejeu
RYTHME_S = 0.5  # temps entre deux étapes
EXPLICATIONS = {
    1: "Les capteurs sont restés figés jusqu'à 0 h 18. Avant, aucune méthode ne pouvait donner d'alerte.",
    2: "La fuite est brutale : le compresseur se met à remplir sans arrêt. Les méthodes la détectent, elles ne la prédisent pas.",
    3: "La fuite est brutale. La pression de purge monte à 9 h 50, dix minutes avant le début déclaré.",
    4: "La fuite grandit lentement. C'est la seule des quatre pannes qui a été prédite.",
}
MESURES = {
    "remplissage en cours (min)": "Durée du remplissage en cours (min)",
    "plus long des 5 derniers repos (min)": "Plus long des 5 derniers repos (min)",
    "part du temps en charge, moyenne": "Part du temps à remplir, moyenne lissée",
    "part du temps en charge": "Part du temps à remplir, sur l'heure",
}


CAPTEURS = {"DV_pressure": "Pression de purge", "TP2": "Pression en sortie du compresseur", "TP3": "Pression au panneau pneumatique",
            "H1": "Pression au filtre", "Reservoirs": "Pression du réservoir", "Motor_current": "Courant du moteur", "Oil_temperature": "Température de l'huile"}


def nombre(x: float, decimales: int = 2) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def heure(t: pd.Timestamp) -> str:
    return f"{t.hour} h {t.minute:02d}"


def utc(dates):
    """Sans fuseau horaire, le navigateur décalerait les heures selon le pays du visiteur."""
    return dates.dt.tz_localize("UTC") if isinstance(dates, pd.Series) else pd.Timestamp(dates).tz_localize("UTC")


def ecart(alerte: pd.Timestamp, debut: pd.Timestamp) -> str:
    """Temps entre le début déclaré et l'alerte, en toutes lettres."""
    minutes = round(abs((alerte - debut).total_seconds()) / 60)
    duree = f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d}"
    return f"{duree} {'avant' if alerte < debut else 'après'} le début déclaré"


@st.cache_data
def charger() -> tuple[dict, dict[int, pd.DataFrame]]:
    resume = json.loads((DONNEES / "resume.json").read_text(encoding="utf-8"))
    return resume, {int(n): pd.read_csv(DONNEES / f"panne_{n}.csv", parse_dates=["date"]) for n in resume["pannes"]}


def graphique(df: pd.DataFrame, colonnes: dict[str, tuple[str, str]], axe_y: tuple[float, float], bornes: list, panne: dict, alertes: list,
              hauteur: int, marches: bool = False, seuil: float | None = None) -> alt.Chart:
    """Courbes jusqu'à l'heure du rejeu, avec la panne déclarée en gris et les alertes en rouge."""
    x = alt.X("date:T", scale=alt.Scale(domain=[utc(b).isoformat() for b in bornes], type="utc"),
              axis=alt.Axis(title=None, format="%H h", tickCount=8, grid=False, labelColor="#666666"))
    y = alt.Y("valeur:Q", scale=alt.Scale(domain=axe_y), axis=alt.Axis(title=None, tickCount=4, gridColor="#e8e8e8", domain=False, labelColor="#666666"))
    noms, couleurs = zip(*colonnes.values())
    longues = df[["date", *colonnes]].assign(date=utc(df.date)).rename(columns=dict(zip(colonnes, noms))).melt("date", var_name="serie", value_name="valeur")
    couleur = alt.Color("serie:N", scale=alt.Scale(domain=list(noms), range=list(couleurs)),
                        legend=alt.Legend(title=None, orient="top", labelFontSize=13, symbolType="stroke") if len(noms) > 1 else None)
    debut, fin = max(pd.Timestamp(panne["debut"]), bornes[0]), min(pd.Timestamp(panne["fin"]), bornes[1])
    zone = alt.Chart(pd.DataFrame({"date": [utc(debut)], "fin": [utc(fin)]})).mark_rect(color="#ebebeb").encode(x=x, x2="fin:T")
    texte = alt.Chart(pd.DataFrame({"date": [utc(debut)], "t": ["panne déclarée"]})).mark_text(align="left", dy=-4, color="#666666", baseline="bottom").encode(
        x=x, y=alt.value(0), text="t:N")
    sonneries = alt.Chart(pd.DataFrame({"date": [utc(a["date"]) for a in alertes], "nom": [NOMS[a["methode"]] for a in alertes]}, columns=["date", "nom"])
                          .astype({"date": "datetime64[ns, UTC]"})).mark_rule(color="#dc3c3d", strokeDash=[4, 3], size=1.5).encode(x=x, tooltip=[alt.Tooltip("nom:N", title="Alerte")])
    lignes = alt.Chart(longues).mark_line(strokeWidth=2, clip=True, interpolate="step-after" if marches else "linear").encode(x=x, y=y, color=couleur)
    couches = [zone, texte, sonneries, lignes]
    if seuil is not None:
        couches.insert(3, alt.Chart(pd.DataFrame({"valeur": [seuil]})).mark_rule(color="#191919", size=1).encode(y=y))
    if not st.session_state.lecture:  # les bulles d'aide ralentiraient le rejeu
        couches.append(bulles(longues, x, y, couleur))
    return alt.layer(*couches).properties(height=hauteur).configure_view(stroke=None)


def bulles(longues: pd.DataFrame, x: alt.X, y: alt.Y, couleur: alt.Color) -> alt.Chart:
    """Montre l'heure et la valeur du point le plus proche de la souris."""
    survol = alt.selection_point(nearest=True, on="pointerover", fields=["date"], empty=False)
    texte = [alt.Tooltip("date:T", title="Heure", format="%d/%m %H:%M", formatType="utc"), alt.Tooltip("serie:N", title=" "), alt.Tooltip("valeur:Q", title="Valeur", format=".2f")]
    return alt.Chart(longues).mark_point(size=60, filled=True, clip=True).encode(
        x=x, y=y, color=couleur, tooltip=texte, opacity=alt.condition(survol, alt.value(1), alt.value(0))).add_params(survol)


def etat_des_methodes(ligne: pd.Series, alertes: list, debut: pd.Timestamp) -> None:
    premieres = {}
    for a in alertes:
        premieres.setdefault(a["methode"], pd.Timestamp(a["date"]))
    for colonne, (methode, nom) in zip(st.columns(4), NOMS.items()):
        with colonne.container(border=True, height="stretch"):
            if methode in premieres:
                etat, detail = f":red[**⚠ Alerte à {heure(premieres[methode])}**]", ecart(premieres[methode], debut)
            elif pd.isna(ligne[methode]):
                etat, detail = "**… Pas de score**", "capteurs figés, ou attente après une reprise"
            else:
                etat = ":green[**✓ Rien à signaler**]"
                detail = f"score : {nombre(ligne[methode])} fois le seuil" if ligne[methode] > 0 else "score plus bas que d'habitude"
            st.markdown(f"{nom}  \n{etat}")
            st.caption(detail)


def tableau_des_mesures(alertes: list) -> None:
    lignes = []
    for a in alertes:
        for m in a["mesures"]:
            capteur, _, resume = m["mesure"].partition(", ")
            nom = MESURES.get(m["mesure"], f"{CAPTEURS.get(capteur, capteur)}, {resume} sur l'heure")
            repere = f"{nombre(m['repere'])} ({'seuil' if a['methode'] == 'règle simple' else 'habitude'})"
            lignes.append({"Heure": heure(pd.Timestamp(a["date"])), "Méthode": NOMS[a["methode"]], "Mesure responsable": nom,
                           "Valeur": nombre(m["valeur"]), "Repère": repere})
    if lignes:
        st.table(pd.DataFrame(lignes).set_index("Heure"))
    else:
        st.caption("Aucune alerte à cette heure du rejeu.")


def rejeu(numero: int) -> None:
    """La partie qui avance toute seule pendant le rejeu."""
    resume, minutes = charger()
    df, panne, cle = minutes[numero], resume["pannes"][str(numero)], f"heure_{numero}"
    bornes = [df.date.iloc[0], df.date.iloc[-1]]
    pas = (bornes[1] - bornes[0]) / IMAGES
    st.session_state.setdefault(cle, bornes[1].to_pydatetime())
    if st.session_state.lecture:
        suivante = min(pd.Timestamp(st.session_state[cle]) + pas, bornes[1])
        st.session_state[cle] = suivante.floor("min").to_pydatetime()
        if suivante == bornes[1]:
            st.session_state.lecture = False
            st.rerun()

    bouton, curseur = st.columns([1, 4], vertical_alignment="bottom")
    if bouton.button("⏸ Pause" if st.session_state.lecture else "▶ Rejouer la panne", type="primary", width="stretch"):
        if not st.session_state.lecture and pd.Timestamp(st.session_state[cle]) >= bornes[1]:
            st.session_state.a_remettre = cle  # le curseur ne peut changer qu'avant d'être dessiné
        st.session_state.lecture = not st.session_state.lecture
        st.rerun()
    maintenant = pd.Timestamp(curseur.slider("Heure dans le jeu de données", *(b.to_pydatetime() for b in bornes), key=cle,
                                             step=pd.Timedelta(minutes=1).to_pytimedelta(), format="DD/MM HH:mm"))

    vus, debut = df[df.date <= maintenant], pd.Timestamp(panne["debut"])
    alertes = [a for a in panne["alertes"] if pd.Timestamp(a["date"]) <= maintenant + pd.Timedelta(minutes=1)]
    etat_des_methodes(vus.iloc[-1], alertes, debut)
    gauche, droite = st.columns(2)
    with gauche:
        st.markdown("**Pression du réservoir (bar)**")
        st.altair_chart(graphique(vus, {"reservoir": ("Réservoir", "#257de0")}, (6, 11), bornes, panne, alertes, 220), key="reservoir")
    with droite:
        st.markdown("**Pression de purge, capteur `DV_pressure` (bar)**")
        st.altair_chart(graphique(vus, {"purge": ("Purge", "#257de0")}, (-0.5, 3), bornes, panne, alertes, 220), key="purge")
    st.markdown("**Score de chaque méthode, divisé par son seuil.** Au-dessus de 1, la méthode sonne. L'axe est coupé à 3.")
    st.altair_chart(graphique(vus, METHODES, (0, 3), bornes, panne, alertes, 260, marches=True, seuil=1), key="scores")
    st.markdown("**Pourquoi ces alertes ?**")
    tableau_des_mesures(alertes)


def bilan(resume: dict) -> None:
    st.subheader("Et sur toute la période de test ?")
    limite = resume["fausses_alertes_max"]
    st.table(pd.DataFrame([{"Méthode": NOMS[m], "Pannes trouvées": "4 sur 4", "Fausses alertes": n, "Limite fixée avant le test": limite}
                           for m, n in resume["fausses_alertes"].items()]).set_index("Méthode"))
    st.markdown(f"""
Les quatre méthodes trouvent les 4 pannes. **La règle simple donne le moins de fausses alertes** : {min(resume['fausses_alertes'].values())} en {nombre(resume['semaines_surveillees'], 1)} semaines, pour un objectif de {limite}. L'IA n'est pas nettement plus rapide.

**La suite :** réduire les fausses alertes, car aucune méthode n'atteint encore l'objectif.
Les quatre pannes sont des fuites d'air, sur un seul compresseur. Une alerte donnée pendant la panne est une détection, pas une prédiction.
""")
    st.caption(f"Données : [MetroPT-3](https://doi.org/10.24432/C5VW3R), licence CC BY 4.0, ici en moyennes par minute. "
               f"Code et explications : [dépôt GitHub]({DEPOT}). Projet personnel, sans lien officiel avec les producteurs des données.")


def main() -> None:
    st.set_page_config(page_title="Alerte Compresseur", page_icon="🚇", layout="wide")
    st.session_state.setdefault("lecture", False)
    if cle := st.session_state.pop("a_remettre", None):
        st.session_state[cle] = charger()[1][int(cle[-1])].date.iloc[0].to_pydatetime()
    resume, _ = charger()

    st.title("Alerte Compresseur")
    st.markdown("Un train de métro produit son air comprimé avec un compresseur. Quand l'air fuit, le compresseur remplit sans arrêt. "
                "**Une méthode d'IA voit-elle la fuite plus tôt qu'une règle simple ?** Rejoue une des quatre pannes de 2020 pour comparer.")
    numero = st.segmented_control("Panne", list(EXPLICATIONS), default=3, required=True, format_func=lambda n: (
        lambda d: f"Panne {n} · {d.day} {MOIS[d.month]}")(pd.Timestamp(resume["pannes"][str(n)]["debut"])),
        on_change=lambda: st.session_state.update(lecture=False))
    st.markdown(EXPLICATIONS[numero])
    st.fragment(rejeu, run_every=RYTHME_S if st.session_state.lecture else None)(numero)
    bilan(resume)


main()
