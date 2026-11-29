from pyModbusTCP.server import ModbusServer
import pygame
import time
import sys


# ==========================================================
# Configuration Modbus
# ==========================================================
HOST = "127.0.0.1"
PORT = 9502

# ==========================================================
# Adresses Modbus - Coils
# ==========================================================
FORC_MAR = 201
FORC_ARR = 202

SUP_CYC_R = 300
SUP_CYC_V = 301
SUP_CYC_M = 302

SUP_CONV1 = 303
SUP_CONV2 = 304
SUP_CONV3 = 305

# ==========================================================
# Adresses Modbus - Registres
# ==========================================================
DEBIT_1 = 11
DEBIT_2 = 12
DEBIT_3 = 13
SUP_NIV_C = 30

# ==========================================================
# Paramètres du procédé simulé
# ==========================================================
NIVEAU_MIN = 0
NIVEAU_MAX = 10000

DEBIT_MIN = 0
DEBIT_MAX = 500

PERIODE_MIN = 0.02


# ==========================================================
# Fonctions utilitaires Modbus
# ==========================================================
def lire_coil(server, adresse):
    value = server.data_bank.get_coils(adresse, 1)
    if value is None:
        return False
    return bool(value[0])


def ecrire_coil(server, adresse, valeur):
    server.data_bank.set_coils(adresse, [bool(valeur)])


def lire_registre(server, adresse):
    value = server.data_bank.get_holding_registers(adresse, 1)
    if value is None:
        return 0
    return int(value[0])


def ecrire_registre(server, adresse, valeur):
    valeur = int(max(0, min(65535, valeur)))
    server.data_bank.set_holding_registers(adresse, [valeur])


def borner(valeur, minimum, maximum):
    return max(minimum, min(maximum, valeur))


# ==========================================================
# Automate simulé
# ==========================================================
class AutomateJus:
    def __init__(self, server):
        self.server = server

        self.marche = False
        self.phase = "ARRET"
        self.niveau = 0.0

        self.initialiser_modbus()

    def initialiser_modbus(self):
        ecrire_coil(self.server, FORC_MAR, False)
        ecrire_coil(self.server, FORC_ARR, False)

        ecrire_coil(self.server, SUP_CYC_R, False)
        ecrire_coil(self.server, SUP_CYC_V, False)
        ecrire_coil(self.server, SUP_CYC_M, False)

        ecrire_coil(self.server, SUP_CONV1, False)
        ecrire_coil(self.server, SUP_CONV2, False)
        ecrire_coil(self.server, SUP_CONV3, False)

        ecrire_registre(self.server, DEBIT_1, 100)
        ecrire_registre(self.server, DEBIT_2, 100)
        ecrire_registre(self.server, DEBIT_3, 200)
        ecrire_registre(self.server, SUP_NIV_C, 0)

    def lire_debits(self):
        d1 = lire_registre(self.server, DEBIT_1)
        d2 = lire_registre(self.server, DEBIT_2)
        d3 = lire_registre(self.server, DEBIT_3)

        d1 = borner(d1, DEBIT_MIN, DEBIT_MAX)
        d2 = borner(d2, DEBIT_MIN, DEBIT_MAX)
        d3 = borner(d3, DEBIT_MIN, DEBIT_MAX)

        ecrire_registre(self.server, DEBIT_1, d1)
        ecrire_registre(self.server, DEBIT_2, d2)
        ecrire_registre(self.server, DEBIT_3, d3)

        return d1, d2, d3

    def publier_etat_modbus(self):
        remplissage = self.marche and self.phase == "REMPLISSAGE"
        embouteillage = self.marche and self.phase == "EMBOUTEILLAGE"

        ecrire_coil(self.server, SUP_CYC_M, self.marche)
        ecrire_coil(self.server, SUP_CYC_R, remplissage)
        ecrire_coil(self.server, SUP_CYC_V, embouteillage)

        ecrire_coil(self.server, SUP_CONV1, remplissage)
        ecrire_coil(self.server, SUP_CONV2, remplissage)
        ecrire_coil(self.server, SUP_CONV3, embouteillage)

        ecrire_registre(self.server, SUP_NIV_C, int(self.niveau))

    def update(self, dt):
        commande_marche = lire_coil(self.server, FORC_MAR)
        commande_arret = lire_coil(self.server, FORC_ARR)

        debit_1, debit_2, debit_3 = self.lire_debits()

        if commande_arret:
            self.marche = False
            self.phase = "ARRET_URGENCE"

        elif commande_marche and not self.marche:
            self.marche = True

            if self.niveau >= NIVEAU_MAX:
                self.phase = "EMBOUTEILLAGE"
            else:
                self.phase = "REMPLISSAGE"

            # La commande marche est consommée comme une impulsion.
            ecrire_coil(self.server, FORC_MAR, False)

        if self.marche:
            if self.phase == "REMPLISSAGE":
                self.niveau += (debit_1 + debit_2) * dt

                if self.niveau >= NIVEAU_MAX:
                    self.niveau = NIVEAU_MAX
                    self.phase = "EMBOUTEILLAGE"

            elif self.phase == "EMBOUTEILLAGE":
                self.niveau -= debit_3 * dt

                if self.niveau <= NIVEAU_MIN:
                    self.niveau = NIVEAU_MIN
                    self.phase = "REMPLISSAGE"

        else:
            if not commande_arret:
                self.phase = "ARRET"

        self.niveau = borner(self.niveau, NIVEAU_MIN, NIVEAU_MAX)
        self.publier_etat_modbus()

    def start_local(self):
        ecrire_coil(self.server, FORC_MAR, True)

    def arret_urgence_local(self):
        ecrire_coil(self.server, FORC_ARR, True)

    def reset_arret_urgence(self):
        ecrire_coil(self.server, FORC_ARR, False)
        if not self.marche:
            self.phase = "ARRET"
        self.publier_etat_modbus()

    def get_etat(self):
        d1 = lire_registre(self.server, DEBIT_1)
        d2 = lire_registre(self.server, DEBIT_2)
        d3 = lire_registre(self.server, DEBIT_3)

        niveau_pct = self.niveau * 100 / NIVEAU_MAX

        return {
            "phase": self.phase,
            "marche": self.marche,
            "niveau": int(self.niveau),
            "niveau_pct": niveau_pct,
            "debit_1": d1,
            "debit_2": d2,
            "debit_3": d3,

            "forc_mar": lire_coil(self.server, FORC_MAR),
            "forc_arr": lire_coil(self.server, FORC_ARR),

            "sup_cyc_r": lire_coil(self.server, SUP_CYC_R),
            "sup_cyc_v": lire_coil(self.server, SUP_CYC_V),
            "sup_cyc_m": lire_coil(self.server, SUP_CYC_M),

            "sup_conv1": lire_coil(self.server, SUP_CONV1),
            "sup_conv2": lire_coil(self.server, SUP_CONV2),
            "sup_conv3": lire_coil(self.server, SUP_CONV3),
        }


# ==========================================================
# Interface graphique
# ==========================================================
class InterfaceAutomate:
    def __init__(self, automate):
        pygame.init()

        self.automate = automate

        self.width = 1400
        self.height = 820

        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Automate simulé - Production de jus - Modbus TCP")

        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("Arial", 34, bold=True)
        self.font_subtitle = pygame.font.SysFont("Arial", 24, bold=True)
        self.font = pygame.font.SysFont("Arial", 22)
        self.font_small = pygame.font.SysFont("Arial", 18)
        self.font_mono = pygame.font.SysFont("Consolas", 19)

        self.colors = {
            "bg": (235, 242, 250),
            "blue": (25, 82, 140),
            "blue_light": (232, 242, 252),
            "green": (60, 170, 80),
            "green_dark": (30, 120, 50),
            "gray": (210, 215, 220),
            "gray_dark": (90, 90, 90),
            "orange": (255, 178, 65),
            "orange_light": (255, 215, 135),
            "apple": (255, 230, 150),
            "red": (210, 55, 55),
            "white": (255, 255, 255),
            "black": (20, 20, 20),
            "line": (60, 60, 60),
            "warning": (230, 120, 35),
        }

    # ------------------------------------------------------
    # Dessin de base
    # ------------------------------------------------------
    def text(self, txt, x, y, font=None, color=None):
        if font is None:
            font = self.font
        if color is None:
            color = self.colors["black"]

        surface = font.render(str(txt), True, color)
        self.screen.blit(surface, (x, y))

    def rect(self, x, y, w, h, fill, border=None, radius=14, border_width=2):
        pygame.draw.rect(self.screen, fill, (x, y, w, h), border_radius=radius)
        if border is not None:
            pygame.draw.rect(self.screen, border, (x, y, w, h), border_width, border_radius=radius)

    def line(self, start, end, active=False, width=8):
        color = self.colors["green_dark"] if active else (150, 150, 150)
        pygame.draw.line(self.screen, color, start, end, width)
        pygame.draw.circle(self.screen, color, end, width)

    def status_led(self, x, y, active, label):
        color = self.colors["green"] if active else self.colors["gray"]
        pygame.draw.circle(self.screen, color, (x, y), 10)
        pygame.draw.circle(self.screen, self.colors["line"], (x, y), 10, 2)
        self.text(label, x + 18, y - 10, self.font_small)

    def button(self, x, y, w, h, label, fill):
        self.rect(x, y, w, h, fill, border=self.colors["line"], radius=12)
        text_surface = self.font_small.render(label, True, self.colors["black"])
        tx = x + (w - text_surface.get_width()) // 2
        ty = y + (h - text_surface.get_height()) // 2
        self.screen.blit(text_surface, (tx, ty))

    # ------------------------------------------------------
    # Dessin du procédé
    # ------------------------------------------------------
    def draw_pump(self, x, y, label, active):
        color = self.colors["green"] if active else self.colors["gray"]
        state = "ON" if active else "OFF"
        state_color = self.colors["green_dark"] if active else self.colors["gray_dark"]

        pygame.draw.circle(self.screen, color, (x, y), 42)
        pygame.draw.circle(self.screen, self.colors["line"], (x, y), 42, 3)

        self.text(label, x - 20, y - 16, self.font_subtitle)
        self.text(state, x - 18, y + 48, self.font_small, state_color)

    def draw_reservoir(self, x, y, label, color):
        self.rect(x, y, 190, 90, color, border=self.colors["line"], radius=14)
        self.text(label, x + 28, y + 32, self.font)

    def draw_tank(self, x, y, w, h, niveau_pct):
        self.text("Cuve de mélange", x - 10, y - 45, self.font_subtitle)

        self.rect(x, y, w, h, self.colors["white"], border=self.colors["line"], radius=6)

        fill_h = int((h - 8) * niveau_pct / 100)
        fill_x = x + 4
        fill_w = w - 8
        fill_y = y + h - 4 - fill_h

        if fill_h > 0:
            pygame.draw.rect(self.screen, self.colors["orange"], (fill_x, fill_y, fill_w, fill_h))

        pygame.draw.rect(self.screen, self.colors["line"], (x, y, w, h), 3)

        # Graduation
        for p in [0, 25, 50, 75, 100]:
            yy = y + h - int(h * p / 100)
            pygame.draw.line(self.screen, self.colors["gray_dark"], (x + w + 5, yy), (x + w + 18, yy), 2)
            self.text(f"{p}%", x + w + 24, yy - 10, self.font_small, self.colors["gray_dark"])

    def draw_process(self, etat):
        # Coordonnées principales
        x_orange, y_orange = 70, 250
        x_pomme, y_pomme = 550, 250
        x_tank, y_tank = 325, 260
        w_tank, h_tank = 180, 310

        p1 = etat["sup_conv1"]
        p2 = etat["sup_conv2"]
        p3 = etat["sup_conv3"]

        # Réservoirs
        self.draw_reservoir(x_orange, y_orange, "Jus orange", self.colors["orange_light"])
        self.draw_reservoir(x_pomme, y_pomme, "Jus pomme", self.colors["apple"])

        # Cuve
        self.draw_tank(x_tank, y_tank, w_tank, h_tank, etat["niveau_pct"])

        # Pompes
        self.draw_pump(250, 430, "P1", p1)
        self.draw_pump(595, 430, "P2", p2)
        self.draw_pump(415, 695, "P3", p3)

        # Lignes de flux
        self.line((260, 340), (250, 388), p1, width=7)
        self.line((292, 430), (325, 430), p1, width=9)

        self.line((575, 340), (595, 388), p2, width=7)
        self.line((553, 430), (505, 430), p2, width=9)

        self.line((415, 570), (415, 652), p3, width=9)
        self.line((455, 695), (540, 695), p3, width=7)

        # Textes débits et niveau
        self.text(f"D1 = {etat['debit_1']}", 80, 360, self.font_small)
        self.text(f"D2 = {etat['debit_2']}", 600, 360, self.font_small)
        self.text(f"D3 = {etat['debit_3']}", 548, 684, self.font_small)
        self.text("Embouteillage", 548, 710, self.font_small)

        niveau_pct = etat["niveau_pct"]
        self.text(f"{niveau_pct:.1f} %", 372, 590, self.font_subtitle)
        self.text(f"Niveau brut : {etat['niveau']} / {NIVEAU_MAX}", 310, 625, self.font_small)

    # ------------------------------------------------------
    # Dessin panneau de droite
    # ------------------------------------------------------
    def draw_phase_panel(self, etat):
        phase = etat["phase"]

        if phase == "REMPLISSAGE":
            color = (40, 145, 195)
            label = "REMPLISSAGE / MELANGE"
        elif phase == "EMBOUTEILLAGE":
            color = (210, 130, 35)
            label = "EMBOUTEILLAGE"
        elif phase == "ARRET_URGENCE":
            color = self.colors["red"]
            label = "ARRET D'URGENCE"
        elif phase == "ARRET":
            color = self.colors["gray_dark"]
            label = "ARRET"
        else:
            color = self.colors["warning"]
            label = phase

        self.rect(45, 105, 780, 74, self.colors["white"], border=color, radius=14, border_width=3)
        self.text(f"Phase actuelle : {label}", 70, 124, self.font_title, color)

    def draw_modbus_variables(self, etat):
        x, y = 900, 105
        w, h = 445, 570

        self.rect(x, y, w, h, self.colors["white"], border=self.colors["line"], radius=16, border_width=3)
        self.text("Variables Modbus", x + 28, y + 24, self.font_title)

        rows = [
            ("FORC_MAR", FORC_MAR, int(etat["forc_mar"])),
            ("FORC_ARR", FORC_ARR, int(etat["forc_arr"])),
            ("SUP_CYC_R", SUP_CYC_R, int(etat["sup_cyc_r"])),
            ("SUP_CYC_V", SUP_CYC_V, int(etat["sup_cyc_v"])),
            ("SUP_CYC_M", SUP_CYC_M, int(etat["sup_cyc_m"])),
            ("SUP_CONV1", SUP_CONV1, int(etat["sup_conv1"])),
            ("SUP_CONV2", SUP_CONV2, int(etat["sup_conv2"])),
            ("SUP_CONV3", SUP_CONV3, int(etat["sup_conv3"])),
            ("DEBIT_1", DEBIT_1, etat["debit_1"]),
            ("DEBIT_2", DEBIT_2, etat["debit_2"]),
            ("DEBIT_3", DEBIT_3, etat["debit_3"]),
            ("SUP_NIV_C", SUP_NIV_C, etat["niveau"]),
        ]

        yy = y + 86
        for name, adr, val in rows:
            color = self.colors["blue"] if name.startswith("SUP_CYC") else self.colors["black"]
            text = f"{name:<10} adr {adr:<3} = {val}"
            self.text(text, x + 32, yy, self.font_mono, color)
            yy += 38

    def draw_status_panel(self, etat):
        x, y = 900, 700

        if etat["forc_arr"]:
            self.text("ALARME PRIORITAIRE : arrêt d'urgence actif", x, y, self.font, self.colors["red"])
        elif etat["sup_cyc_r"] and etat["sup_cyc_v"]:
            self.text("ALARME : deux phases actives simultanément", x, y, self.font, self.colors["red"])
        else:
            self.text("Aucune alarme prioritaire", x, y, self.font, self.colors["green_dark"])

    def draw_controls(self):
        self.rect(45, 735, 1300, 60, self.colors["white"], border=(190, 200, 210), radius=14)

        self.button(70, 748, 165, 34, "M : Demarrer", (215, 245, 220))
        self.button(250, 748, 180, 34, "A : Arret urgence", (255, 210, 210))
        self.button(445, 748, 165, 34, "R : Reset arret", (230, 235, 245))
        self.button(625, 748, 150, 34, "Q : Quitter", (230, 230, 230))

        self.text("Les commandes peuvent aussi venir d'une supervision Modbus externe.", 815, 756, self.font_small, self.colors["gray_dark"])

    # ------------------------------------------------------
    # Boucle interface
    # ------------------------------------------------------
    def draw(self):
        etat = self.automate.get_etat()

        self.screen.fill(self.colors["bg"])

        self.text("Automate simulé - Unité de production de jus", 45, 35, self.font_title, self.colors["blue"])
        self.text(f"Serveur Modbus TCP : {HOST}:{PORT}", 47, 74, self.font, self.colors["gray_dark"])

        self.draw_phase_panel(etat)
        self.draw_process(etat)
        self.draw_modbus_variables(etat)
        self.draw_status_panel(etat)
        self.draw_controls()

        pygame.display.flip()

    def run(self):
        last_time = time.time()
        running = True

        while running:
            now = time.time()
            dt = max(PERIODE_MIN, now - last_time)
            last_time = now

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        running = False

                    elif event.key == pygame.K_m:
                        self.automate.start_local()

                    elif event.key == pygame.K_a:
                        self.automate.arret_urgence_local()

                    elif event.key == pygame.K_r:
                        self.automate.reset_arret_urgence()

            self.automate.update(dt)
            self.draw()
            self.clock.tick(30)

        pygame.quit()


# ==========================================================
# Programme principal
# ==========================================================
def main():
    server = ModbusServer(
        host=HOST,
        port=PORT,
        no_block=True
    )

    try:
        server.start()
        print(f"Serveur Modbus lancé sur {HOST}:{PORT}")
        print("Interface graphique lancée.")
        print("Touches : M démarrer | A arrêt urgence | R reset arrêt | Q quitter")

        automate = AutomateJus(server)
        interface = InterfaceAutomate(automate)
        interface.run()

    except OSError:
        print("Erreur : impossible de lancer le serveur Modbus.")
        print("Le port 9502 est peut-être déjà utilisé par ClassicLadder ou par un autre script Python.")

    except KeyboardInterrupt:
        print("\nArrêt demandé par l'utilisateur.")

    finally:
        server.stop()
        print("Serveur Modbus arrêté.")


if __name__ == "__main__":
    main()
    