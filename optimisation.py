"""Module 3 : algorithme génétique qui cherche la meilleure stratégie.

Chaque individu = une Strategie (ses paramètres sont les « gènes », voir
strategies.ESPACE). Sa valeur (fitness) = score moyen simulé sur une cohorte
d'ENTRAÎNEMENT. La stratégie gagnante est ensuite évaluée, avec les stratégies
de référence, sur une cohorte de VALIDATION différente (anti-surapprentissage).

Usage :
    python optimisation.py                       # paramètres par défaut
    python optimisation.py --pop 30 --gen 20 --n 5000
"""
import argparse
import json
import time

import numpy as np
import pandas as pd

import config
from simulateur import charger_table, comparer, generer_cohorte, resumer, score, simuler
from strategies import ESPACE, STRATEGIES_REFERENCE, Strategie

GENES = list(ESPACE)


def vers_strategie(genome, nom="Optimisée (AG)"):
    return Strategie(nom, **{g: ESPACE[g][i] for g, i in zip(GENES, genome)})


def depuis_strategie(s: Strategie):
    return tuple(ESPACE[g].index(getattr(s, g)) if getattr(s, g) in ESPACE[g]
                 else len(ESPACE[g]) - 1 for g in GENES)


def algorithme_genetique(n_patientes=3000, population=20, generations=12,
                         p_mutation=0.15, elites=2, poids=None, graine=config.GRAINE,
                         rappel=None, verbeux=True):
    """Renvoie (meilleure Strategie, son score d'entraînement, historique)."""
    rng = np.random.default_rng(graine)
    coh = generer_cohorte(n_patientes, graine)   # MÊME cohorte pour tous : équitable
    table = charger_table()
    cache = {}

    def fitness(genome):
        if genome not in cache:
            cache[genome] = score(resumer(simuler(coh, vers_strategie(genome), table)), poids)
        return cache[genome]

    def aleatoire():
        return tuple(int(rng.integers(len(ESPACE[g]))) for g in GENES)

    # Population initiale : stratégies de référence + individus aléatoires
    pop = [depuis_strategie(s) for s in STRATEGIES_REFERENCE.values()]
    pop += [aleatoire() for _ in range(population - len(pop))]
    historique = []

    for gen in range(generations):
        notes = [fitness(g) for g in pop]
        ordre = np.argsort(notes)[::-1]
        historique.append({"generation": gen + 1, "meilleur": notes[ordre[0]],
                           "moyenne": float(np.mean(notes))})
        if verbeux:
            print(f"  génération {gen + 1:2d} : meilleur score {notes[ordre[0]]:.4f} "
                  f"(moyenne {np.mean(notes):.4f}, {len(cache)} stratégies évaluées)")
        if rappel:
            rappel(gen + 1, generations, notes[ordre[0]])

        def tournoi():
            idx = rng.choice(len(pop), 3, replace=False)
            return pop[max(idx, key=lambda j: notes[j])]

        nouvelle = [pop[j] for j in ordre[:elites]]          # élitisme
        while len(nouvelle) < population:
            p1, p2 = tournoi(), tournoi()
            enfant = tuple(a if rng.random() < 0.5 else b for a, b in zip(p1, p2))
            enfant = tuple(int(rng.integers(len(ESPACE[g]))) if rng.random() < p_mutation
                           else v for g, v in zip(GENES, enfant))
            nouvelle.append(enfant)
        pop = nouvelle

    meilleur = max(cache, key=cache.get)
    return vers_strategie(meilleur), cache[meilleur], pd.DataFrame(historique)


def evaluer_sur_validation(strategie_opt, n=10000, poids=None):
    """Compare l'optimisée aux références sur une cohorte jamais vue."""
    coh = generer_cohorte(n, config.GRAINE_VALIDATION)
    strategies = list(STRATEGIES_REFERENCE.values()) + [strategie_opt]
    tab = comparer(strategies, coh, poids)

    # Détail par tranche d'âge
    from donnees import tranche_age
    lignes = []
    for s in strategies:
        df = simuler(coh, s)
        df["tranche"] = tranche_age(df["age"]).astype(str)
        for tr, g in df.groupby("tranche"):
            r = resumer(g)
            lignes.append({"strategie": s.nom, "tranche": tr, "patientes": len(g),
                           **{k: r[k] for k in ["naissance", "jumeaux", "transferts", "cout"]}})
    par_age = pd.DataFrame(lignes)
    return tab, par_age


def figure_comparaison(tab, chemin):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    indicateurs = [("naissance", "Naissance vivante / ponction", True),
                   ("jumeaux", "Naissance gémellaire / ponction", True),
                   ("transferts", "Transferts / ponction", False),
                   ("cout", "Coût moyen / ponction", False)]
    fig, axes = plt.subplots(1, 4, figsize=(16, 4), sharey=True)
    couleurs = ["#f47230" if n.startswith("Optimisée") else "#257de0" for n in tab.index]
    for ax, (col, titre, pct) in zip(axes, indicateurs):
        v = tab[col] * (100 if pct else 1)
        ax.barh(tab.index, v, color=couleurs, height=0.6)
        for y, val in enumerate(v):
            ax.text(val, y, f" {val:.1f}{' %' if pct else ''}" if col != "cout"
                    else f" {val:,.0f}".replace(",", " "), va="center", fontsize=8)
        ax.set_title(titre, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0, v.max() * 1.3)
    axes[0].invert_yaxis()
    fig.suptitle("Comparaison des stratégies (cohorte de validation)", fontsize=11)
    fig.tight_layout()
    fig.savefig(chemin, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", type=int, default=30)
    ap.add_argument("--gen", type=int, default=20)
    ap.add_argument("--n", type=int, default=5000, help="patientes de la cohorte d'entraînement")
    args = ap.parse_args()

    config.DOSSIER_RESULTATS.mkdir(exist_ok=True)
    t0 = time.time()
    print(f"Algorithme génétique : population {args.pop}, {args.gen} générations, "
          f"{args.n} patientes\nPoids de l'objectif : {config.POIDS_SCORE}")
    opt, score_ent, hist = algorithme_genetique(args.n, args.pop, args.gen)
    print(f"\nStratégie optimisée : {opt.decrire()}")
    print(f"Paramètres : {opt.parametres()}")

    print("\nÉvaluation sur la cohorte de validation (indépendante)...")
    tab, par_age = evaluer_sur_validation(opt)
    aff = tab[["naissance", "jumeaux", "jumeaux_parmi_naissances", "transferts",
               "cout", "cout_par_naissance", "score"]].copy()
    print(aff.round(4).to_string())

    tab.to_csv(config.DOSSIER_RESULTATS / "comparaison_strategies.csv")
    par_age.to_csv(config.DOSSIER_RESULTATS / "comparaison_par_age.csv", index=False)
    hist.to_csv(config.DOSSIER_RESULTATS / "historique_ag.csv", index=False)
    figure_comparaison(tab, config.DOSSIER_RESULTATS / "comparaison_strategies.png")
    (config.DOSSIER_RESULTATS / "strategie_optimale.json").write_text(json.dumps({
        "description": opt.decrire(), "parametres": opt.parametres(),
        "score_entrainement": score_ent,
        "score_validation": float(tab.loc[opt.nom, "score"]),
        "poids": config.POIDS_SCORE,
    }, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nRésultats dans {config.DOSSIER_RESULTATS} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
