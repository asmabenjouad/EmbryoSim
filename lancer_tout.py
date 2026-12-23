"""Exécute toute la chaîne, de la donnée à l'interface (à relancer après toute
modification de config.py ou des données).

Usage : python lancer_tout.py
Puis :  streamlit run app.py
"""
import subprocess
import sys
import time

ETAPES = [
    ("1. Exploration des données", ["donnees.py"]),
    ("2. Modèles prédictifs", ["modele_ml.py"]),
    ("3-5. Calibrage et validation du simulateur", ["simulateur.py", "--calibrer"]),
    ("6-7. Optimisation et comparaison des stratégies", ["optimisation.py"]),
    ("8. Méta-modèle", ["metamodele.py"]),
]

if __name__ == "__main__":
    t0 = time.time()
    for titre, cmd in ETAPES:
        print(f"\n{'=' * 70}\n{titre}\n{'=' * 70}", flush=True)
        r = subprocess.run([sys.executable, *cmd])
        if r.returncode != 0:
            sys.exit(f"Échec à l'étape « {titre} »")
    print(f"\nTerminé en {time.time() - t0:.0f} s. Lancez : streamlit run app.py")
