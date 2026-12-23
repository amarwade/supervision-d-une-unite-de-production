# Couche Modbus TCP, contre un vrai serveur local (fixture `serveur`).
import threading
import time

from src import modbus_client as mb
from src.constantes import DEBIT_1, FORC_MAR, SUP_CYC_R, SUP_NIV_C
from src.etat_procede import lire_etat


def test_ecriture_puis_lecture_d_un_bit(serveur):
    assert mb.ecrire_bit(FORC_MAR, True) is True
    assert mb.lire_bit(FORC_MAR) is True
    assert serveur.data_bank.get_coils(FORC_MAR, 1) == [True]
    assert mb.est_connecte()


def test_ecriture_puis_lecture_d_un_registre(serveur):
    assert mb.ecrire_registre(DEBIT_1, 150) is True
    assert mb.lire_registre(DEBIT_1) == 150


def test_ecriture_registre_bornee_a_16_bits(serveur):
    mb.ecrire_registre(DEBIT_1, 70000)
    assert mb.lire_registre(DEBIT_1) == 65535
    mb.ecrire_registre(DEBIT_1, -5)
    assert mb.lire_registre(DEBIT_1) == 0


def test_lecture_groupee(serveur):
    serveur.data_bank.set_coils(SUP_CYC_R, [True, False, True, False, True, True])
    serveur.data_bank.set_holding_registers(SUP_NIV_C, [4321])
    assert mb.lire_bits(SUP_CYC_R, 6) == [True, False, True, False, True, True]
    assert mb.lire_registres(SUP_NIV_C, 1) == [4321]


def test_serveur_injoignable(sans_serveur):
    assert mb.lire_bit(FORC_MAR) is None
    assert mb.lire_registres(DEBIT_1, 3) is None
    assert mb.ecrire_bit(FORC_MAR, True) is False
    assert not mb.est_connecte()


def test_reconnexion_apres_redemarrage_du_serveur(serveur):
    assert mb.lire_bit(FORC_MAR) is not None
    serveur.stop()
    assert mb.lire_bit(FORC_MAR) is None
    serveur.start()
    assert mb.tenter_reconnexion() is True
    assert mb.lire_bit(FORC_MAR) is not None


def test_lectures_et_commandes_simultanees_sans_fausse_perte(serveur):
    """
    Régression : la supervision lit l'automate dans un thread pendant que
    l'interface envoie des commandes. Sans verrou, les trames se mélangeaient :
    fausses « communication perdue » et commandes perdues.
    """
    lectures, pertes, stop = [0], [0], threading.Event()

    def lecteur():
        while not stop.is_set():
            lectures[0] += 1
            if not lire_etat()["communication_ok"]:
                pertes[0] += 1

    t = threading.Thread(target=lecteur)
    t.start()
    echecs, ecritures, fin = 0, 0, time.time() + 1.5
    while time.time() < fin:
        ecritures += 1
        if not mb.ecrire_registre(DEBIT_1, ecritures % 500):
            echecs += 1
    stop.set()
    t.join()

    assert lectures[0] > 10 and ecritures > 10
    assert pertes[0] == 0
    assert echecs == 0
