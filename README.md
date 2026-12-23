# Projet FIV : simulation et optimisation de la stratégie de transfert embryonnaire

Outil d'aide à la décision. Il ne remplace pas la décision médicale.

## Installation

```
pip install -r requirements.txt
```

## Lancer

```
python lancer_tout.py     # toute la chaîne, des données au méta-modèle (~4 min)
streamlit run app.py      # interface, dans le navigateur (http://localhost:8501)
```

À relancer après toute modification de `config.py` ou des données. Chaque étape
peut aussi se lancer seule :

| Commande | Étape | Produit |
|---|---|---|
| `python donnees.py` | 1. Exploration | statistiques, `resultats/histogrammes_*.png` |
| `python modele_ml.py` | 2. Modèles prédictifs | `modeles/modele_implantation.joblib`, `modeles/modele_embryon.joblib` |
| `python simulateur.py --calibrer` | 3 et 5. Simulateur, calibrage, validation | `modeles/calibrage_simulateur.json`, `resultats/validation_simulateur.*` |
| `python optimisation.py` | 6 et 7. Algorithme génétique, comparaison | `resultats/comparaison_strategies.*`, `strategie_optimale.json` |
| `python metamodele.py` | 8. Réseau de neurones | `modeles/metamodele.joblib` |

Base analysée par `modele_ml.py` : réglage `SOURCE_DONNEES` dans `config.py`
(`"auto"`, `"mendeley"` ou `"synthetique"`).

## Architecture

| Fichier | Rôle |
|---|---|
| `config.py` | Tous les paramètres : taux de référence, coûts, biologie, poids de l'objectif |
| `donnees.py` | Chargement, nettoyage (Mendeley), générateur synthétique, exploration |
| `modele_ml.py` | Module 1 : régression logistique, Gradient Boosting, Random Forest (AUC, Brier, calibration) |
| `strategies.py` | Règles de décision paramétrées et stratégies de référence |
| `simulateur.py` | Module 2 : Monte Carlo patiente par patiente, calibrage, validation |
| `optimisation.py` | Module 3 : algorithme génétique, évaluation sur une cohorte indépendante |
| `metamodele.py` | Module 4 : réseau de neurones qui imite le simulateur |
| `decision.py` | Moteur de décision du jour du transfert : options comparées pour les embryons réellement disponibles |
| `app.py` | Interface de laboratoire (voir ci-dessous) |

### Interface de laboratoire

| Page | Usage |
|---|---|
| Nouvelle décision | Saisie du dossier (patiente, cycle, embryons A/B/C à J3 ou J5), recommandation (transférer / congeler), options comparées, validation par l'opérateur, fiche imprimable |
| Registre | Historique des décisions, recherche, export CSV (`data/registre_decisions.csv`) |
| Activité | Indicateurs du centre : % SET, % freeze-all, conformité à la recommandation, par mois et par âge |
| Politique du centre | Stratégie optimisée par l'algorithme génétique et comparaison des stratégies |
| Paramètres | Nom du centre, priorités (pénalités), précision du calcul (`data/parametres_centre.json`) |

Seul le n° de dossier identifie la patiente (pseudonymisation, loi 09-08). Le
registre est un fichier local : en production, il faudrait une base de données
avec authentification et journal des accès.

### Fonctionnement du simulateur

Pour une ponction : ovocytes (selon l'AMH), puis embryons J3, grade A/B/C selon
l'âge, puis éventuellement culture J5. La patiente enchaîne ensuite les transferts
(frais puis congelés, ou tous congelés) jusqu'à une naissance, l'épuisement des
embryons, l'abandon (10 % après chaque échec) ou 8 transferts.

- **Probabilité d'implantation de chaque embryon** : elle vient du modèle ML
  « embryon » (âge, grade, stade, frais ou congelé), plus un effet propre à chaque
  patiente. Elle est ensuite recalée par tranche d'âge (`calibrer()`) pour que la
  naissance par transfert simulée corresponde aux taux de référence.
- **Culture J5** : elle sélectionne les embryons viables, elle n'en crée pas. On a
  donc P(atteindre J5) = P(J3) / P(J5) : J5 donne autant de naissances, avec moins
  de transferts.
- **Nombres aléatoires communs** : chaque patiente virtuelle porte ses propres
  tirages, réutilisés pour toutes les stratégies. Les comparaisons sont donc équitables.
- **Validation** : le simulateur est calibré sur une cohorte et validé sur une
  autre. L'écart reste sous 1,6 point dans chaque tranche d'âge.

### Optimisation

L'algorithme génétique (30 individus, 20 générations) règle 5 paramètres :
- le seuil de culture J3/J5 ;
- le seuil d'ovocytes pour le freeze-all ;
- l'âge à partir duquel on fait un DET ;
- le DET après k échecs ;
- le DET si aucun embryon de grade A.

Score = naissance − w₁·jumeaux − w₂·transferts − w₃·coût/100 000 (poids dans
`config.py`, modifiables dans l'interface). La stratégie retenue est réévaluée sur
une cohorte de validation différente.

### Méta-modèle et recommandation individuelle

Le réseau de neurones (64-64), entraîné sur 3 000 profils × 400 patientes
simulées, a un R² de 0,87 à 0,98. Seul, il **surestime** la stratégie qu'il classe
première : à 42 ans, il annonce 19 % de naissances contre 11 % simulés, un effet
classique du choix du maximum. L'interface l'utilise donc pour **présélectionner**
10 stratégies parmi environ 1 000. Le simulateur vérifie ensuite ces 10 candidates
et tranche. Les chiffres affichés viennent tous de la simulation.

## Données

### Base Mendeley (à télécharger à la main)

Le site bloque le téléchargement automatique (protection Cloudflare). Procédure :

1. Ouvrir https://data.mendeley.com/datasets/hd8yy6gzc5 dans un navigateur.
2. Télécharger `Dataset Clean.xlsx`.
3. Le placer dans `data/` sans le renommer.

`donnees.py` l'utilise alors automatiquement à la place de la base synthétique.
Les noms des 20 variables ne sont pas documentés sur la page : après le premier
chargement, adaptez les noms de colonnes dans `donnees.py` et `modele_ml.py`.

Points à vérifier sur cette base :
- **Réelle ou synthétique ?** La description ne le dit pas : aucune source
  clinique, aucun avis éthique, aucune méthode de simulation n'est mentionnée.
  Cherchez l'article associé ou contactez les auteurs (Erbil Polytechnic University).
- **Licence** : la version 1 est sous CC BY 4.0, mais la version 2 (juillet 2026)
  est sous CC BY-NC-ND 4.0 (pas d'usage commercial, pas d'œuvre dérivée).
  Citez la version utilisée (DOI 10.17632/hd8yy6gzc5.1 ou .2).
- Plusieurs variables sont déjà normalisées entre 0 et 1, ce qui rend les valeurs
  cliniques (âge en années, etc.) illisibles sans les bornes d'origine.

### Constats sur la base Mendeley (exploration du 18/12/2026)

- 5 002 lignes, dont 2 lignes de synthèse (min et max) en fin de fichier, et
  1 248 cycles sans embryon transféré. Il reste 3 703 transferts analysables.
- La colonne **β-HCG** est le test de grossesse, c'est-à-dire le résultat
  lui-même : elle concorde avec la cible dans 99,7 % des cas. Elle est exclue du modèle.
- L'unité varie : la mobilité et la morphologie du sperme mélangent fractions et
  pourcentages, d'où une harmonisation. Les AMH supérieures à 20 (jusqu'à 482) sont
  considérées comme manquantes.
- **Le taux d'implantation est de 66 % par transfert et ne baisse pas avec l'âge**
  (65 % avant 35 ans, 78 % à 45 ans et plus). Cela contredit toute la littérature,
  où la naissance passe d'environ 32 % à environ 2 %. La cible est équilibrée à 50/50 sur
  l'ensemble du fichier. On a donc soit des données synthétiques ou rééchantillonnées,
  soit une population très particulière (dons d'ovocytes ?). Dans les deux cas, cette
  base **ne peut pas servir à calibrer les taux absolus du simulateur**.
- Deux variables présentent des artefacts : l'année de ponction (de 43 % à 83 %
  selon l'année) et le nombre d'embryons congelés (de 53 % à 87 % dès le premier
  congelé). Elles sont exclues du modèle.
- Modèle retenu : Gradient Boosting calibré, AUC test de 0,70 et Brier de 0,198.
  Avant l'exclusion de ces deux variables, l'AUC atteignait 0,79, mais grâce à
  ces artefacts.

Conséquence pour la suite : le simulateur doit utiliser les taux publiés
(PMC8144418, HFEA) pour les niveaux absolus. La base Mendeley sert au mieux pour
les effets relatifs, et à montrer la démarche de nettoyage et de modélisation.

### Base synthétique (plan B)

`donnees.generer_donnees_synthetiques()` : 5 000 transferts d'un seul embryon.

| Hypothèse | Valeur de travail |
|---|---|
| Âge | normale(34, 5), bornée entre 20 et 46 ans |
| AMH | log-normale, baisse d'environ 8 % par an après 30 ans |
| Ovocytes | Poisson, croissant avec l'AMH |
| Grade A/B/C | part de A en baisse avec l'âge, part de C en hausse |
| Implantation | logistique : âge (cassure à 38 ans), grade, J5 > J3, endomètre, IMC, échecs antérieurs |
| Naissance | implantation × (1 − fausse couche selon l'âge, de 15 à 50 %) |

Calibrage obtenu (naissance par transfert simulée, contre la référence de `config.py`) :

| Âge | <35 | 35-37 | 38-39 | 40-42 | 43-44 | 45+ |
|---|---|---|---|---|---|---|
| Simulé | 33,4 % | 24,4 % | 19,4 % | 11,8 % | 4,5 % | 3,4 % |
| Référence | 32 % | 25 % | 19 % | 11 % | 5 % | 2 % |

**À faire avant le rapport :** remplacer les taux de référence et les taux de
fausse couche de `config.py` par les valeurs exactes de PMC8144418 et du tableau
de bord HFEA, citer ces sources, puis relancer `python donnees.py --generer` et
réajuster les coefficients si besoin.

## Résultats de l'étape 2 (base synthétique, jeu de test de 1 250 lignes)

| Modèle | AUC (CV 5 plis) | AUC test | Brier test |
|---|---|---|---|
| Régression logistique | 0,700 ± 0,023 | 0,696 | 0,197 |
| Gradient Boosting (calibré) | 0,677 ± 0,019 | 0,662 | 0,203 |
| Random Forest (calibrée) | 0,693 ± 0,023 | 0,690 | 0,199 |

La régression logistique gagne. C'est attendu, puisque les données sont générées
par un modèle logistique. Il ne faut donc pas en tirer de conclusion sur des
données réelles. Une AUC d'environ 0,70 est l'ordre de grandeur des modèles
publiés en FIV. Le modèle est retenu sur le score de Brier, car le simulateur
utilise les probabilités elles-mêmes : la calibration compte plus que le classement.

## Éthique et protection des données

- L'outil aide la décision et ne la remplace pas.
- Les données de santé sont des données sensibles. Au Maroc, la loi 09-08
  (protection des données personnelles, déclaration ou autorisation de la CNDP)
  et la loi 47-14 (assistance médicale à la procréation) s'appliquent.
- Une base synthétique ne contient aucune donnée de patiente réelle.

## Résultats (cohorte de validation de 10 000 patientes, poids par défaut)

| Stratégie | Naissance | Jumeaux | Transferts | Coût moyen | Score |
|---|---|---|---|---|---|
| SET systématique | 39,0 % | 0,0 % | 1,52 | 42 151 | 0,338 |
| DET systématique | 39,9 % | 8,0 % | 1,10 | 41 909 | 0,276 |
| Freeze-all + SET | 39,5 % | 0,0 % | 1,48 | 45 384 | 0,342 |
| SET à J3 | 38,0 % | 0,0 % | 2,14 | 46 462 | 0,314 |
| Pratique courante | 39,6 % | 1,3 % | 1,48 | 42 434 | 0,332 |
| Optimisée (AG) | 39,4 % | 0,0 % | 1,48 | 45 606 | 0,341 |

Lecture : la naissance cumulée par ponction varie peu d'une stratégie à l'autre
(de 38 à 40 %), car tous les embryons finissent par être transférés. Le DET
systématique fait gagner moins d'un point de naissance, mais 20 % des naissances
sont alors gémellaires. L'optimiseur converge vers J5, freeze-all, SET et DET
seulement à partir de 40-42 ans. Son score est équivalent à celui de « Freeze-all
+ SET », à l'erreur de simulation près. Ces conclusions dépendent des hypothèses
de `config.py`, en particulier du léger avantage donné au transfert congelé
(+0,10 en logit) et du risque d'hyperstimulation.

## Limites

- Les taux de `config.py` sont des ordres de grandeur, à remplacer par les valeurs sourcées.
- Le modèle « embryon » est entraîné sur des données synthétiques. La base
  Mendeley n'a pas les variables par embryon et ses taux ne sont pas plausibles.
- Le Q-learning, optionnel dans le cahier des charges, n'est pas implémenté. Le
  simulateur s'y prête : `Strategie.nb_a_transferer()` est la décision à remplacer
  par un agent.
