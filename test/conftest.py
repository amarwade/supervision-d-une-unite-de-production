# Fixtures partagées : un vrai serveur Modbus TCP démarré pour chaque test
# qui en a besoin, sur un port libre. Aucun automate à lancer à la main.
import os
import socket

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # l'automate importe pygame

from pyModbusTCP.server import ModbusServer

from src import modbus_client as mb
from src import alarmes


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def serveur():
    """Serveur Modbus TCP local ; la couche client est configurée pour l'utiliser."""
    port = port_libre()
    srv = ModbusServer(host="127.0.0.1", port=port, no_block=True)
    srv.start()
    mb.configurer("127.0.0.1", port)
    yield srv
    mb.deconnecter()
    srv.stop()
    mb.configurer()


@pytest.fixture
def automate(serveur):
    """L'automate simulé du sujet, piloté pas à pas par le test (sans fenêtre)."""
    from automate_jus_visuel import AutomateJus
    return AutomateJus(serveur)


@pytest.fixture
def sans_serveur():
    """Client configuré vers un port où rien n'écoute."""
    mb.configurer("127.0.0.1", port_libre())
    yield
    mb.deconnecter()
    mb.configurer()


@pytest.fixture(autouse=True)
def memoire_alarmes_vierge():
    alarmes.reinitialiser_alarmes()
    yield
    alarmes.reinitialiser_alarmes()
