"""EmbryoSim : interface web d'aide à la décision de transfert embryonnaire.

Lancer : streamlit run app.py
"""
import json
import re
from datetime import date, datetime
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import config
from i18n import LANGUES, T, date_courte, en, fige, langue, pct, plan_texte, valeur

MARQUE, SLOGAN = "EmbryoSim", "Fewer attempts. More births."

st.set_page_config(page_title=f"{MARQUE} · {SLOGAN}", page_icon=str(config.RACINE / "assets" / "embryosim-icon.png"), layout="wide",
                   initial_sidebar_state="expanded")

# Langue : conservée dans l'URL (?lang=en) pour survivre au rechargement de la page
if "langue" not in st.session_state:
    st.session_state["langue"] = st.query_params.get("lang", "fr") \
        if st.query_params.get("lang") in LANGUES else "fr"
st.query_params["lang"] = st.session_state["langue"]


def garder_saisie():
    """Au changement de langue, les libellés changent et Streamlit recrée les
    widgets : on réaffecte leurs valeurs pour que la saisie ne soit pas perdue."""
    for k in list(st.session_state):
        if isinstance(k, str) and (k.startswith("k_") or k == "page"):
            st.session_state[k] = st.session_state[k]

BLEU, BLEU_FONCE, ORANGE, GRIS = "#257de0", "#0e3d7e", "#f47230", "#b8c2cf"
REGISTRE = config.DOSSIER_DONNEES / "registre_decisions.csv"
PARAMS = config.DOSSIER_DONNEES / "parametres_centre.json"
R, M = config.DOSSIER_RESULTATS, config.DOSSIER_MODELES
SPERME = {"Normal": "normal", "Altération modérée": "modere", "Altération sévère": "severe"}

PAGES = {
    "Nouvelle décision": (":material/biotech:", "Recommandation pour les embryons du jour"),
    "Registre": (":material/folder_open:", "Historique des décisions validées"),
    "Activité": (":material/monitoring:", "Indicateurs du laboratoire"),
    "Politique du centre": (":material/insights:", "Stratégie optimisée sur une population simulée"),
    "Paramètres": (":material/tune:", "Centre, priorités et précision du calcul"),
}

def logo(taille: int) -> str:
    """Logo EmbryoSim (assets/embryosim-logo.svg) en SVG inline, à la taille voulue."""
    svg = (config.RACINE / "assets" / "embryosim-logo.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<metadata>.*?</metadata>|<title.*?</title>|<!--.*?-->", "", svg, flags=re.S)
    # sur une seule ligne : une ligne vide ou indentée casserait le rendu Markdown
    svg = re.sub(r">\s+<", "><", svg).strip().replace(' xmlns:c2pa="http://c2pa.org/manifest"', "")
    svg = re.sub(r'width="128" height="128" role="img" aria-labelledby="t"',
                 f'width="{taille}" height="{taille}" aria-hidden="true"', svg, count=1)
    # identifiant unique : le logo apparaît plusieurs fois dans la page
    return svg.replace('"tuile"', f'"tuile{taille}"').replace("#tuile)", f"#tuile{taille})")

st.markdown("""
<style>
#MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stDecoration"] {display:none !important;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 3.2rem; padding-bottom: 2rem; max-width: 1320px;}

/* ---- Bandeau de marque ---- */
.hero {display:flex; justify-content:space-between; align-items:center; gap:1rem; flex-wrap:wrap;
  background: linear-gradient(120deg, #0d2747 0%, #14427a 55%, #257de0 100%);
  border-radius:18px; padding:1.25rem 1.6rem; color:#fff; margin-bottom:1.4rem;
  box-shadow: 0 10px 30px -12px rgba(13,39,71,.45);}
.hero .gauche {display:flex; align-items:center; gap:.9rem;}
.hero .nom {font-size:2rem; font-weight:800; letter-spacing:-.035em; line-height:1.15;}
.hero .slogan {font-size:.98rem; opacity:.85; font-weight:500;}
.hero .logo {display:flex; filter: drop-shadow(0 4px 10px rgba(0,0,0,.25));}
.hero .puces {display:flex; gap:.5rem; flex-wrap:wrap;}
.puce {background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.22);
  padding:.35rem .75rem; border-radius:999px; font-size:.82rem; font-weight:500; white-space:nowrap;}

/* ---- Titre de page ---- */
.titre-page {margin:.2rem 0 1.1rem 0;}
.titre-page h2 {font-size:1.45rem; margin:0; padding:0; font-weight:750; letter-spacing:-.02em;}
.titre-page p {margin:.15rem 0 0 0; color:#64748b; font-size:.92rem;}

/* ---- Cartes (conteneurs à clé "carte...") ---- */
div[class*="st-key-carte"] {background:#fff; border:1px solid #e3e9f1 !important;
  border-radius:16px !important; padding:1.15rem 1.25rem 1.2rem 1.25rem;
  box-shadow: 0 1px 2px rgba(16,35,58,.04), 0 6px 18px -10px rgba(16,35,58,.12);}
.etape {display:flex; align-items:center; gap:.6rem; font-weight:700; font-size:1.02rem;
  margin-bottom:.35rem;}
.etape .num {width:28px; height:28px; border-radius:9px; display:inline-flex; align-items:center;
  justify-content:center; background:#eaf2fd; color:#1b64be; font-weight:800; font-size:.9rem;}
.etape .aide {font-weight:500; color:#64748b; font-size:.82rem; margin-left:auto;}
.section {font-weight:700; font-size:1.02rem; margin:0 0 .6rem 0;}

/* ---- Recommandation ---- */
.reco {border-radius:16px; padding:1.3rem 1.4rem; color:#0d2747; height:100%;
  background: linear-gradient(135deg, #eaf2fd 0%, #f7faff 100%); border:1px solid #cfe1f8;}
.badge {display:inline-flex; align-items:center; gap:.35rem; background:#257de0; color:#fff;
  border-radius:999px; padding:.22rem .7rem; font-size:.75rem; font-weight:700;
  letter-spacing:.03em; text-transform:uppercase;}
.reco .option {font-size:1.7rem; font-weight:800; letter-spacing:-.03em; margin:.55rem 0 .9rem 0;
  line-height:1.15;}
.plan {display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:.7rem;}
.plan .case {background:#fff; border:1px solid #dbe7f6; border-radius:12px; padding:.7rem .85rem;}
.plan .k {font-size:.72rem; text-transform:uppercase; letter-spacing:.06em; color:#64748b;
  font-weight:600;}
.plan .v {font-size:.95rem; font-weight:600; margin-top:.2rem; color:#16233a;}
.dossier {font-size:.85rem; color:#475569; margin-left:.6rem;}

/* ---- Indicateurs ---- */
.kpis {display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:.8rem; height:100%;}
.kpis.ligne {grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); margin-bottom:1rem;}
.kpi {background:#fff; border:1px solid #e3e9f1; border-radius:14px; padding:.9rem 1rem;
  box-shadow: 0 1px 2px rgba(16,35,58,.04);}
.kpi .k {font-size:.78rem; color:#64748b; font-weight:600; min-height:2.6em;}
.kpis.ligne .kpi .k {min-height:0;}
.kpi .v {font-size:1.65rem; font-weight:800; letter-spacing:-.03em; margin:.15rem 0 .45rem 0;
  color:#16233a;}
.jauge {height:6px; background:#edf1f6; border-radius:99px; overflow:hidden;}
.jauge span {display:block; height:100%; border-radius:99px; background:#257de0;}
.jauge.risque span {background:#f47230;}

/* ---- État vide ---- */
.vide {text-align:center; padding:2.4rem 1rem; color:#64748b;}
.vide .ico {font-size:2.2rem; margin-bottom:.4rem;}
.vide .t {font-weight:700; color:#16233a; font-size:1.05rem;}

/* ---- Navigation latérale ---- */
section[data-testid="stSidebar"] {border-right:none;}
section[data-testid="stSidebar"] .block-container {padding-top: 1.2rem;}
.marque-lat {display:flex; align-items:center; gap:.6rem; margin:.2rem 0 .2rem 0;}
.marque-lat .nom {font-size:1.35rem; font-weight:800; letter-spacing:-.03em; color:#fff;}
.marque-lat .logo {display:flex;}
.slogan-lat {font-size:.8rem; color:#9fb4d1; margin:.1rem 0 1.2rem 0;}
.rubrique {font-size:.7rem; letter-spacing:.09em; text-transform:uppercase; color:#7f97b8;
  font-weight:700; margin:.4rem 0 .4rem .2rem;}
section[data-testid="stSidebar"] [data-testid="stRadio"],
section[data-testid="stSidebar"] [data-testid="stRadioGroup"] {width:100%;}
section[data-testid="stSidebar"] [data-testid="stRadioGroup"] {display:flex; flex-direction:column;
  align-items:stretch !important; gap:.2rem;}
section[data-testid="stSidebar"] [data-testid="stRadio"] > div,
section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]) {
  width:100% !important;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {display:flex; width:100% !important;
  max-width:none !important; box-sizing:border-box;
  margin:0; padding:.6rem .8rem; border-radius:10px; transition:background .15s; cursor:pointer;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div {width:100%;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {
  display:none;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] p {font-size:.95rem;
  color:#c9d6e8; margin:0;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] p span[role="img"] {
  font-size:1.2rem; margin-right:.35rem; color:#7fa6d6; vertical-align:-4px;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {
  background:rgba(255,255,255,.06);}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {
  background:rgba(106,171,241,.16); box-shadow: inset 3px 0 0 #6aabf1;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] p {
  color:#fff; font-weight:650;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] p span[role="img"] {
  color:#9cc8f7;}
.carte-lat {border:1px solid rgba(255,255,255,.12); border-radius:12px; padding:.75rem .85rem;
  font-size:.8rem; color:#c3d2e6; margin-top:1.2rem; line-height:1.55;}
.carte-lat b {color:#fff;}

.pied {font-size:.75rem; color:#8a97a8; margin-top:2.2rem; text-align:center;}
@media (max-width: 900px) {.plan {grid-template-columns: 1fr;} .hero .nom {font-size:1.6rem;}}
</style>""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Persistance et formats
# -----------------------------------------------------------------------------
def lire_parametres():
    if PARAMS.exists():
        return json.loads(PARAMS.read_text(encoding="utf-8"))
    return {"centre": "Laboratoire de FIV", "poids": dict(config.POIDS_SCORE),
            "simulations": 4000}


def ecrire_parametres(p):
    PARAMS.write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")


def lire_registre():
    if REGISTRE.exists():
        return pd.read_csv(REGISTRE, dtype={"dossier": str})
    return pd.DataFrame()


def enregistrer(ligne: dict):
    df = pd.concat([lire_registre(), pd.DataFrame([ligne])], ignore_index=True)
    df.to_csv(REGISTRE, index=False)


def kpi(label, valeur, jauge=None, risque=False):
    barre = ""
    if jauge is not None:
        barre = (f'<div class="jauge{" risque" if risque else ""}">'
                 f'<span style="width:{max(0, min(1, jauge)) * 100:.1f}%"></span></div>')
    return (f'<div class="kpi"><div class="k">{escape(label)}</div>'
            f'<div class="v">{escape(str(valeur))}</div>{barre}</div>')


def etat_vide(icone, titre, texte=""):
    st.markdown(f'<div class="vide"><div class="ico">{icone}</div><div class="t">{escape(titre)}'
                f'</div><div>{escape(texte)}</div></div>', unsafe_allow_html=True)


def style_graphique(c):
    return (c.configure(background="#ffffff").configure_view(strokeWidth=0)
             .configure_axis(gridColor="#eef2f7", domain=False, tickColor="#dfe6ef",
                             labelLimit=260, labelFontSize=12,
                             labelColor="#475569", titleColor="#64748b", labelFont="Inter",
                             titleFont="Inter", titleFontWeight=600)
             .configure_text(font="Inter"))


@st.cache_data(show_spinner=False)
def calculer(patiente_items, embryons_items, stade, n, poids_items):
    from decision import simuler_cycle
    df = simuler_cycle(dict(patiente_items), dict(embryons_items), stade, n=n,
                       poids=dict(poids_items))
    return df.drop(columns="_opt")


def option_par_code(code, res):
    from decision import options_disponibles
    nb = sum(res["embryons"].values())
    return {o.code: o for o in options_disponibles(res["stade"], nb)}[code]


def fiche_html(d: dict, options: pd.DataFrame) -> str:
    lignes = "".join(
        f"<tr><td>{escape(valeur(r['option']))}</td><td>{pct(r['naissance_1er'])}</td>"
        f"<td>{pct(r['naissance_cumulee'])}</td><td>{pct(r['jumeaux'])}</td>"
        f"<td>{r['transferts']:.2f}</td></tr>" for _, r in options.iterrows())
    sep = ":" if en() else " :"
    champs = [(T("Dossier"), d["dossier"]), (T("Date de ponction"), d["date_ponction"]),
              (T("Âge"), f"{d['age']} {T('ans')}"), ("AMH", f"{d['amh']} ng/mL"),
              (T("IMC"), d["imc"]),
              (T("Tentatives antérieures"), d["nb_fiv_anterieures"]),
              (T("Ovocytes / MII"), f"{d['nb_ovocytes']} / {d['nb_mii']}"),
              (T("Endomètre"), f"{d['epaisseur_endometre']} mm"),
              (T("Embryons"), f"{d['stade']}{sep} {d['embryons_A']} A, {d['embryons_B']} B, "
                              f"{d['embryons_C']} C"),
              (T("Recommandation"), valeur(d["recommandation"])),
              (T("Décision retenue"), valeur(d["decision"])),
              (T("Transfert"), plan_texte(d["plan_transfert"])),
              (T("Congélation"), plan_texte(d["plan_congelation"])),
              (T("Opérateur"), d["operateur"]), (T("Commentaire"), d["commentaire"] or "—"),
              (T("Enregistré le"), d["horodatage"])]
    info = "".join(f"<tr><th>{escape(str(k))}</th><td>{escape(str(v))}</td></tr>"
                   for k, v in champs)
    return f"""<!DOCTYPE html><html lang="{langue()}"><head><meta charset="utf-8">
<title>{T("Fiche de décision")} {escape(d['dossier'])}</title>
<style>body{{font-family:Inter,Segoe UI,Arial,sans-serif;margin:32px;color:#16233a}}
.bandeau{{display:flex;align-items:center;gap:12px;padding:16px 20px;border-radius:14px;
background:linear-gradient(120deg,#0d2747,#257de0);color:#fff;margin-bottom:20px}}
.bandeau .n{{font-size:24px;font-weight:800;letter-spacing:-.5px}} .bandeau .s{{opacity:.85;font-size:13px}}
h1{{font-size:18px;margin:0 0 4px}} .m{{color:#64748b;font-size:12px;margin-bottom:16px}}
table{{border-collapse:collapse;width:100%;margin:10px 0 22px}}
th,td{{border:1px solid #e3e9f1;padding:7px 9px;text-align:left;font-size:13px}}
th{{background:#f4f7fb;width:210px;font-weight:600}} h2{{font-size:15px;margin-top:20px}}
.sig{{margin-top:46px;display:flex;gap:80px;font-size:13px}}
@media print{{.bandeau{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}</style></head><body>
<div class="bandeau">{logo(44)}<div><div class="n">{MARQUE}</div><div class="s">{SLOGAN}</div></div></div>
<h1>{escape(lire_parametres()['centre'])} · {T("Fiche de décision de transfert")}</h1>
<div class="m">{T("Dossier")} {escape(d['dossier'])} · {escape(d['horodatage'])}</div>
<table>{info}</table>
<h2>{T("Options évaluées")}</h2>
<table><tr><th>{T("Option")}</th><th>{T("Naissance au 1er transfert")}</th>
<th>{T("Naissance cumulée")}</th><th>{T("Grossesse gémellaire")}</th>
<th>{T("Transferts attendus")}</th></tr>{lignes}</table>
<div class="sig"><div>{T("Biologiste")}{sep} ____________________</div>
<div>{T("Médecin")}{sep} ____________________</div></div></body></html>"""


# -----------------------------------------------------------------------------
# Structure : barre latérale, bandeau, titre
# -----------------------------------------------------------------------------
params = lire_parametres()
manquants = [f for f in ["modele_embryon.joblib", "calibrage_simulateur.json"]
             if not (M / f).exists()]

with st.sidebar:
    st.markdown(f'<div class="marque-lat"><span class="logo">{logo(34)}</span>'
                f'<span class="nom">{MARQUE}</span></div>'
                f'<div class="slogan-lat">{SLOGAN}</div>', unsafe_allow_html=True)
    st.segmented_control(T("Langue"), list(LANGUES), key="langue", required=True,
                         on_change=garder_saisie,
                         format_func=lambda l: f"{l.upper()} · {LANGUES[l]}",
                         label_visibility="collapsed", width="stretch")
    st.markdown(f'<div class="rubrique">{T("Menu")}</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", list(PAGES), label_visibility="collapsed",
                    format_func=lambda p, tr=fige(T): f"{PAGES[p][0]} {tr(p)}",
                    key="page")
    nb_dec = len(lire_registre())
    st.markdown(f'<div class="carte-lat"><b>{escape(T(params["centre"]))}</b><br>'
                f'{date_courte(date.today())}<br>{nb_dec} '
                f'{T("décisions enregistrées" if nb_dec > 1 else "décision enregistrée")}'
                f'</div>', unsafe_allow_html=True)

st.markdown(f"""<div class="hero"><div class="gauche"><span class="logo">{logo(52)}</span>
<div><div class="nom">{MARQUE}</div><div class="slogan">{SLOGAN}</div></div></div>
<div class="puces"><span class="puce">🏥 {escape(T(params['centre']))}</span>
<span class="puce">📅 {date_courte(date.today())}</span></div></div>
<div class="titre-page"><h2>{escape(T(page))}</h2><p>{escape(T(PAGES[page][1]))}</p></div>""",
            unsafe_allow_html=True)

if manquants:
    st.error(T("Modèles absents. Exécuter `python lancer_tout.py`."), icon=":material/error:")
    st.stop()


# -----------------------------------------------------------------------------
# Nouvelle décision
# -----------------------------------------------------------------------------
def page_decision():
    with st.form("saisie", border=False):
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1, st.container(border=True, key="carte_patiente"):
            st.markdown(f'<div class="etape"><span class="num">1</span>{T("Patiente")}</div>',
                        unsafe_allow_html=True)
            dossier = st.text_input(T("N° de dossier"), placeholder=T("ex. 2026-0412"), key="k_dossier")
            a, b = st.columns(2)
            age = a.number_input(T("Âge (ans)"), 18, 50, 34, key="k_age")
            amh = b.number_input("AMH (ng/mL)", 0.01, 20.0, 2.0, 0.1, format="%.2f", key="k_amh")
            a, b = st.columns(2)
            imc = a.number_input(T("IMC (kg/m²)"), 15.0, 50.0, 24.0, 0.5, format="%.1f", key="k_imc")
            duree = b.number_input(T("Infertilité (ans)"), 0.0, 20.0, 3.0, 0.5, format="%.1f", key="k_duree")
            nb_ant = st.number_input(T("Tentatives de FIV antérieures"), 0, 15, 0, key="k_nb_ant")
        with c2, st.container(border=True, key="carte_cycle"):
            st.markdown(f'<div class="etape"><span class="num">2</span>{T("Cycle")}</div>',
                        unsafe_allow_html=True)
            d_ponction = st.date_input(T("Date de ponction"), date.today(),
                                       format="DD/MM/YYYY", key="k_ponction")
            a, b = st.columns(2)
            nb_ovo = a.number_input(T("Ovocytes"), 1, 60, 10, key="k_ovo")
            nb_mii = b.number_input(T("Dont MII"), 0, 60, 8, key="k_mii")
            endo = st.number_input(T("Endomètre (mm)"), 3.0, 20.0, 9.5, 0.5, format="%.1f", key="k_endo")
            sperme = st.selectbox(T("Sperme"), list(SPERME), format_func=fige(T), key="k_sperme")
        with c3, st.container(border=True, key="carte_embryons"):
            st.markdown(f'<div class="etape"><span class="num">3</span>{T("Embryons")}</div>',
                        unsafe_allow_html=True)
            stade = st.radio(T("Jour d'évaluation"), ["J3", "J5"], index=1, horizontal=True,
                             format_func=lambda s, e=en(): s.replace("J", "Day ") if e else s,
                             key="k_stade")
            e_a = st.number_input(T("Grade A · top"), 0, 30, 2, key="k_ea")
            e_b = st.number_input(T("Grade B · bon"), 0, 30, 1, key="k_eb")
            e_c = st.number_input(T("Grade C · moyen"), 0, 30, 0, key="k_ec")
        soumis = st.form_submit_button(T("Calculer la recommandation"), type="primary",
                                       icon=":material/auto_awesome:", width="stretch")

    if soumis:
        erreurs = []
        if not dossier.strip():
            erreurs.append("Indiquer le n° de dossier.")
        if nb_mii > nb_ovo:
            erreurs.append("Le nombre d'ovocytes MII dépasse le nombre d'ovocytes ponctionnés.")
        if e_a + e_b + e_c == 0:
            erreurs.append("Indiquer au moins un embryon.")
        if e_a + e_b + e_c > nb_mii and nb_mii > 0:
            erreurs.append("Plus d'embryons que d'ovocytes matures.")
        if erreurs:
            for e in erreurs:
                st.error(T(e), icon=":material/error:")
            st.session_state.pop("resultat", None)
        else:
            patiente = {"age": int(age), "amh": float(amh), "imc": float(imc),
                        "duree_infertilite": float(duree), "nb_fiv_anterieures": int(nb_ant),
                        "nb_ovocytes": int(nb_ovo), "epaisseur_endometre": float(endo),
                        "qualite_sperme": SPERME[sperme]}
            embryons = {"A": int(e_a), "B": int(e_b), "C": int(e_c)}
            with st.spinner(T("Simulation des options...")):
                options = calculer(tuple(patiente.items()), tuple(embryons.items()), stade,
                                   params["simulations"], tuple(params["poids"].items()))
            st.session_state["resultat"] = {
                "dossier": dossier.strip(), "date_ponction": d_ponction.isoformat(),
                "nb_mii": int(nb_mii), "sperme": sperme, "patiente": patiente,
                "embryons": embryons, "stade": stade, "options": options}
            st.session_state.pop("enregistre", None)

    res = st.session_state.get("resultat")
    if not res:
        with st.container(border=True, key="carte_vide"):
            etat_vide("🧬", T("Prêt pour un nouveau dossier"),
                      T("Renseignez les trois blocs puis lancez le calcul."))
        return

    from decision import plan
    options = res["options"]
    meilleure = options.iloc[0]
    p_reco = plan(option_par_code(meilleure["code"], res), res["embryons"], res["stade"])
    st.write("")

    g, d = st.columns([7, 5], gap="medium")
    with g:
        st.markdown(f"""<div class="reco"><span class="badge">{T("★ Recommandé")}</span>
<span class="dossier">{T("Dossier")} {escape(res['dossier'])} · {escape(res['stade'])}</span>
<div class="option">{escape(valeur(meilleure['option']))}</div>
<div class="plan"><div class="case"><div class="k">{T("Action")}</div><div class="v">{escape(plan_texte(p_reco['action']))}</div></div>
<div class="case"><div class="k">{T("Transférer")}</div><div class="v">{escape(plan_texte(p_reco['transferer']))}</div></div>
<div class="case"><div class="k">{T("Congeler")}</div><div class="v">{escape(plan_texte(p_reco['congeler']))}</div></div>
</div></div>""", unsafe_allow_html=True)
    with d:
        st.markdown('<div class="kpis">'
                    + kpi(T("Naissance au 1er transfert"), pct(meilleure["naissance_1er"]),
                          meilleure["naissance_1er"])
                    + kpi(T("Naissance cumulée"), pct(meilleure["naissance_cumulee"]),
                          meilleure["naissance_cumulee"])
                    + kpi(T("Grossesse gémellaire"), pct(meilleure["jumeaux"]),
                          meilleure["jumeaux"], risque=True)
                    + kpi(T("Hyperstimulation"), pct(meilleure["hso"]), meilleure["hso"],
                          risque=True)
                    + "</div>", unsafe_allow_html=True)
    st.write("")

    with st.container(border=True, key="carte_options"):
        st.markdown(f'<div class="section">{T("Comparaison des options")}</div>',
                    unsafe_allow_html=True)
        tab = pd.DataFrame({
            "etoile": ["★" if i == 0 else "" for i in range(len(options))],
            "option": options["option"].map(valeur),
            "naissance_1er": options["naissance_1er"] * 100,
            "naissance_cumulee": options["naissance_cumulee"] * 100,
            "jumeaux": options["jumeaux"] * 100,
            "transferts": options["transferts"],
            "cout": options["cout"],
        })
        st.dataframe(tab, hide_index=True, width="stretch", column_config={
            "etoile": st.column_config.TextColumn("", width=30),
            "option": st.column_config.TextColumn(T("Option"), width="medium"),
            "naissance_1er": st.column_config.ProgressColumn(
                T("Naissance 1er transfert"), format="%.1f %%", min_value=0, max_value=100),
            "naissance_cumulee": st.column_config.ProgressColumn(
                T("Naissance cumulée"), format="%.1f %%", min_value=0, max_value=100),
            "jumeaux": st.column_config.NumberColumn(T("Gémellaire"), format="%.1f %%"),
            "transferts": st.column_config.NumberColumn(T("Transferts"), format="%.2f"),
            "cout": st.column_config.NumberColumn(T("Coût à venir"), format="%.0f MAD"),
        })

    st.write("")
    with st.container(border=True, key="carte_validation"):
        st.markdown(f'<div class="section">{T("Validation")}</div>', unsafe_allow_html=True)
        with st.form("validation", border=False):
            v1, v2 = st.columns([3, 2])
            choix = v1.selectbox(T("Décision retenue"), list(options["option"]), index=0,
                                 format_func=fige(valeur), key="k_choix")
            operateur = v2.text_input(T("Opérateur"), placeholder=T("Nom du biologiste"),
                                      key="k_operateur")
            commentaire = st.text_input(T("Commentaire"), placeholder=T("Facultatif"),
                                        key="k_commentaire")
            valider = st.form_submit_button(T("Enregistrer la décision"), type="primary",
                                            icon=":material/check_circle:")
        if valider:
            if not operateur.strip():
                st.error(T("Indiquer l'opérateur."), icon=":material/error:")
            else:
                ligne_opt = options[options["option"] == choix].iloc[0]
                p_ret = plan(option_par_code(ligne_opt["code"], res), res["embryons"],
                             res["stade"])
                p = res["patiente"]
                fiche = {
                    "horodatage": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "dossier": res["dossier"], "date_ponction": res["date_ponction"],
                    "age": p["age"], "amh": p["amh"], "imc": p["imc"],
                    "nb_fiv_anterieures": p["nb_fiv_anterieures"],
                    "nb_ovocytes": p["nb_ovocytes"], "nb_mii": res["nb_mii"],
                    "epaisseur_endometre": p["epaisseur_endometre"], "sperme": res["sperme"],
                    "stade": res["stade"], "embryons_A": res["embryons"]["A"],
                    "embryons_B": res["embryons"]["B"], "embryons_C": res["embryons"]["C"],
                    "recommandation": meilleure["option"], "decision": choix,
                    "conforme": choix == meilleure["option"],
                    "plan_transfert": p_ret["transferer"], "plan_congelation": p_ret["congeler"],
                    "p_naissance_1er": round(ligne_opt["naissance_1er"], 4),
                    "p_naissance_cumulee": round(ligne_opt["naissance_cumulee"], 4),
                    "p_jumeaux": round(ligne_opt["jumeaux"], 4),
                    "operateur": operateur.strip(), "commentaire": commentaire.strip(),
                }
                enregistrer(fiche)
                st.session_state["enregistre"] = fiche
                st.toast(f"{T('Décision enregistrée')} · {T('Dossier').lower()} {fiche['dossier']}",
                         icon=":material/check_circle:")
        if st.session_state.get("enregistre"):
            f = st.session_state["enregistre"]
            st.success(f"{T('Décision enregistrée')} · {T('Dossier').lower()} {f['dossier']} · "
                       f"{f['horodatage']}",
                       icon=":material/task_alt:")
            st.download_button(T("Télécharger la fiche de décision"),
                               fiche_html(f, options).encode("utf-8"),
                               file_name=f"decision_{f['dossier']}.html", mime="text/html",
                               icon=":material/download:")


# -----------------------------------------------------------------------------
# Registre
# -----------------------------------------------------------------------------
def page_registre():
    reg = lire_registre()
    if reg.empty:
        with st.container(border=True, key="carte_vide_reg"):
            etat_vide("🗂️", T("Aucune décision enregistrée"),
                      T("Les décisions validées apparaîtront ici."))
        return
    with st.container(border=True, key="carte_filtres"):
        f1, f2, f3 = st.columns(3)
        recherche = f1.text_input(T("Rechercher un dossier"), placeholder=T("N° de dossier"), key="k_rech",
                                  icon=":material/search:")
        ops = f2.multiselect(T("Opérateur"), sorted(reg["operateur"].dropna().unique()),
                             placeholder=T("Tous"), key="k_ops")
        decs = f3.multiselect(T("Décision"), sorted(reg["decision"].dropna().unique()),
                              placeholder=T("Toutes"), format_func=fige(valeur), key="k_decs")
    vue = reg.copy()
    if recherche:
        vue = vue[vue["dossier"].str.contains(recherche, case=False, na=False)]
    if ops:
        vue = vue[vue["operateur"].isin(ops)]
    if decs:
        vue = vue[vue["decision"].isin(decs)]
    vue = vue.sort_values("horodatage", ascending=False)
    st.write("")
    with st.container(border=True, key="carte_registre"):
        h1, h2 = st.columns([3, 1])
        h1.markdown(f'<div class="section">{len(vue)} '
                    f'{T("décisions" if len(vue) > 1 else "décision")}</div>', unsafe_allow_html=True)
        h2.download_button(T("Exporter CSV"), vue.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"registre_{date.today():%Y%m%d}.csv", mime="text/csv",
                           icon=":material/download:", width="stretch")
        aff = vue.assign(p_naissance_cumulee=vue["p_naissance_cumulee"] * 100)
        for col in ["recommandation", "decision", "plan_transfert", "plan_congelation"]:
            aff[col] = aff[col].map(valeur)
        st.dataframe(aff, hide_index=True, width="stretch",
                     column_order=["horodatage", "dossier", "age", "stade", "embryons_A",
                                   "embryons_B", "embryons_C", "recommandation", "decision",
                                   "conforme", "plan_transfert", "plan_congelation",
                                   "p_naissance_cumulee", "operateur", "commentaire"],
                     column_config={
                         "horodatage": T("Date"), "dossier": T("Dossier"), "age": T("Âge"),
                         "stade": T("Stade"), "embryons_A": "A", "embryons_B": "B",
                         "embryons_C": "C", "recommandation": T("Recommandation"),
                         "decision": T("Décision"),
                         "conforme": st.column_config.CheckboxColumn(T("Conforme")),
                         "plan_transfert": T("Transfert"),
                         "plan_congelation": T("Congélation"),
                         "p_naissance_cumulee": st.column_config.ProgressColumn(
                             T("Naissance cumulée"), format="%.1f %%", min_value=0,
                             max_value=100),
                         "operateur": T("Opérateur"), "commentaire": T("Commentaire")})


# -----------------------------------------------------------------------------
# Activité
# -----------------------------------------------------------------------------
def page_activite():
    reg = lire_registre()
    if reg.empty:
        with st.container(border=True, key="carte_vide_act"):
            etat_vide("📈", T("Pas encore d'activité"),
                      T("Les indicateurs s'affichent dès la première décision enregistrée."))
        return
    reg["mois"] = pd.to_datetime(reg["horodatage"]).dt.to_period("M").astype(str)
    p_set = reg["decision"].str.contains("SET").mean()
    p_fa = reg["decision"].str.contains("reeze-all").mean()
    p_conf = reg["conforme"].astype(str).eq("True").mean()
    st.markdown('<div class="kpis ligne">'
                + kpi(T("Décisions"), len(reg))
                + kpi(T("Âge moyen"), f"{reg['age'].mean():.1f} {T('ans')}"
                      if en() else f"{reg['age'].mean():.1f} ans".replace(".", ","))
                + kpi("SET", pct(p_set), p_set)
                + kpi("Freeze-all", pct(p_fa), p_fa)
                + kpi(T("Conformité à la recommandation"), pct(p_conf), p_conf)
                + "</div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2, gap="medium")
    with c1, st.container(border=True, key="carte_act_options"):
        st.markdown(f'<div class="section">{T("Décisions par option")}</div>',
                    unsafe_allow_html=True)
        cpt = reg["decision"].map(valeur).value_counts().rename_axis("decision") \
            .reset_index(name="n")
        st.altair_chart(style_graphique(
            alt.Chart(cpt).mark_bar(cornerRadiusEnd=5, color=BLEU, height=18)
            .encode(y=alt.Y("decision:N", sort="-x", title=None),
                    x=alt.X("n:Q", title=T("Nombre"), axis=alt.Axis(tickMinStep=1)),
                    tooltip=[alt.Tooltip("decision:N", title=T("Décision")),
                             alt.Tooltip("n:Q", title=T("Nombre"))])
            .properties(height=max(150, 40 * len(cpt) + 50))), width="stretch")
    with c2, st.container(border=True, key="carte_act_mois"):
        st.markdown(f'<div class="section">{T("Décisions par mois")}</div>',
                    unsafe_allow_html=True)
        mois = reg.groupby("mois").size().reset_index(name="n")
        st.altair_chart(style_graphique(
            alt.Chart(mois).mark_bar(cornerRadiusEnd=5, color=BLEU, size=28)
            .encode(x=alt.X("mois:N", title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("n:Q", title=T("Nombre"), axis=alt.Axis(tickMinStep=1)),
                    tooltip=[alt.Tooltip("mois:N", title=T("Mois")),
                             alt.Tooltip("n:Q", title=T("Nombre"))]).properties(height=240)), width="stretch")
    st.write("")
    with st.container(border=True, key="carte_act_age"):
        st.markdown('<div class="section">' + T("Par tranche d'âge") + '</div>',
                    unsafe_allow_html=True)
        from donnees import tranche_age
        reg["tranche"] = tranche_age(reg["age"]).astype(str)
        t = reg.groupby("tranche").agg(
            decisions=("dossier", "size"),
            set_=("decision", lambda s: s.str.contains("SET").mean() * 100),
            freeze_all=("decision", lambda s: s.str.contains("reeze-all").mean() * 100),
            p_naissance=("p_naissance_cumulee", lambda s: s.mean() * 100)).reindex(
                [l for l in config.LIBELLES_AGE if l in set(reg["tranche"])])
        st.dataframe(t.rename_axis(T("Âge")), width="stretch", column_config={
            "decisions": T("Décisions"),
            "set_": st.column_config.ProgressColumn("SET", format="%.0f %%",
                                                    min_value=0, max_value=100),
            "freeze_all": st.column_config.ProgressColumn("Freeze-all", format="%.0f %%",
                                                          min_value=0, max_value=100),
            "p_naissance": st.column_config.ProgressColumn(
                T("Naissance cumulée moyenne"), format="%.1f %%", min_value=0, max_value=100)})


# -----------------------------------------------------------------------------
# Politique du centre
# -----------------------------------------------------------------------------
def tableau_strategies(comp):
    d = pd.DataFrame({
        "naissance": comp["naissance"] * 100,
        "jumeaux": comp["jumeaux"] * 100,
        "transferts": comp["transferts"],
        "cout": comp["cout"],
        "score": comp["score"]}, index=comp.index.map(valeur)).rename_axis(T("Stratégie"))
    st.dataframe(d, width="stretch", column_config={
        "naissance": st.column_config.ProgressColumn(
            T("Naissance / ponction"), format="%.1f %%", min_value=0, max_value=100),
        "jumeaux": st.column_config.NumberColumn(T("Gémellaire"), format="%.1f %%"),
        "transferts": st.column_config.NumberColumn(T("Transferts"), format="%.2f"),
        "cout": st.column_config.NumberColumn(T("Coût moyen"), format="%.0f MAD"),
        "score": st.column_config.NumberColumn(T("Score"), format="%.3f")})


def page_politique():
    if (R / "strategie_optimale.json").exists():
        info = json.loads((R / "strategie_optimale.json").read_text(encoding="utf-8"))
        description = info["description"]
        if en() and "parametres" in info:
            from strategies import Strategie
            description = Strategie(**info["parametres"]).decrire("en")
        st.markdown(f"""<div class="reco"><span class="badge">{T("★ Politique optimisée")}</span>
<div class="option" style="font-size:1.25rem">{escape(description)}</div></div>""",
                    unsafe_allow_html=True)
        st.write("")
    if (R / "comparaison_strategies.csv").exists():
        with st.container(border=True, key="carte_pol_comp"):
            st.markdown(f'<div class="section">{T("Comparaison des stratégies")}</div>',
                        unsafe_allow_html=True)
            tableau_strategies(pd.read_csv(R / "comparaison_strategies.csv", index_col=0))
    if (R / "comparaison_par_age.csv").exists():
        pa = pd.read_csv(R / "comparaison_par_age.csv")
        cols = [l for l in config.LIBELLES_AGE if l in set(pa["tranche"])]
        st.write("")
        for titre, var in [("Naissance par ponction", "naissance"),
                           ("Naissance gémellaire", "jumeaux")]:
            with st.container(border=True, key=f"carte_pol_{var}"):
                st.markdown(f'<div class="section">{T(titre)} · {T("par âge")}</div>',
                            unsafe_allow_html=True)
                piv = pa.pivot(index="strategie", columns="tranche", values=var)[cols] * 100
                piv.index = piv.index.map(valeur)
                st.dataframe(piv.rename_axis(T("Stratégie")), width="stretch",
                             column_config={c: st.column_config.NumberColumn(format="%.1f %%")
                                            for c in cols})
            st.write("")
    st.write("")
    with st.expander(T("Recalculer la politique"), icon=":material/refresh:"):
        c = st.columns(3)
        pop = c[0].number_input(T("Population"), 10, 60, 20, 2, key="k_pop")
        gens = c[1].number_input(T("Générations"), 3, 40, 10, key="k_gens")
        n_ent = c[2].select_slider(T("Patientes simulées"), [1000, 2000, 3000, 5000], 2000,
                                   key="k_n_ent")
        if st.button(T("Lancer l'optimisation"), icon=":material/play_arrow:"):
            from optimisation import algorithme_genetique, evaluer_sur_validation
            barre = st.progress(0.0, text=T("Optimisation..."))
            opt, _, _ = algorithme_genetique(
                n_ent, pop, gens, poids=params["poids"], verbeux=False,
                rappel=lambda g, tot, m: barre.progress(g / tot, text=f"{T('Génération')} {g}/{tot}"))
            tab, _ = evaluer_sur_validation(opt, n=5000, poids=params["poids"])
            barre.empty()
            st.success(opt.decrire(langue()), icon=":material/task_alt:")
            tableau_strategies(tab)


# -----------------------------------------------------------------------------
# Paramètres
# -----------------------------------------------------------------------------
def page_parametres():
    with st.form("parametres", border=False):
        c1, c2 = st.columns(2, gap="medium")
        with c1, st.container(border=True, key="carte_par_centre"):
            st.markdown(f'<div class="section">{T("Centre")}</div>', unsafe_allow_html=True)
            centre = st.text_input(T("Nom du centre"), params["centre"], key="k_centre")
            n_sim = st.select_slider(T("Patientes virtuelles par calcul"),
                                     [1000, 2000, 4000, 8000], params["simulations"], key="k_nsim")
        with c2, st.container(border=True, key="carte_par_poids"):
            st.markdown(f'<div class="section">{T("Priorités de la recommandation")}</div>',
                        unsafe_allow_html=True)
            w_j = st.slider(T("Pénalité grossesse gémellaire"), 0.0, 5.0,
                            float(params["poids"]["jumeaux"]), 0.1, key="k_wj")
            w_t = st.slider(T("Pénalité par transfert"), 0.0, 0.2,
                            float(params["poids"]["transferts"]), 0.005, format="%.3f",
                            key="k_wt")
            w_c = st.slider(T("Pénalité coût (par 100 000 MAD)"), 0.0, 1.0,
                            float(params["poids"]["cout"]), 0.01, key="k_wc")
        enreg = st.form_submit_button(T("Enregistrer les paramètres"), type="primary",
                                      icon=":material/save:")
    if enreg:
        params.update({"centre": centre.strip() or "Laboratoire de FIV",
                       "poids": {"jumeaux": w_j, "transferts": w_t, "cout": w_c},
                       "simulations": n_sim})
        ecrire_parametres(params)
        st.cache_data.clear()
        st.toast(T("Paramètres enregistrés"), icon=":material/check_circle:")

    st.write("")
    with st.container(border=True, key="carte_par_modele"):
        st.markdown(f'<div class="section">{T("Modèle")}</div>', unsafe_allow_html=True)
        import joblib
        emb = joblib.load(M / "modele_embryon.joblib")
        st.markdown('<div class="kpis ligne">'
                    + kpi(T("AUC implantation"), f"{emb['perf']['AUC']:.3f}")
                    + kpi(T("Score de Brier"), f"{emb['perf']['Brier']:.3f}")
                    + "</div>", unsafe_allow_html=True)
        if (R / "validation_simulateur.csv").exists():
            v = pd.read_csv(R / "validation_simulateur.csv", index_col=0)
            cols = [T("Simulé / transfert"), T("Référence"), T("Cumulé / ponction")]
            st.dataframe(pd.DataFrame(dict(zip(cols, [
                v["simule_par_transfert"] * 100, v["reference"] * 100, v["cumul"] * 100])))
                .rename_axis(T("Âge")), width="stretch",
                column_config={c: st.column_config.NumberColumn(format="%.1f %%")
                               for c in cols})


{"Nouvelle décision": page_decision, "Registre": page_registre, "Activité": page_activite,
 "Politique du centre": page_politique, "Paramètres": page_parametres}[page]()

PIED = ("prototype d'aide à la décision · la décision finale relève de l'équipe médicale · "
        "données pseudonymisées (loi 09-08)")
st.markdown(f'<div class="pied">{MARQUE} · {escape(T(PIED))}</div>',
            unsafe_allow_html=True)
