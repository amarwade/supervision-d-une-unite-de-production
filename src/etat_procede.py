# =============================================================
# etat_procede.py
# Modèle d'état du procédé + détermination de phase
#
# Rôle : lire toutes les variables Modbus utiles et construire
# un état structuré exploitable par l'interface graphique,
# les alarmes et l'historique CSV.
#
# AUCUN appel direct à pyModbusTCP ici.
# On passe toujours par modbus_client.py
# =============================================================

from src import modbus_client as mb
from src.constantes import (
    FORC_MAR, FORC_ARR,
    SUP_CYC_R, SUP_CYC_V, SUP_CYC_M,
    SUP_CONV1, SUP_CONV2, SUP_CONV3,
    DEBIT_1, DEBIT_2, DEBIT_3,
    SUP_NIV_C,
    NIVEAU_MAX, DEBIT_MIN, DEBIT_MAX,
    PHASE_ARRET, PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE,
    PHASE_ARRET_URGENCE, PHASE_INCOHERENT, PHASE_COMM_PERDUE
)


# =============================================================
# État par défaut
# Retourné quand la communication est perdue
# =============================================================
def _etat_communication_perdue():
    """
    Retourne un état neutre indiquant la perte de communication.
    Toutes les valeurs sont à zéro / False pour éviter de
    déclencher de fausses alarmes procédé.
    """
    return {
        "communication_ok" : False,
        "systeme"          : False,
        "remplissage"      : False,
        "embouteillage"    : False,
        "p1"               : False,
        "p2"               : False,
        "p3"               : False,
        "forc_mar"         : False,
        "forc_arr"         : False,
        "niveau"           : 0,
        "niveau_pct"       : 0.0,
        "debit_1"          : 0,
        "debit_2"          : 0,
        "debit_3"          : 0,
        "phase"            : PHASE_COMM_PERDUE,
        "alarmes"          : ["COMMUNICATION_PERDUE"],
    }


# =============================================================
# Lecture de l'état complet
# =============================================================
def lire_etat():
    """
    Lit toutes les variables Modbus utiles et retourne
    un dictionnaire d'état structuré.

    Si une variable ne peut pas être lue (None), on considère
    que la communication est perdue et on retourne l'état dégradé.

    Retourne un dictionnaire avec les clés :
        communication_ok, systeme, remplissage, embouteillage,
        p1, p2, p3, forc_mar, forc_arr,
        niveau, niveau_pct, debit_1, debit_2, debit_3,
        phase, alarmes
    """

    # --- Lectures groupées : 3 requêtes au lieu de 12 ---
    # Les variables d'une même plage sont lues au même instant :
    # l'état affiché ne mélange jamais deux cycles de l'automate.
    commandes = mb.lire_bits(FORC_MAR, FORC_ARR - FORC_MAR + 1)          # 201–202
    cycle     = mb.lire_bits(SUP_CYC_R, SUP_CONV3 - SUP_CYC_R + 1)       # 300–305
    registres = mb.lire_registres(DEBIT_1, SUP_NIV_C - DEBIT_1 + 1)      # 11–30

    # --- Vérification de communication ---
    # Une plage illisible suffit : on ne complète jamais avec des valeurs
    # par défaut, qui pourraient par exemple masquer un arrêt d'urgence.
    if commandes is None or cycle is None or registres is None:
        return _etat_communication_perdue()

    def bit(adresse, base, valeurs):
        return valeurs[adresse - base]

    forc_mar = bit(FORC_MAR, FORC_MAR, commandes)
    forc_arr = bit(FORC_ARR, FORC_MAR, commandes)
    cyc_r    = bit(SUP_CYC_R, SUP_CYC_R, cycle)
    cyc_v    = bit(SUP_CYC_V, SUP_CYC_R, cycle)
    cyc_m    = bit(SUP_CYC_M, SUP_CYC_R, cycle)
    conv1    = bit(SUP_CONV1, SUP_CYC_R, cycle)
    conv2    = bit(SUP_CONV2, SUP_CYC_R, cycle)
    conv3    = bit(SUP_CONV3, SUP_CYC_R, cycle)
    debit_1  = registres[DEBIT_1 - DEBIT_1]
    debit_2  = registres[DEBIT_2 - DEBIT_1]
    debit_3  = registres[DEBIT_3 - DEBIT_1]
    niveau   = registres[SUP_NIV_C - DEBIT_1]

    # --- Calcul du niveau en pourcentage ---
    niveau_pct = round((niveau / NIVEAU_MAX) * 100, 1)

    # --- Construction de l'état brut ---
    etat = {
        "communication_ok" : True,
        "systeme"          : bool(cyc_m),
        "remplissage"      : bool(cyc_r),
        "embouteillage"    : bool(cyc_v),
        "p1"               : bool(conv1),
        "p2"               : bool(conv2),
        "p3"               : bool(conv3),
        "forc_mar"         : bool(forc_mar),
        "forc_arr"         : bool(forc_arr),
        "niveau"           : int(niveau),
        "niveau_pct"       : niveau_pct,
        "debit_1"          : int(debit_1),
        "debit_2"          : int(debit_2),
        "debit_3"          : int(debit_3),
        "phase"            : PHASE_ARRET,   # calculé juste après
        "alarmes"          : [],            # calculé par alarmes.py
    }

    # --- Détermination de la phase ---
    etat["phase"] = determiner_phase(etat)

    return etat


# =============================================================
# Détermination de la phase
# =============================================================
def determiner_phase(etat):
    """
    Déduit la phase du procédé à partir des coils d'état.

    Règles de priorité (ordre important) :
        1. Communication perdue  → COMMUNICATION_PERDUE
        2. Arrêt d'urgence actif → ARRET_URGENCE
        3. Deux phases en même temps → ETAT_INCOHERENT
        4. Système en marche + remplissage → REMPLISSAGE/MELANGE
        5. Système en marche + embouteillage → EMBOUTEILLAGE
        6. Système en marche mais aucune phase → ETAT_INCOHERENT
        7. Système arrêté → ARRET

    Paramètre :
        etat : dict — état brut retourné par lire_etat()

    Retourne :
        str — l'une des constantes PHASE_* de constantes.py
    """

    # Règle 1 — communication perdue
    if not etat["communication_ok"]:
        return PHASE_COMM_PERDUE

    # Raccourcis lisibles
    systeme      = etat["systeme"]
    remplissage  = etat["remplissage"]
    embouteillage= etat["embouteillage"]
    forc_arr     = etat["forc_arr"]

    # Règle 2 — arrêt d'urgence
    # forc_arr = 1 signifie que l'opérateur a déclenché l'arrêt
    if forc_arr:
        return PHASE_ARRET_URGENCE

    # Règle 3 — deux phases actives simultanément (incohérence automate)
    if remplissage and embouteillage:
        return PHASE_INCOHERENT

    # Règle 4 — remplissage/mélange
    if systeme and remplissage:
        return PHASE_REMPLISSAGE

    # Règle 5 — embouteillage
    if systeme and embouteillage:
        return PHASE_EMBOUTEILLAGE

    # Règle 6 — système en marche mais aucune phase connue
    if systeme and not remplissage and not embouteillage:
        return PHASE_INCOHERENT

    # Règle 7 — système arrêté normalement
    return PHASE_ARRET


# =============================================================
# Validation des débits (avant écriture Modbus)
# =============================================================
def valider_debit(valeur):
    """
    Vérifie qu'une valeur de débit est acceptable avant
    de l'écrire dans l'automate.

    Règles :
        - doit être un entier (ou convertible en entier)
        - doit être entre 0 et 500 inclus

    Paramètre :
        valeur — la valeur saisie par l'opérateur (str, int, float)

    Retourne :
        (True,  valeur_int)   si valide
        (False, message_str)  si invalide
    """

    # Vérification du type — refuser les chaînes non numériques
    try:
        valeur_int = int(valeur)
    except (ValueError, TypeError):
        return False, f"Valeur '{valeur}' invalide : doit être un entier"

    # Vérification des bornes
    if valeur_int < DEBIT_MIN:
        return False, f"Valeur {valeur_int} refusée : doit être >= {DEBIT_MIN}"

    if valeur_int > DEBIT_MAX:
        return False, f"Valeur {valeur_int} refusée : doit être <= {DEBIT_MAX}"

    return True, valeur_int
