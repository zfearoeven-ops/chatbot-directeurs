"""Carte des lieux de séjour Aroéven. Clic sur un marqueur = choix du lieu."""
import csv
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium


@st.cache_data
def lire_coordonnees():
    fichier = Path(__file__).parent / "coordonnees_lieux.csv"
    with fichier.open(encoding="utf-8-sig", newline="") as fichier_csv:
        return {
            ligne["id_lieu"]: (float(ligne["latitude"]), float(ligne["longitude"]))
            for ligne in csv.DictReader(fichier_csv)
            if ligne.get("latitude") and ligne.get("longitude")
        }


def afficher_carte_interactive(lieux, key="carte-interactive"):
    """Retourne l'id du lieu cliqué, ou None. Aucune géolocalisation utilisateur."""
    coordonnees = lire_coordonnees()
    centres = [(lieu, coordonnees[lieu["id_lieu"]]) for lieu in lieux
               if lieu["id_lieu"] in coordonnees]
    if not centres:
        st.info("La carte n'a pas encore de coordonnées. Utilise les boutons ci-dessous.")
        return None

    m = folium.Map(
        location=[46.7, 2.45],
        zoom_start=5,
        tiles="CartoDB positron",
        zoom_control=True,
        scrollWheelZoom=False,
        dragging=True,
        control_scale=True,
        attribution_control=True,
        prefer_canvas=False,
    )
    # Cadrage de la France métropolitaine, un peu d'air autour des repères.
    m.fit_bounds([[43.7, -2.0], [50.3, 7.8]], padding=(12, 12))

    for lieu, (lat, lon) in centres:
        name = lieu["nom_lieu"]
        folium.CircleMarker(
            location=(lat, lon),
            radius=12,
            color="#005680",
            weight=3,
            fill=True,
            fill_color="#9fc646",
            fill_opacity=1,
            tooltip=folium.Tooltip(f"📍 {name} — cliquer pour choisir", sticky=True),
        ).add_to(m)
        # Étiquette lisible à la demande au survol ou au toucher.

    retour = st_folium(
        m,
        key=key,
        height=445,
        use_container_width=True,
        returned_objects=["last_object_clicked"],
    )
    clic = retour.get("last_object_clicked") if retour else None
    if not isinstance(clic, dict):
        return None
    try:
        latitude, longitude = float(clic["lat"]), float(clic["lng"])
    except (ValueError, KeyError, TypeError):
        return None
    # Les événements de clic sur un marqueur renvoient le centre du repère.
    # Un clic sur le fond de la carte n'est pas assimilé à un choix de séjour.
    for lieu, (lat, lon) in centres:
        if abs(latitude - lat) < 0.00005 and abs(longitude - lon) < 0.00005:
            return lieu["id_lieu"]
    return None
