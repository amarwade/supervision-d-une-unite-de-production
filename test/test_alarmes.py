# =============================================================
# test_alarmes.py  —  TEST Phase 5
#
# Lance d'abord : python automate_jus_visuel.py
# Puis          : python test_alarmes.py
# =============================================================
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
from src import modbus_client as mb
from src.alarmes import (
    verifier_alarmes, reinitialiser_alarmes,
    ALM_COMM_PERDUE, ALM_ARRET_URGENCE, ALM_DEUX_PHASES,
    ALM_NIVEAU_HORS_PLAGE, ALM_DEBIT_HORS_PLAGE,
    ALM_POMPE_INCOHERENTE, ALM_NIVEAU_BLOQUE
)
from src.constantes import PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE, PHASE_ARRET


def titre(texte):
    print("\n" + "=" * 55)
    print(f"  {texte}")
    print("=" * 55)


def verifier(description, alarmes, alarme_attendue, doit_etre_presente=True):
    """Vérifie qu'une alarme est (ou n'est pas) dans la liste."""
    presente = alarme_attendue in alarmes
    ok = presente == doit_etre_presente
    symbole = "✓" if ok else "✗"
    etat_str = "présente " if presente else "absente  "
    print(f"  {symbole} {description:<45} → {etat_str} | alarmes={alarmes}")
    return ok


# =============================================================
# TEST 1 — Communication perdue
# =============================================================
def test_communication_perdue():
    titre("TEST 1 — Alarme communication perdue")
    etat = {
        "communication_ok": False, "forc_arr": False,
        "remplissage": False, "embouteillage": False,
        "p1": False, "p2": False, "p3": False,
        "niveau": 0, "niveau_pct": 0.0,
        "debit_1": 0, "debit_2": 0, "debit_3": 0,
        "phase": "COMMUNICATION_PERDUE", "alarmes": []
    }
    alarmes = verifier_alarmes(etat)
    verifier("Communication perdue → ALM_COMM_PERDUE", alarmes, ALM_COMM_PERDUE)


# =============================================================
# TEST 2 — Arrêt d'urgence
# =============================================================
def test_arret_urgence():
    titre("TEST 2 — Alarme arrêt d'urgence")

    etat_avec = {
        "communication_ok": True, "forc_arr": True,
        "remplissage": False, "embouteillage": False,
        "p1": False, "p2": False, "p3": False,
        "niveau": 5000, "niveau_pct": 50.0,
        "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "phase": "ARRET_URGENCE", "alarmes": []
    }
    etat_sans = dict(etat_avec)
    etat_sans["forc_arr"] = False
    etat_sans["phase"] = PHASE_ARRET

    alarmes = verifier_alarmes(etat_avec)
    verifier("forc_arr=True  → ALM_ARRET_URGENCE présente", alarmes, ALM_ARRET_URGENCE, True)

    alarmes = verifier_alarmes(etat_sans)
    verifier("forc_arr=False → ALM_ARRET_URGENCE absente ", alarmes, ALM_ARRET_URGENCE, False)


# =============================================================
# TEST 3 — Deux phases simultanées
# =============================================================
def test_deux_phases():
    titre("TEST 3 — Alarme deux phases simultanées")

    etat = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": True, "embouteillage": True,   # ← incohérent
        "p1": True, "p2": True, "p3": True,
        "niveau": 5000, "niveau_pct": 50.0,
        "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "phase": "ETAT_INCOHERENT", "alarmes": []
    }
    alarmes = verifier_alarmes(etat)
    verifier("R=1 et V=1 → ALM_DEUX_PHASES présente", alarmes, ALM_DEUX_PHASES)


# =============================================================
# TEST 4 — Niveau hors plage
# =============================================================
def test_niveau_hors_plage():
    titre("TEST 4 — Alarme niveau hors plage")

    base = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": False, "embouteillage": False,
        "p1": False, "p2": False, "p3": False,
        "niveau_pct": 0.0,
        "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "phase": PHASE_ARRET, "alarmes": []
    }

    for niveau, attendu in [(5000, False), (-1, True), (10001, True), (0, False), (10000, False)]:
        etat = dict(base)
        etat["niveau"] = niveau
        alarmes = verifier_alarmes(etat)
        verifier(
            f"niveau={niveau:<6} → ALM_NIVEAU_HORS_PLAGE {'présente' if attendu else 'absente '}",
            alarmes, ALM_NIVEAU_HORS_PLAGE, attendu
        )


# =============================================================
# TEST 5 — Débit hors plage
# =============================================================
def test_debit_hors_plage():
    titre("TEST 5 — Alarme débit hors plage")

    base = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": False, "embouteillage": False,
        "p1": False, "p2": False, "p3": False,
        "niveau": 5000, "niveau_pct": 50.0,
        "phase": PHASE_ARRET, "alarmes": []
    }

    for d1, d2, d3, attendu in [
        (100, 100, 200, False),   # tout normal
        (600, 100, 200, True),    # D1 hors plage
        (100, 100, 501, True),    # D3 hors plage
        (0,   0,   0,   False),   # minimum valide
        (500, 500, 500, False),   # maximum valide
    ]:
        etat = dict(base)
        etat["debit_1"] = d1
        etat["debit_2"] = d2
        etat["debit_3"] = d3
        alarmes = verifier_alarmes(etat)
        verifier(
            f"D1={d1} D2={d2} D3={d3} → {'présente' if attendu else 'absente '}",
            alarmes, ALM_DEBIT_HORS_PLAGE, attendu
        )


# =============================================================
# TEST 6 — Pompe incohérente
# =============================================================
def test_pompe_incoherente():
    titre("TEST 6 — Alarme pompe incohérente")

    base = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": False, "embouteillage": False,
        "niveau": 5000, "niveau_pct": 50.0,
        "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "alarmes": []
    }

    cas = [
        # (phase, p1, p2, p3, alarme_attendue, description)
        (PHASE_REMPLISSAGE,    True,  True,  False, False, "REMPLISSAGE P1+P2 ON, P3 OFF → cohérent"),
        (PHASE_REMPLISSAGE,    False, True,  False, True,  "REMPLISSAGE P1 OFF → incohérent"),
        (PHASE_REMPLISSAGE,    True,  True,  True,  True,  "REMPLISSAGE P3 ON  → incohérent"),
        (PHASE_EMBOUTEILLAGE,  False, False, True,  False, "EMBOUTEILLAGE P3 ON, P1+P2 OFF → cohérent"),
        (PHASE_EMBOUTEILLAGE,  True,  False, True,  True,  "EMBOUTEILLAGE P1 ON → incohérent"),
        (PHASE_EMBOUTEILLAGE,  False, False, False, True,  "EMBOUTEILLAGE P3 OFF → incohérent"),
    ]

    for phase, p1, p2, p3, attendu, desc in cas:
        etat = dict(base)
        etat["phase"] = phase
        etat["p1"] = p1
        etat["p2"] = p2
        etat["p3"] = p3
        alarmes = verifier_alarmes(etat)
        verifier(desc, alarmes, ALM_POMPE_INCOHERENTE, attendu)


# =============================================================
# TEST 7 — Niveau bloqué (alarme temporelle)
# =============================================================
def test_niveau_bloque():
    titre("TEST 7 — Alarme temporelle niveau bloqué")

    reinitialiser_alarmes()

    etat_base = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": True, "embouteillage": False,
        "p1": True, "p2": True, "p3": False,
        "niveau_pct": 50.0,
        "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "phase": PHASE_REMPLISSAGE, "alarmes": []
    }

    # Simuler un niveau bloqué à 5000 pendant 6 secondes
    print("  Simulation : niveau bloqué à 5000 pendant 6 secondes...")
    for i in range(7):
        etat = dict(etat_base)
        etat["niveau"] = 5000       # niveau qui ne bouge pas
        alarmes = verifier_alarmes(etat)
        presente = ALM_NIVEAU_BLOQUE in alarmes
        print(f"    t+{i}s → niveau=5000 | ALM_NIVEAU_BLOQUE={'OUI' if presente else 'non'}")
        time.sleep(1.0)

    # Vérifier que l'alarme s'est déclenchée après le délai
    if ALM_NIVEAU_BLOQUE in alarmes:
        print("  ✓ Alarme niveau bloqué déclenchée après 5 secondes")
    else:
        print("  ✗ Alarme niveau bloqué NON déclenchée")

    # Simuler une variation → alarme doit disparaître
    reinitialiser_alarmes()
    print("\n  Simulation : niveau qui varie normalement...")
    for i, niveau in enumerate([5000, 5100, 5200, 5350, 5500]):
        etat = dict(etat_base)
        etat["niveau"] = niveau
        alarmes = verifier_alarmes(etat)
        presente = ALM_NIVEAU_BLOQUE in alarmes
        print(f"    t+{i}s → niveau={niveau} | ALM_NIVEAU_BLOQUE={'OUI' if presente else 'non'}")
        time.sleep(1.0)

    if ALM_NIVEAU_BLOQUE not in alarmes:
        print("  ✓ Pas d'alarme niveau bloqué si le niveau varie")
    else:
        print("  ✗ Alarme niveau bloqué déclenchée à tort")


# =============================================================
# Main
# =============================================================
def main():
    print("\n[TEST ALARMES — Phase 5]\n")

    mb.connecter()

    test_communication_perdue()
    test_arret_urgence()
    test_deux_phases()
    test_niveau_hors_plage()
    test_debit_hors_plage()
    test_pompe_incoherente()
    test_niveau_bloque()

    mb.deconnecter()
    print("\n[Tous les tests terminés]\n")


if __name__ == "__main__":
    main()
