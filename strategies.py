"""Stratégies d'utilisation des embryons : des règles de décision paramétrées.

Une stratégie répond à trois questions :
  1. Stade : culture jusqu'à J5 (blastocyste) ou transfert à J3 ?
  2. Frais ou congélation totale (freeze-all) ?
  3. Combien d'embryons transférer (1 = SET, 2 = DET) à chaque transfert ?

Les paramètres numériques sont ceux que l'algorithme génétique ajuste.
"""
from dataclasses import asdict, dataclass

import config

JAMAIS = 99  # valeur sentinelle : « la condition n'est jamais remplie »


@dataclass(frozen=True)
class Strategie:
    nom: str = "Personnalisée"
    # Culture jusqu'à J5 seulement s'il y a PLUS de `seuil_j3` embryons à J3
    # (0 = toujours J5 ; 99 = toujours J3). Pratique : J3 si peu d'embryons.
    seuil_j3: int = 0
    # Freeze-all si nb d'ovocytes >= seuil (0 = toujours ; 99 = jamais)
    seuil_freeze_all: int = JAMAIS
    # DET si âge >= age_det (0 = toujours ; 99 = jamais)
    age_det: int = JAMAIS
    # DET après k transferts sans naissance (99 = jamais)
    det_apres_echecs: int = JAMAIS
    # DET si le meilleur embryon disponible n'est pas de grade A
    det_si_pas_top: bool = False

    # --- Décisions ---------------------------------------------------------------
    def stade(self, nb_embryons_j3: int) -> str:
        return "J5" if nb_embryons_j3 > self.seuil_j3 else "J3"

    def freeze_all(self, nb_ovocytes: int) -> bool:
        return nb_ovocytes >= self.seuil_freeze_all

    def nb_a_transferer(self, age: int, nb_echecs: int, meilleur_grade: str,
                        nb_disponibles: int) -> int:
        det = (age >= self.age_det
               or nb_echecs >= self.det_apres_echecs
               or (self.det_si_pas_top and meilleur_grade != "A"))
        return 2 if det and nb_disponibles >= 2 else 1

    # --- Affichage -----------------------------------------------------------------
    def decrire(self, langue: str = "fr") -> str:
        """Description lisible par un médecin (langue : "fr" ou "en")."""
        if langue == "en":
            return self._decrire_en()
        if self.seuil_j3 >= JAMAIS:
            stade = "transfert à J3"
        elif self.seuil_j3 == 0:
            stade = "culture jusqu'à J5"
        else:
            stade = f"J5, sauf J3 si {self.seuil_j3} embryon(s) ou moins"
        if self.seuil_freeze_all == 0:
            frais = "congélation totale (freeze-all)"
        elif self.seuil_freeze_all >= JAMAIS:
            frais = "1er transfert frais"
        else:
            frais = f"freeze-all si {self.seuil_freeze_all} ovocytes ou plus, sinon frais"
        conditions = []
        if self.age_det == 0:
            conditions.append("toujours")
        elif self.age_det < JAMAIS:
            conditions.append(f"âge ≥ {self.age_det} ans")
        if self.det_apres_echecs < JAMAIS:
            conditions.append(f"après {self.det_apres_echecs} échec(s)")
        if self.det_si_pas_top:
            conditions.append("si pas d'embryon de grade A")
        nb = ("2 embryons (DET) : " + " ou ".join(conditions)) if conditions \
            else "1 seul embryon (SET)"
        if conditions and conditions != ["toujours"]:
            nb = "SET, sauf " + nb
        return f"{stade} ; {frais} ; {nb}"

    def _decrire_en(self) -> str:
        if self.seuil_j3 >= JAMAIS:
            stade = "Day 3 transfer"
        elif self.seuil_j3 == 0:
            stade = "culture to Day 5"
        else:
            stade = f"Day 5, except Day 3 if {self.seuil_j3} embryo(s) or fewer"
        if self.seuil_freeze_all == 0:
            frais = "freeze-all"
        elif self.seuil_freeze_all >= JAMAIS:
            frais = "fresh 1st transfer"
        else:
            frais = f"freeze-all if {self.seuil_freeze_all} oocytes or more, otherwise fresh"
        conditions = []
        if self.age_det == 0:
            conditions.append("always")
        elif self.age_det < JAMAIS:
            conditions.append(f"age ≥ {self.age_det}")
        if self.det_apres_echecs < JAMAIS:
            conditions.append(f"after {self.det_apres_echecs} failure(s)")
        if self.det_si_pas_top:
            conditions.append("if no grade A embryo")
        nb = ("2 embryos (DET): " + " or ".join(conditions)) if conditions \
            else "single embryo (SET)"
        if conditions and conditions != ["always"]:
            nb = "SET, except " + nb
        return f"{stade}; {frais}; {nb}"

    def parametres(self) -> dict:
        d = asdict(self)
        d.pop("nom")
        return d


# --- Stratégies de référence (étape 4) ----------------------------------------------
STRATEGIES_REFERENCE = {
    "SET systématique": Strategie("SET systématique"),
    "DET systématique": Strategie("DET systématique", age_det=0),
    "Freeze-all + SET": Strategie("Freeze-all + SET", seuil_freeze_all=0),
    "SET à J3": Strategie("SET à J3", seuil_j3=JAMAIS),
    "Pratique courante": Strategie(
        "Pratique courante", seuil_j3=2, seuil_freeze_all=config.SEUIL_HYPER_REPONSE,
        age_det=38, det_apres_echecs=2),
}

# --- Espace de recherche de l'optimiseur (valeurs permises par gène) ---------------
ESPACE = {
    "seuil_j3": [0, 1, 2, 3, 4, 6, JAMAIS],
    "seuil_freeze_all": [0, 10, 12, 15, 18, 20, 25, JAMAIS],
    "age_det": [0, 30, 33, 35, 36, 37, 38, 39, 40, 41, 42, 43, JAMAIS],
    "det_apres_echecs": [1, 2, 3, 4, JAMAIS],
    "det_si_pas_top": [False, True],
}
