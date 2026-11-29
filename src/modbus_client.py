# =============================================================
# modbus_client.py
# Couche de communication Modbus TCP
#
# Rôle : isoler complètement pyModbusTCP du reste du programme.
# Aucun autre module ne doit appeler read_coils() ou
# read_holding_registers() directement.
#
# Toutes les fonctions retournent None en cas d'erreur.
# L'appelant doit toujours vérifier si le retour est None.
# =============================================================

try:
    from pyModbusTCP.client import ModbusClient  # type: ignore
    _have_pymodbus = True
except Exception:
    ModbusClient = None
    _have_pymodbus = False

from src.constantes import (
    MODBUS_HOST, MODBUS_PORT, MODBUS_UNIT_ID, MODBUS_TIMEOUT
)


# -------------------------------------------------------------
# Client Modbus — instance unique (singleton de module)
# -------------------------------------------------------------
_client = None
if _have_pymodbus and ModbusClient is not None:
    _client = ModbusClient(
        host=MODBUS_HOST,
        port=MODBUS_PORT,
        unit_id=MODBUS_UNIT_ID,
        auto_open=True,
        auto_close=False,
        timeout=MODBUS_TIMEOUT
    )

# Indicateur interne de l'état de communication
_communication_ok = False


# =============================================================
# Connexion
# =============================================================

def connecter():
    global _communication_ok, _client
    if ModbusClient is None:
        print("[MODBUS] pyModbusTCP package is not installed.")
        _communication_ok = False
        return False
    if _client is None:
        try:
            _client = ModbusClient(
                host=MODBUS_HOST,
                port=MODBUS_PORT,
                unit_id=MODBUS_UNIT_ID,
                auto_open=True,
                auto_close=False,
                timeout=MODBUS_TIMEOUT
            )
        except Exception as e:
            print(f"[MODBUS] Erreur création client : {e}")
            _communication_ok = False
            return False
    try:
        resultat = _client.open()
        _communication_ok = resultat
        return resultat
    except Exception as e:
        print(f"[MODBUS] Erreur de connexion : {e}")
        _communication_ok = False
        return False


def deconnecter():
    global _communication_ok
    try:
        _client.close()
    except Exception:
        pass
    _communication_ok = False


def est_connecte():
    return _communication_ok


# =============================================================
# Lecture
# =============================================================

def lire_bit(adresse):
    global _communication_ok, _client
    if _client is None:
        _communication_ok = False
        return None
    try:
        resultat = _client.read_coils(adresse, 1)
        if not resultat:
            _communication_ok = False
            return None
        _communication_ok = True
        return bool(resultat[0])
    except Exception as e:
        print(f"[MODBUS] Erreur lecture bit adresse {adresse} : {e}")
        _communication_ok = False
        return None


def lire_registre(adresse):
    global _communication_ok, _client
    if _client is None:
        _communication_ok = False
        return None
    try:
        resultat = _client.read_holding_registers(adresse, 1)
        if not resultat:
            _communication_ok = False
            return None
        _communication_ok = True
        return int(resultat[0])
    except Exception as e:
        print(f"[MODBUS] Erreur lecture registre adresse {adresse} : {e}")
        _communication_ok = False
        return None


# =============================================================
# Écriture
# =============================================================

def ecrire_bit(adresse, valeur):
    global _communication_ok, _client
    if _client is None:
        _communication_ok = False
        return False
    try:
        resultat = _client.write_single_coil(adresse, bool(valeur))
        if not resultat:
            _communication_ok = False
            return False
        _communication_ok = True
        return True
    except Exception as e:
        print(f"[MODBUS] Erreur écriture bit adresse {adresse} : {e}")
        _communication_ok = False
        return False


def ecrire_registre(adresse, valeur):
    global _communication_ok, _client
    if _client is None:
        _communication_ok = False
        return False
    try:
        valeur = int(max(0, min(65535, valeur)))
        resultat = _client.write_single_register(adresse, valeur)
        if not resultat:
            _communication_ok = False
            return False
        _communication_ok = True
        return True
    except Exception as e:
        print(f"[MODBUS] Erreur écriture registre adresse {adresse} : {e}")
        _communication_ok = False
        return False


# =============================================================
# Reconnexion automatique
# =============================================================

def tenter_reconnexion():
    print("[MODBUS] Tentative de reconnexion...")
    deconnecter()
    return connecter()