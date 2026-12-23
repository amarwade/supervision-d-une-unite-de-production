# Historique CSV : création, contenu des lignes et cadence d'écriture.
import csv
import os
from datetime import datetime

from src.historique import COLONNES, GestionnaireHistorique, ligne_csv, nom_fichier_horodate

ETAT = {
    "phase": "REMPLISSAGE/MELANGE", "niveau": 5000, "niveau_pct": 50.0,
    "debit_1": 150, "debit_2": 100, "debit_3": 200,
    "p1": True, "p2": True, "p3": False,
    "alarmes": ["ARRET_URGENCE", "NIVEAU_BLOQUE"],
}


def lire(fichier):
    with open(fichier, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Horloge:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_nom_de_fichier_horodate():
    nom = nom_fichier_horodate("historique", datetime(2026, 5, 25, 6, 48, 3))
    assert nom == os.path.join("historique", "historique_2026-05-25_06h48-03.csv")


def test_init_cree_le_dossier_et_l_en_tete(tmp_path):
    fichier = tmp_path / "sous-dossier" / "h.csv"
    gh = GestionnaireHistorique(fichier=str(fichier))
    assert gh.init() is True
    assert fichier.read_text(encoding="utf-8").splitlines() == [",".join(COLONNES)]


def test_ligne_enregistree(tmp_path):
    gh = GestionnaireHistorique(fichier=str(tmp_path / "h.csv"))
    gh.init()
    gh.enregistrer(ETAT)
    [ligne] = lire(gh.fichier)
    assert ligne["phase"] == "REMPLISSAGE/MELANGE"
    assert (ligne["level"], ligne["level_pct"]) == ("5000", "50.0")
    assert (ligne["d1"], ligne["d2"], ligne["d3"]) == ("150", "100", "200")
    assert (ligne["p1"], ligne["p2"], ligne["p3"]) == ("1", "1", "0")
    assert ligne["alarms"] == "ARRET_URGENCE|NIVEAU_BLOQUE"


def test_aucune_alarme_notee_none():
    assert ligne_csv({"alarmes": []})["alarms"] == "none"


def test_cadence_respectee(tmp_path):
    horloge = Horloge()
    gh = GestionnaireHistorique(fichier=str(tmp_path / "h.csv"), intervalle=1.0, horloge=horloge)
    gh.init()
    ecrites = 0
    for _ in range(50):                 # 5 secondes simulées, appel toutes les 100 ms
        ecrites += gh.enregistrer_si_besoin(ETAT)
        horloge.t += 0.1
    assert ecrites == 5
    assert len(lire(gh.fichier)) == 5


def test_erreur_d_ecriture_sans_plantage(tmp_path):
    gh = GestionnaireHistorique(fichier=str(tmp_path))   # un dossier : écriture impossible
    assert gh.init() is False
    assert gh.enregistrer(ETAT) is False
