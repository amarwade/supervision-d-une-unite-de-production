# Modèle d'état : détermination de phase, validation des débits,
# et lecture de l'état réel publié par l'automate simulé.
import pytest

from src.constantes import (
    FORC_ARR, FORC_MAR, NIVEAU_MAX,
    PHASE_ARRET, PHASE_ARRET_URGENCE, PHASE_COMM_PERDUE,
    PHASE_EMBOUTEILLAGE, PHASE_INCOHERENT, PHASE_REMPLISSAGE,
)
from src import modbus_client as mb
from src.etat_procede import determiner_phase, lire_etat, valider_debit


def etat(**valeurs):
    base = {"communication_ok": True, "systeme": False, "remplissage": False,
            "embouteillage": False, "forc_arr": False}
    base.update(valeurs)
    return base


@pytest.mark.parametrize("valeurs, phase", [
    ({"communication_ok": False}, PHASE_COMM_PERDUE),
    ({"forc_arr": True, "systeme": True, "remplissage": True}, PHASE_ARRET_URGENCE),
    ({"remplissage": True, "embouteillage": True}, PHASE_INCOHERENT),
    ({"systeme": True, "remplissage": True}, PHASE_REMPLISSAGE),
    ({"systeme": True, "embouteillage": True}, PHASE_EMBOUTEILLAGE),
    ({"systeme": True}, PHASE_INCOHERENT),
    ({}, PHASE_ARRET),
])
def test_determiner_phase(valeurs, phase):
    assert determiner_phase(etat(**valeurs)) == phase


@pytest.mark.parametrize("saisie, attendu", [
    ("0", 0), ("150", 150), ("500", 500), (150, 150), (3.7, 3),
])
def test_debit_accepte(saisie, attendu):
    assert valider_debit(saisie) == (True, attendu)


@pytest.mark.parametrize("saisie", ["-1", "501", "700", "abc", "", None, "12.5"])
def test_debit_refuse(saisie):
    ok, message = valider_debit(saisie)
    assert ok is False
    assert isinstance(message, str) and message


def test_etat_sans_serveur(sans_serveur):
    e = lire_etat()
    assert e["communication_ok"] is False
    assert e["phase"] == PHASE_COMM_PERDUE


def test_etat_initial_de_l_automate(automate):
    e = lire_etat()
    assert e["communication_ok"] is True
    assert e["phase"] == PHASE_ARRET
    assert (e["debit_1"], e["debit_2"], e["debit_3"]) == (100, 100, 200)
    assert e["niveau"] == 0 and e["niveau_pct"] == 0.0


def test_cycle_complet_avec_l_automate(automate):
    # Démarrage depuis la supervision : remplissage, P1 et P2 en marche
    mb.ecrire_bit(FORC_MAR, True)
    automate.update(0.1)
    e = lire_etat()
    assert e["phase"] == PHASE_REMPLISSAGE
    assert (e["p1"], e["p2"], e["p3"]) == (True, True, False)
    assert e["niveau"] > 0

    # La cuve se remplit puis l'automate passe à l'embouteillage
    while lire_etat()["phase"] == PHASE_REMPLISSAGE:
        automate.update(5)
    e = lire_etat()
    assert e["phase"] == PHASE_EMBOUTEILLAGE
    assert e["niveau"] == NIVEAU_MAX
    assert (e["p1"], e["p2"], e["p3"]) == (False, False, True)

    # Arrêt d'urgence puis reset
    mb.ecrire_bit(FORC_ARR, True)
    automate.update(0.1)
    e = lire_etat()
    assert e["phase"] == PHASE_ARRET_URGENCE
    assert (e["p1"], e["p2"], e["p3"]) == (False, False, False)

    mb.ecrire_bit(FORC_ARR, False)
    automate.update(0.1)
    assert lire_etat()["phase"] == PHASE_ARRET
