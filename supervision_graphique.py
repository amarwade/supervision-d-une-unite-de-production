# =============================================================
# supervision_graphique.py
# Interface graphique opérateur — Unité de production de jus
#
# Lancer d'abord : python automate_jus_visuel.py
# Puis           : python supervision_graphique.py
# =============================================================

import pygame
import sys
import time
import threading
from datetime import datetime

from src import modbus_client as mb
from src.etat_procede import lire_etat, valider_debit
from src.alarmes import verifier_alarmes, reinitialiser_alarmes, GestionnaireAlarmes, libelle
from src.historique import GestionnaireHistorique
from src.constantes import (
    FORC_MAR, FORC_ARR,
    DEBIT_1, DEBIT_2, DEBIT_3,
    DEBIT_MIN, DEBIT_MAX,
    NIVEAU_MAX,
    PHASE_ARRET, PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE,
    PHASE_ARRET_URGENCE, PHASE_INCOHERENT, PHASE_COMM_PERDUE
)

pygame.init()
pygame.font.init()

LARGEUR = 1200
HAUTEUR = 720
FPS     = 30

# =============================================================
# Palette
# =============================================================
C_FOND          = (13,  17,  23)
C_PANNEAU       = (22,  27,  34)
C_PANNEAU2      = (28,  35,  46)
C_BORDURE       = (48,  60,  78)
C_BORDURE2      = (66,  84, 110)
C_ACCENT        = (56, 139, 253)
C_ACCENT2       = (63, 185, 120)
C_ORANGE        = (210, 105,  30)
C_ORANGE_CLAIR  = (250, 160,  50)
C_ROUGE         = (220,  60,  60)
C_ROUGE_FONCE   = ( 90,  20,  20)
C_JAUNE         = (230, 200,  60)
C_BLANC         = (230, 237, 243)
C_GRIS          = (120, 138, 158)
C_GRIS_FONCE    = ( 55,  65,  80)
C_POMPE_ON      = ( 50, 170, 100)
C_POMPE_OFF     = ( 50,  60,  75)
C_JUS           = (220, 120,  40)
C_JUS_HAUT      = (230, 160,  60)
C_TUYAU         = ( 50,  62,  78)
C_TUYAU_ON      = ( 56, 139, 253)
C_VERT_FONCE    = ( 20,  70,  40)
C_BLEU_FONCE    = ( 15,  40,  80)
C_QUITTER       = ( 55,  60,  75)

# =============================================================
# Polices
# =============================================================
def _police(taille, gras=False):
    for nom in ("Consolas", "Courier New", "monospace"):
        try:
            return pygame.font.SysFont(nom, taille, bold=gras)
        except:
            pass
    return pygame.font.Font(None, taille)

FT  = _police(13)
FS  = _police(15)
FM  = _police(17)
FB  = _police(17, gras=True)
FG  = _police(22, gras=True)
FT2 = _police(12)

# =============================================================
# État partagé
# =============================================================
_etat_courant    = {}
_verrou          = threading.Lock()
_running         = True
_compteur_cycles = 0
_phase_precedente= ""
_alarmes         = GestionnaireAlarmes()
_message         = None   # (texte, succès, instant) : retour de la dernière commande
DUREE_MESSAGE    = 6.0

def thread_modbus(gh):
    global _etat_courant, _running, _compteur_cycles, _phase_precedente
    while _running:
        etat = lire_etat()
        etat["alarmes"] = verifier_alarmes(etat)
        _alarmes.mettre_a_jour(etat["alarmes"])

        phase = etat.get("phase", "")
        if phase == PHASE_REMPLISSAGE and _phase_precedente != PHASE_REMPLISSAGE:
            _compteur_cycles += 1
        _phase_precedente = phase
        etat["cycles"] = _compteur_cycles

        with _verrou:
            _etat_courant = etat
        gh.enregistrer_si_besoin(etat)
        time.sleep(0.5)

# =============================================================
# Helpers dessin
# =============================================================
def panneau(surf, rect, c=None, r=8, bordure=True):
    pygame.draw.rect(surf, c or C_PANNEAU, rect, border_radius=r)
    if bordure:
        pygame.draw.rect(surf, C_BORDURE, rect, width=1, border_radius=r)

def texte(surf, txt, x, y, font, c=C_BLANC, ancre="topleft"):
    s = font.render(str(txt), True, c)
    r = s.get_rect()
    setattr(r, ancre, (x, y))
    surf.blit(s, r)
    return r

def bouton(surf, rect, label, cf, ct=C_BLANC, actif=True):
    c = cf if actif else C_GRIS_FONCE
    pygame.draw.rect(surf, c, rect, border_radius=6)
    reflet = pygame.Rect(rect.x+2, rect.y+2, rect.w-4, rect.h//3)
    reflet_surf = pygame.Surface((reflet.w, reflet.h), pygame.SRCALPHA)
    reflet_surf.fill((255,255,255,18))
    surf.blit(reflet_surf, reflet)
    pygame.draw.rect(surf, C_BORDURE2 if actif else C_BORDURE,
                     rect, width=1, border_radius=6)
    s = FS.render(label, True, ct if actif else C_GRIS)
    surf.blit(s, s.get_rect(center=rect.center))

def tuyau_h(surf, x1, x2, y, actif, ep=3):
    c = C_TUYAU_ON if actif else C_TUYAU
    pygame.draw.line(surf, c, (x1, y), (x2, y), ep)
    if actif:
        pygame.draw.line(surf, (120,180,255), (x1, y-1), (x2, y-1), 1)

def tuyau_v(surf, x, y1, y2, actif, ep=3):
    c = C_TUYAU_ON if actif else C_TUYAU
    pygame.draw.line(surf, c, (x, y1), (x, y2), ep)
    if actif:
        pygame.draw.line(surf, (120,180,255), (x-1, y1), (x-1, y2), 1)

# =============================================================
# ENTÊTE
# =============================================================
def draw_entete(surf, etat):
    r = pygame.Rect(8, 6, LARGEUR-16, 82)
    panneau(surf, r, C_PANNEAU2)
    pygame.draw.rect(surf, C_ACCENT,
                     pygame.Rect(8, 6, 4, 82), border_radius=2)

    texte(surf, "Supervision — Unité de production de jus",
          24, 14, FG, C_ACCENT)
    texte(surf, f"Serveur Modbus TCP : {mb.adresse_serveur()}",
          24, 44, FM, C_GRIS)

    # Horodatage + compteur cycles
    heure  = datetime.now().strftime("%d/%m/%Y  %H:%M:%S")
    cycles = etat.get("cycles", 0)
    texte(surf, heure,             24,  65, FS, C_GRIS)
    texte(surf, f"Cycles : {cycles}", 230, 65, FS, C_ACCENT)

    # Connexion
    comm = etat.get("communication_ok", False)
    cc   = C_ACCENT2 if comm else C_ROUGE
    texte(surf, "● CONNECTÉ" if comm else "● DÉCONNECTÉ",
          LARGEUR-16, 14, FM, cc, ancre="topright")

    # Phase
    phase = etat.get("phase", PHASE_COMM_PERDUE)
    cp = {
        PHASE_ARRET         : C_GRIS,
        PHASE_REMPLISSAGE   : C_ACCENT2,
        PHASE_EMBOUTEILLAGE : C_ACCENT,
        PHASE_ARRET_URGENCE : C_ROUGE,
        PHASE_INCOHERENT    : C_JAUNE,
        PHASE_COMM_PERDUE   : C_ROUGE,
    }.get(phase, C_BLANC)
    texte(surf, f"Phase : {phase}", LARGEUR-16, 44, FM, cp, ancre="topright")

# =============================================================
# SCHÉMA PROCÉDÉ
# =============================================================
def draw_procede(surf, etat):
    zone = pygame.Rect(8, 96, 560, 616)
    panneau(surf, zone, C_PANNEAU2)
    pygame.draw.rect(surf, C_ACCENT,
                     pygame.Rect(8, 96, 4, 616), border_radius=2)

    texte(surf, "Schéma du procédé",
          zone.centerx, zone.y+10, FB, C_GRIS, ancre="midtop")

    p1 = etat.get("p1", False)
    p2 = etat.get("p2", False)
    p3 = etat.get("p3", False)
    pct    = etat.get("niveau_pct", 0.0)
    niveau = etat.get("niveau", 0)
    d1 = etat.get("debit_1", 0)
    d2 = etat.get("debit_2", 0)
    d3 = etat.get("debit_3", 0)

    res_or  = pygame.Rect(30,  110, 120, 50)
    res_po  = pygame.Rect(410, 110, 120, 50)
    cuve_x, cuve_y, cuve_l, cuve_h = 205, 170, 150, 260
    p1x, p1y = 160, 265
    p2x, p2y = 400, 265
    p3x, p3y = 280, 535
    pr = 30

    # Réservoirs
    c_res = C_ORANGE_CLAIR if p1 else C_GRIS_FONCE
    pygame.draw.rect(surf, c_res, res_or, border_radius=6)
    pygame.draw.rect(surf, C_BORDURE2 if p1 else C_BORDURE,
                     res_or, width=2, border_radius=6)
    texte(surf, "Jus orange", res_or.centerx, res_or.centery,
          FS, C_BLANC, ancre="center")
    texte(surf, f"D1 = {d1}", res_or.centerx, res_or.bottom+6,
          FT, C_GRIS, ancre="midtop")

    c_res2 = C_ORANGE_CLAIR if p2 else C_GRIS_FONCE
    pygame.draw.rect(surf, c_res2, res_po, border_radius=6)
    pygame.draw.rect(surf, C_BORDURE2 if p2 else C_BORDURE,
                     res_po, width=2, border_radius=6)
    texte(surf, "Jus pomme", res_po.centerx, res_po.centery,
          FS, C_BLANC, ancre="center")
    texte(surf, f"D2 = {d2}", res_po.centerx, res_po.bottom+6,
          FT, C_GRIS, ancre="midtop")

    # Tuyaux
    tuyau_h(surf, res_or.right, p1x-pr, 135, p1)
    tuyau_v(surf, p1x-pr+3, 135, p1y, p1)
    tuyau_h(surf, p1x+pr, cuve_x, p1y, p1)
    tuyau_h(surf, res_po.x, p2x+pr, 135, p2)
    tuyau_v(surf, p2x+pr-3, 135, p2y, p2)
    tuyau_h(surf, cuve_x+cuve_l, p2x-pr, p2y, p2)
    tuyau_v(surf, p3x, cuve_y+cuve_h, p3y-pr, p3)
    tuyau_v(surf, p3x, p3y+pr, p3y+pr+40, p3)

    # Cuve
    texte(surf, "Cuve de mélange",
          cuve_x+cuve_l//2, cuve_y-18, FT, C_GRIS, ancre="midtop")
    cuve_rect = pygame.Rect(cuve_x, cuve_y, cuve_l, cuve_h)
    pygame.draw.rect(surf, (18, 22, 30), cuve_rect)

    if pct > 0:
        h_liq = int(cuve_h * pct / 100)
        liq = pygame.Rect(cuve_x, cuve_y+cuve_h-h_liq, cuve_l, h_liq)
        c_liq = C_ROUGE if pct>=90 else (C_JAUNE if pct>=75 else C_JUS)
        pygame.draw.rect(surf, c_liq, liq)
        if h_liq > 4:
            pygame.draw.rect(surf, C_JUS_HAUT,
                             pygame.Rect(cuve_x+2, cuve_y+cuve_h-h_liq, cuve_l-4, 4))

    pygame.draw.rect(surf, C_BORDURE2, cuve_rect, width=2)

    for g in [25, 50, 75, 100]:
        gy = cuve_y + cuve_h - int(cuve_h*g/100)
        pygame.draw.line(surf, C_GRIS_FONCE,
                         (cuve_x+cuve_l, gy), (cuve_x+cuve_l+10, gy), 1)
        texte(surf, f"{g}%", cuve_x+cuve_l+13, gy-6, FT2, C_GRIS_FONCE)

    c_pct = C_ROUGE if pct>=90 else (C_JAUNE if pct>=75 else C_BLANC)
    texte(surf, f"{pct:.1f}%",
          cuve_x+cuve_l//2, cuve_y+cuve_h+6, FG, c_pct, ancre="midtop")
    texte(surf, f"Niveau brut : {niveau} / {NIVEAU_MAX}",
          cuve_x+cuve_l//2, cuve_y+cuve_h+36, FT, C_GRIS, ancre="midtop")

    # Pompes
    def draw_pompe(cx, cy, actif, label):
        c = C_POMPE_ON if actif else C_POMPE_OFF
        pygame.draw.circle(surf, (0,0,0), (cx+2, cy+2), pr)
        pygame.draw.circle(surf, c, (cx, cy), pr)
        pygame.draw.circle(surf, C_BLANC if actif else C_GRIS_FONCE,
                           (cx, cy), pr, width=2)
        texte(surf, label, cx, cy, FB, C_BLANC, ancre="center")
        texte(surf, "ON" if actif else "OFF",
              cx, cy+pr+6, FT, C_ACCENT2 if actif else C_GRIS, ancre="midtop")

    draw_pompe(p1x, p1y, p1, "P1")
    draw_pompe(p2x, p2y, p2, "P2")
    draw_pompe(p3x, p3y, p3, "P3")

    texte(surf, f"D3={d3}  →  Embouteillage",
          p3x, p3y+pr+20, FT, C_GRIS, ancre="midtop")

# =============================================================
# VARIABLES MODBUS
# =============================================================
def draw_modbus(surf, etat):
    zone = pygame.Rect(576, 96, 296, 331)
    panneau(surf, zone, C_PANNEAU2)
    pygame.draw.rect(surf, C_ACCENT,
                     pygame.Rect(576, 96, 4, 331), border_radius=2)
    texte(surf, "Variables Modbus",
          zone.x+14, zone.y+10, FB, C_ACCENT)

    vars_liste = [
        ("FORC_MAR",  201, etat.get("forc_mar",      False), "bit"),
        ("FORC_ARR",  202, etat.get("forc_arr",      False), "bit"),
        ("SUP_CYC_R", 300, etat.get("remplissage",   False), "bit"),
        ("SUP_CYC_V", 301, etat.get("embouteillage", False), "bit"),
        ("SUP_CYC_M", 302, etat.get("systeme",       False), "bit"),
        ("SUP_CONV1", 303, etat.get("p1",            False), "bit"),
        ("SUP_CONV2", 304, etat.get("p2",            False), "bit"),
        ("SUP_CONV3", 305, etat.get("p3",            False), "bit"),
        ("DEBIT_1",    11, etat.get("debit_1",       0),     "reg"),
        ("DEBIT_2",    12, etat.get("debit_2",       0),     "reg"),
        ("DEBIT_3",    13, etat.get("debit_3",       0),     "reg"),
        ("SUP_NIV_C",  30, etat.get("niveau",        0),     "reg"),
    ]

    y = zone.y + 36
    for i, (nom, adr, val, typ) in enumerate(vars_liste):
        if i == 8:
            pygame.draw.line(surf, C_BORDURE,
                             (zone.x+10, y-4), (zone.right-10, y-4), 1)
        cn = C_BLANC if (typ == "bit" and val) or typ == "reg" else C_GRIS
        texte(surf, f"{nom:<10}", zone.x+14, y, FT, cn)
        texte(surf, f"{adr:<3}",  zone.x+122, y, FT, C_GRIS_FONCE)
        if typ == "bit":
            texte(surf, f"= {int(val)}", zone.x+175, y, FB,
                  C_ACCENT2 if val else C_ROUGE)
        else:
            texte(surf, f"= {val}", zone.x+175, y, FM, C_BLANC)
        y += 24

# =============================================================
# COMMANDES
# =============================================================
def draw_commandes(surf, etat, boutons):
    zone = pygame.Rect(576, 435, 296, 277)
    panneau(surf, zone, C_PANNEAU2)
    pygame.draw.rect(surf, C_ORANGE_CLAIR,
                     pygame.Rect(576, 435, 4, 277), border_radius=2)
    texte(surf, "Commandes opérateur",
          zone.x+14, zone.y+10, FB, C_ORANGE_CLAIR)

    comm = etat.get("communication_ok", False)

    bw, bh = 130, 40
    bx1 = zone.x + 10
    bx2 = zone.x + 152
    by1 = zone.y + 38
    by2 = zone.y + 88

    b_dem = pygame.Rect(bx1, by1, bw, bh)
    b_arr = pygame.Rect(bx2, by1, bw, bh)
    b_rst = pygame.Rect(bx1, by2, bw, bh)
    b_qui = pygame.Rect(bx2, by2, bw, bh)

    bouton(surf, b_dem, "M : Démarrer",   C_VERT_FONCE,  C_ACCENT2,      comm)
    bouton(surf, b_arr, "A : Arrêt URG.", C_ROUGE_FONCE, C_ROUGE,        comm)
    bouton(surf, b_rst, "R : Reset",      (60, 40, 10),  C_ORANGE_CLAIR, comm)
    bouton(surf, b_qui, "Q : Quitter",    C_QUITTER,     C_BLANC,        True)

    boutons["demarrer"] = b_dem
    boutons["arret"]    = b_arr
    boutons["reset"]    = b_rst
    boutons["quitter"]  = b_qui

    pygame.draw.line(surf, C_BORDURE,
                     (zone.x+10, zone.y+142),
                     (zone.right-10, zone.y+142), 1)

    texte(surf, f"Modifier les débits ({DEBIT_MIN} – {DEBIT_MAX}) :",
          zone.x+14, zone.y+152, FT, C_GRIS)

    dw  = 82
    dx1 = zone.x + 8
    dx2 = zone.x + 104
    dx3 = zone.x + 200
    dy  = zone.y + 174

    b_d1 = pygame.Rect(dx1, dy, dw, 34)
    b_d2 = pygame.Rect(dx2, dy, dw, 34)
    b_d3 = pygame.Rect(dx3, dy, dw, 34)

    bouton(surf, b_d1, f"D1:{etat.get('debit_1',0)}", C_GRIS_FONCE, C_BLANC, comm)
    bouton(surf, b_d2, f"D2:{etat.get('debit_2',0)}", C_GRIS_FONCE, C_BLANC, comm)
    bouton(surf, b_d3, f"D3:{etat.get('debit_3',0)}", C_GRIS_FONCE, C_BLANC, comm)

    boutons["debit1"] = b_d1
    boutons["debit2"] = b_d2
    boutons["debit3"] = b_d3

    # Retour de la dernière commande, sinon rappel des raccourcis
    if _message and time.time() - _message[2] < DUREE_MESSAGE:
        txt, ok, _ = _message
        texte(surf, tronquer(("OK  " if ok else "ÉCHEC  ") + txt, FT, zone.w-28),
              zone.x+14, zone.y+218, FT, C_ACCENT2 if ok else C_ROUGE)
    else:
        texte(surf, "Clavier : M  A  R  K  1  2  3  C  Q",
              zone.x+14, zone.y+218, FT2, C_GRIS_FONCE)

    if not comm:
        b_rec = pygame.Rect(zone.x+10, zone.y+240, zone.w-20, 30)
        pygame.draw.rect(surf, (40, 20, 60), b_rec, border_radius=5)
        pygame.draw.rect(surf, C_ROUGE, b_rec, width=1, border_radius=5)
        texte(surf, "C : Reconnecter", b_rec.centerx, b_rec.centery,
              FB, C_ROUGE, ancre="center")
        boutons["reconnecter"] = b_rec
    else:
        boutons.pop("reconnecter", None)

# =============================================================
# ALARMES
# =============================================================
def tronquer(txt, font, largeur):
    """Raccourcit un texte avec « … » pour qu'il tienne dans `largeur` pixels."""
    if font.size(txt)[0] <= largeur:
        return txt
    while txt and font.size(txt + "…")[0] > largeur:
        txt = txt[:-1]
    return txt + "…"


def heure(instant):
    return datetime.fromtimestamp(instant).strftime("%H:%M:%S")


def draw_alarmes(surf, etat, boutons):
    zone = pygame.Rect(880, 96, 312, 616)
    panneau(surf, zone, C_PANNEAU2)

    affichees = _alarmes.alarmes_affichees()
    a_acquitter = sum(1 for a in affichees if not a["acquittee"])
    actives = sum(1 for a in affichees if a["active"])
    c_titre = C_ROUGE if a_acquitter else (C_ORANGE_CLAIR if actives else C_ACCENT2)
    pygame.draw.rect(surf, c_titre,
                     pygame.Rect(880, 96, 4, 616), border_radius=2)

    texte(surf, f"Alarmes  ({actives})", zone.x+14, zone.y+10, FB, c_titre)
    if a_acquitter:
        texte(surf, f"{a_acquitter} à acquitter", zone.right-14, zone.y+12,
              FT, C_ROUGE, ancre="topright")

    # --- Alarmes affichées : non acquittées d'abord ---
    liste = pygame.Rect(zone.x+8, zone.y+38, zone.w-16, 5*48)
    if not affichees:
        texte(surf, "Aucune alarme active", liste.centerx, liste.centery-14,
              FM, C_ACCENT2, ancre="center")
        texte(surf, "Système nominal", liste.centerx, liste.centery+10,
              FT, C_GRIS, ancre="center")
    else:
        y = liste.y
        for alarme in affichees[:5]:
            r_alm = pygame.Rect(liste.x, y, liste.w, 42)
            if not alarme["acquittee"]:
                # Non acquittée : fond rouge et bord vif, qui clignote
                clignote = int(time.time() * 2) % 2 == 0
                pygame.draw.rect(surf, C_ROUGE_FONCE, r_alm, border_radius=5)
                pygame.draw.rect(surf, C_ROUGE if clignote else C_BORDURE2,
                                 r_alm, width=2, border_radius=5)
                c_txt = C_BLANC
            else:
                pygame.draw.rect(surf, C_PANNEAU, r_alm, border_radius=5)
                pygame.draw.rect(surf, C_ROUGE_FONCE, r_alm, width=1, border_radius=5)
                c_txt = C_ROUGE
            texte(surf, tronquer(alarme["libelle"], FT, r_alm.w-20),
                  r_alm.x+10, r_alm.y+5, FT, c_txt)
            if alarme["active"]:
                detail = f"depuis {heure(alarme['debut'])}"
                detail += ", acquittée" if alarme["acquittee"] else ""
            else:
                detail = f"apparue à {heure(alarme['debut'])}, terminée : à acquitter"
            texte(surf, detail, r_alm.x+10, r_alm.y+23, FT2, C_GRIS)
            y += 48
        if len(affichees) > 5:
            texte(surf, f"+ {len(affichees) - 5} autre(s)", liste.right, liste.bottom-4,
                  FT2, C_GRIS, ancre="topright")

    # --- Acquittement ---
    b_acq = pygame.Rect(zone.x+8, liste.bottom+12, zone.w-16, 34)
    bouton(surf, b_acq, "K : Acquitter les alarmes", C_ROUGE_FONCE, C_BLANC, a_acquitter > 0)
    boutons["acquitter"] = b_acq

    # --- Journal des événements ---
    y = b_acq.bottom + 16
    pygame.draw.line(surf, C_BORDURE, (zone.x+10, y), (zone.right-10, y), 1)
    texte(surf, "Journal", zone.x+14, y+8, FB, C_GRIS)
    y += 34
    couleurs = {
        GestionnaireAlarmes.APPARITION:   (C_ROUGE, "début"),
        GestionnaireAlarmes.ACQUITTEMENT: (C_JAUNE, "acq."),
        GestionnaireAlarmes.DISPARITION:  (C_ACCENT2, "fin"),
    }
    lignes = (zone.bottom - 12 - y) // 19
    evenements = _alarmes.journal(lignes)
    if not evenements:
        texte(surf, "Aucun événement depuis le lancement.", zone.x+14, y, FT, C_GRIS_FONCE)
    for instant, evenement, code in evenements:
        couleur, signe = couleurs[evenement]
        texte(surf, heure(instant), zone.x+14, y, FT2, C_GRIS)
        texte(surf, signe, zone.x+86, y, FT2, couleur)
        texte(surf, tronquer(libelle(code), FT2, zone.right-14-(zone.x+128)),
              zone.x+128, y, FT2, C_BLANC if evenement == GestionnaireAlarmes.APPARITION else C_GRIS)
        y += 19

# =============================================================
# SAISIE DÉBIT
# =============================================================
def draw_saisie(surf, titre_saisie, valeur_saisie, message_erreur):
    ov = pygame.Surface((LARGEUR, HAUTEUR), pygame.SRCALPHA)
    ov.fill((0, 0, 0, 170))
    surf.blit(ov, (0, 0))

    dlg = pygame.Rect(LARGEUR//2-220, HAUTEUR//2-100, 440, 200)
    panneau(surf, dlg, (24, 30, 42))
    pygame.draw.rect(surf, C_ACCENT, dlg, width=2, border_radius=10)

    titre_r = pygame.Rect(dlg.x+2, dlg.y+2, dlg.w-4, 36)
    pygame.draw.rect(surf, C_BLEU_FONCE, titre_r, border_radius=8)
    texte(surf, titre_saisie, dlg.centerx, titre_r.centery,
          FB, C_ACCENT, ancre="center")

    texte(surf, f"Entrer la nouvelle valeur ({DEBIT_MIN} – {DEBIT_MAX}) :",
          dlg.centerx, dlg.y+50, FT, C_GRIS, ancre="midtop")

    champ = pygame.Rect(dlg.centerx-90, dlg.y+76, 180, 38)
    pygame.draw.rect(surf, C_FOND, champ, border_radius=5)
    pygame.draw.rect(surf, C_ACCENT, champ, width=2, border_radius=5)
    texte(surf, valeur_saisie + "▌", champ.centerx, champ.centery,
          FG, C_BLANC, ancre="center")

    if message_erreur:
        texte(surf, message_erreur,
              dlg.centerx, dlg.y+126, FT, C_ROUGE, ancre="midtop")
    else:
        texte(surf, "Entrée : valider    Échap : annuler    A : arrêt d'urgence",
              dlg.centerx, dlg.y+126, FT, C_GRIS, ancre="midtop")

# =============================================================
# Commandes opérateur
# =============================================================
NOMS_DEBIT = {"debit1": "D1", "debit2": "D2", "debit3": "D3"}
TITRES_SAISIE = {
    "debit1": "Modifier DEBIT_1 — Jus orange",
    "debit2": "Modifier DEBIT_2 — Jus pomme",
    "debit3": "Modifier DEBIT_3 — Sortie",
}


def envoyer_commande(action, etat, saisie=None):
    """
    Envoie une commande à l'automate.
    Retourne (succès, message) : le message est affiché à l'opérateur.
    """
    if not etat.get("communication_ok", False):
        return False, "Communication perdue : commande non envoyée"

    if action == "demarrer":
        ok = mb.ecrire_bit(FORC_MAR, True)
        return ok, "Démarrage envoyé" if ok else "Démarrage non transmis à l'automate"

    if action == "arret":
        ok = mb.ecrire_bit(FORC_ARR, True)
        return ok, "Arrêt d'urgence envoyé" if ok else "Arrêt d'urgence NON transmis : réessayer"

    if action == "reset":
        ok = mb.ecrire_bit(FORC_MAR, False) and mb.ecrire_bit(FORC_ARR, False)
        if ok:
            reinitialiser_alarmes()
        return ok, "Reset envoyé" if ok else "Reset non transmis à l'automate"

    if action in NOMS_DEBIT and saisie is not None:
        ok_val, res = valider_debit(saisie)
        if not ok_val:
            return False, res
        adresses = {"debit1": DEBIT_1, "debit2": DEBIT_2, "debit3": DEBIT_3}
        ok = mb.ecrire_registre(adresses[action], res)
        nom = NOMS_DEBIT[action]
        return ok, f"{nom} réglé à {res}" if ok else f"{nom} non transmis à l'automate"

    return False, "Commande inconnue"


def signaler(ok, message):
    global _message
    _message = (message, ok, time.time())


def executer(action, etat):
    """Exécute une action opérateur hors saisie et affiche son résultat."""
    if action == "acquitter":
        nombre = _alarmes.acquitter()
        signaler(True, f"{nombre} alarme(s) acquittée(s)" if nombre else "Aucune alarme à acquitter")
    elif action == "reconnecter":
        ok = mb.tenter_reconnexion()
        signaler(ok, "Reconnecté à l'automate" if ok else "Reconnexion impossible")
    else:
        signaler(*envoyer_commande(action, etat))


# =============================================================
# BOUCLE PRINCIPALE
# =============================================================
TOUCHES = {
    pygame.K_m: "demarrer",
    pygame.K_a: "arret",
    pygame.K_r: "reset",
    pygame.K_k: "acquitter",
    pygame.K_c: "reconnecter",
    pygame.K_1: "debit1", pygame.K_KP1: "debit1",
    pygame.K_2: "debit2", pygame.K_KP2: "debit2",
    pygame.K_3: "debit3", pygame.K_KP3: "debit3",
}
BOUTONS = ("demarrer", "arret", "reset", "acquitter", "reconnecter",
           "debit1", "debit2", "debit3", "quitter")


def main():
    global _running

    print("[Supervision] Connexion Modbus...")
    ok = mb.connecter()
    print("  Connecté" if ok else "  Mode dégradé : automate injoignable")

    gh = GestionnaireHistorique()
    gh.init()

    t = threading.Thread(target=thread_modbus, args=(gh,), daemon=True)
    t.start()

    ecran   = pygame.display.set_mode((LARGEUR, HAUTEUR))
    pygame.display.set_caption(
        f"Supervision — Production de jus — Modbus TCP {mb.adresse_serveur()}")
    horloge = pygame.time.Clock()

    boutons        = {}
    saisie_active  = None
    valeur_saisie  = ""
    message_erreur = ""

    etat_vide = {
        "communication_ok": False, "phase": PHASE_COMM_PERDUE,
        "alarmes": ["COMMUNICATION_PERDUE"],
        "p1": False, "p2": False, "p3": False,
        "niveau": 0, "niveau_pct": 0.0,
        "debit_1": 0, "debit_2": 0, "debit_3": 0,
        "systeme": False, "remplissage": False,
        "embouteillage": False, "forc_mar": False, "forc_arr": False,
        "cycles": 0,
    }

    def declencher(action, etat):
        """Ouvre la saisie d'un débit, quitte, ou exécute directement l'action."""
        nonlocal saisie_active, valeur_saisie, message_erreur
        global _running
        if action == "quitter":
            _running = False
        elif action in NOMS_DEBIT:
            if not etat.get("communication_ok", False):
                signaler(False, "Communication perdue : commande non envoyée")
                return
            saisie_active, valeur_saisie, message_erreur = action, "", ""
        else:
            executer(action, etat)

    while _running:
        horloge.tick(FPS)

        with _verrou:
            etat = dict(_etat_courant) if _etat_courant else etat_vide

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                _running = False

            elif event.type == pygame.KEYDOWN:

                if saisie_active:
                    if event.key == pygame.K_a:
                        # L'arrêt d'urgence reste disponible pendant la saisie
                        executer("arret", etat)
                    elif event.key == pygame.K_ESCAPE:
                        saisie_active, valeur_saisie, message_erreur = None, "", ""
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        ok, message = envoyer_commande(saisie_active, etat, valeur_saisie)
                        if ok:
                            signaler(True, message)
                            saisie_active, valeur_saisie, message_erreur = None, "", ""
                        else:
                            message_erreur = message
                    elif event.key == pygame.K_BACKSPACE:
                        valeur_saisie  = valeur_saisie[:-1]
                        message_erreur = ""
                    elif event.unicode.isdigit() and len(valeur_saisie) < 4:
                        valeur_saisie += event.unicode
                        message_erreur = ""
                elif event.key in (pygame.K_q, pygame.K_ESCAPE):
                    _running = False
                elif event.key in TOUCHES:
                    declencher(TOUCHES[event.key], etat)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not saisie_active:
                for nom in BOUTONS:
                    if nom in boutons and boutons[nom].collidepoint(event.pos):
                        declencher(nom, etat)
                        break

        # Dessin
        ecran.fill(C_FOND)
        draw_entete(ecran, etat)
        draw_procede(ecran, etat)
        draw_modbus(ecran, etat)
        draw_commandes(ecran, etat, boutons)
        draw_alarmes(ecran, etat, boutons)

        if saisie_active:
            draw_saisie(ecran, TITRES_SAISIE[saisie_active], valeur_saisie, message_erreur)

        pygame.display.flip()

    _running = False
    mb.deconnecter()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
