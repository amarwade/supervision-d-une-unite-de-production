# =============================================================
# test_historique.py  —  TEST Phase 7
#
# Lance d'abord : python automate_jus_visuel.py
# Puis          : python test_historique.py
# =============================================================
import time
import csv
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))



from src import modbus_client as mb
from src.etat_procede import lire_etat
from src.alarmes import verifier_alarmes, reinitialiser_alarmes
from src.historique import init_csv, enregistrer_ligne, GestionnaireHistorique
from src.constantes import HISTORIQUE_FICHIER


def titre(texte):
    print("\n" + "=" * 55)
    print(f"  {texte}")
    print("=" * 55)


# =============================================================
# TEST 1 — Création du fichier CSV
# =============================================================
def test_creation_csv():
    titre("TEST 1 — Création du fichier CSV")

    # Supprimer s'il existe déjà
    if os.path.exists(HISTORIQUE_FICHIER):
        os.remove(HISTORIQUE_FICHIER)
        print(f"  (ancien fichier supprimé)")

    ok = init_csv()

    if ok and os.path.exists(HISTORIQUE_FICHIER):
        print(f"  ✓ Fichier créé : {HISTORIQUE_FICHIER}")
    else:
        print(f"  ✗ Fichier non créé")
        return False

    # Vérifier l'en-tête
    with open(HISTORIQUE_FICHIER, encoding="utf-8") as f:
        premiere_ligne = f.readline().strip()

    attendu = "time,phase,level,level_pct,d1,d2,d3,p1,p2,p3,alarms"
    if premiere_ligne == attendu:
        print(f"  ✓ En-tête correct : {premiere_ligne}")
    else:
        print(f"  ✗ En-tête inattendu : {premiere_ligne}")

    return True


# =============================================================
# TEST 2 — Enregistrement d'une ligne
# =============================================================
def test_enregistrement_ligne():
    titre("TEST 2 — Enregistrement d'une ligne")

    etat_test = {
        "communication_ok" : True,
        "phase"            : "REMPLISSAGE/MELANGE",
        "niveau"           : 5200,
        "niveau_pct"       : 52.0,
        "debit_1"          : 100,
        "debit_2"          : 100,
        "debit_3"          : 200,
        "p1"               : True,
        "p2"               : True,
        "p3"               : False,
        "alarmes"          : ["ARRET_URGENCE"],
    }

    enregistrer_ligne(etat_test)

    with open(HISTORIQUE_FICHIER, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))

    if len(lignes) == 1:
        l = lignes[0]
        print(f"  ✓ Ligne enregistrée :")
        print(f"      time      = {l['time']}")
        print(f"      phase     = {l['phase']}")
        print(f"      level     = {l['level']}")
        print(f"      level_pct = {l['level_pct']}")
        print(f"      d1/d2/d3  = {l['d1']} / {l['d2']} / {l['d3']}")
        print(f"      p1/p2/p3  = {l['p1']} / {l['p2']} / {l['p3']}")
        print(f"      alarms    = {l['alarms']}")
    else:
        print(f"  ✗ Nombre de lignes inattendu : {len(lignes)}")


# =============================================================
# TEST 3 — GestionnaireHistorique (10 secondes réelles)
# =============================================================
def test_gestionnaire():
    titre("TEST 3 — GestionnaireHistorique (10 secondes)")

    mb.connecter()
    reinitialiser_alarmes()

    gh = GestionnaireHistorique(intervalle=1.0)
    gh.init()

    print("  Enregistrement pendant 10 secondes...")
    debut = time.time()

    while time.time() - debut < 10:
        etat = lire_etat()
        etat["alarmes"] = verifier_alarmes(etat)
        gh.enregistrer_si_besoin(etat)
        time.sleep(0.1)   # boucle rapide — non bloquant

    mb.deconnecter()

    # Compter les lignes enregistrées
    with open(HISTORIQUE_FICHIER, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))

    nb = len(lignes)
    print(f"  Lignes enregistrées : {nb}")

    if 9 <= nb <= 11:
        print(f"  ✓ Environ 1 ligne/seconde ({nb} lignes en 10s)")
    else:
        print(f"  ✗ Fréquence incorrecte ({nb} lignes en 10s)")

    # Afficher les 3 premières lignes
    print("\n  Aperçu des premières lignes :")
    print(f"  {'time':<21} {'phase':<22} {'level':<6} {'pct':<6} {'alarms'}")
    print("  " + "-" * 70)
    for l in lignes[:3]:
        print(f"  {l['time']:<21} {l['phase']:<22} {l['level']:<6} {l['level_pct']:<6} {l['alarms']}")


# =============================================================
# Main
# =============================================================
def main():
    print("\n[TEST HISTORIQUE CSV — Phase 7]\n")

    if not test_creation_csv():
        print("Arrêt : fichier CSV non créé.")
        return

    test_enregistrement_ligne()
    test_gestionnaire()

    print(f"\n  → Fichier final : {os.path.abspath(HISTORIQUE_FICHIER)}")
    print("\n[Tous les tests terminés]\n")


if __name__ == "__main__":
    main()
