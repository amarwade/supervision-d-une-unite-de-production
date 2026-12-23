# =============================================================
# constantes.py
# Toutes les adresses Modbus, limites et paramètres partagés
# NE PAS modifier les adresses — elles correspondent exactement
# à celles déclarées dans automate_jus_visuel.py
# =============================================================

# -------------------------------------------------------------
# Connexion Modbus TCP
# -------------------------------------------------------------
MODBUS_HOST = "127.0.0.1"
MODBUS_PORT = 9502
MODBUS_UNIT_ID = 1
MODBUS_TIMEOUT = 1.5       # secondes avant échec de lecture

# -------------------------------------------------------------
# Adresses Modbus — Coils (binaires, lecture/écriture)
# -------------------------------------------------------------

# Commandes opérateur (écriture depuis la supervision)
FORC_MAR = 201             # Démarrer le cycle automatique
FORC_ARR = 202             # Arrêt d'urgence / Reset arrêt

# États du cycle (lecture seule, publiés par l'automate)
SUP_CYC_R = 300            # Phase remplissage/mélange active
SUP_CYC_V = 301            # Phase embouteillage active
SUP_CYC_M = 302            # Système en marche

# États des pompes (lecture seule)
SUP_CONV1 = 303            # Pompe P1 (jus orange) active
SUP_CONV2 = 304            # Pompe P2 (jus pomme) active
SUP_CONV3 = 305            # Pompe P3 (sortie embouteillage) active

# -------------------------------------------------------------
# Adresses Modbus — Registres (entiers 16 bits)
# -------------------------------------------------------------
DEBIT_1  = 11              # Débit jus orange  (lecture/écriture, 0–500)
DEBIT_2  = 12              # Débit jus pomme   (lecture/écriture, 0–500)
DEBIT_3  = 13              # Débit sortie      (lecture/écriture, 0–500)
SUP_NIV_C = 30             # Niveau cuve       (lecture seule,    0–10000)

# -------------------------------------------------------------
# Limites du procédé
# -------------------------------------------------------------
NIVEAU_MIN  = 0
NIVEAU_MAX  = 10000
DEBIT_MIN   = 0
DEBIT_MAX   = 500

# -------------------------------------------------------------
# Phases du procédé (valeurs textuelles renvoyées par determiner_phase)
# -------------------------------------------------------------
PHASE_ARRET            = "ARRET"
PHASE_REMPLISSAGE      = "REMPLISSAGE/MELANGE"
PHASE_EMBOUTEILLAGE    = "EMBOUTEILLAGE"
PHASE_ARRET_URGENCE    = "ARRET_URGENCE"
PHASE_INCOHERENT       = "ETAT_INCOHERENT"
PHASE_COMM_PERDUE      = "COMMUNICATION_PERDUE"

# -------------------------------------------------------------
# Historique CSV
# -------------------------------------------------------------
HISTORIQUE_DOSSIER      = "historique"   # un fichier horodaté par lancement
HISTORIQUE_INTERVALLE   = 1.0    # secondes entre deux lignes

# -------------------------------------------------------------
# Alarme temporelle — niveau bloqué
# -------------------------------------------------------------
NIVEAU_VARIATION_MIN    = 50     # variation minimale attendue (sur 10000)
NIVEAU_BLOCAGE_DELAI    = 5.0    # secondes avant déclenchement de l'alarme
