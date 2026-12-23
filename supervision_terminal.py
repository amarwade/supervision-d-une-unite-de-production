# =============================================================
# supervision_terminal.py
# Version terminal de diagnostic
#
# Rôle : affichage automatique toutes les secondes +
# saisie de commandes en parallèle via threading.
#
# Usage :
#   1. python automate_jus_visuel.py
#   2. python supervision_terminal.py
# =============================================================

import time
import os
import threading

from src import modbus_client as mb
from src.etat_procede import lire_etat, valider_debit
from src.constantes import (
    FORC_MAR, FORC_ARR,
    DEBIT_1, DEBIT_2, DEBIT_3,
    PHASE_ARRET, PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE,
    PHASE_ARRET_URGENCE, PHASE_INCOHERENT, PHASE_COMM_PERDUE
)


# =============================================================
# État partagé entre les threads
# =============================================================
_etat_courant   = {}
_verrou         = threading.Lock()   # protège _etat_courant
_running        = True               # False = arrêt demandé


# =============================================================
# Affichage
# =============================================================

def effacer_ecran():
    os.system("cls" if os.name == "nt" else "clear")


def afficher_etat(etat):
    effacer_ecran()

    print("=" * 60)
    print("   SUPERVISION TERMINAL — Unité de production de jus")
    print("=" * 60)

    # Communication
    if etat.get("communication_ok"):
        print(f"  [COMM]  ✓ Modbus TCP connecté sur {mb.adresse_serveur()}")
    else:
        print("  [COMM]  ✗ COMMUNICATION PERDUE")

    print()

    # Phase
    phase = etat.get("phase", PHASE_COMM_PERDUE)
    prefixes = {
        PHASE_REMPLISSAGE   : ">>> ",
        PHASE_EMBOUTEILLAGE : ">>> ",
        PHASE_ARRET_URGENCE : "!!! ",
        PHASE_INCOHERENT    : "??? ",
        PHASE_COMM_PERDUE   : "--- ",
    }
    print(f"  [PHASE] {prefixes.get(phase, '')}{phase}")
    print()

    # Pompes
    def statut(actif):
        return "ON  ████" if actif else "OFF ░░░░"

    print(f"  [P1] Jus orange    : {statut(etat.get('p1', False))}")
    print(f"  [P2] Jus pomme     : {statut(etat.get('p2', False))}")
    print(f"  [P3] Embouteillage : {statut(etat.get('p3', False))}")
    print()

    # Niveau
    pct    = etat.get("niveau_pct", 0.0)
    niveau = etat.get("niveau", 0)
    barres = int(pct / 5)
    barre  = "█" * barres + "░" * (20 - barres)
    print(f"  [NIV] {barre}  {pct:5.1f}%  ({niveau}/10000)")
    print()

    # Débits
    print(f"  [D1]  Débit orange      : {etat.get('debit_1', 0):>4}  (0–500)")
    print(f"  [D2]  Débit pomme       : {etat.get('debit_2', 0):>4}  (0–500)")
    print(f"  [D3]  Débit embouteill. : {etat.get('debit_3', 0):>4}  (0–500)")
    print()

    # Alarmes
    alarmes = etat.get("alarmes", [])
    if alarmes:
        print(f"  [ALARME] {'  |  '.join(alarmes)}")
    else:
        print("  [ALARME] Aucune alarme active")

    print()
    print("=" * 60)
    print("  Commandes : [m] Démarrer   [a] Arrêt urgence   [r] Reset")
    print("              [1] Débit D1   [2] Débit D2         [3] Débit D3")
    print("              [q] Quitter")
    print("=" * 60)
    print("  Commande > ", end="", flush=True)


# =============================================================
# Thread de rafraîchissement automatique (toutes les secondes)
# =============================================================

def thread_rafraichissement():
    """
    Tourne en arrière-plan.
    Lit l'état Modbus et rafraîchit l'affichage toutes les secondes.
    """
    global _etat_courant, _running

    while _running:
        nouvel_etat = lire_etat()

        with _verrou:
            _etat_courant = nouvel_etat

        afficher_etat(nouvel_etat)
        time.sleep(3.0)


# =============================================================
# Commandes opérateur
# =============================================================

def cmd_demarrer(etat):
    if not etat.get("communication_ok"):
        print("\n  ✗ Commande bloquée : communication perdue")
        time.sleep(1)
        return
    ok = mb.ecrire_bit(FORC_MAR, True)
    print(f"\n  {'✓ Commande DEMARRER envoyée' if ok else '✗ Échec DEMARRER'}")
    time.sleep(0.5)


def cmd_arret_urgence(etat):
    if not etat.get("communication_ok"):
        print("\n  ✗ Commande bloquée : communication perdue")
        time.sleep(1)
        return
    ok = mb.ecrire_bit(FORC_ARR, True)
    print(f"\n  {'✓ ARRET URGENCE envoyé' if ok else '✗ Échec ARRET URGENCE'}")
    time.sleep(0.5)


def cmd_reset_arret(etat):
    if not etat.get("communication_ok"):
        print("\n  ✗ Commande bloquée : communication perdue")
        time.sleep(1)
        return
    ok = mb.ecrire_bit(FORC_ARR, False)
    print(f"\n  {'✓ RESET ARRET envoyé' if ok else '✗ Échec RESET'}")
    time.sleep(0.5)


def cmd_modifier_debit(adresse, nom, etat):
    if not etat.get("communication_ok"):
        print("\n  ✗ Commande bloquée : communication perdue")
        time.sleep(1)
        return
    print(f"\n  Nouvelle valeur pour {nom} (0–500) : ", end="", flush=True)
    saisie = input().strip()
    ok, resultat = valider_debit(saisie)
    if not ok:
        print(f"  ✗ {resultat}")
        time.sleep(1.5)
        return
    ecrit = mb.ecrire_registre(adresse, resultat)
    print(f"  {'✓' if ecrit else '✗'} {nom} → {resultat}")
    time.sleep(0.8)


# =============================================================
# Boucle principale (thread principal — gère les commandes)
# =============================================================

def main():
    global _running

    print("\n[Supervision Terminal — démarrage]\n")
    print(f"  Connexion au serveur Modbus TCP {mb.adresse_serveur()}...")

    ok = mb.connecter()
    if not ok:
        print("  ✗ Connexion échouée.")
        print("    → Vérifiez que automate_jus_visuel.py est lancé.")
        print("    → Démarrage en mode dégradé.\n")
        time.sleep(2)
    else:
        print("  ✓ Connexion établie.\n")
        time.sleep(0.5)

    # Lancer le thread de rafraîchissement en arrière-plan
    t = threading.Thread(target=thread_rafraichissement, daemon=True)
    t.start()

    # Boucle de saisie des commandes (thread principal)
    while _running:
        try:
            touche = input().strip().lower()
        except (KeyboardInterrupt, EOFError):
            break

        if not touche:
            continue

        # Lire l'état courant de façon thread-safe
        with _verrou:
            etat = dict(_etat_courant)

        c = touche[0]

        if c == "q":
            print("\n  Au revoir.\n")
            break
        elif c == "m":
            cmd_demarrer(etat)
        elif c == "a":
            cmd_arret_urgence(etat)
        elif c == "r":
            cmd_reset_arret(etat)
        elif c == "1":
            cmd_modifier_debit(DEBIT_1, "DEBIT_1 (orange)", etat)
        elif c == "2":
            cmd_modifier_debit(DEBIT_2, "DEBIT_2 (pomme)", etat)
        elif c == "3":
            cmd_modifier_debit(DEBIT_3, "DEBIT_3 (sortie)", etat)

    _running = False
    mb.deconnecter()


if __name__ == "__main__":
    main()