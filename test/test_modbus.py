# =============================================================
# test_modbus.py  —  TEST TEMPORAIRE, à supprimer après validation
#
# Lance d'abord : python automate_jus_visuel.py
# Puis dans un autre terminal : python test_modbus.py
# =============================================================
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import modbus_client as mb
import src.modbus_client as _mb_module
from src.constantes import *


def tester_connexion():
    print("=" * 50)
    print("TEST 1 — Connexion Modbus")
    print("=" * 50)
    ok = mb.connecter()
    if ok:
        print("  ✓ Connexion établie sur 127.0.0.1:9502")
    else:
        print("  ✗ Connexion échouée — le simulateur est-il lancé ?")
        return False
    return True


def tester_lecture_coils():
    print("\n" + "=" * 50)
    print("TEST 2 — Lecture des coils")
    print("=" * 50)

    coils = {
        "FORC_MAR  (201)": FORC_MAR,
        "FORC_ARR  (202)": FORC_ARR,
        "SUP_CYC_R (300)": SUP_CYC_R,
        "SUP_CYC_V (301)": SUP_CYC_V,
        "SUP_CYC_M (302)": SUP_CYC_M,
        "SUP_CONV1 (303)": SUP_CONV1,
        "SUP_CONV2 (304)": SUP_CONV2,
        "SUP_CONV3 (305)": SUP_CONV3,
    }

    for nom, adresse in coils.items():
        valeur = mb.lire_bit(adresse)
        if valeur is None:
            print(f"  ✗ {nom} = ERREUR DE LECTURE")
        else:
            print(f"  ✓ {nom} = {int(valeur)}")


def tester_lecture_registres():
    print("\n" + "=" * 50)
    print("TEST 3 — Lecture des registres")
    print("=" * 50)

    registres = {
        "DEBIT_1   ( 11)": DEBIT_1,
        "DEBIT_2   ( 12)": DEBIT_2,
        "DEBIT_3   ( 13)": DEBIT_3,
        "SUP_NIV_C ( 30)": SUP_NIV_C,
    }

    for nom, adresse in registres.items():
        valeur = mb.lire_registre(adresse)
        if valeur is None:
            print(f"  ✗ {nom} = ERREUR DE LECTURE")
        else:
            print(f"  ✓ {nom} = {valeur}")


def tester_ecriture_debit():
    print("\n" + "=" * 50)
    print("TEST 4 — Écriture d'un registre (DEBIT_1)")
    print("=" * 50)

    ancienne = mb.lire_registre(DEBIT_1)
    print(f"  Valeur actuelle DEBIT_1 = {ancienne}")

    nouvelle = 150
    ok = mb.ecrire_registre(DEBIT_1, nouvelle)
    if ok:
        verif = mb.lire_registre(DEBIT_1)
        if verif == nouvelle:
            print(f"  ✓ Écriture réussie : DEBIT_1 = {verif}")
        else:
            print(f"  ✗ Valeur lue après écriture = {verif} (attendu {nouvelle})")
    else:
        print("  ✗ Écriture échouée")

    mb.ecrire_registre(DEBIT_1, ancienne)
    print(f"  → Valeur restaurée à {ancienne}")


def tester_robustesse_client_none():
    print("\n" + "=" * 50)
    print("TEST 5 — Robustesse (client None simulé)")
    print("=" * 50)

    # Sauvegarder et remplacer le client par None
    client_sauvegarde = _mb_module._client
    _mb_module._client = None

    val_bit = mb.lire_bit(SUP_CYC_R)
    val_reg = mb.lire_registre(DEBIT_1)
    ok_bit  = mb.ecrire_bit(FORC_MAR, False)
    ok_reg  = mb.ecrire_registre(DEBIT_1, 100)

    # Restaurer le client
    _mb_module._client = client_sauvegarde

    if val_bit is None:
        print("  ✓ lire_bit()        client None → None")
    else:
        print(f"  ✗ lire_bit()        attendu None, reçu : {val_bit}")

    if val_reg is None:
        print("  ✓ lire_registre()   client None → None")
    else:
        print(f"  ✗ lire_registre()   attendu None, reçu : {val_reg}")

    if ok_bit is False:
        print("  ✓ ecrire_bit()      client None → False")
    else:
        print(f"  ✗ ecrire_bit()      attendu False, reçu : {ok_bit}")

    if ok_reg is False:
        print("  ✓ ecrire_registre() client None → False")
    else:
        print(f"  ✗ ecrire_registre() attendu False, reçu : {ok_reg}")


def main():
    print("\n[TEST COUCHE MODBUS — Phase 1]\n")

    if not tester_connexion():
        print("\nArrêt des tests : pas de connexion.")
        return

    tester_lecture_coils()
    tester_lecture_registres()
    tester_ecriture_debit()
    tester_robustesse_client_none()

    mb.deconnecter()
    print("\n[Tous les tests terminés]\n")


if __name__ == "__main__":
    main()