# =============================================================
# test_etat.py  —  TEST Phase 2
#
# Lance d'abord : python automate_jus_visuel.py
# Puis : python test_etat.py
# =============================================================
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import modbus_client as mb
from src.etat_procede import lire_etat, determiner_phase, valider_debit
from src.constantes import *


# =============================================================
# TEST 1 — Lecture complète de l'état
# =============================================================
def tester_lecture_etat():
    print("=" * 55)
    print("TEST 1 — Lecture complète de l'état du procédé")
    print("=" * 55)

    etat = lire_etat()

    print(f"  communication_ok : {etat['communication_ok']}")
    print(f"  phase            : {etat['phase']}")
    print(f"  systeme          : {etat['systeme']}")
    print(f"  remplissage      : {etat['remplissage']}")
    print(f"  embouteillage    : {etat['embouteillage']}")
    print(f"  p1               : {etat['p1']}")
    print(f"  p2               : {etat['p2']}")
    print(f"  p3               : {etat['p3']}")
    print(f"  niveau           : {etat['niveau']} / {NIVEAU_MAX}")
    print(f"  niveau_pct       : {etat['niveau_pct']} %")
    print(f"  debit_1          : {etat['debit_1']}")
    print(f"  debit_2          : {etat['debit_2']}")
    print(f"  debit_3          : {etat['debit_3']}")
    print(f"  forc_arr         : {etat['forc_arr']}")
    print(f"  alarmes          : {etat['alarmes']}")

    if etat["communication_ok"]:
        print("\n  ✓ Communication OK — état lu avec succès")
    else:
        print("\n  ✗ Communication perdue")


# =============================================================
# TEST 2 — Détermination de phase (cas simulés)
# =============================================================
def tester_determination_phase():
    print("\n" + "=" * 55)
    print("TEST 2 — Détermination de phase (cas simulés)")
    print("=" * 55)

    cas = [
        # (description, etat_partiel, phase_attendue)
        (
            "Système arrêté normalement",
            {"communication_ok": True, "systeme": False,
             "remplissage": False, "embouteillage": False, "forc_arr": False},
            PHASE_ARRET
        ),
        (
            "Arrêt d'urgence actif",
            {"communication_ok": True, "systeme": False,
             "remplissage": False, "embouteillage": False, "forc_arr": True},
            PHASE_ARRET_URGENCE
        ),
        (
            "Phase remplissage/mélange",
            {"communication_ok": True, "systeme": True,
             "remplissage": True, "embouteillage": False, "forc_arr": False},
            PHASE_REMPLISSAGE
        ),
        (
            "Phase embouteillage",
            {"communication_ok": True, "systeme": True,
             "remplissage": False, "embouteillage": True, "forc_arr": False},
            PHASE_EMBOUTEILLAGE
        ),
        (
            "Deux phases actives (incohérence)",
            {"communication_ok": True, "systeme": True,
             "remplissage": True, "embouteillage": True, "forc_arr": False},
            PHASE_INCOHERENT
        ),
        (
            "Système en marche sans phase connue",
            {"communication_ok": True, "systeme": True,
             "remplissage": False, "embouteillage": False, "forc_arr": False},
            PHASE_INCOHERENT
        ),
        (
            "Communication perdue",
            {"communication_ok": False, "systeme": False,
             "remplissage": False, "embouteillage": False, "forc_arr": False},
            PHASE_COMM_PERDUE
        ),
    ]

    tous_ok = True
    for description, etat_partiel, attendu in cas:
        obtenu = determiner_phase(etat_partiel)
        ok = obtenu == attendu
        symbole = "✓" if ok else "✗"
        print(f"  {symbole} {description}")
        if not ok:
            print(f"      attendu  : {attendu}")
            print(f"      obtenu   : {obtenu}")
            tous_ok = False

    if tous_ok:
        print("\n  ✓ Tous les cas de phase sont corrects")


# =============================================================
# TEST 3 — Validation des débits
# =============================================================
def tester_validation_debit():
    print("\n" + "=" * 55)
    print("TEST 3 — Validation des débits")
    print("=" * 55)

    cas = [
        # (valeur saisie, valide attendu)
        (100,   True),
        (0,     True),
        (500,   True),
        (-10,   False),
        (700,   False),
        ("abc", False),
        ("150", True),    # chaîne numérique → doit être acceptée
        (3.7,   True),    # float → converti en int
        (None,  False),
    ]

    tous_ok = True
    for valeur, valide_attendu in cas:
        ok, resultat = valider_debit(valeur)
        symbole = "✓" if ok == valide_attendu else "✗"
        statut  = "acceptée" if ok else "refusée "
        print(f"  {symbole} valider_debit({str(valeur):<6}) → {statut}  |  {resultat}")
        if ok != valide_attendu:
            tous_ok = False

    if tous_ok:
        print("\n  ✓ Tous les cas de validation sont corrects")


# =============================================================
# TEST 4 — Cohérence état réel vs simulateur
# =============================================================
def tester_coherence_simulateur():
    print("\n" + "=" * 55)
    print("TEST 4 — Cohérence avec le simulateur")
    print("=" * 55)

    etat = lire_etat()

    if not etat["communication_ok"]:
        print("  ✗ Communication perdue — test ignoré")
        return

    # Vérifier que le niveau est dans les bornes
    if 0 <= etat["niveau"] <= NIVEAU_MAX:
        print(f"  ✓ Niveau dans les bornes : {etat['niveau']} / {NIVEAU_MAX}")
    else:
        print(f"  ✗ Niveau hors bornes : {etat['niveau']}")

    # Vérifier que les débits sont dans les bornes
    for nom, val in [("debit_1", etat["debit_1"]),
                     ("debit_2", etat["debit_2"]),
                     ("debit_3", etat["debit_3"])]:
        if DEBIT_MIN <= val <= DEBIT_MAX:
            print(f"  ✓ {nom} dans les bornes : {val}")
        else:
            print(f"  ✗ {nom} hors bornes : {val}")

    # Vérifier la cohérence pompes / phase
    phase = etat["phase"]
    if phase == PHASE_REMPLISSAGE:
        if etat["p1"] and etat["p2"] and not etat["p3"]:
            print(f"  ✓ Pompes cohérentes avec REMPLISSAGE (P1+P2 ON, P3 OFF)")
        else:
            print(f"  ⚠ Pompes incohérentes avec REMPLISSAGE")
    elif phase == PHASE_EMBOUTEILLAGE:
        if not etat["p1"] and not etat["p2"] and etat["p3"]:
            print(f"  ✓ Pompes cohérentes avec EMBOUTEILLAGE (P1+P2 OFF, P3 ON)")
        else:
            print(f"  ⚠ Pompes incohérentes avec EMBOUTEILLAGE")
    else:
        print(f"  ℹ Phase actuelle : {phase} — vérification pompes non applicable")


# =============================================================
# Main
# =============================================================
def main():
    print("\n[TEST MODÈLE D'ÉTAT — Phase 2]\n")

    mb.connecter()

    tester_lecture_etat()
    tester_determination_phase()
    tester_validation_debit()
    tester_coherence_simulateur()

    mb.deconnecter()
    print("\n[Tous les tests terminés]\n")


if __name__ == "__main__":
    main()
