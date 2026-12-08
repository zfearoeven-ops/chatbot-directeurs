"""Lecture des tableaux éditables ; aucune requête réseau ni géolocalisation."""
import csv
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).parent

@st.cache_data

def load_csv(filename):
    with (ROOT / filename).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=","))


def get_places():
    return [p for p in load_csv('lieux.csv') if p.get('id_lieu') and p.get('nom_lieu')]


def get_places_businesses(place_id):
    return [c for c in load_csv('commerces.csv') if c.get('id_lieu') == place_id and c.get('nom')]
