# =============================================================
# alarmes.py
# Gestion des alarmes industrielles
#
# Rôle : détecter les situations anormales à partir de l'état
# du procédé et retourner la liste des alarmes actives.
#
# Deux types d'alarmes :
#   - Instantanées : détectées à chaque lecture de l'état
#   - Temporelles  : nécessitent un historique + durée
#
# Usage :
#   from src.alarmes import verifier_alarmes, reinitialiser_alarmes
#   alarmes = verifier_alarmes(etat)
# =============================================================

import threading
import time

from src.constantes import (
    NIVEAU_MIN, NIVEAU_MAX,
    DEBIT_MIN, DEBIT_MAX,
    PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE,
    PHASE_COMM_PERDUE, PHASE_ARRET_URGENCE,
    NIVEAU_VARIATION_MIN, NIVEAU_BLOCAGE_DELAI
)


# =============================================================
# Codes d'alarme (constantes textuelles)
# =============================================================
ALM_COMM_PERDUE         = "COMMUNICATION_PERDUE"
ALM_ARRET_URGENCE       = "ARRET_URGENCE"
ALM_DEUX_PHASES         = "DEUX_PHASES_SIMULTANEES"
ALM_NIVEAU_HORS_PLAGE   = "NIVEAU_HORS_PLAGE"
ALM_DEBIT_HORS_PLAGE    = "DEBIT_HORS_PLAGE"
ALM_NIVEAU_BLOQUE       = "NIVEAU_BLOQUE"
ALM_POMPE_INCOHERENTE   = "POMPE_INCOHERENTE"


# =============================================================
# Mémoire interne pour les alarmes temporelles
# =============================================================
_historique_niveau = {
    "derniere_valeur"    : None,   # niveau lors du dernier contrôle
    "derniere_variation" : None,   # timestamp de la dernière variation
    "alarme_active"      : False,  # alarme niveau bloqué déjà déclenchée
}


def reinitialiser_alarmes():
    """
    Remet à zéro la mémoire des alarmes temporelles.
    À appeler au démarrage ou après un reset d'arrêt.
    """
    global _historique_niveau
    _historique_niveau = {
        "derniere_valeur"    : None,
        "derniere_variation" : None,
        "alarme_active"      : False,
    }


# =============================================================
# Alarmes instantanées
# =============================================================

def _alarme_communication(etat, alarmes):
    """Alarme 1 — Perte de communication Modbus."""
    if not etat.get("communication_ok", False):
        alarmes.append(ALM_COMM_PERDUE)


def _alarme_arret_urgence(etat, alarmes):
    """Alarme 2 — Arrêt d'urgence actif."""
    if etat.get("forc_arr", False):
        alarmes.append(ALM_ARRET_URGENCE)


def _alarme_deux_phases(etat, alarmes):
    """
    Alarme 3 — Deux phases actives simultanément.
    SUP_CYC_R et SUP_CYC_V ne peuvent pas être à 1 en même temps.
    """
    if etat.get("remplissage", False) and etat.get("embouteillage", False):
        alarmes.append(ALM_DEUX_PHASES)


def _alarme_niveau_hors_plage(etat, alarmes):
    """
    Alarme 4 — Niveau de cuve hors plage autorisée (0–10000).
    Ne se déclenche que si la communication est OK.
    """
    if not etat.get("communication_ok", False):
        return
    niveau = etat.get("niveau", 0)
    if not (NIVEAU_MIN <= niveau <= NIVEAU_MAX):
        alarmes.append(ALM_NIVEAU_HORS_PLAGE)


def _alarme_debit_hors_plage(etat, alarmes):
    """
    Alarme 5 — Un ou plusieurs débits hors plage (0–500).
    Ne se déclenche que si la communication est OK.
    """
    if not etat.get("communication_ok", False):
        return
    for cle in ("debit_1", "debit_2", "debit_3"):
        val = etat.get(cle, 0)
        if not (DEBIT_MIN <= val <= DEBIT_MAX):
            alarmes.append(ALM_DEBIT_HORS_PLAGE)
            break   # une seule occurrence suffit


def _alarme_pompe_incoherente(etat, alarmes):
    """
    Alarme 6 — État d'une pompe incohérent avec la phase active.

    Règles :
      - Phase REMPLISSAGE  → P1 et P2 doivent être ON, P3 OFF
      - Phase EMBOUTEILLAGE → P3 doit être ON, P1 et P2 OFF
    """
    if not etat.get("communication_ok", False):
        return

    phase = etat.get("phase", "")
    p1, p2, p3 = etat.get("p1"), etat.get("p2"), etat.get("p3")

    if phase == PHASE_REMPLISSAGE:
        if not p1 or not p2 or p3:
            alarmes.append(ALM_POMPE_INCOHERENTE)

    elif phase == PHASE_EMBOUTEILLAGE:
        if p1 or p2 or not p3:
            alarmes.append(ALM_POMPE_INCOHERENTE)


# =============================================================
# Alarme temporelle — niveau bloqué
# =============================================================

def _alarme_niveau_bloque(etat, alarmes):
    """
    Alarme 7 — Niveau bloqué (alarme temporelle).

    Principe :
      - En phase REMPLISSAGE  : le niveau doit augmenter
      - En phase EMBOUTEILLAGE : le niveau doit diminuer
      - Si le niveau ne varie pas de NIVEAU_VARIATION_MIN
        pendant NIVEAU_BLOCAGE_DELAI secondes → alarme

    La mémoire _historique_niveau conserve :
      - la dernière valeur connue
      - le timestamp de la dernière variation significative
    """
    global _historique_niveau

    if not etat.get("communication_ok", False):
        # Remettre à zéro si on perd la comm
        _historique_niveau["derniere_variation"] = None
        _historique_niveau["derniere_valeur"]    = None
        return

    phase  = etat.get("phase", "")
    niveau = etat.get("niveau", 0)
    now    = time.time()

    # Ne surveiller que pendant les phases actives
    if phase not in (PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE):
        # Hors phase active → réinitialiser le chronomètre
        _historique_niveau["derniere_variation"] = None
        _historique_niveau["derniere_valeur"]    = None
        _historique_niveau["alarme_active"]      = False
        return

    derniere_valeur = _historique_niveau["derniere_valeur"]

    # Premier appel en phase active → initialiser
    if derniere_valeur is None:
        _historique_niveau["derniere_valeur"]    = niveau
        _historique_niveau["derniere_variation"] = now
        return

    # Calculer la variation depuis la dernière mesure
    variation = abs(niveau - derniere_valeur)

    if variation >= NIVEAU_VARIATION_MIN:
        # Variation suffisante → mettre à jour et réinitialiser le chrono
        _historique_niveau["derniere_valeur"]    = niveau
        _historique_niveau["derniere_variation"] = now
        _historique_niveau["alarme_active"]      = False
        return

    # Variation insuffisante → vérifier si le délai est dépassé
    temps_ecoule = now - _historique_niveau["derniere_variation"]

    if temps_ecoule >= NIVEAU_BLOCAGE_DELAI:
        _historique_niveau["alarme_active"] = True

    if _historique_niveau["alarme_active"]:
        alarmes.append(ALM_NIVEAU_BLOQUE)


# =============================================================
# Fonction principale — vérification de toutes les alarmes
# =============================================================

def verifier_alarmes(etat):
    """
    Vérifie l'ensemble des alarmes à partir de l'état du procédé.

    Paramètre :
        etat : dict — retourné par lire_etat()

    Retourne :
        list — liste des codes d'alarme actifs (peut être vide)

    Ordre de vérification :
        1. Communication perdue
        2. Arrêt d'urgence
        3. Deux phases simultanées
        4. Niveau hors plage
        5. Débit hors plage
        6. Pompe incohérente
        7. Niveau bloqué (temporelle)
    """
    alarmes = []

    _alarme_communication(etat, alarmes)
    _alarme_arret_urgence(etat, alarmes)
    _alarme_deux_phases(etat, alarmes)
    _alarme_niveau_hors_plage(etat, alarmes)
    _alarme_debit_hors_plage(etat, alarmes)
    _alarme_pompe_incoherente(etat, alarmes)
    _alarme_niveau_bloque(etat, alarmes)

    return alarmes


# =============================================================
# Libellés opérateur
# =============================================================
LIBELLES = {
    ALM_COMM_PERDUE       : "Perte de communication Modbus",
    ALM_ARRET_URGENCE     : "Arrêt d'urgence actif",
    ALM_DEUX_PHASES       : "Deux phases actives en même temps",
    ALM_NIVEAU_HORS_PLAGE : "Niveau de cuve hors plage",
    ALM_DEBIT_HORS_PLAGE  : "Débit hors plage",
    ALM_POMPE_INCOHERENTE : "Pompe incohérente avec la phase",
    ALM_NIVEAU_BLOQUE     : "Niveau bloqué depuis 5 s",
}


def libelle(code):
    return LIBELLES.get(code, code.replace("_", " ").capitalize())


# =============================================================
# Suivi des alarmes : apparition, acquittement, journal
# =============================================================

class GestionnaireAlarmes:
    """
    Suit le cycle de vie des alarmes, comme sur un poste de conduite :

      - une alarme qui apparaît est horodatée et « non acquittée » ;
      - l'opérateur l'acquitte pour indiquer qu'il l'a vue ;
      - une alarme qui disparaît sans avoir été acquittée reste
        affichée jusqu'à son acquittement, pour qu'un défaut bref
        ne passe pas inaperçu ;
      - chaque événement (apparition, acquittement, disparition)
        est ajouté au journal.

    mettre_a_jour() est appelé par le thread de lecture et acquitter()
    par l'interface : un verrou protège l'état partagé.
    """

    APPARITION   = "APPARITION"
    ACQUITTEMENT = "ACQUITTEMENT"
    DISPARITION  = "DISPARITION"

    def __init__(self, taille_journal=200, horloge=time.time):
        self._horloge = horloge
        self._alarmes = {}     # code -> {"debut", "acquittee", "active"}
        self._journal = []     # (horodatage, evenement, code), du plus récent au plus ancien
        self._taille_journal = taille_journal
        self._verrou = threading.Lock()

    def _noter(self, evenement, code, instant):
        self._journal.insert(0, (instant, evenement, code))
        del self._journal[self._taille_journal:]

    def mettre_a_jour(self, codes_actifs):
        """Compare la liste d'alarmes courante à la précédente et journalise les changements."""
        instant = self._horloge()
        actifs = set(codes_actifs)
        with self._verrou:
            for code in codes_actifs:
                alarme = self._alarmes.get(code)
                if alarme is None or not alarme["active"]:
                    if alarme is None:
                        self._alarmes[code] = {"debut": instant, "acquittee": False, "active": True}
                    else:
                        # Réapparition d'une alarme pas encore acquittée : nouvel horodatage
                        alarme.update(debut=instant, active=True)
                    self._noter(self.APPARITION, code, instant)
            for code, alarme in list(self._alarmes.items()):
                if alarme["active"] and code not in actifs:
                    alarme["active"] = False
                    self._noter(self.DISPARITION, code, instant)
                    if alarme["acquittee"]:
                        del self._alarmes[code]

    def acquitter(self):
        """Acquitte toutes les alarmes affichées. Retourne le nombre d'alarmes acquittées."""
        instant = self._horloge()
        nombre = 0
        with self._verrou:
            for code, alarme in list(self._alarmes.items()):
                if alarme["acquittee"]:
                    continue
                alarme["acquittee"] = True
                nombre += 1
                self._noter(self.ACQUITTEMENT, code, instant)
                if not alarme["active"]:
                    del self._alarmes[code]
        return nombre

    def alarmes_affichees(self):
        """
        Liste des alarmes à afficher : non acquittées d'abord, puis par
        ancienneté. Chaque élément : {code, libelle, debut, acquittee, active}.
        """
        with self._verrou:
            liste = [
                {"code": code, "libelle": libelle(code), **alarme}
                for code, alarme in self._alarmes.items()
            ]
        return sorted(liste, key=lambda a: (a["acquittee"], a["debut"]))

    def non_acquittees(self):
        with self._verrou:
            return sum(1 for alarme in self._alarmes.values() if not alarme["acquittee"])

    def journal(self, nombre=None):
        with self._verrou:
            return list(self._journal[:nombre] if nombre else self._journal)
