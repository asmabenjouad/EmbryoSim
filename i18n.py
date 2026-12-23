"""Traduction de l'interface EmbryoSim (français / anglais).

Le texte source reste en français dans app.py : `T("texte")` renvoie la version
anglaise quand la langue choisie est l'anglais. Les données enregistrées
(registre, résultats) restent en français ; seule leur présentation est traduite.
"""
from __future__ import annotations

import re

import streamlit as st

LANGUES = {"fr": "Français", "en": "English"}


def langue() -> str:
    return st.session_state.get("langue", "fr")


def en() -> bool:
    return langue() == "en"


# -----------------------------------------------------------------------------
# Textes de l'interface
# -----------------------------------------------------------------------------
EN = {
    # Navigation et structure
    "Nouvelle décision": "New decision",
    "Registre": "Register",
    "Activité": "Activity",
    "Politique du centre": "Clinic policy",
    "Paramètres": "Settings",
    "Recommandation pour les embryons du jour": "Recommendation for today's embryos",
    "Historique des décisions validées": "History of validated decisions",
    "Indicateurs du laboratoire": "Laboratory indicators",
    "Stratégie optimisée sur une population simulée": "Strategy optimised on a simulated population",
    "Centre, priorités et précision du calcul": "Clinic, priorities and computation accuracy",
    "Menu": "Menu",
    "Langue": "Language",
    "décision enregistrée": "decision recorded",
    "décisions enregistrées": "decisions recorded",
    "Modèles absents. Exécuter `python lancer_tout.py`.":
        "Models missing. Run `python lancer_tout.py`.",
    "Laboratoire de FIV": "IVF laboratory",
    "prototype d'aide à la décision · la décision finale relève de l'équipe médicale · "
    "données pseudonymisées (loi 09-08)":
        "decision-support prototype · the final decision rests with the medical team · "
        "pseudonymised data (law 09-08)",

    # Nouvelle décision : saisie
    "Patiente": "Patient",
    "N° de dossier": "File no.",
    "ex. 2026-0412": "e.g. 2026-0412",
    "Âge (ans)": "Age (years)",
    "IMC (kg/m²)": "BMI (kg/m²)",
    "Infertilité (ans)": "Infertility (years)",
    "Tentatives de FIV antérieures": "Previous IVF attempts",
    "Cycle": "Cycle",
    "Date de ponction": "Retrieval date",
    "Ovocytes": "Oocytes",
    "Dont MII": "Of which MII",
    "Endomètre (mm)": "Endometrium (mm)",
    "Sperme": "Sperm",
    "Normal": "Normal",
    "Altération modérée": "Moderate impairment",
    "Altération sévère": "Severe impairment",
    "Embryons": "Embryos",
    "Jour d'évaluation": "Assessment day",
    "Grade A · top": "Grade A · top",
    "Grade B · bon": "Grade B · good",
    "Grade C · moyen": "Grade C · fair",
    "Calculer la recommandation": "Compute the recommendation",
    "Indiquer le n° de dossier.": "Enter the file number.",
    "Le nombre d'ovocytes MII dépasse le nombre d'ovocytes ponctionnés.":
        "The number of MII oocytes exceeds the number of retrieved oocytes.",
    "Indiquer au moins un embryon.": "Enter at least one embryo.",
    "Plus d'embryons que d'ovocytes matures.": "More embryos than mature oocytes.",
    "Simulation des options...": "Simulating the options...",
    "Prêt pour un nouveau dossier": "Ready for a new file",
    "Renseignez les trois blocs puis lancez le calcul.":
        "Fill in the three blocks, then run the computation.",

    # Nouvelle décision : résultat
    "★ Recommandé": "★ Recommended",
    "Dossier": "File",
    "Action": "Action",
    "Transférer": "Transfer",
    "Congeler": "Freeze",
    "Naissance au 1er transfert": "Live birth at 1st transfer",
    "Naissance cumulée": "Cumulative live birth",
    "Grossesse gémellaire": "Twin pregnancy",
    "Hyperstimulation": "Hyperstimulation (OHSS)",
    "Comparaison des options": "Options compared",
    "Option": "Option",
    "Naissance 1er transfert": "Birth at 1st transfer",
    "Gémellaire": "Twins",
    "Transferts": "Transfers",
    "Coût à venir": "Cost ahead",
    "Validation": "Validation",
    "Décision retenue": "Decision taken",
    "Opérateur": "Operator",
    "Nom du biologiste": "Embryologist's name",
    "Commentaire": "Comment",
    "Facultatif": "Optional",
    "Enregistrer la décision": "Save the decision",
    "Indiquer l'opérateur.": "Enter the operator.",
    "Décision enregistrée": "Decision saved",
    "Télécharger la fiche de décision": "Download the decision sheet",

    # Fiche de décision
    "Âge": "Age",
    "ans": "years",
    "IMC": "BMI",
    "Tentatives antérieures": "Previous attempts",
    "Ovocytes / MII": "Oocytes / MII",
    "Endomètre": "Endometrium",
    "Recommandation": "Recommendation",
    "Transfert": "Transfer",
    "Congélation": "Freezing",
    "Enregistré le": "Recorded on",
    "Fiche de décision de transfert": "Transfer decision sheet",
    "Fiche de décision": "Decision sheet",
    "Options évaluées": "Options evaluated",
    "Transferts attendus": "Expected transfers",
    "Biologiste": "Embryologist",
    "Médecin": "Physician",

    # Registre
    "Aucune décision enregistrée": "No decision recorded",
    "Les décisions validées apparaîtront ici.": "Validated decisions will appear here.",
    "Rechercher un dossier": "Search a file",
    "Tous": "All",
    "Toutes": "All",
    "Décision": "Decision",
    "décision": "decision",
    "décisions": "decisions",
    "Exporter CSV": "Export CSV",
    "Date": "Date",
    "Stade": "Stage",
    "Conforme": "Compliant",

    # Activité
    "Pas encore d'activité": "No activity yet",
    "Les indicateurs s'affichent dès la première décision enregistrée.":
        "Indicators appear as soon as the first decision is saved.",
    "Décisions": "Decisions",
    "Âge moyen": "Mean age",
    "Conformité à la recommandation": "Compliance with recommendation",
    "Décisions par option": "Decisions by option",
    "Décisions par mois": "Decisions by month",
    "Nombre": "Count",
    "Mois": "Month",
    "Par tranche d'âge": "By age group",
    "Naissance cumulée moyenne": "Mean cumulative live birth",

    # Politique du centre
    "★ Politique optimisée": "★ Optimised policy",
    "Comparaison des stratégies": "Strategies compared",
    "Stratégie": "Strategy",
    "Naissance / ponction": "Birth / retrieval",
    "Coût moyen": "Mean cost",
    "Score": "Score",
    "Naissance par ponction": "Live birth per retrieval",
    "Naissance gémellaire": "Twin birth",
    "par âge": "by age",
    "Recalculer la politique": "Recompute the policy",
    "Population": "Population",
    "Générations": "Generations",
    "Patientes simulées": "Simulated patients",
    "Lancer l'optimisation": "Run the optimisation",
    "Optimisation...": "Optimising...",
    "Génération": "Generation",

    # Paramètres
    "Centre": "Clinic",
    "Nom du centre": "Clinic name",
    "Patientes virtuelles par calcul": "Virtual patients per computation",
    "Priorités de la recommandation": "Recommendation priorities",
    "Pénalité grossesse gémellaire": "Twin pregnancy penalty",
    "Pénalité par transfert": "Penalty per transfer",
    "Pénalité coût (par 100 000 MAD)": "Cost penalty (per 100,000 MAD)",
    "Enregistrer les paramètres": "Save settings",
    "Paramètres enregistrés": "Settings saved",
    "Modèle": "Model",
    "AUC implantation": "Implantation AUC",
    "Score de Brier": "Brier score",
    "Simulé / transfert": "Simulated / transfer",
    "Référence": "Reference",
    "Cumulé / ponction": "Cumulative / retrieval",

    # Options de transfert (decision.py) et stratégies (strategies.py)
    "SET frais": "Fresh SET",
    "DET frais": "Fresh DET",
    "Freeze-all, puis SET": "Freeze-all, then SET",
    "Freeze-all, puis DET": "Freeze-all, then DET",
    "Culture J5, puis SET frais": "Culture to Day 5, then fresh SET",
    "Culture J5, freeze-all, puis SET": "Culture to Day 5, freeze-all, then SET",
    "SET systématique": "Systematic SET",
    "DET systématique": "Systematic DET",
    "Freeze-all + SET": "Freeze-all + SET",
    "SET à J3": "SET at Day 3",
    "Pratique courante": "Current practice",
    "Optimisée (AG)": "Optimised (GA)",
}


def T(texte: str, lang: str | None = None) -> str:
    """Texte de l'interface dans la langue choisie."""
    return EN.get(texte, texte) if (lang or langue()) == "en" else texte


def fige(fonction):
    """Version de `fonction` liée à la langue courante, pour les format_func des
    widgets (Streamlit peut les rappeler hors de l'exécution du script)."""
    lang = langue()
    return lambda x: fonction(x, lang)


# -----------------------------------------------------------------------------
# Textes produits par decision.plan()
# -----------------------------------------------------------------------------
_PLAN_EN = {
    "Aucun aujourd'hui": "None today",
    "Aucun": "None",
    "Aucun (transfert différé sur cycle congelé)": "None (deferred frozen-cycle transfer)",
    "Poursuivre la culture jusqu'à J5 et réévaluer": "Continue culture to Day 5 and reassess",
}


def plan_texte(texte, lang: str | None = None) -> str:
    """Traduit une valeur de plan (« 2 embryons (1 grade A, 1 grade B) », etc.)."""
    if (lang or langue()) != "en" or not isinstance(texte, str):
        return texte
    if texte in _PLAN_EN:
        return _PLAN_EN[texte]
    m = re.fullmatch(r"Vitrifier tous les embryons \((J\d)\)", texte)
    if m:
        return f"Vitrify all embryos ({m.group(1)})"
    m = re.fullmatch(r"Transfert frais à (J\d)", texte)
    if m:
        return f"Fresh transfer at {m.group(1)}"
    m = re.fullmatch(r"(\d+) embryons? \((.*)\)", texte)
    if m:
        n = int(m.group(1))
        return f"{n} embryo{'s' if n > 1 else ''} ({m.group(2)})"
    return texte


def valeur(texte, lang: str | None = None):
    """Traduit une valeur enregistrée (option, plan) pour l'affichage."""
    if not isinstance(texte, str) or (lang or langue()) != "en":
        return texte
    return EN.get(texte, plan_texte(texte, "en"))


# -----------------------------------------------------------------------------
# Formats
# -----------------------------------------------------------------------------
def pct(x) -> str:
    s = f"{100 * x:.1f}"
    return f"{s}%" if en() else f"{s.replace('.', ',')} %"


def montant(x) -> str:
    return f"{x:,.0f} MAD" if en() else f"{x:,.0f}".replace(",", " ") + " MAD"


def date_courte(d) -> str:
    return f"{d:%d/%m/%Y}" if not en() else f"{d:%d %b %Y}"
