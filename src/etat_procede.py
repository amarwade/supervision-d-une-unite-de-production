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
    NIVEAU_MAX,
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

    # --- Lecture des coils ---
    forc_mar    = mb.lire_bit(FORC_MAR)
    forc_arr    = mb.lire_bit(FORC_ARR)
    cyc_r       = mb.lire_bit(SUP_CYC_R)
    cyc_v       = mb.lire_bit(SUP_CYC_V)
    cyc_m       = mb.lire_bit(SUP_CYC_M)
    conv1       = mb.lire_bit(SUP_CONV1)
    conv2       = mb.lire_bit(SUP_CONV2)
    conv3       = mb.lire_bit(SUP_CONV3)

    # --- Lecture des registres ---
    niveau      = mb.lire_registre(SUP_NIV_C)
    debit_1     = mb.lire_registre(DEBIT_1)
    debit_2     = mb.lire_registre(DEBIT_2)
    debit_3     = mb.lire_registre(DEBIT_3)

    # --- Vérification de communication ---
    # Si l'une des lectures critiques échoue → communication perdue
    lectures_critiques = [cyc_m, cyc_r, cyc_v, niveau]
    if any(v is None for v in lectures_critiques):
        return _etat_communication_perdue()

    # --- Valeurs par défaut pour les lectures non critiques ---
    # (débits et conv peuvent échouer sans bloquer l'affichage)
    forc_mar = forc_mar if forc_mar is not None else False
    forc_arr = forc_arr if forc_arr is not None else False
    conv1    = conv1    if conv1    is not None else False
    conv2    = conv2    if conv2    is not None else False
    conv3    = conv3    if conv3    is not None else False
    debit_1  = debit_1  if debit_1  is not None else 0
    debit_2  = debit_2  if debit_2  is not None else 0
    debit_3  = debit_3  if debit_3  is not None else 0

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
    if valeur_int < 0:
        return False, f"Valeur {valeur_int} refusée : doit être >= 0"

    if valeur_int > 500:
        return False, f"Valeur {valeur_int} refusée : doit être <= 500"

    return True, valeur_int
