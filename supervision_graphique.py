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
from src.alarmes import verifier_alarmes, reinitialiser_alarmes
from src.historique import GestionnaireHistorique
from src.constantes import (
    FORC_MAR, FORC_ARR,
    DEBIT_1, DEBIT_2, DEBIT_3,
    NIVEAU_MAX,
    PHASE_ARRET, PHASE_REMPLISSAGE, PHASE_EMBOUTEILLAGE,
    PHASE_ARRET_URGENCE, PHASE_INCOHERENT, PHASE_COMM_PERDUE
)

def nom_fichier_historique():
    """Génère un nom de fichier unique avec la date et l'heure."""
    return f"historique_{datetime.now().strftime('%Y-%m-%d_%Hh%M')}.csv"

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

def thread_modbus(gh):
    global _etat_courant, _running, _compteur_cycles, _phase_precedente
    while _running:
        etat = lire_etat()
        etat["alarmes"] = verifier_alarmes(etat)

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
    texte(surf, "Serveur Modbus TCP : 127.0.0.1:9502",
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

    texte(surf, "Modifier les débits (0 – 500) :",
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

    texte(surf, "Clavier : M  A  R  1  2  3  Q",
          zone.x+14, zone.y+218, FT2, C_GRIS_FONCE)

    if not comm:
        b_rec = pygame.Rect(zone.x+10, zone.y+240, zone.w-20, 30)
        pygame.draw.rect(surf, (40, 20, 60), b_rec, border_radius=5)
        pygame.draw.rect(surf, C_ROUGE, b_rec, width=1, border_radius=5)
        texte(surf, "↺  Reconnecter", b_rec.centerx, b_rec.centery,
              FB, C_ROUGE, ancre="center")
        boutons["reconnecter"] = b_rec
    else:
        boutons.pop("reconnecter", None)

# =============================================================
# ALARMES
# =============================================================
def draw_alarmes(surf, etat):
    zone = pygame.Rect(880, 96, 312, 616)
    panneau(surf, zone, C_PANNEAU2)

    alarmes  = etat.get("alarmes", [])
    c_titre  = C_ROUGE if alarmes else C_ACCENT2
    pygame.draw.rect(surf, c_titre,
                     pygame.Rect(880, 96, 4, 616), border_radius=2)

    texte(surf, f"Alarmes  ({len(alarmes)})",
          zone.x+14, zone.y+10, FB, c_titre)

    if not alarmes:
        pygame.draw.circle(surf, C_VERT_FONCE,
                           (zone.centerx, zone.centery-40), 32)
        pygame.draw.circle(surf, C_ACCENT2,
                           (zone.centerx, zone.centery-40), 32, width=2)
        texte(surf, "✓", zone.centerx, zone.centery-40,
              FG, C_ACCENT2, ancre="center")
        texte(surf, "Aucune alarme active",
              zone.centerx, zone.centery+4,
              FM, C_ACCENT2, ancre="midtop")
        texte(surf, "Système nominal",
              zone.centerx, zone.centery+28,
              FT, C_GRIS, ancre="midtop")
    else:
        y = zone.y + 40
        for alm in alarmes:
            r_alm = pygame.Rect(zone.x+8, y, zone.w-16, 36)
            pygame.draw.rect(surf, C_ROUGE_FONCE, r_alm, border_radius=5)
            pygame.draw.rect(surf, C_ROUGE, r_alm, width=1, border_radius=5)
            texte(surf, f"⚠  {alm.replace('_',' ')}",
                  r_alm.x+10, r_alm.centery, FT, C_ROUGE, ancre="midleft")
            y += 44
            if y > zone.bottom - 50:
                break

    pygame.draw.line(surf, C_BORDURE,
                     (zone.x+10, zone.bottom-52),
                     (zone.right-10, zone.bottom-52), 1)
    msg = "⚠ ALARME PRIORITAIRE" if alarmes else "● Surveillance active"
    mc  = C_ROUGE if alarmes else C_ACCENT2
    texte(surf, msg, zone.centerx, zone.bottom-38,
          FM, mc, ancre="midtop")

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

    texte(surf, "Entrer la nouvelle valeur (0 – 500) :",
          dlg.centerx, dlg.y+50, FT, C_GRIS, ancre="midtop")

    champ = pygame.Rect(dlg.centerx-90, dlg.y+76, 180, 38)
    pygame.draw.rect(surf, C_FOND, champ, border_radius=5)
    pygame.draw.rect(surf, C_ACCENT, champ, width=2, border_radius=5)
    texte(surf, valeur_saisie + "▌", champ.centerx, champ.centery,
          FG, C_BLANC, ancre="center")

    if message_erreur:
        texte(surf, f"✗  {message_erreur}",
              dlg.centerx, dlg.y+126, FT, C_ROUGE, ancre="midtop")
    else:
        texte(surf, "↵ Entrée : valider      Échap : annuler",
              dlg.centerx, dlg.y+126, FT, C_GRIS, ancre="midtop")

# =============================================================
# Commandes Modbus
# =============================================================
def envoyer_commande(action, etat, saisie=None):
    if not etat.get("communication_ok", False):
        return "Communication perdue — commande bloquée"

    if action == "demarrer":
        ok = mb.ecrire_bit(FORC_MAR, True)
        return None if ok else "Échec commande DÉMARRER"

    elif action == "arret":
        ok = mb.ecrire_bit(FORC_ARR, True)
        return None if ok else "Échec commande ARRÊT"

    elif action == "reset":
        mb.ecrire_bit(FORC_MAR, False)
        ok = mb.ecrire_bit(FORC_ARR, False)
        reinitialiser_alarmes()
        return None if ok else "Échec commande RESET"

    elif action in ("debit1", "debit2", "debit3") and saisie is not None:
        ok_val, res = valider_debit(saisie)
        if not ok_val:
            return res
        adresses = {"debit1": DEBIT_1, "debit2": DEBIT_2, "debit3": DEBIT_3}
        ok = mb.ecrire_registre(adresses[action], res)
        return None if ok else "Échec écriture débit"

    return None

# =============================================================
# BOUCLE PRINCIPALE
# =============================================================
def main():
    global _running

    print("[Supervision] Connexion Modbus...")
    ok = mb.connecter()
    print("  ✓ Connecté" if ok else "  ✗ Mode dégradé")

    gh = GestionnaireHistorique(intervalle=1.0)
    gh._fichier = nom_fichier_historique()
    gh.init()

    t = threading.Thread(target=thread_modbus, args=(gh,), daemon=True)
    t.start()

    ecran   = pygame.display.set_mode((LARGEUR, HAUTEUR))
    pygame.display.set_caption(
        "Supervision — Production de jus — Modbus TCP 127.0.0.1:9502")
    horloge = pygame.time.Clock()

    boutons        = {}
    saisie_active  = None
    valeur_saisie  = ""
    message_erreur = ""
    titre_saisie   = ""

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

    while _running:
        horloge.tick(FPS)

        with _verrou:
            etat = dict(_etat_courant) if _etat_courant else etat_vide

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                _running = False

            elif event.type == pygame.KEYDOWN:

                if saisie_active:
                    if event.key == pygame.K_ESCAPE:
                        saisie_active  = None
                        valeur_saisie  = ""
                        message_erreur = ""
                    elif event.key == pygame.K_RETURN:
                        err = envoyer_commande(saisie_active, etat, valeur_saisie)
                        if err:
                            message_erreur = err
                        else:
                            saisie_active  = None
                            valeur_saisie  = ""
                            message_erreur = ""
                    elif event.key == pygame.K_BACKSPACE:
                        valeur_saisie  = valeur_saisie[:-1]
                        message_erreur = ""
                    elif event.unicode.isprintable():
                        valeur_saisie += event.unicode
                        message_erreur = ""
                else:
                    k = event.key
                    if k in (pygame.K_q, pygame.K_ESCAPE):
                        _running = False
                    elif k == pygame.K_m:
                        envoyer_commande("demarrer", etat)
                    elif k == pygame.K_a:
                        envoyer_commande("arret", etat)
                    elif k == pygame.K_r:
                        envoyer_commande("reset", etat)
                    elif k == pygame.K_c:
                        mb.tenter_reconnexion()
                    elif k in (pygame.K_1, pygame.K_KP1):
                        saisie_active  = "debit1"
                        titre_saisie   = "Modifier DEBIT_1 — Jus orange"
                        valeur_saisie  = ""
                        message_erreur = ""
                    elif k in (pygame.K_2, pygame.K_KP2):
                        saisie_active  = "debit2"
                        titre_saisie   = "Modifier DEBIT_2 — Jus pomme"
                        valeur_saisie  = ""
                        message_erreur = ""
                    elif k in (pygame.K_3, pygame.K_KP3):
                        saisie_active  = "debit3"
                        titre_saisie   = "Modifier DEBIT_3 — Sortie"
                        valeur_saisie  = ""
                        message_erreur = ""

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if not saisie_active:
                    if boutons.get("demarrer",    pygame.Rect(0,0,0,0)).collidepoint(pos):
                        envoyer_commande("demarrer", etat)
                    elif boutons.get("arret",     pygame.Rect(0,0,0,0)).collidepoint(pos):
                        envoyer_commande("arret", etat)
                    elif boutons.get("reset",     pygame.Rect(0,0,0,0)).collidepoint(pos):
                        envoyer_commande("reset", etat)
                    elif boutons.get("quitter",   pygame.Rect(0,0,0,0)).collidepoint(pos):
                        _running = False
                    elif boutons.get("reconnecter", pygame.Rect(0,0,0,0)).collidepoint(pos):
                        mb.tenter_reconnexion()
                    elif boutons.get("debit1",    pygame.Rect(0,0,0,0)).collidepoint(pos):
                        saisie_active  = "debit1"
                        titre_saisie   = "Modifier DEBIT_1 — Jus orange"
                        valeur_saisie  = ""
                        message_erreur = ""
                    elif boutons.get("debit2",    pygame.Rect(0,0,0,0)).collidepoint(pos):
                        saisie_active  = "debit2"
                        titre_saisie   = "Modifier DEBIT_2 — Jus pomme"
                        valeur_saisie  = ""
                        message_erreur = ""
                    elif boutons.get("debit3",    pygame.Rect(0,0,0,0)).collidepoint(pos):
                        saisie_active  = "debit3"
                        titre_saisie   = "Modifier DEBIT_3 — Sortie"
                        valeur_saisie  = ""
                        message_erreur = ""

        # Dessin
        ecran.fill(C_FOND)
        draw_entete(ecran, etat)
        draw_procede(ecran, etat)
        draw_modbus(ecran, etat)
        draw_commandes(ecran, etat, boutons)
        draw_alarmes(ecran, etat)

        if saisie_active:
            draw_saisie(ecran, titre_saisie, valeur_saisie, message_erreur)

        pygame.display.flip()

    _running = False
    mb.deconnecter()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
