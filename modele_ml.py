"""Module 1 : modèle prédictif de la probabilité d'implantation d'un embryon.

Compare une régression logistique (référence) à du Gradient Boosting et une
Random Forest. Évaluation : AUC, score de Brier, courbe de calibration.
Le meilleur modèle (Brier le plus bas) est sauvegardé pour le simulateur.

Usage : python modele_ml.py
"""
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import config
from donnees import CIBLE, charger_donnees, nettoyer

# Colonnes à ne jamais utiliser comme prédicteurs (cible ou fuite d'information)
EXCLUES = {
    CIBLE, "naissance",
    "beta_hcg",              # test de grossesse = le résultat lui-même (fuite)
    "annee_ponction",        # non transposable à une future patiente ; taux de 43 % à 83 % selon l'année
    "nb_embryons_congeles",  # effet suspect (53 % -> 87 % dès 1 embryon congelé) : artefact d'enregistrement probable
}


def construire_preprocesseur(X):
    num = X.select_dtypes("number").columns.tolist()
    cat = [c for c in X.columns if c not in num]
    return ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")),
                          ("std", StandardScaler())]), num),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                          ("ohe", OneHotEncoder(handle_unknown="ignore"))]), cat),
    ])


def modeles_candidats(X):
    pre = construire_preprocesseur
    return {
        "Régression logistique": Pipeline([
            ("pre", pre(X)), ("clf", LogisticRegression(max_iter=2000))]),
        "Gradient Boosting": Pipeline([
            ("pre", pre(X)),
            ("clf", CalibratedClassifierCV(
                HistGradientBoostingClassifier(learning_rate=0.05, max_iter=300,
                                               max_leaf_nodes=15, l2_regularization=1.0,
                                               random_state=config.GRAINE),
                method="isotonic", cv=5))]),
        "Random Forest": Pipeline([
            ("pre", pre(X)),
            ("clf", CalibratedClassifierCV(
                RandomForestClassifier(n_estimators=400, min_samples_leaf=20,
                                       n_jobs=-1, random_state=config.GRAINE),
                method="isotonic", cv=5))]),
    }


def entrainer_et_evaluer():
    config.DOSSIER_RESULTATS.mkdir(exist_ok=True)
    config.DOSSIER_MODELES.mkdir(exist_ok=True)

    df, source = charger_donnees()
    df = nettoyer(df)
    X = df.drop(columns=[c for c in df.columns if c in EXCLUES])
    y = df[CIBLE].astype(int)

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=config.GRAINE)
    cv = StratifiedKFold(5, shuffle=True, random_state=config.GRAINE)

    resultats, probas = [], {}
    for nom, modele in modeles_candidats(X).items():
        auc_cv = cross_val_score(modele, X_tr, y_tr, cv=cv, scoring="roc_auc")
        modele.fit(X_tr, y_tr)
        p = modele.predict_proba(X_te)[:, 1]
        probas[nom] = (modele, p)
        resultats.append({
            "modele": nom,
            "AUC_cv (moy±et)": f"{auc_cv.mean():.3f} ± {auc_cv.std():.3f}",
            "AUC_test": roc_auc_score(y_te, p),
            "Brier_test": brier_score_loss(y_te, p),
        })

    # Brier de référence : prédire toujours le taux moyen
    brier_ref = brier_score_loss(y_te, np.full(len(y_te), y_tr.mean()))
    tab = pd.DataFrame(resultats).set_index("modele")
    tab["Brier_skill"] = 1 - tab["Brier_test"] / brier_ref
    print(f"\n=== Source : {source} | train {len(X_tr)} / test {len(X_te)} ===")
    print(tab.round(4).to_string())
    print(f"(Brier d'un modèle naïf = {brier_ref:.4f})")
    tab.to_csv(config.DOSSIER_RESULTATS / "comparaison_modeles.csv")

    # Courbes de calibration
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 1], [0, 1], ls="--", c="grey", label="Calibration parfaite")
    for nom, (_, p) in probas.items():
        frac, moy = calibration_curve(y_te, p, n_bins=10, strategy="quantile")
        ax.plot(moy, frac, marker="o", label=nom)
    ax.set_xlabel("Probabilité prédite")
    ax.set_ylabel("Fréquence observée")
    ax.set_title("Courbe de calibration (jeu de test)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(config.DOSSIER_RESULTATS / "calibration.png", dpi=110)
    plt.close(fig)

    # Sauvegarde du meilleur modèle (calibration avant tout : le simulateur
    # utilise les probabilités elles-mêmes, pas seulement leur classement)
    meilleur = tab["Brier_test"].idxmin()
    modele = probas[meilleur][0]
    joblib.dump({"modele": modele, "colonnes": X.columns.tolist(), "source": source},
                config.DOSSIER_MODELES / "modele_implantation.joblib")
    print(f"\nModèle retenu : {meilleur} -> modeles/modele_implantation.joblib")

    # Importance des variables (par permutation, sur le jeu de test)
    imp = permutation_importance(modele, X_te, y_te, scoring="roc_auc",
                                 n_repeats=10, random_state=config.GRAINE)
    imp_s = pd.Series(imp.importances_mean, index=X.columns).sort_values()
    print("\nImportance par permutation (baisse d'AUC) :\n",
          imp_s[::-1].round(4).to_string())
    fig, ax = plt.subplots(figsize=(7, 5))
    imp_s.plot.barh(ax=ax)
    ax.set_xlabel("Baisse d'AUC quand la variable est permutée")
    ax.set_title(f"Importance des variables ({meilleur})")
    fig.tight_layout()
    fig.savefig(config.DOSSIER_RESULTATS / "importance_variables.png", dpi=110)
    plt.close(fig)
    return modele


def predire_proba(patiente_embryon: dict, chemin=None):
    """Probabilité d'implantation pour une combinaison patiente + embryon.

    Exemple :
        predire_proba({"age": 36, "amh": 2.1, "imc": 24, "duree_infertilite": 3,
                       "nb_fiv_anterieures": 0, "nb_ovocytes": 10,
                       "epaisseur_endometre": 9.5, "qualite_sperme": "normal",
                       "grade_embryon": "A", "stade": "J5",
                       "type_transfert": "congele"})
    """
    paquet = joblib.load(chemin or config.DOSSIER_MODELES / "modele_implantation.joblib")
    X = pd.DataFrame([patiente_embryon])[paquet["colonnes"]]
    return float(paquet["modele"].predict_proba(X)[0, 1])


def entrainer_modele_embryon(verbeux=True):
    """Modèle au niveau EMBRYON utilisé par le simulateur.

    Il faut des variables par embryon (grade, stade J3/J5, frais/congelé), que la
    base Mendeley n'a pas : on l'entraîne donc sur la base synthétique calibrée
    sur les taux publiés. Régression logistique : la mieux calibrée sur ces
    données (voir README).
    """
    from donnees import generer_donnees_synthetiques
    config.DOSSIER_MODELES.mkdir(exist_ok=True)
    df = generer_donnees_synthetiques(n=20000, graine=config.GRAINE)
    X = df.drop(columns=[CIBLE, "naissance"])
    y = df[CIBLE]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=config.GRAINE)
    modele = Pipeline([("pre", construire_preprocesseur(X)),
                       ("clf", LogisticRegression(max_iter=2000))]).fit(X_tr, y_tr)
    p = modele.predict_proba(X_te)[:, 1]
    perf = {"AUC": roc_auc_score(y_te, p), "Brier": brier_score_loss(y_te, p)}
    joblib.dump({"modele": modele, "colonnes": X.columns.tolist(), "source": "synthetique",
                 "perf": perf}, config.DOSSIER_MODELES / "modele_embryon.joblib")
    if verbeux:
        print(f"Modèle embryon (simulateur) : AUC {perf['AUC']:.3f}, Brier {perf['Brier']:.3f}"
              " -> modeles/modele_embryon.joblib")
    return modele


if __name__ == "__main__":
    entrainer_et_evaluer()
    entrainer_modele_embryon()
    exemple = {"age": 36, "amh": 2.1, "imc": 24, "duree_infertilite": 3,
               "nb_fiv_anterieures": 0, "nb_ovocytes": 10, "epaisseur_endometre": 9.5,
               "qualite_sperme": "normal", "grade_embryon": "A", "stade": "J5",
               "type_transfert": "congele"}
    if all(c in exemple for c in joblib.load(
            config.DOSSIER_MODELES / "modele_implantation.joblib")["colonnes"]):
        print(f"\nExemple (36 ans, embryon A, J5, congelé) : "
              f"P(implantation) = {predire_proba(exemple):.1%}")
