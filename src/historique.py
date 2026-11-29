# =============================================================
# historique.py
# Enregistrement périodique de l'état du procédé en CSV
#
# Rôle : créer le fichier historique.csv au démarrage et
# écrire une ligne par seconde avec l'état complet.
#
# Colonnes :
#   time, phase, level, level_pct, d1, d2, d3, p1, p2, p3, alarms
#
# Usage :
#   from src.historique import init_csv, enregistrer_ligne
# =============================================================

import csv
import os
import time
from datetime import datetime

from src.constantes import HISTORIQUE_FICHIER


# =============================================================
# Colonnes du fichier CSV
# =============================================================
COLONNES = [
    "time",
    "phase",
    "level",
    "level_pct",
    "d1",
    "d2",
    "d3",
    "p1",
    "p2",
    "p3",
    "alarms"
]


# =============================================================
# Initialisation du fichier CSV
# =============================================================

def init_csv():
    """
    Crée le fichier historique.csv avec l'en-tête.
    Si le fichier existe déjà, il est écrasé.

    Retourne :
        True  si le fichier est créé avec succès
        False si une erreur survient
    """
    try:
        with open(HISTORIQUE_FICHIER, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLONNES)
            writer.writeheader()
        print(f"[HISTORIQUE] Fichier créé : {HISTORIQUE_FICHIER}")
        return True
    except Exception as e:
        print(f"[HISTORIQUE] Erreur création fichier : {e}")
        return False


# =============================================================
# Enregistrement d'une ligne
# =============================================================

def enregistrer_ligne(etat):
    """
    Écrit une ligne dans le fichier CSV à partir de l'état courant.

    Paramètre :
        etat : dict — retourné par lire_etat()

    La ligne n'est pas écrite si :
        - le fichier n'existe pas
        - une erreur d'écriture survient (pas de plantage)
    """
    try:
        ligne = {
            "time"      : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "phase"     : etat.get("phase", "INCONNU"),
            "level"     : etat.get("niveau", 0),
            "level_pct" : etat.get("niveau_pct", 0.0),
            "d1"        : etat.get("debit_1", 0),
            "d2"        : etat.get("debit_2", 0),
            "d3"        : etat.get("debit_3", 0),
            "p1"        : int(etat.get("p1", False)),
            "p2"        : int(etat.get("p2", False)),
            "p3"        : int(etat.get("p3", False)),
            "alarms"    : "|".join(etat.get("alarmes", [])) or "none",
        }

        with open(HISTORIQUE_FICHIER, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLONNES)
            writer.writerow(ligne)

    except Exception as e:
        print(f"[HISTORIQUE] Erreur écriture : {e}")


# =============================================================
# Gestionnaire de timing (évite de bloquer la boucle principale)
# =============================================================

class GestionnaireHistorique:
    """
    Gère l'intervalle d'enregistrement sans bloquer la boucle.

    Usage dans la boucle principale :
        gh = GestionnaireHistorique()
        gh.init()
        while True:
            etat = lire_etat()
            gh.enregistrer_si_besoin(etat)
    """

    def __init__(self, intervalle=1.0):
        self._intervalle   = intervalle
        self._derniere_maj = 0.0
        self._fichier      = HISTORIQUE_FICHIER   # peut être surchargé

    def init(self):
        """Initialise le fichier CSV. À appeler une seule fois au démarrage."""
        try:
            with open(self._fichier, mode="w", newline="", encoding="utf-8") as f:
                import csv
                writer = csv.DictWriter(f, fieldnames=COLONNES)
                writer.writeheader()
            print(f"[HISTORIQUE] Fichier créé : {self._fichier}")
            return True
        except Exception as e:
            print(f"[HISTORIQUE] Erreur création fichier : {e}")
            return False

    def enregistrer_si_besoin(self, etat):
        """
        Enregistre une ligne CSV si l'intervalle est écoulé.
        À appeler à chaque itération de la boucle principale.
        Non bloquant.
        """
        maintenant = time.time()
        if maintenant - self._derniere_maj >= self._intervalle:
            self._enregistrer(etat)
            self._derniere_maj = maintenant

    def _enregistrer(self, etat):
        try:
            from datetime import datetime
            import csv
            ligne = {
                "time"      : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "phase"     : etat.get("phase", "INCONNU"),
                "level"     : etat.get("niveau", 0),
                "level_pct" : etat.get("niveau_pct", 0.0),
                "d1"        : etat.get("debit_1", 0),
                "d2"        : etat.get("debit_2", 0),
                "d3"        : etat.get("debit_3", 0),
                "p1"        : int(etat.get("p1", False)),
                "p2"        : int(etat.get("p2", False)),
                "p3"        : int(etat.get("p3", False)),
                "alarms"    : "|".join(etat.get("alarmes", [])) or "none",
            }
            with open(self._fichier, mode="a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=COLONNES)
                writer.writerow(ligne)
        except Exception as e:
            print(f"[HISTORIQUE] Erreur écriture : {e}")
