"""Module 4 : méta-modèle (réseau de neurones) qui imite le simulateur.

Le simulateur demande quelques secondes par profil. Le méta-modèle apprend la
relation (profil de patiente + stratégie) -> résultats simulés, puis répond
instantanément : il peut alors tester les ~1 000 stratégies possibles pour UNE
patiente et recommander la meilleure.

Usage : python metamodele.py   # génère les données de simulation et entraîne le réseau
"""
import itertools
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import config
from simulateur import charger_table, generer_cohorte, resumer, simuler
from strategies import ESPACE, JAMAIS, STRATEGIES_REFERENCE, Strategie

SORTIES = ["naissance", "jumeaux", "transferts", "cout", "hyperstimulation"]
CHEMIN = config.DOSSIER_MODELES / "metamodele.joblib"


def caracteristiques(age, amh, s: Strategie) -> list:
    """Encodage numérique (profil + stratégie) en entrée du réseau."""
    return [
        age, np.log(amh),
        10 if s.seuil_j3 >= JAMAIS else s.seuil_j3,
        40 if s.seuil_freeze_all >= JAMAIS else s.seuil_freeze_all,
        1.0 if age >= s.age_det else 0.0,          # DET lié à l'âge actif ?
        10 if s.det_apres_echecs >= JAMAIS else s.det_apres_echecs,
        float(s.det_si_pas_top),
    ]


def strategie_aleatoire(rng):
    return Strategie("aléatoire", **{g: v[rng.integers(len(v))] for g, v in ESPACE.items()})


def generer_donnees(n_profils=3000, n_clones=400, graine=config.GRAINE):
    """Simule n_profils couples (profil, stratégie), n_clones patientes chacun."""
    rng = np.random.default_rng(graine)
    table = charger_table()
    refs = list(STRATEGIES_REFERENCE.values())
    X, Y = [], []
    for i in range(n_profils):
        age = int(rng.integers(20, 47))
        amh = float(np.clip(np.exp(np.log(3.0) - 0.08 * (age - 30) + rng.normal(0, 0.8)),
                            0.05, 15))
        s = refs[i % len(refs)] if i % 4 == 0 else strategie_aleatoire(rng)
        r = resumer(simuler(generer_cohorte(n_clones, graine + 1 + i, age=age, amh=amh),
                            s, table))
        r["cout"] /= 100000
        X.append(caracteristiques(age, amh, s))
        Y.append([r[k] for k in SORTIES])
    return np.array(X), np.array(Y)


def entrainer(n_profils=3000, n_clones=400):
    t0 = time.time()
    print(f"Génération des données : {n_profils} profils x {n_clones} patientes virtuelles...")
    X, Y = generer_donnees(n_profils, n_clones)
    print(f"  fait en {time.time() - t0:.0f} s")
    X_tr, X_te, Y_tr, Y_te = train_test_split(X, Y, test_size=0.2, random_state=config.GRAINE)
    modele = TransformedTargetRegressor(
        regressor=Pipeline([
            ("std", StandardScaler()),
            ("mlp", MLPRegressor(hidden_layer_sizes=(64, 64), max_iter=3000,
                                 early_stopping=True, random_state=config.GRAINE))]),
        transformer=StandardScaler())
    modele.fit(X_tr, Y_tr)
    P = modele.predict(X_te)
    perf = pd.DataFrame({
        "R2": [r2_score(Y_te[:, j], P[:, j]) for j in range(len(SORTIES))],
        "MAE": [mean_absolute_error(Y_te[:, j], P[:, j]) for j in range(len(SORTIES))],
    }, index=SORTIES)
    print("\nPerformance du méta-modèle (jeu de test) :")
    print("(coût en centaines de milliers ; la cible elle-même est bruitée par la")
    print(f" simulation de {n_clones} patientes, d'où un R² plafonné)\n")
    print(perf.round(4).to_string())
    config.DOSSIER_MODELES.mkdir(exist_ok=True)
    joblib.dump({"modele": modele, "perf": perf}, CHEMIN)
    perf.to_csv(config.DOSSIER_RESULTATS / "performance_metamodele.csv")
    print(f"\nMéta-modèle enregistré : {CHEMIN}")
    return modele


_MODELE = None


def charger():
    global _MODELE
    if _MODELE is None:
        _MODELE = joblib.load(CHEMIN)["modele"]
    return _MODELE


def predire(age, amh, strategies, poids=None) -> pd.DataFrame:
    """Prédiction instantanée des résultats de chaque stratégie pour un profil."""
    w = poids or config.POIDS_SCORE
    X = np.array([caracteristiques(age, amh, s) for s in strategies])
    P = charger().predict(X)
    df = pd.DataFrame(P, columns=SORTIES, index=[s.nom for s in strategies])
    df["naissance"] = df["naissance"].clip(0, 1)
    df[["jumeaux", "hyperstimulation"]] = df[["jumeaux", "hyperstimulation"]].clip(0, 1)
    df["cout"] = df["cout"].clip(lower=0) * 100000
    df["score"] = (df["naissance"] - w["jumeaux"] * df["jumeaux"]
                   - w["transferts"] * df["transferts"] - w["cout"] * df["cout"] / 100000)
    return df


def toutes_strategies(age):
    """Toutes les stratégies distinctes POUR CET ÂGE (le seuil d'âge du DET se
    réduit à « actif » ou « inactif »)."""
    vues, sortie = set(), []
    for combi in itertools.product(*ESPACE.values()):
        d = dict(zip(ESPACE, combi))
        d["age_det"] = 0 if age >= d["age_det"] else JAMAIS
        cle = tuple(d.values())
        if cle not in vues:
            vues.add(cle)
            sortie.append(Strategie(f"Candidate {len(sortie) + 1}", **d))
    return sortie


def recommander(age, amh, poids=None, k=5):
    """Les k meilleures stratégies pour ce profil, selon le méta-modèle."""
    cands = toutes_strategies(age)
    df = predire(age, amh, cands, poids)
    df["strategie"] = cands
    return df.sort_values("score", ascending=False).head(k)


if __name__ == "__main__":
    entrainer()
    print("\nExemple : patiente de 38 ans, AMH 1,5")
    top = recommander(38, 1.5)
    for _, r in top.head(3).iterrows():
        print(f"  score {r['score']:.3f} | naissance {r['naissance']:.1%} | "
              f"jumeaux {r['jumeaux']:.1%} | {r['strategie'].decrire()}")
