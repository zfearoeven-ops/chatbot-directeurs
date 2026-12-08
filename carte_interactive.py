"""Carte de France autonome : contours et repères inclus dans le dépôt.

Aucun fond cartographique, service géographique externe ou jeton API.
Un clic sur un point Plotly le sélectionne via l'API native Streamlit.
"""
import csv
import json
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent
BLEU = "#005680"
VERT = "#9fc646"


@st.cache_data
def lire_coordonnees():
    with (ROOT / "coordonnees_lieux.csv").open(encoding="utf-8-sig", newline="") as fichier:
        return {
            ligne["id_lieu"]: (float(ligne["latitude"]), float(ligne["longitude"]))
            for ligne in csv.DictReader(fichier)
            if ligne.get("latitude") and ligne.get("longitude")
        }


@st.cache_data
def lire_contours():
    """Contour simplifié de la France métropolitaine embarqué dans le projet."""
    return json.loads((ROOT / "france_metropolitaine.geojson").read_text(encoding="utf-8"))["features"]


def preparer_figure(lieux):
    coords = lire_coordonnees()
    visibles = [(lieu, coords[lieu["id_lieu"]]) for lieu in lieux if lieu["id_lieu"] in coords]
    if not visibles:
        return None, []

    fig = go.Figure()
    for feature in lire_contours():
        contour = feature["geometry"]["coordinates"][0]
        fig.add_trace(go.Scatter(
            x=[p[0] for p in contour], y=[p[1] for p in contour],
            mode="lines", fill="toself", fillcolor="#eaf4f5",
            line={"color": BLEU, "width": 2.2},
            hoverinfo="skip", showlegend=False,
        ))

    # La trace des repères vient en dernier : seuls ses points sont interprétés comme des lieux.
    positions = {
        "Albiez-Montrond": "top right",
        "Aurec-sur-Loire": "top left",
        "Beaumont-Saint-Cyr": "bottom right",
        "Chandolas": "bottom right",
        "Coucy-le-Château": "top right",
        "Pissos": "bottom left",
    }
    fig.add_trace(go.Scatter(
        x=[lon for _, (lat, lon) in visibles],
        y=[lat for _, (lat, lon) in visibles],
        customdata=[lieu["id_lieu"] for lieu, _ in visibles],
        text=[lieu["nom_lieu"] for lieu, _ in visibles],
        mode="markers+text",
        textposition=[positions.get(lieu["nom_lieu"], "top center") for lieu, _ in visibles],
        textfont={"size": 12, "color": BLEU, "family": "Arial"},
        marker={"size": 18, "color": VERT, "line": {"color": BLEU, "width": 2.5}},
        hovertemplate="<b>%{text}</b><br>Cliquer pour choisir ce séjour<extra></extra>",
        selected={"marker": {"color": VERT, "size": 22}},
        unselected={"marker": {"opacity": 1}},
        showlegend=False,
    ))
    fig.update_layout(
        height=470,
        margin={"l": 15, "r": 20, "t": 18, "b": 15},
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        clickmode="event+select", dragmode="zoom",
        font={"family": "Arial", "color": BLEU},
        xaxis={"range": [-5.7, 10.1], "visible": False, "fixedrange": False},
        yaxis={"range": [41.0, 51.7], "visible": False,
               "scaleanchor": "x", "scaleratio": 1, "fixedrange": False},
    )
    return fig, visibles


def afficher_carte_interactive(lieux, key="carte-interactive"):
    """Retourne l'id du séjour sélectionné, ou None (sans clé API)."""
    fig, visibles = preparer_figure(lieux)
    if fig is None:
        st.info("Pas encore de coordonnées pour ces lieux. Utilise les boutons ci-dessous.")
        return None

    evenement = st.plotly_chart(
        fig,
        key=key,
        on_select="rerun",
        selection_mode=("points",),
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": False,
                "modeBarButtonsToRemove": ["lasso2d", "select2d"], "responsive": True},
    )
    selection = evenement.selection.points if evenement is not None else []
    marker_trace = len(fig.data) - 1
    for point in selection:
        # Évite de traiter les sommets du contour comme des clics sur un séjour.
        if point.get("curve_number", point.get("curveNumber")) != marker_trace:
            continue
        index = point.get("point_index", point.get("pointIndex", point.get("point_number")))
        if isinstance(index, int) and 0 <= index < len(visibles):
            return visibles[index][0]["id_lieu"]
    return None
