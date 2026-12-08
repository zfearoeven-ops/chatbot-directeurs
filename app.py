"""Assistant Aroéven, navigation ludique 100 % par boutons, sans IA."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote
from local_data import get_places, get_places_businesses

import streamlit as st
from carte_interactive import afficher_carte_interactive

st.set_page_config(page_title="Mon copilote Aroéven", page_icon="🏕️", layout="centered")

st.markdown(
    """
<style>
.block-container {max-width:980px;padding-top:1.25rem;padding-bottom:3rem;}
.hero {padding:1.4rem 1.5rem;border-radius:22px;background:linear-gradient(125deg,#005680,#004c72);color:#fff;margin-bottom:1.1rem;}
.hero-inner {display:flex;align-items:center;gap:1.2rem;flex-wrap:wrap;}
.hero-logo-wrap {background:rgba(255,255,255,.06);padding:.5rem .7rem;border-radius:18px;display:flex;align-items:center;justify-content:center;}
.hero-logo {width:220px;max-width:100%;height:auto;display:block;border-radius:12px;}
.hero-copy {flex:1;min-width:240px;}
.hero h1 {color:#fff;font-size:2rem;line-height:1.25;margin:0;}
.hero p {color:#f1ffff;margin:.55rem 0 0;}
.stButton>button {min-height:3.1rem;white-space:normal;text-align:left;border-radius:15px;font-weight:570;}
.bubble-q {background:#e8f4ff;color:#183b55;padding:.95rem 1.1rem;border-radius:19px 19px 5px 19px;margin:.6rem 0 .75rem 12%;}
.bubble-a {background:#eff8f3;color:#1e3930;padding:1.1rem 1.2rem;border-radius:19px 19px 19px 5px;margin:.6rem 12% .9rem 0;line-height:1.65;overflow-wrap:break-word;}
.small-label {color:#005680;font-size:.85rem;font-weight:600;margin-bottom:.35rem;}
.permanence {background:#fff8e8;color:#332b1d;border:1px solid #e9cf93;border-left:5px solid #d5a33b;border-radius:16px;padding:1rem 1.25rem;margin:0 0 1.25rem;line-height:1.6;}
.permanence h3 {font-size:1.13rem;color:#332b1d;margin:0 0 .5rem;}
.permanence p {margin:.45rem 0;}
.permanence .telephone {font-weight:700;margin-top:.7rem;}
@media(max-width:600px) {.hero h1 {font-size:1.65rem}.bubble-q {margin-left:3%}.bubble-a {margin-right:3%}.hero-logo {width:170px;}}
</style>
""",
    unsafe_allow_html=True,
)

BASE_DIR = Path(__file__).parent
PLACES = get_places()
BANNER_PATH = BASE_DIR / "assets" / "banniere_permanence_aroeven.png"


@st.cache_data
def charger_faq():
    return json.loads((BASE_DIR / "faq.json").read_text(encoding="utf-8"))


faq = charger_faq()
if "historique" not in st.session_state:
    st.session_state.historique = []
if "situation" not in st.session_state:
    st.session_state.situation = None
if "cas" not in st.session_state:
    st.session_state.cas = None
if "page" not in st.session_state:
    st.session_state.page = 0
if "decouverte" not in st.session_state:
    st.session_state.decouverte = 0

STOP = {
    "quelles", "quelle", "quels", "quel", "comment", "quand", "pourquoi", "avec", "dans",
    "pour", "doit", "faire", "sont", "une", "des", "les", "aux", "sur", "est", "que",
    "qui", "son", "ses", "par", "nous", "vous", "peut", "elle", "etre", "avant", "apres",
    "faut", "dont", "leur", "avoir", "plus", "sans", "chez"
}


def mots(texte):
    texte = unicodedata.normalize("NFKD", texte.lower())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return {s for s in re.findall(r"[a-z]{3,}", texte) if s not in STOP}


@st.cache_data
def proches(index):
    base = mots(faq[index]["question"] + " " + faq[index]["rubrique"])
    scores = []
    for i, item in enumerate(faq):
        if i == index:
            continue
        cible = mots(item["question"] + " " + item["rubrique"])
        score = len(base & cible) * 2 + int(faq[index]["rubrique"] == item["rubrique"])
        if score:
            scores.append((score, i))
    scores.sort(key=lambda s: (-s[0], s[1]))
    return [i for _, i in scores[:4]]


# Les choix d'une situation conduisent d'abord à des cas concrets, jamais à une réponse directe.
# Les réponses restent exactement celles des FAQ : elles sont associées par leur indice dans faq.json.
SITUATIONS = [
    ("🧳 Je prépare mon séjour", "Planning, projet pédagogique, documents et activités", [
        ("Je démarre la préparation du séjour", 27),
        ("Je veux connaître le rôle de la direction", 5),
        ("Je me demande ce que prend en charge l'Aroéven", 4),
        ("J'organise la réunion de préparation", 28),
        ("Je dois envoyer mon projet pédagogique", 30),
        ("Je vérifie le délai de transmission du projet pédagogique", 7),
        ("Je dois contacter la structure d'accueil", 29),
        ("Je prépare les activités et leurs devis", 38),
        ("Je veux connaître le calendrier général", 6),
        ("Je prépare les démarches avant le départ", 8),
        ("Je dois compléter la fiche de déclaration", 33),
    ]),
    ("🚍 Je prépare un départ ou un retour", "Convoyage, familles et derniers préparatifs", [
        ("Je prépare le convoyage", 31),
        ("Je cherche les horaires et lieux de départ", 42),
        ("J'organise l'accueil le jour du départ", 32),
        ("J'organise les départs et retours", 43),
        ("Je me demande si le tee-shirt est obligatoire", 44),
        ("Je veux vérifier ce qu'il faut prévoir au départ", 9),
    ]),
    ("📁 J'ai une question de documents", "OneDrive, contrôle, contrats et fiches", [
        ("Je cherche les documents du séjour", 11),
        ("Je cherche les dossiers des participants", 34),
        ("Je prépare un éventuel contrôle", 35),
        ("Je constitue le dossier d'un membre de l'équipe", 36),
        ("Je me pose une question sur les contrats et la paie", 37),
    ]),
    ("💳 J'ai un souci de budget", "Cartes de paiement, justificatifs et rémunération", [
        ("Je veux savoir quelle carte utiliser", 39),
        ("Je dois conserver un justificatif de dépense", 40),
        ("J'ai une dépense imprévue ou un dépassement", 41),
        ("Je me pose une question sur les rémunérations", 16),
        ("Je veux comprendre les compléments de rémunération", 17),
    ]),
    ("🚨 Je rencontre une situation préoccupante", "Santé, urgences, sanctions et rapatriement", [
        ("Un jeune consulte un médecin ou est hospitalisé", 47),
        ("Une situation grave survient pendant le séjour", 24),
        ("Un jeune a consommé de l'alcool ou des drogues", 61),
        ("Je dois réagir à un comportement transgressif", 57),
        ("J'envisage un rapatriement disciplinaire", 62),
        ("J'envisage un rapatriement médical", 63),
        ("J'ai une question sur la cigarette", 59),
        ("Je cherche les consignes de mixité", 60),
        ("Je me demande si je dois demander de l'aide", 66),
    ]),
    ("👥 Je gère mon équipe et les jeunes", "Recrutement, vie collective et pédagogie", [
        ("Je veux publier une annonce de recrutement", 13),
        ("Je prépare le contenu d'une annonce", 14),
        ("Je dois composer mon équipe", 15),
        ("Je prépare les règles de vie", 54),
        ("Je réfléchis à ma posture éducative", 55),
        ("Je veux associer les jeunes aux décisions", 56),
        ("Je veux préserver la cohérence de l'équipe", 58),
        ("Je souhaite connaître le public accueilli", 53),
        ("Je cherche les valeurs éducatives de l'Aroéven", 0),
        ("Je cherche les objectifs éducatifs des séjours", 1),
        ("Je me renseigne sur les types de séjours", 3),
        ("Je veux connaître les centres Aroéven", 2),
    ]),
    ("🚐 Je gère le matériel ou le minibus", "Véhicules, dommages et inventaires", [
        ("Je dois récupérer le véhicule ou le matériel", 49),
        ("Je dois savoir qui peut conduire", 50),
        ("Le véhicule a subi un dommage", 51),
        ("Je prépare ou vérifie le matériel pédagogique", 52),
    ]),
    ("📱 Je dois communiquer", "WhatsApp, familles, photos et réseaux sociaux", [
        ("Je contacte l'Aroéven sur le bon canal", 10),
        ("Je veux savoir qui contacte les familles", 45),
        ("Je dois transmettre les photos du séjour", 46),
        ("Je me demande comment gérer les réseaux sociaux", 48),
        ("Je vérifie mes tâches quotidiennes de suivi", 25),
    ]),
    ("📞 J'ai besoin de joindre quelqu'un", "Permanence, siège et interlocuteurs", [
        ("Je dois joindre le siège aux heures de bureau", 64),
        ("Je dois joindre l'astreinte le soir ou le week-end", 65),
        ("Je veux savoir à quoi sert le permanent", 12),
        ("Je souhaite savoir quand demander de l'aide", 66),
        ("Je cherche les coordonnées du siège", 67),
        ("Je cherche les coordonnées de l'association", 26),
        ("Je cherche les missions de Bryan Drion", 18),
        ("Je cherche les missions de Justine Lolivier", 19),
        ("Je cherche les missions de Sébastien Kuczmarski", 20),
        ("Je cherche les missions de Zakary Ferro", 21),
        ("Je cherche les missions d'Émilie Bacquet", 22),
        ("Je cherche les missions d'Anne-Sophie Matthys", 23),
    ]),
]


def selectionner_situation(index):
    st.session_state.situation = index
    st.session_state.cas = None


def selectionner_cas(index):
    st.session_state.cas = index


def accueil():
    st.session_state.situation = None
    st.session_state.cas = None


def revenir_aux_cas():
    st.session_state.cas = None


def surprise():
    st.session_state.decouverte += 1
    idx = (st.session_state.decouverte * 17 + 5) % len(faq)
    for situation_id, (_nom, _desc, cas) in enumerate(SITUATIONS):
        if any(j == idx for _, j in cas):
            st.session_state.situation = situation_id
            st.session_state.cas = idx
            return

# Accueil : le lieu est la porte d’entrée de toute la navigation.
if "lieu_id" not in st.session_state:
    st.session_state.lieu_id = None
if "parcours" not in st.session_state:
    st.session_state.parcours = None
if "categorie_locale" not in st.session_state:
    st.session_state.categorie_locale = None
if "commerce_id" not in st.session_state:
    st.session_state.commerce_id = None


def choisir_lieu(place_id):
    st.session_state.lieu_id = place_id
    st.session_state.carte_instance = st.session_state.get("carte_instance", 0) + 1
    st.session_state.parcours = None
    st.session_state.situation = None
    st.session_state.cas = None
    st.session_state.categorie_locale = None
    st.session_state.commerce_id = None


def choisir_parcours(name):
    st.session_state.parcours = name
    st.session_state.situation = None
    st.session_state.cas = None
    st.session_state.categorie_locale = None
    st.session_state.commerce_id = None


def choisir_categorie(nom):
    st.session_state.categorie_locale = nom
    st.session_state.commerce_id = None


def choisir_commerce(identifiant):
    st.session_state.commerce_id = identifiant


def retour_categories():
    st.session_state.categorie_locale = None
    st.session_state.commerce_id = None


def retour_commerces():
    st.session_state.commerce_id = None


# Bannière officielle fournie par l’association.
if BANNER_PATH.exists():
    st.image(str(BANNER_PATH), use_container_width=True)

st.markdown("## 🏕️ Mon copilote Aroéven")
with st.expander("📞 Rappel : permanence et astreinte"):
    st.markdown("""Appelle la permanence lorsqu’une décision, une validation ou un arbitrage Aroéven est nécessaire,
    ou face à une situation préoccupante qui ne peut attendre.

    **Hors horaires de bureau**, l’astreinte est réservée aux urgences. Si personne ne répond,
    laisse obligatoirement un message décrivant la situation.

    Pour les questions courantes, utilise **ce chatbot en priorité** ou le groupe WhatsApp du séjour.

    **📞 Siège : 03 20 75 10 85** — de 9 h à 17 h en semaine, hors jours fériés.

    **📱 Astreinte :** hors horaires du siège. Tous les numéros sont dans le téléphone professionnel
    ou dans le groupe WhatsApp.
    """)

lieu = next((p for p in PLACES if p['id_lieu'] == st.session_state.lieu_id), None)
if not lieu:
    st.markdown("### 👋 Où se déroule ton séjour ?")
    st.write("**Clique directement sur un repère vert** pour choisir ton lieu de séjour. Tu peux zoomer et déplacer la carte.")
    clicked_place = afficher_carte_interactive(PLACES, key=f"france-interactive-{st.session_state.get('carte_instance',0)}")
    if clicked_place:
        choisir_lieu(clicked_place)
        st.rerun()
    st.markdown("#### Ou sélectionne ton lieu ci-dessous")
    st.caption("Les boutons restent disponibles pour une navigation facile sur téléphone.")
    ordre_carte = ["sejour-05", "sejour-03", "sejour-02", "sejour-01", "sejour-04", "sejour-06"]
    lieux_affiches = sorted(PLACES, key=lambda p: ordre_carte.index(p["id_lieu"]) if p["id_lieu"] in ordre_carte else len(ordre_carte))
    for pos in range(0,len(lieux_affiches),2):
        cols=st.columns(2)
        for decalage, (col, p) in enumerate(zip(cols,lieux_affiches[pos:pos+2])):
            with col:
                numero = pos + decalage + 1
                st.button(f"{numero}. 📍 {p['nom_lieu']}",key='lieu-'+p['id_lieu'],on_click=choisir_lieu,
                          args=(p['id_lieu'],),use_container_width=True)
else:
    top1,top2=st.columns([3,1])
    with top1:
        st.markdown(f"**📍 {lieu['nom_lieu']}**")
    with top2:
        st.button("🔄 Changer de lieu",on_click=choisir_lieu,args=(None,),use_container_width=True)

    commerces=get_places_businesses(lieu['id_lieu'])
    if st.session_state.parcours is None:
        st.markdown("### Comment puis-je t’aider ?")
        st.write("Choisis ton besoin, puis le cas précis qui te correspond.")
        col1,col2=st.columns(2)
        with col1:
            st.button("🛒 Commerces et services du secteur",on_click=choisir_parcours,
                      args=('local',),use_container_width=True)
        with col2:
            st.button("📋 Procédures et situations Aroéven",on_click=choisir_parcours,
                      args=('faq',),use_container_width=True)
        st.caption(f"{len(commerces)} références issues du tableau pour ce lieu. Proximité et coordonnées à vérifier.")
    else:
        st.button("🏠 Revenir aux besoins",on_click=choisir_parcours,args=(None,),use_container_width=True)
        if st.session_state.parcours == 'local':
            if st.session_state.categorie_locale is None:
                st.markdown("### 🛒 De quoi as-tu besoin ?")
                st.caption("Les établissements sont regroupés par type, sans garantie de proximité ou d’ouverture.")
                cats=sorted({c.get('categorie','Autres / à identifier') or 'Autres / à identifier' for c in commerces})
                for cat in cats:
                    nb=sum(c.get('categorie')==cat for c in commerces)
                    st.button(f"👉 {cat} ({nb})",on_click=choisir_categorie,args=(cat,),
                              key='cat-'+cat,use_container_width=True)
                if not cats: st.info("Aucun commerce renseigné pour ce lieu. Complète commerces.csv.")
            else:
                st.button("⬅️ Autres types de commerces",on_click=retour_categories,use_container_width=True)
                cat=st.session_state.categorie_locale
                selection=[c for c in commerces if c.get('categorie')==cat]
                st.markdown(f"### {cat}")
                if st.session_state.commerce_id is None:
                    st.write("**Quel établissement souhaites-tu consulter ?**")
                    for c in selection:
                        st.button('🏪 '+c['nom'],key='commerce-'+c['id_commerce'],
                                  on_click=choisir_commerce,args=(c['id_commerce'],),use_container_width=True)
                else:
                    st.button("⬅️ Voir les autres établissements",on_click=retour_commerces,use_container_width=True)
                    c=next((x for x in selection if x['id_commerce']==st.session_state.commerce_id),None)
                    if c:
                        st.markdown('### 🏪 '+c['nom'])
                        st.warning("Fiche issue du tableau fourni — données et proximité non vérifiées. Confirmer avant tout déplacement.")
                        for champ,libelle in [('adresse','Adresse indiquée'),('commune','Commune'),('telephone','Téléphone'),('horaires','Horaires'),('distance','Distance'),('temps_trajet','Temps de trajet'),('transport','Transport'),('informations','Informations'),('derniere_verification','Dernière vérification')]:
                            if c.get(champ): st.markdown(f"**{libelle} :** {c[champ]}")
                        url=c.get('lien_maps','').strip()
                        if not url and c.get('adresse','').strip():
                            url='https://www.google.com/maps/search/?api=1&query='+quote(c['adresse'])
                        if url.startswith(('https://','http://')):
                            st.link_button("🗺️ Ouvrir dans Google Maps",url,use_container_width=True)
                        else:
                            st.info("Aucune adresse exploitable pour afficher une carte. Complète commerces.csv.")
        elif st.session_state.parcours=='faq':
            if st.session_state.situation is None:
                st.markdown("### 📋 Quelle situation te concerne ?")
                for a in range(0,len(SITUATIONS),2):
                    cols=st.columns(2)
                    for j in range(a,min(a+2,len(SITUATIONS))):
                        with cols[j-a]:
                            nom,desc,_=SITUATIONS[j]
                            st.button(nom,key=f'sit-{j}',on_click=selectionner_situation,args=(j,),use_container_width=True)
                            st.caption(desc)
            else:
                st.button("⬅️ Changer de situation",on_click=accueil,use_container_width=True)
                nom,description,cas=SITUATIONS[st.session_state.situation]
                st.markdown(f"### {nom}")
                if st.session_state.cas is None:
                    st.write("**Quel cas correspond à ta situation ?**")
                    for pos,(titre,index) in enumerate(cas):
                        st.button('👉 '+titre,key=f'cas-{st.session_state.situation}-{pos}',
                                  on_click=selectionner_cas,args=(index,),use_container_width=True)
                else:
                    st.button("⬅️ Voir les autres cas possibles",on_click=revenir_aux_cas,use_container_width=True)
                    i=st.session_state.cas
                    item=faq[i]
                    titre_cas=next((titre for titre,j in cas if j==i),item['question'])
                    st.markdown('<div class="small-label">💬 Ta situation</div>',unsafe_allow_html=True)
                    st.markdown('<div class="bubble-q">'+__import__('html').escape(titre_cas)+'</div>',unsafe_allow_html=True)
                    st.markdown('<div class="small-label">🌟 La réponse Aroéven</div>',unsafe_allow_html=True)
                    st.markdown('<div class="bubble-a">'+__import__('html').escape(item['reponse']).replace('\n','<br>')+'</div>',unsafe_allow_html=True)
                    st.markdown('### 🤔 Un autre cas ?')
                    for pos,(titre,index) in enumerate(cas):
                        if index!=i:
                            st.button('👉 '+titre,key=f'autre-{st.session_state.situation}-{pos}',
                                      on_click=selectionner_cas,args=(index,),use_container_width=True)

st.divider()
st.caption(f"💚 {len(faq)} réponses Aroéven · {len(PLACES)} lieux · Sans IA ni barre de recherche")
st.caption("⚠️ Vérifier les établissements et les informations locales avant utilisation. Les consignes réglementaires internes restent à confirmer auprès de l’Aroéven.")
