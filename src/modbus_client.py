# =============================================================
# modbus_client.py
# Couche de communication Modbus TCP
#
# Rôle : isoler complètement pyModbusTCP du reste du programme.
# Aucun autre module ne doit appeler read_coils() ou
# read_holding_registers() directement.
#
# Les lectures retournent None en cas d'erreur, les écritures False.
# L'appelant doit toujours vérifier le retour.
#
# Accès concurrent : la supervision lit l'automate dans un thread
# pendant que l'interface envoie les commandes. pyModbusTCP ne
# protège pas son socket : deux requêtes simultanées mélangent
# leurs trames et échouent toutes les deux. Chaque échange passe
# donc par un verrou unique (_verrou).
# =============================================================

import threading

try:
    from pyModbusTCP.client import ModbusClient  # type: ignore
except ImportError:
    ModbusClient = None

from src.constantes import (
    MODBUS_HOST, MODBUS_PORT, MODBUS_UNIT_ID, MODBUS_TIMEOUT
)


# -------------------------------------------------------------
# Client Modbus — instance unique (singleton de module)
# -------------------------------------------------------------
_hote = MODBUS_HOST
_port = MODBUS_PORT
_client = None
_communication_ok = False
_verrou = threading.RLock()


def _nouveau_client():
    if ModbusClient is None:
        return None
    return ModbusClient(
        host=_hote,
        port=_port,
        unit_id=MODBUS_UNIT_ID,
        auto_open=True,
        auto_close=False,
        timeout=MODBUS_TIMEOUT
    )


def configurer(hote=None, port=None):
    """
    Change l'adresse du serveur Modbus (par défaut celle de constantes.py).
    Ferme la connexion courante : la suivante utilisera la nouvelle adresse.
    """
    global _hote, _port, _client, _communication_ok
    with _verrou:
        if _client is not None:
            _client.close()
        _hote = hote or MODBUS_HOST
        _port = port or MODBUS_PORT
        _client = None
        _communication_ok = False


def adresse_serveur():
    """Retourne « hôte:port » du serveur utilisé."""
    return f"{_hote}:{_port}"


# =============================================================
# Connexion
# =============================================================

def connecter():
    global _communication_ok, _client
    with _verrou:
        if ModbusClient is None:
            print("[MODBUS] Le paquet pyModbusTCP n'est pas installé.")
            _communication_ok = False
            return False
        if _client is None:
            _client = _nouveau_client()
        try:
            _communication_ok = bool(_client.open())
        except Exception as e:
            print(f"[MODBUS] Erreur de connexion : {e}")
            _communication_ok = False
        return _communication_ok


def deconnecter():
    global _communication_ok
    with _verrou:
        if _client is not None:
            try:
                _client.close()
            except Exception:
                pass
        _communication_ok = False


def est_connecte():
    return _communication_ok


def tenter_reconnexion():
    print("[MODBUS] Tentative de reconnexion...")
    with _verrou:
        deconnecter()
        return connecter()


# =============================================================
# Échange protégé
# =============================================================

def _echanger(operation, description):
    """
    Exécute operation(client) sous le verrou et met à jour l'état
    de communication. Retourne le résultat, ou None en cas d'échec.
    """
    global _communication_ok, _client
    with _verrou:
        if _client is None:
            _client = _nouveau_client()   # auto_open : la connexion s'ouvre à la première requête
        if _client is None:
            _communication_ok = False
            return None
        try:
            resultat = operation(_client)
        except Exception as e:
            print(f"[MODBUS] Erreur {description} : {e}")
            resultat = None
        _communication_ok = resultat is not None and resultat is not False
        return resultat if _communication_ok else None


# =============================================================
# Lecture
# =============================================================

def lire_bits(adresse, nombre):
    """Lit `nombre` coils consécutifs en une seule requête. Liste de bool ou None."""
    resultat = _echanger(lambda c: c.read_coils(adresse, nombre), f"lecture bits {adresse}+{nombre}")
    if resultat is None or len(resultat) != nombre:
        return None
    return [bool(v) for v in resultat]


def lire_registres(adresse, nombre):
    """Lit `nombre` registres consécutifs en une seule requête. Liste d'int ou None."""
    resultat = _echanger(lambda c: c.read_holding_registers(adresse, nombre), f"lecture registres {adresse}+{nombre}")
    if resultat is None or len(resultat) != nombre:
        return None
    return [int(v) for v in resultat]


def lire_bit(adresse):
    valeurs = lire_bits(adresse, 1)
    return None if valeurs is None else valeurs[0]


def lire_registre(adresse):
    valeurs = lire_registres(adresse, 1)
    return None if valeurs is None else valeurs[0]


# =============================================================
# Écriture
# =============================================================

def ecrire_bit(adresse, valeur):
    return _echanger(lambda c: c.write_single_coil(adresse, bool(valeur)), f"écriture bit {adresse}") is not None


def ecrire_registre(adresse, valeur):
    valeur = int(max(0, min(65535, valeur)))
    return _echanger(lambda c: c.write_single_register(adresse, valeur), f"écriture registre {adresse}") is not None
