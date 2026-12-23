"""Paramètres globaux du projet FIV : chemins, graine, taux de référence, coûts.

IMPORTANT : les taux ci-dessous sont des ORDRES DE GRANDEUR de travail.
Avant le rapport final, remplacez-les par les valeurs exactes de vos sources
(PMC8144418, tableau de bord HFEA) et citez-les.
"""
from pathlib import Path

# --- Chemins -----------------------------------------------------------------
RACINE = Path(__file__).resolve().parent
DOSSIER_DONNEES = RACINE / "data"
DOSSIER_RESULTATS = RACINE / "resultats"
DOSSIER_MODELES = RACINE / "modeles"

# Fichiers Mendeley attendus (à télécharger à la main, voir README)
FICHIER_MENDELEY_XLSX = DOSSIER_DONNEES / "Dataset Clean.xlsx"
FICHIER_SYNTHETIQUE = DOSSIER_DONNEES / "fiv_synthetique.csv"

# --- Reproductibilité ----------------------------------------------------------
GRAINE = 42                # même graine pour comparer les stratégies équitablement
GRAINE_VALIDATION = 2026   # cohorte DIFFÉRENTE pour tester la stratégie optimisée

# --- Tranches d'âge (découpage HFEA) --------------------------------------------
TRANCHES_AGE = [(18, 35), (35, 38), (38, 40), (40, 43), (43, 45), (45, 51)]
LIBELLES_AGE = ["<35", "35-37", "38-39", "40-42", "43-44", "45+"]

# Taux de NAISSANCE VIVANTE par embryon transféré (SET, blastocyste, bonne qualité
# moyenne), par tranche d'âge. Ordres de grandeur proches des chiffres HFEA récents.
# À VÉRIFIER / REMPLACER par les valeurs exactes de vos sources.
TAUX_NAISSANCE_REF = {
    "<35": 0.32, "35-37": 0.25, "38-39": 0.19,
    "40-42": 0.11, "43-44": 0.05, "45+": 0.02,
}

# Rapport naissance / implantation (fausses couches après implantation, ~15-35 %
# selon l'âge). Sert à passer de l'implantation (base Mendeley) à la naissance.
TAUX_FAUSSE_COUCHE = {
    "<35": 0.15, "35-37": 0.18, "38-39": 0.22,
    "40-42": 0.30, "43-44": 0.40, "45+": 0.50,
}

# --- Coûts (unité monétaire à choisir, p. ex. MAD) – valeurs d'exemple -----------
COUTS = {
    "stimulation_ponction": 25000,
    "fecondation_culture": 8000,
    "transfert_frais": 3000,
    "congelation": 4000,
    "transfert_congele": 6000,    # décongélation + préparation endomètre
    "surcout_grossesse_gemellaire": 40000,
}
COUTS["hyperstimulation"] = 30000   # prise en charge d'un syndrome d'hyperstimulation (HSO)

# --- Choix de la base pour l'analyse ML (modele_ml.py) ---------------------------
# "auto" : Mendeley si le fichier est présent, sinon synthétique
SOURCE_DONNEES = "auto"   # "auto" | "mendeley" | "synthetique"

# --- Paramètres biologiques du simulateur (ordres de grandeur, À SOURCER) --------
TAUX_MATURITE_MII = 0.80          # ovocytes matures
TAUX_FECONDATION = 0.65           # ovocytes matures fécondés
TAUX_EMBRYON_J3 = 0.90            # fécondés -> embryons J3 utilisables
SURVIE_DECONGELATION = {"J3": 0.90, "J5": 0.95}
BLASTULATION_BORNES = (0.20, 0.90)  # bornes de P(atteindre J5) par embryon
SD_EFFET_PATIENTE = 0.4           # hétérogénéité entre patientes (échelle logit)
ABANDON_APRES_ECHEC = 0.10        # P(arrêter le parcours après un transfert raté)
MAX_TRANSFERTS = 8                # transferts maximum par ponction
NB_EMBRYONS_MAX = 40
SEUIL_HYPER_REPONSE = 15          # ovocytes : au-delà, risque d'hyperstimulation
RISQUE_HSO = {"frais": 0.05, "congele": 0.005}  # chez les hyper-répondeuses

# --- Objectif à maximiser par l'optimiseur ------------------------------------------
# score = P(naissance) - w_jumeaux * P(jumeaux) - w_transferts * nb transferts moyen
#         - w_cout * (coût moyen / 100 000)
POIDS_SCORE = {"jumeaux": 1.0, "transferts": 0.02, "cout": 0.05}
