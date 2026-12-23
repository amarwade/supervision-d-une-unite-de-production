# =============================================================
# historique.py
# Enregistrement périodique de l'état du procédé en CSV
#
# Chaque lancement crée un nouveau fichier horodaté dans le
# dossier historique/, puis une ligne est ajoutée environ toutes
# les secondes sans bloquer la boucle principale.
#
# Colonnes :
#   time, phase, level, level_pct, d1, d2, d3, p1, p2, p3, alarms
#
# Usage :
#   gh = GestionnaireHistorique()
#   gh.init()
#   while True:
#       gh.enregistrer_si_besoin(etat)
# =============================================================

import csv
import os
import time
from datetime import datetime

from src.constantes import HISTORIQUE_DOSSIER, HISTORIQUE_INTERVALLE


COLONNES = [
    "time", "phase", "level", "level_pct",
    "d1", "d2", "d3", "p1", "p2", "p3", "alarms",
]


def nom_fichier_horodate(dossier=HISTORIQUE_DOSSIER, maintenant=None):
    """historique/historique_AAAA-MM-JJ_HHhMM-SS.csv : jamais deux fois le même nom."""
    maintenant = maintenant or datetime.now()
    return os.path.join(dossier, f"historique_{maintenant.strftime('%Y-%m-%d_%Hh%M-%S')}.csv")


def ligne_csv(etat, maintenant=None):
    """Convertit un état du procédé en ligne CSV."""
    maintenant = maintenant or datetime.now()
    return {
        "time"      : maintenant.strftime("%Y-%m-%d %H:%M:%S"),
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


class GestionnaireHistorique:
    """Écrit l'historique CSV à intervalle régulier, sans bloquer la boucle."""

    def __init__(self, fichier=None, intervalle=HISTORIQUE_INTERVALLE, horloge=time.time):
        self.fichier       = fichier or nom_fichier_horodate()
        self._intervalle   = intervalle
        self._horloge      = horloge
        self._derniere_maj = None

    def init(self):
        """Crée le fichier avec son en-tête. À appeler une seule fois au démarrage."""
        try:
            dossier = os.path.dirname(self.fichier)
            if dossier:
                os.makedirs(dossier, exist_ok=True)
            with open(self.fichier, mode="w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=COLONNES).writeheader()
            print(f"[HISTORIQUE] Fichier créé : {self.fichier}")
            return True
        except OSError as e:
            print(f"[HISTORIQUE] Erreur création fichier : {e}")
            return False

    def enregistrer_si_besoin(self, etat):
        """Ajoute une ligne si l'intervalle est écoulé. Retourne True si une ligne a été écrite."""
        maintenant = self._horloge()
        if self._derniere_maj is not None and maintenant - self._derniere_maj < self._intervalle:
            return False
        self._derniere_maj = maintenant
        return self.enregistrer(etat)

    def enregistrer(self, etat):
        try:
            with open(self.fichier, mode="a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=COLONNES).writerow(ligne_csv(etat))
            return True
        except OSError as e:
            print(f"[HISTORIQUE] Erreur écriture : {e}")
            return False
