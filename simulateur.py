"""Module 2 : simulateur Monte Carlo du parcours FIV d'une patiente virtuelle.

Parcours simulé pour UNE ponction :
  ovocytes -> embryons J3 -> (culture J5 : certains s'arrêtent) -> transferts
  successifs (frais puis congelés, ou tout congelé) jusqu'à une naissance,
  l'épuisement des embryons, l'abandon ou MAX_TRANSFERTS.

Le modèle ML (module 1) fournit la probabilité d'implantation de chaque embryon
selon l'âge, le grade, le stade et le type de transfert, sous forme d'une table
pré-calculée (rapide pour des millions de tirages).

Hypothèse clé : la culture prolongée SÉLECTIONNE les embryons viables, elle n'en
crée pas. P(atteindre J5) = P_implantation(J3) / P_implantation(J5), si bien
qu'un embryon a la même chance « globale » à J3 ou à J5 : J5 donne moins de
transferts pour le même nombre de naissances.

Nombres communs : chaque patiente porte ses propres tirages aléatoires (un par
embryon et par étape), réutilisés pour toutes les stratégies. Les différences
entre stratégies viennent donc des décisions, pas du hasard.

Usage : python simulateur.py              # étape 5 : validation (calibre si besoin)
        python simulateur.py --calibrer   # recalibre (après changement de config.py)
"""
from dataclasses import dataclass
from math import exp

import joblib
import numpy as np
import pandas as pd

import config

GRADES = ["A", "B", "C"]
AGE_MIN, AGE_MAX = 18, 50


# -----------------------------------------------------------------------------
# Table des probabilités issue du modèle ML
# -----------------------------------------------------------------------------
@dataclass
class TableProbas:
    logit: np.ndarray   # [âge, grade, stade (0=J3, 1=J5), type (0=frais, 1=congelé)]
    blast: np.ndarray   # [âge, grade] : P(embryon J3 -> blastocyste J5)
    fausse_couche: np.ndarray  # [âge]


def _profil_type(age):
    """Valeurs typiques des autres variables du modèle pour un âge donné."""
    amh = 3.0 * np.exp(-0.08 * (age - 30))
    return {"amh": amh, "imc": 25.0, "duree_infertilite": 3.0, "nb_fiv_anterieures": 0,
            "nb_ovocytes": int(round(2 + 3.2 * amh ** 0.7)), "epaisseur_endometre": 9.5,
            "qualite_sperme": "normal"}


FICHIER_CALIBRAGE = config.DOSSIER_MODELES / "calibrage_simulateur.json"


def charger_decalages():
    """Décalages logit par tranche d'âge (issus de calibrer()), 0 si absents."""
    import json
    if FICHIER_CALIBRAGE.exists():
        return json.loads(FICHIER_CALIBRAGE.read_text(encoding="utf-8"))
    return {lib: 0.0 for lib in config.LIBELLES_AGE}


def construire_table(paquet=None, decalages=None) -> TableProbas:
    if paquet is None:
        chemin = config.DOSSIER_MODELES / "modele_embryon.joblib"
        if not chemin.exists():
            from modele_ml import entrainer_modele_embryon
            entrainer_modele_embryon(verbeux=False)
        paquet = joblib.load(chemin)

    ages = range(AGE_MIN, AGE_MAX + 1)
    lignes = [{"age": a, **_profil_type(a), "grade_embryon": g, "stade": s,
               "type_transfert": t}
              for a in ages for g in GRADES for s in ["J3", "J5"]
              for t in ["frais", "congele"]]
    X = pd.DataFrame(lignes)[paquet["colonnes"]]
    p = np.clip(paquet["modele"].predict_proba(X)[:, 1], 1e-4, 1 - 1e-4)
    from donnees import tranche_age
    tranches = tranche_age(pd.Series(list(ages))).astype(str)
    decalages = decalages if decalages is not None else charger_decalages()
    d = tranches.map(decalages).fillna(0.0).to_numpy(dtype=float)

    logit = np.log(p / (1 - p)).reshape(len(ages), 3, 2, 2) + d[:, None, None, None]
    p_frais = 1 / (1 + np.exp(-logit[:, :, :, 0]))
    blast = np.clip(p_frais[:, :, 0] / p_frais[:, :, 1], *config.BLASTULATION_BORNES)
    fc = tranches.map(config.TAUX_FAUSSE_COUCHE).to_numpy(dtype=float)
    return TableProbas(logit=logit, blast=blast, fausse_couche=fc)


_TABLE = None


def charger_table() -> TableProbas:
    global _TABLE
    if _TABLE is None:
        _TABLE = construire_table()
    return _TABLE


# -----------------------------------------------------------------------------
# Cohorte de patientes virtuelles (avec leurs tirages aléatoires figés)
# -----------------------------------------------------------------------------
@dataclass
class Cohorte:
    age: np.ndarray
    amh: np.ndarray
    nb_ovocytes: np.ndarray
    nb_j3: np.ndarray
    grades: np.ndarray      # (n, NB_EMBRYONS_MAX) codes 0=A, 1=B, 2=C
    u_blast: np.ndarray
    u_decong: np.ndarray
    u_implant: np.ndarray
    u_fc: np.ndarray        # (n, MAX_TRANSFERTS)
    u_abandon: np.ndarray
    u_hso: np.ndarray
    z: np.ndarray           # effet patiente (logit)

    def __len__(self):
        return len(self.age)


def generer_cohorte(n=5000, graine=config.GRAINE, age=None, amh=None) -> Cohorte:
    """Cohorte de n patientes. `age` / `amh` fixés = clones d'un même profil."""
    rng = np.random.default_rng(graine)
    if age is None:
        ages = np.clip(rng.normal(34, 5, n), 20, 46).round().astype(int)
    else:
        ages = np.full(n, int(np.clip(age, AGE_MIN, AGE_MAX)))
    if amh is None:
        amhs = np.exp(np.log(3.0) - 0.08 * (ages - 30) + rng.normal(0, 0.6, n))
    else:
        amhs = np.full(n, float(amh))
    ovocytes = np.maximum(1, rng.poisson(2 + 3.2 * amhs ** 0.7))
    p_emb = config.TAUX_MATURITE_MII * config.TAUX_FECONDATION * config.TAUX_EMBRYON_J3
    nb_j3 = np.minimum(rng.binomial(ovocytes, p_emb), config.NB_EMBRYONS_MAX)

    m, t = config.NB_EMBRYONS_MAX, config.MAX_TRANSFERTS
    p_a = np.clip(0.45 - 0.012 * (ages - 30), 0.15, 0.55)[:, None]
    p_c = np.clip(0.20 + 0.010 * (ages - 30), 0.10, 0.40)[:, None]
    u = rng.random((n, m))
    grades = np.where(u < p_a, 0, np.where(u < 1 - p_c, 1, 2))
    return Cohorte(
        age=ages, amh=amhs, nb_ovocytes=ovocytes, nb_j3=nb_j3, grades=grades,
        u_blast=rng.random((n, m)), u_decong=rng.random((n, m)),
        u_implant=rng.random((n, m)), u_fc=rng.random((n, t)),
        u_abandon=rng.random((n, t)), u_hso=rng.random(n),
        z=rng.normal(0, config.SD_EFFET_PATIENTE, n),
    )


# -----------------------------------------------------------------------------
# Simulation
# -----------------------------------------------------------------------------
COLONNES = ["age", "nb_ovocytes", "nb_embryons_utilisables", "naissance", "jumeaux",
            "nb_transferts", "nb_embryons_transferes", "naissance_1er_transfert",
            "hyperstimulation", "cout"]


def simuler(coh: Cohorte, strat, table: TableProbas = None) -> pd.DataFrame:
    """Fait vivre chaque patiente de la cohorte selon la stratégie. 1 ligne/patiente."""
    table = table or charger_table()
    C = config.COUTS
    L, B, FC = table.logit, table.blast, table.fausse_couche
    max_t = config.MAX_TRANSFERTS
    res = np.zeros((len(coh), len(COLONNES)))

    for i in range(len(coh)):
        age = int(coh.age[i])
        ai = min(max(age, AGE_MIN), AGE_MAX) - AGE_MIN
        n3 = int(coh.nb_j3[i])
        cout = C["stimulation_ponction"] + C["fecondation_culture"]

        # 1. Stade : culture jusqu'à J5 ou non
        stade = strat.stade(n3)
        si = 1 if stade == "J5" else 0
        dispo = []
        for k in range(n3):
            g = int(coh.grades[i, k])
            if si == 1 and coh.u_blast[i, k] >= B[ai, g]:
                continue                    # arrêt de développement avant J5
            dispo.append((g, k))
        dispo.sort()                        # meilleurs grades d'abord
        nb_util = len(dispo)

        # 2. Frais ou freeze-all ; risque d'hyperstimulation
        fa = strat.freeze_all(int(coh.nb_ovocytes[i]))
        hso = 0
        if coh.nb_ovocytes[i] >= config.SEUIL_HYPER_REPONSE:
            risque = config.RISQUE_HSO["congele" if (fa or not dispo) else "frais"]
            if coh.u_hso[i] < risque:
                hso = 1
                cout += C["hyperstimulation"]
        if fa and dispo:
            cout += C["congelation"]
        survie = config.SURVIE_DECONGELATION[stade]

        # 3. Transferts successifs
        z = coh.z[i]
        t = echecs = nais = jum = nb_emb_tr = nais1 = 0
        premier = True
        while dispo and t < max_t:
            frais = premier and not fa
            nb = strat.nb_a_transferer(age, echecs, GRADES[dispo[0][0]], len(dispo))
            if frais:
                choisis, dispo = dispo[:nb], dispo[nb:]
                if dispo:
                    cout += C["congelation"]          # surnuméraires congelés
            else:
                choisis = []
                while dispo and len(choisis) < nb:
                    g, k = dispo.pop(0)
                    if coh.u_decong[i, k] < survie:   # survie à la décongélation
                        choisis.append((g, k))
                if not choisis:
                    break
            premier = False
            ti = 0 if frais else 1
            cout += C["transfert_frais"] if frais else C["transfert_congele"]
            implantes = 0
            for g, k in choisis:
                p = 1.0 / (1.0 + exp(-(L[ai, g, si, ti] + z)))
                if coh.u_implant[i, k] < p:
                    implantes += 1
            nb_emb_tr += len(choisis)
            t += 1
            if implantes and coh.u_fc[i, t - 1] >= FC[ai]:
                nais = 1
                jum = 1 if implantes >= 2 else 0
                nais1 = 1 if t == 1 else 0
                if jum:
                    cout += C["surcout_grossesse_gemellaire"]
                break
            echecs += 1
            if coh.u_abandon[i, t - 1] < config.ABANDON_APRES_ECHEC:
                break                               # la patiente arrête le parcours

        res[i] = (age, coh.nb_ovocytes[i], nb_util, nais, jum, t, nb_emb_tr,
                  nais1, hso, cout)
    return pd.DataFrame(res, columns=COLONNES)


def resumer(df: pd.DataFrame) -> dict:
    """Indicateurs agrégés d'une simulation (par ponction)."""
    nais = df["naissance"].sum()
    return {
        "naissance": df["naissance"].mean(),
        "jumeaux": df["jumeaux"].mean(),
        "jumeaux_parmi_naissances": df["jumeaux"].sum() / nais if nais else 0.0,
        "naissance_1er_transfert": df["naissance_1er_transfert"].mean(),
        "transferts": df["nb_transferts"].mean(),
        "embryons_transferes": df["nb_embryons_transferes"].mean(),
        "naissance_par_transfert": nais / max(df["nb_transferts"].sum(), 1),
        "hyperstimulation": df["hyperstimulation"].mean(),
        "cout": df["cout"].mean(),
        "cout_par_naissance": df["cout"].sum() / nais if nais else float("inf"),
    }


def score(res: dict, poids=None) -> float:
    """Objectif : naissance vivante, pénalisée par jumeaux, transferts et coût."""
    w = poids or config.POIDS_SCORE
    return (res["naissance"] - w["jumeaux"] * res["jumeaux"]
            - w["transferts"] * res["transferts"] - w["cout"] * res["cout"] / 100000)


def comparer(strategies, coh: Cohorte, poids=None, table=None) -> pd.DataFrame:
    """Simule chaque stratégie sur la MÊME cohorte et renvoie un tableau comparatif."""
    lignes = []
    for s in strategies:
        r = resumer(simuler(coh, s, table))
        r["score"] = score(r, poids)
        lignes.append({"strategie": s.nom, **r})
    return pd.DataFrame(lignes).set_index("strategie")


def simuler_profil(age, amh, strategies, n=3000, graine=config.GRAINE, poids=None):
    """Compare des stratégies pour un profil de patiente (n clones virtuels)."""
    return comparer(strategies, generer_cohorte(n, graine, age=age, amh=amh), poids)


# -----------------------------------------------------------------------------
# Calibrage : ancrer les niveaux absolus sur les taux publiés
# -----------------------------------------------------------------------------
def taux_par_transfert(table, n=20000):
    """Naissance par transfert simulée par tranche d'âge (SET, J5)."""
    from donnees import tranche_age
    from strategies import STRATEGIES_REFERENCE
    df = simuler(generer_cohorte(n, config.GRAINE),
                 STRATEGIES_REFERENCE["SET systématique"], table)
    df["tranche"] = tranche_age(df["age"]).astype(str)
    g = df.groupby("tranche")
    return g["naissance"].sum() / g["nb_transferts"].sum()


def calibrer(iterations=6, n=20000):
    """Ajuste un décalage logit par tranche d'âge pour que la naissance par
    transfert simulée (SET, J5) retombe sur config.TAUX_NAISSANCE_REF.
    Le modèle ML garde les effets RELATIFS (grade, stade, frais/congelé)."""
    import json
    global _TABLE
    paquet = None
    dec = {lib: 0.0 for lib in config.LIBELLES_AGE}
    for it in range(iterations):
        table = construire_table(paquet, dec)
        sim = taux_par_transfert(table, n)
        for lib, ref in config.TAUX_NAISSANCE_REF.items():
            if lib in sim and 0 < sim[lib] < 1:
                dec[lib] += np.log(ref / (1 - ref)) - np.log(sim[lib] / (1 - sim[lib]))
        ecart = max(abs(sim.get(l, r) - r) for l, r in config.TAUX_NAISSANCE_REF.items())
        print(f"  itération {it + 1} : écart max {100 * ecart:.1f} points")
    config.DOSSIER_MODELES.mkdir(exist_ok=True)
    FICHIER_CALIBRAGE.write_text(json.dumps({k: round(v, 4) for k, v in dec.items()},
                                            indent=2), encoding="utf-8")
    _TABLE = None
    print(f"Décalages enregistrés : {FICHIER_CALIBRAGE}")
    return dec


# -----------------------------------------------------------------------------
# Étape 5 : validation
# -----------------------------------------------------------------------------
def valider(n=20000):
    """Compare la naissance PAR TRANSFERT simulée (SET, J5) aux taux de référence."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from donnees import tranche_age
    from strategies import STRATEGIES_REFERENCE

    config.DOSSIER_RESULTATS.mkdir(exist_ok=True)
    # Cohorte DIFFÉRENTE de celle du calibrage
    df = simuler(generer_cohorte(n, config.GRAINE_VALIDATION),
                 STRATEGIES_REFERENCE["SET systématique"])
    df["tranche"] = tranche_age(df["age"])
    tab = df.groupby("tranche", observed=True).agg(
        patientes=("naissance", "size"), naissances=("naissance", "sum"),
        transferts=("nb_transferts", "sum"), cumul=("naissance", "mean"))
    tab["simule_par_transfert"] = tab["naissances"] / tab["transferts"]
    tab["reference"] = tab.index.astype(str).map(config.TAUX_NAISSANCE_REF).astype(float)
    tab["ecart_points"] = 100 * (tab["simule_par_transfert"] - tab["reference"])
    print("\nValidation (SET, J5, cohorte indépendante) : naissance vivante par transfert\n")
    print(tab[["patientes", "simule_par_transfert", "reference", "ecart_points",
               "cumul"]].round(3).to_string())
    print("\n(« cumul » = naissance cumulée par ponction, tous transferts compris)")
    tab.to_csv(config.DOSSIER_RESULTATS / "validation_simulateur.csv")

    x = np.arange(len(tab))
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(x - 0.2, tab["simule_par_transfert"], 0.38, label="Simulé", color="#257de0")
    ax.bar(x + 0.2, tab["reference"], 0.38, label="Référence (config.py)", color="#f47230")
    ax.set_xticks(x, tab.index.astype(str))
    ax.set_xlabel("Âge")
    ax.set_ylabel("Naissance vivante par transfert")
    ax.set_title("Validation du simulateur par tranche d'âge")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(config.DOSSIER_RESULTATS / "validation_simulateur.png", dpi=110)
    plt.close(fig)
    return tab


if __name__ == "__main__":
    import time
    import sys
    t0 = time.time()
    if "--calibrer" in sys.argv or not FICHIER_CALIBRAGE.exists():
        print("Calibrage du simulateur sur les taux de référence...")
        calibrer()
    valider()
    print(f"\nDurée : {time.time() - t0:.1f} s")
