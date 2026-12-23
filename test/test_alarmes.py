# Détection des 7 alarmes et suivi apparition / acquittement / journal.
import pytest

from src import alarmes
from src.alarmes import (
    ALM_ARRET_URGENCE, ALM_COMM_PERDUE, ALM_DEBIT_HORS_PLAGE, ALM_DEUX_PHASES,
    ALM_NIVEAU_BLOQUE, ALM_NIVEAU_HORS_PLAGE, ALM_POMPE_INCOHERENTE,
    GestionnaireAlarmes, verifier_alarmes,
)
from src.constantes import (
    NIVEAU_BLOCAGE_DELAI, PHASE_ARRET, PHASE_EMBOUTEILLAGE, PHASE_REMPLISSAGE,
)


def etat(**valeurs):
    base = {
        "communication_ok": True, "forc_arr": False,
        "remplissage": False, "embouteillage": False,
        "p1": False, "p2": False, "p3": False,
        "niveau": 5000, "debit_1": 100, "debit_2": 100, "debit_3": 200,
        "phase": PHASE_ARRET,
    }
    base.update(valeurs)
    return base


class Horloge:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


# ----- Alarmes instantanées -----

def test_aucune_alarme_en_fonctionnement_normal():
    assert verifier_alarmes(etat()) == []
    assert verifier_alarmes(etat(phase=PHASE_REMPLISSAGE, remplissage=True, p1=True, p2=True)) == []


@pytest.mark.parametrize("valeurs, alarme", [
    ({"communication_ok": False}, ALM_COMM_PERDUE),
    ({"forc_arr": True}, ALM_ARRET_URGENCE),
    ({"remplissage": True, "embouteillage": True}, ALM_DEUX_PHASES),
    ({"niveau": -1}, ALM_NIVEAU_HORS_PLAGE),
    ({"niveau": 10001}, ALM_NIVEAU_HORS_PLAGE),
    ({"debit_2": 501}, ALM_DEBIT_HORS_PLAGE),
    ({"phase": PHASE_REMPLISSAGE, "p1": True, "p2": False}, ALM_POMPE_INCOHERENTE),
    ({"phase": PHASE_EMBOUTEILLAGE, "p1": True, "p3": True}, ALM_POMPE_INCOHERENTE),
])
def test_alarme_detectee(valeurs, alarme):
    assert alarme in verifier_alarmes(etat(**valeurs))


@pytest.mark.parametrize("niveau", [0, 10000])
def test_bornes_de_niveau_acceptees(niveau):
    assert ALM_NIVEAU_HORS_PLAGE not in verifier_alarmes(etat(niveau=niveau))


def test_pas_de_fausse_alarme_procede_quand_la_communication_est_perdue():
    assert verifier_alarmes(etat(communication_ok=False, niveau=99999, debit_1=9999)) == [ALM_COMM_PERDUE]


# ----- Alarme temporelle : niveau bloqué -----

def remplissage(niveau):
    return etat(phase=PHASE_REMPLISSAGE, remplissage=True, p1=True, p2=True, niveau=niveau)


def test_niveau_bloque_apres_le_delai(monkeypatch):
    horloge = Horloge()
    monkeypatch.setattr(alarmes.time, "time", horloge)
    verifier_alarmes(remplissage(3000))
    horloge.t += NIVEAU_BLOCAGE_DELAI - 0.5
    assert ALM_NIVEAU_BLOQUE not in verifier_alarmes(remplissage(3010))
    horloge.t += 1
    assert ALM_NIVEAU_BLOQUE in verifier_alarmes(remplissage(3020))


def test_niveau_qui_monte_ne_declenche_rien(monkeypatch):
    horloge = Horloge()
    monkeypatch.setattr(alarmes.time, "time", horloge)
    for i in range(20):
        assert ALM_NIVEAU_BLOQUE not in verifier_alarmes(remplissage(1000 + i * 100))
        horloge.t += 1


def test_niveau_bloque_retombe_quand_le_niveau_repart(monkeypatch):
    horloge = Horloge()
    monkeypatch.setattr(alarmes.time, "time", horloge)
    verifier_alarmes(remplissage(3000))
    horloge.t += NIVEAU_BLOCAGE_DELAI + 1
    assert ALM_NIVEAU_BLOQUE in verifier_alarmes(remplissage(3000))
    assert ALM_NIVEAU_BLOQUE not in verifier_alarmes(remplissage(3200))


def test_niveau_non_surveille_a_l_arret(monkeypatch):
    horloge = Horloge()
    monkeypatch.setattr(alarmes.time, "time", horloge)
    verifier_alarmes(etat(niveau=3000))
    horloge.t += 60
    assert ALM_NIVEAU_BLOQUE not in verifier_alarmes(etat(niveau=3000))


# ----- Gestionnaire : apparition, acquittement, journal -----

def test_apparition_horodatee_et_non_acquittee():
    horloge = Horloge(500)
    g = GestionnaireAlarmes(horloge=horloge)
    g.mettre_a_jour([ALM_ARRET_URGENCE])
    [a] = g.alarmes_affichees()
    assert (a["code"], a["debut"], a["acquittee"], a["active"]) == (ALM_ARRET_URGENCE, 500, False, True)
    assert a["libelle"] == "Arrêt d'urgence actif"
    assert g.non_acquittees() == 1
    assert g.journal() == [(500, GestionnaireAlarmes.APPARITION, ALM_ARRET_URGENCE)]


def test_alarme_acquittee_puis_terminee_disparait():
    horloge = Horloge()
    g = GestionnaireAlarmes(horloge=horloge)
    g.mettre_a_jour([ALM_ARRET_URGENCE])
    horloge.t += 2
    assert g.acquitter() == 1
    assert g.alarmes_affichees()[0]["acquittee"] is True
    horloge.t += 3
    g.mettre_a_jour([])
    assert g.alarmes_affichees() == []
    assert [e for _, e, _ in g.journal()] == [
        GestionnaireAlarmes.DISPARITION, GestionnaireAlarmes.ACQUITTEMENT, GestionnaireAlarmes.APPARITION,
    ]


def test_alarme_breve_reste_affichee_jusqu_a_l_acquittement():
    g = GestionnaireAlarmes(horloge=Horloge())
    g.mettre_a_jour([ALM_POMPE_INCOHERENTE])
    g.mettre_a_jour([])
    [a] = g.alarmes_affichees()
    assert a["active"] is False and a["acquittee"] is False
    g.acquitter()
    assert g.alarmes_affichees() == []


def test_reapparition_avant_acquittement_reprend_un_nouvel_horodatage():
    horloge = Horloge(100)
    g = GestionnaireAlarmes(horloge=horloge)
    g.mettre_a_jour([ALM_NIVEAU_BLOQUE])
    g.mettre_a_jour([])
    horloge.t = 130
    g.mettre_a_jour([ALM_NIVEAU_BLOQUE])
    [a] = g.alarmes_affichees()
    assert a["debut"] == 130 and a["active"] is True
    assert len(g.journal()) == 3


def test_alarme_toujours_active_n_est_pas_rejournalisee():
    g = GestionnaireAlarmes(horloge=Horloge())
    for _ in range(5):
        g.mettre_a_jour([ALM_ARRET_URGENCE])
    assert len(g.journal()) == 1


def test_non_acquittees_affichees_en_premier():
    horloge = Horloge(10)
    g = GestionnaireAlarmes(horloge=horloge)
    g.mettre_a_jour([ALM_ARRET_URGENCE])
    g.acquitter()
    horloge.t = 20
    g.mettre_a_jour([ALM_ARRET_URGENCE, ALM_NIVEAU_BLOQUE])
    assert [a["code"] for a in g.alarmes_affichees()] == [ALM_NIVEAU_BLOQUE, ALM_ARRET_URGENCE]


def test_journal_limite_et_du_plus_recent_au_plus_ancien():
    horloge = Horloge(0)
    g = GestionnaireAlarmes(taille_journal=4, horloge=horloge)
    for i in range(5):
        horloge.t = i
        g.mettre_a_jour([ALM_DEUX_PHASES] if i % 2 == 0 else [])
    journal = g.journal()
    assert len(journal) == 4
    assert [t for t, _, _ in journal] == [4, 3, 2, 1]
    assert g.journal(2) == journal[:2]


def test_acquitter_sans_alarme():
    assert GestionnaireAlarmes().acquitter() == 0
