"""Moteur de décision au niveau du CYCLE : le jour du transfert, à partir des
embryons réellement disponibles, compare les options (SET / DET, frais /
freeze-all, culture prolongée) par simulation Monte Carlo personnalisée.
"""
from dataclasses import dataclass
from math import exp

import joblib
import numpy as np
import pandas as pd

import config
from simulateur import charger_decalages

GRADES = ["A", "B", "C"]


@dataclass(frozen=True)
class Option:
    code: str
    libelle: str
    culture_j5: bool      # prolonger la culture jusqu'à J5 avant de décider
    freeze_all: bool
    nb_premier: int       # embryons au 1er transfert
    nb_suivants: int      # embryons aux transferts suivants


def options_disponibles(stade: str, nb_embryons: int):
    opts = [Option("SET_FRAIS", "SET frais", False, False, 1, 1)]
    if nb_embryons >= 2:
        opts.append(Option("DET_FRAIS", "DET frais", False, False, 2, 2))
    opts.append(Option("FA_SET", "Freeze-all, puis SET", False, True, 1, 1))
    if nb_embryons >= 2:
        opts.append(Option("FA_DET", "Freeze-all, puis DET", False, True, 2, 2))
    if stade == "J3":
        opts.append(Option("J5_SET", "Culture J5, puis SET frais", True, False, 1, 1))
        opts.append(Option("J5_FA_SET", "Culture J5, freeze-all, puis SET", True, True, 1, 1))
    return opts


def _tranche(age):
    for (a, b), lib in zip(config.TRANCHES_AGE, config.LIBELLES_AGE):
        if a <= age < b:
            return lib
    return config.LIBELLES_AGE[-1]


_PAQUET = None


def probabilites_patiente(patiente: dict):
    """Logits d'implantation [grade, stade, type] pour CETTE patiente (modèle ML
    + calibrage par tranche d'âge), et P(J3 -> blastocyste) par grade."""
    global _PAQUET
    if _PAQUET is None:
        _PAQUET = joblib.load(config.DOSSIER_MODELES / "modele_embryon.joblib")
    lignes = [{**patiente, "grade_embryon": g, "stade": s, "type_transfert": t}
              for g in GRADES for s in ["J3", "J5"] for t in ["frais", "congele"]]
    X = pd.DataFrame(lignes)[_PAQUET["colonnes"]]
    p = np.clip(_PAQUET["modele"].predict_proba(X)[:, 1], 1e-4, 1 - 1e-4)
    decalage = charger_decalages().get(_tranche(patiente["age"]), 0.0)
    L = (np.log(p / (1 - p)) + decalage).reshape(3, 2, 2)
    p_frais = 1 / (1 + np.exp(-L[:, :, 0]))
    blast = np.clip(p_frais[:, 0] / p_frais[:, 1], *config.BLASTULATION_BORNES)
    return L, blast


def simuler_cycle(patiente: dict, embryons: dict, stade: str, n=4000,
                  graine=config.GRAINE, poids=None) -> pd.DataFrame:
    """Compare les options pour un cycle réel.

    patiente : age, amh, imc, duree_infertilite, nb_fiv_anterieures, nb_ovocytes,
               epaisseur_endometre, qualite_sperme
    embryons : {"A": n, "B": n, "C": n} disponibles au jour `stade` ("J3"/"J5")
    """
    w = poids or config.POIDS_SCORE
    C = config.COUTS
    L, blast = probabilites_patiente(patiente)
    fc = config.TAUX_FAUSSE_COUCHE[_tranche(patiente["age"])]
    hyper = patiente["nb_ovocytes"] >= config.SEUIL_HYPER_REPONSE
    liste = sorted([0] * embryons.get("A", 0) + [1] * embryons.get("B", 0)
                   + [2] * embryons.get("C", 0))
    m, tmax = len(liste), config.MAX_TRANSFERTS

    rng = np.random.default_rng(graine)
    z = rng.normal(0, config.SD_EFFET_PATIENTE, n)
    u_imp, u_dec, u_bl = rng.random((n, m)), rng.random((n, m)), rng.random((n, m))
    u_fc, u_ab, u_hso = rng.random((n, tmax)), rng.random((n, tmax)), rng.random(n)

    lignes = []
    for opt in options_disponibles(stade, m):
        si = 1 if (stade == "J5" or opt.culture_j5) else 0
        survie = config.SURVIE_DECONGELATION["J5" if si else "J3"]
        r = np.zeros((n, 6))  # naissance, 1er, jumeaux, transferts, cout, hso
        for i in range(n):
            dispo = [(g, k) for k, g in enumerate(liste)
                     if not (opt.culture_j5 and u_bl[i, k] >= blast[g])]
            cout, hso = 0.0, 0
            if hyper and u_hso[i] < config.RISQUE_HSO["congele" if opt.freeze_all or not dispo
                                                      else "frais"]:
                hso, cout = 1, cout + C["hyperstimulation"]
            if opt.freeze_all and dispo:
                cout += C["congelation"]
            t = nais = nais1 = jum = 0
            while dispo and t < tmax:
                frais = t == 0 and not opt.freeze_all
                nb = opt.nb_premier if t == 0 else opt.nb_suivants
                if frais:
                    choisis, dispo = dispo[:nb], dispo[nb:]
                    if dispo:
                        cout += C["congelation"]
                else:
                    choisis = []
                    while dispo and len(choisis) < nb:
                        g, k = dispo.pop(0)
                        if u_dec[i, k] < survie:
                            choisis.append((g, k))
                    if not choisis:
                        break
                cout += C["transfert_frais"] if frais else C["transfert_congele"]
                ti = 0 if frais else 1
                implantes = sum(1 for g, k in choisis
                                if u_imp[i, k] < 1 / (1 + exp(-(L[g, si, ti] + z[i]))))
                t += 1
                if implantes and u_fc[i, t - 1] >= fc:
                    nais, nais1, jum = 1, int(t == 1), int(implantes >= 2)
                    if jum:
                        cout += C["surcout_grossesse_gemellaire"]
                    break
                if u_ab[i, t - 1] < config.ABANDON_APRES_ECHEC:
                    break
            r[i] = (nais, nais1, jum, t, cout, hso)
        moy = r.mean(axis=0)
        score = moy[0] - w["jumeaux"] * moy[2] - w["transferts"] * moy[3] \
            - w["cout"] * moy[4] / 100000
        lignes.append({"code": opt.code, "option": opt.libelle,
                       "naissance_1er": moy[1], "naissance_cumulee": moy[0],
                       "jumeaux": moy[2], "transferts": moy[3], "hso": moy[5],
                       "cout": moy[4], "score": score, "_opt": opt})
    return pd.DataFrame(lignes).sort_values("score", ascending=False).reset_index(drop=True)


def plan(option: Option, embryons: dict, stade: str) -> dict:
    """Ce que le laboratoire fait concrètement aujourd'hui."""
    liste = [g for g in GRADES for _ in range(embryons.get(g, 0))]
    if option.culture_j5:
        return {"transferer": "Aucun aujourd'hui",
                "congeler": "Aucun aujourd'hui",
                "action": "Poursuivre la culture jusqu'à J5 et réévaluer"}
    if option.freeze_all:
        return {"transferer": "Aucun (transfert différé sur cycle congelé)",
                "congeler": _compte(liste),
                "action": f"Vitrifier tous les embryons ({stade})"}
    t, c = liste[:option.nb_premier], liste[option.nb_premier:]
    return {"transferer": _compte(t), "congeler": _compte(c) if c else "Aucun",
            "action": f"Transfert frais à {stade}"}


def _compte(liste):
    n = len(liste)
    detail = ", ".join(f"{liste.count(g)} grade {g}" for g in GRADES if liste.count(g))
    return f"{n} embryon{'s' if n > 1 else ''} ({detail})"
