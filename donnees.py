"""Module données : chargement, génération synthétique (plan B), nettoyage, exploration.

Usage :
    python donnees.py            # explore la base disponible (Mendeley sinon synthétique)
    python donnees.py --generer  # (re)génère la base synthétique
"""
import sys

import numpy as np
import pandas as pd

import config

# Variables de la base synthétique (une ligne = un transfert d'UN embryon)
VARIABLES_NUM = ["age", "amh", "imc", "duree_infertilite", "nb_fiv_anterieures",
                 "nb_ovocytes", "epaisseur_endometre"]
VARIABLES_CAT = ["qualite_sperme", "grade_embryon", "stade", "type_transfert"]
CIBLE = "implantation"


# -----------------------------------------------------------------------------
# Plan B : génération synthétique calibrée
# -----------------------------------------------------------------------------
def tranche_age(age):
    """Renvoie le libellé de tranche d'âge HFEA pour un âge (scalaire ou Series)."""
    bornes = [b for b, _ in config.TRANCHES_AGE] + [config.TRANCHES_AGE[-1][1]]
    return pd.cut(age, bins=bornes, labels=config.LIBELLES_AGE, right=False)


def generer_donnees_synthetiques(n=5000, graine=config.GRAINE):
    """Génère n transferts mono-embryon.

    Logique (hypothèses documentées, à citer dans le rapport) :
    - l'AMH baisse avec l'âge, le nombre d'ovocytes dépend de l'AMH ;
    - la proportion de bons embryons baisse avec l'âge (aneuploïdie) ;
    - la probabilité d'implantation suit un modèle logistique : âge (effet fort,
      non linéaire), grade, stade J5 > J3, endomètre, IMC, tentatives antérieures.
    """
    rng = np.random.default_rng(graine)

    age = np.clip(rng.normal(34, 5, n), 20, 46).round()
    amh = np.exp(np.log(3.0) - 0.08 * (age - 30) + rng.normal(0, 0.6, n)).round(2)
    imc = np.clip(rng.normal(25, 4.5, n), 16, 45).round(1)
    duree = np.clip(rng.gamma(2, 1.5, n), 0.5, 15).round(1)
    nb_fiv_ant = rng.poisson(0.6 + 0.04 * np.maximum(age - 30, 0))
    nb_ovocytes = np.maximum(1, rng.poisson(2 + 3.2 * amh ** 0.7))
    endometre = np.clip(rng.normal(9.5, 1.8, n), 5, 15).round(1)
    qualite_sperme = rng.choice(["normal", "modere", "severe"], n, p=[0.6, 0.3, 0.1])

    # Grade embryonnaire : A (top) / B / C, plus défavorable avec l'âge
    p_a = np.clip(0.45 - 0.012 * (age - 30), 0.15, 0.55)
    p_c = np.clip(0.20 + 0.010 * (age - 30), 0.10, 0.40)
    u = rng.random(n)
    grade = np.where(u < p_a, "A", np.where(u < 1 - p_c, "B", "C"))
    grade = np.where((qualite_sperme == "severe") & (rng.random(n) < 0.15), "C", grade)

    stade = rng.choice(["J3", "J5"], n, p=[0.35, 0.65])
    type_transfert = rng.choice(["frais", "congele"], n, p=[0.6, 0.4])

    # Modèle logistique d'implantation (coefficients choisis pour retomber
    # sur les ordres de grandeur de config.TAUX_NAISSANCE_REF, voir calibrage)
    logit = (-0.70
             - 0.07 * np.maximum(age - 30, 0)
             - 0.26 * np.maximum(age - 38, 0)        # chute accélérée après 38 ans
             + np.select([grade == "A", grade == "B"], [0.55, 0.0], -0.9)
             + np.where(stade == "J5", 0.35, -0.25)
             + np.where(type_transfert == "congele", 0.10, 0.0)
             + 0.10 * np.clip(endometre - 8, -3, 3)
             - 0.03 * np.maximum(imc - 25, 0)
             - 0.12 * nb_fiv_ant
             + 0.05 * np.log1p(nb_ovocytes)
             + rng.normal(0, 0.35, n))                # facteurs non observés
    p_implant = 1 / (1 + np.exp(-logit))
    implantation = (rng.random(n) < p_implant).astype(int)

    df = pd.DataFrame({
        "age": age.astype(int), "amh": amh, "imc": imc, "duree_infertilite": duree,
        "nb_fiv_anterieures": nb_fiv_ant, "nb_ovocytes": nb_ovocytes,
        "epaisseur_endometre": endometre, "qualite_sperme": qualite_sperme,
        "grade_embryon": grade, "stade": stade, "type_transfert": type_transfert,
        CIBLE: implantation,
    })

    # Naissance vivante = implantation sans fausse couche (dépend de l'âge)
    tc = tranche_age(df["age"]).astype(str).map(config.TAUX_FAUSSE_COUCHE).to_numpy()
    df["naissance"] = ((implantation == 1) & (rng.random(n) >= tc)).astype(int)

    # Quelques valeurs manquantes réalistes, pour exercer le nettoyage
    for col, frac in [("amh", 0.04), ("imc", 0.02), ("epaisseur_endometre", 0.03)]:
        df.loc[rng.random(n) < frac, col] = np.nan
    return df


# -----------------------------------------------------------------------------
# Chargement
# -----------------------------------------------------------------------------
def charger_donnees():
    """Charge la base Mendeley si présente, sinon la base synthétique.

    Renvoie (df, source).
    """
    choix = getattr(config, "SOURCE_DONNEES", "auto")
    if choix == "mendeley" or (choix == "auto" and config.FICHIER_MENDELEY_XLSX.exists()):
        return preparer_mendeley(pd.read_excel(config.FICHIER_MENDELEY_XLSX)), "mendeley"

    if not config.FICHIER_SYNTHETIQUE.exists():
        config.DOSSIER_DONNEES.mkdir(exist_ok=True)
        generer_donnees_synthetiques().to_csv(config.FICHIER_SYNTHETIQUE, index=False)
    return pd.read_csv(config.FICHIER_SYNTHETIQUE), "synthetique"


# Correspondance colonnes Mendeley -> noms du projet
COLONNES_MENDELEY = {
    "Female Age": "age",
    "Number of attempts": "nb_tentatives",
    "AMH": "amh",
    "Medicines and treatments": "code_traitement",
    "Egg retrieval date": "date_ponction",
    "Oocyte Maturity MII": "ovocytes_mii",
    "Oocyte Maturity MI": "ovocytes_mi",
    "Oocyte Maturity others": "ovocytes_autres",
    "Male Age": "age_homme",
    "Sperm count": "sperme_numeration",
    "Sperm motility": "sperme_mobilite",
    "Sperm morphology": "sperme_morphologie",
    "Number of fertilized eggs": "nb_ovocytes_fecondes",
    "Embryo Grade 1": "embryons_grade1",
    "Embryo Grade 2": "embryons_grade2",
    "Embryo Grade 3": "embryons_grade3",
    "Embryo Grade 4": "embryons_grade4",
    "Number of embryos": "nb_embryons_transferes",
    "frezzing": "nb_embryons_congeles",
    "β-HCG": "beta_hcg",
}


def preparer_mendeley(df):
    """Nettoyage spécifique à la base Mendeley (constats de l'exploration).

    - β-HCG : c'est le test de grossesse, donc le RÉSULTAT lui-même (concordance
      ~99,7 % avec la cible). Gardée seulement pour contrôle, exclue du modèle.
    - Les 2 dernières lignes du fichier sont des lignes de synthèse (min/max) sans
      cible : supprimées par nettoyer().
    - « Number of attempts » contient des fautes de saisie (« `1 »).
    - Mobilité et morphologie du sperme mélangent fractions (0,45) et
      pourcentages (45) : les valeurs > 1 sont divisées par 100.
    - AMH > 20 ng/mL (jusqu'à 482) : physiologiquement aberrant -> manquant.
    - « Medicines and treatments » : code de protocole à 182 modalités, sans
      dictionnaire -> non utilisable tel quel, retiré.
    """
    df = df.rename(columns=COLONNES_MENDELEY)
    df = df.rename(columns={df.columns[-1]: CIBLE})  # « Output(failed ... ) »
    df["nb_tentatives"] = pd.to_numeric(
        df["nb_tentatives"].astype(str).str.replace(r"[^0-9]", "", regex=True),
        errors="coerce")
    for col in ["sperme_mobilite", "sperme_morphologie"]:
        df[col] = df[col].where(df[col] <= 1, df[col] / 100)
    df.loc[df["amh"] > 20, "amh"] = np.nan
    df = df.drop(columns=["code_traitement"])

    # Variables dérivées utiles au simulateur
    grades = [f"embryons_grade{i}" for i in range(1, 5)]
    df["nb_ovocytes"] = df[["ovocytes_mii", "ovocytes_mi", "ovocytes_autres"]].sum(axis=1)
    df["nb_embryons_obtenus"] = df[grades].sum(axis=1)
    df["part_grade1"] = df["embryons_grade1"] / df["nb_embryons_obtenus"].replace(0, np.nan)
    df["annee_ponction"] = df.pop("date_ponction").dt.year
    return df


def nettoyer(df):
    """Nettoyage minimal : doublons, cible manquante, valeurs aberrantes d'âge.

    L'imputation des valeurs manquantes est faite DANS le pipeline du modèle
    (modele_ml.py), pour ne pas faire fuiter d'information du jeu de test.
    """
    avant = len(df)
    df = df.drop_duplicates()
    df = df.dropna(subset=[CIBLE])
    if "age" in df:
        df = df[df["age"].between(18, 55) | df["age"].between(0, 1)]  # 0-1 si normalisé
    if "nb_embryons_transferes" in df:
        # Sans embryon transféré, il n'y a pas de transfert à prédire (0,6 % de
        # « succès » dans ce groupe = erreurs de saisie probables).
        df = df[df["nb_embryons_transferes"] > 0]
    print(f"Nettoyage : {avant} -> {len(df)} lignes (transferts analysables)")
    return df.reset_index(drop=True)


# -----------------------------------------------------------------------------
# Exploration
# -----------------------------------------------------------------------------
def explorer(df, source):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    config.DOSSIER_RESULTATS.mkdir(exist_ok=True)
    print(f"\n=== Source : {source} | {df.shape[0]} lignes x {df.shape[1]} colonnes ===")
    print("\nTypes :\n", df.dtypes.to_string())
    manq = df.isna().mean().mul(100).round(1)
    print("\nValeurs manquantes (%) :\n", manq[manq > 0].to_string() or "aucune")
    print("\nStatistiques descriptives :\n", df.describe().T.round(2).to_string())
    print(f"\nTaux global de {CIBLE} : {df[CIBLE].mean():.1%}")

    if source == "mendeley":
        tab = (df.assign(tranche=tranche_age(df["age"]))
                 .groupby("tranche", observed=True)[CIBLE].agg(["size", "mean"]))
        print("\nImplantation par tranche d'âge (Mendeley) :\n", tab.round(3).to_string())
        print("\nImplantation selon le nb d'embryons transférés :\n",
              df.groupby("nb_embryons_transferes")[CIBLE].agg(["size", "mean"])
                .round(3).to_string())

    if source == "synthetique":
        tab = (df.assign(tranche=tranche_age(df["age"]))
                 .groupby("tranche", observed=True)
                 .agg(n=(CIBLE, "size"), implantation=(CIBLE, "mean"),
                      naissance=("naissance", "mean")))
        tab["naissance_ref"] = tab.index.astype(str).map(config.TAUX_NAISSANCE_REF)
        print("\nCalibrage par tranche d'âge (simulé vs référence) :\n",
              tab.round(3).to_string())
        for col in ["grade_embryon", "stade", "type_transfert", "qualite_sperme"]:
            print(f"\n{CIBLE} selon {col} :\n",
                  df.groupby(col)[CIBLE].agg(["size", "mean"]).round(3).to_string())

    # Figures : histogrammes des variables numériques + corrélations
    num = df.select_dtypes("number")
    num.hist(bins=30, figsize=(14, 10))
    plt.tight_layout()
    plt.savefig(config.DOSSIER_RESULTATS / f"histogrammes_{source}.png", dpi=110)
    plt.close("all")

    corr = num.corr()
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=90)
    ax.set_yticks(range(len(corr)), corr.columns)
    fig.colorbar(im)
    ax.set_title("Corrélations")
    fig.tight_layout()
    fig.savefig(config.DOSSIER_RESULTATS / f"correlations_{source}.png", dpi=110)
    plt.close(fig)
    print(f"\nFigures enregistrées dans {config.DOSSIER_RESULTATS}")


if __name__ == "__main__":
    if "--generer" in sys.argv:
        config.DOSSIER_DONNEES.mkdir(exist_ok=True)
        generer_donnees_synthetiques().to_csv(config.FICHIER_SYNTHETIQUE, index=False)
        print(f"Base synthétique écrite : {config.FICHIER_SYNTHETIQUE}")
    df, source = charger_donnees()
    explorer(nettoyer(df), source)
