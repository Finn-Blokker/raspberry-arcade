"""
DOOM on the start screen: its menu, its controls screen and the screen behind
the running game. A mixin like the other *_ui files: main.py's App inherits it.

Doom itself is a separate program (Chocolate Doom, see doom_launcher.py): the
arcade starts it, keeps reading the stick and buttons and types them into Doom
as keys, and comes back to the DOOM menu when Doom quits.

Doom has no score, so it has no top 10 (and no SCOREBOARD item).
"""
import math
import sys
import time

import pygame

from common import W, H, WHITE, GOLD, RED
import doom_launcher as dl

ON_PI = sys.platform.startswith("linux")
EMBER = (255, 120, 40)


class DoomUI:
    # ------------------------------------------------------------------
    # Starting and stopping
    # ------------------------------------------------------------------
    def init_doom(self):
        """Called once by App.__init__."""
        self.doom = None                    # the running Doom (doom_launcher.DoomRun)
        self.do_wads = dl.find_wads()       # [(title, path)], best first
        self.do_wad = 0
        self.do_port = dl.find_port()
        self.do_presses = []
        self.do_started = 0.0

    def doom_rescan(self):
        """Look again (the owner may have installed it or added a WAD)."""
        old = self.do_wads[self.do_wad][0] if self.do_wads else None
        self.do_port = dl.find_port()
        self.do_wads = dl.find_wads()
        titles = [t for t, _p in self.do_wads]
        self.do_wad = titles.index(old) if old in titles else 0

    def doom_problem(self):
        """What stops Doom from starting here, as lines for the screen (or [])."""
        if not self.do_port:
            if ON_PI:
                return ["DOOM IS NOT INSTALLED YET", "ON THIS PI RUN ONCE:",
                        "cd ~/picade/main && bash install.sh"]
            return ["DOOM ONLY RUNS ON THE ARCADE PI", "(CHOCOLATE DOOM IS NOT ON",
                    "THIS COMPUTER)"]
        if not self.do_wads:
            return ["NO DOOM GAME FILES FOUND", "ON THIS PI RUN ONCE:",
                    "cd ~/picade/main && bash install.sh"]
        return []

    def start_doom(self):
        if self.doom is not None:
            return
        self.doom_rescan()
        problem = self.doom_problem()
        if problem:
            self.say(problem[0], 5)
            return
        title, path = self.do_wads[self.do_wad]
        run, why = dl.DoomRun.start(path, self.cfg)
        if run is None:
            self.say("DOOM COULD NOT START (SEE main/game.log)", 5)
            return
        self.doom = run
        self.do_presses = []
        self.do_started = time.monotonic()
        self.input.keys_enabled = False     # the keyboard goes straight to Doom
        self.set_state("do_run")

    def doom_finished(self):
        code = self.doom.close()
        ran = time.monotonic() - self.do_started
        self.doom = None
        self.input.keys_enabled = True
        self.input.held.clear()
        self.set_state("do_main", reset=False)
        try:                                # bring the arcade's window to the front
            from pygame._sdl2.video import Window
            Window.from_display_module().focus()
        except Exception:
            pass
        if code and ran < 5:                # stopped by itself right away
            self.say("DOOM STOPPED WITH AN ERROR (SEE main/game.log)", 5)

    def stop_doom(self):
        """The arcade is closing: don't leave Doom running."""
        if getattr(self, "doom", None) is not None:
            self.doom.close()
            self.doom = None

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def doom_menu_label(self, item):
        if item == "GAME":
            name = self.do_wads[self.do_wad][0] if self.do_wads else "NONE"
            return "<  %s  >" % name
        return item

    def handle_do_main(self, presses):
        r = self.menus["do_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        item = self.menus["do_main"].items[idx]
        if kind == "back" or (kind == "ok" and item == "BACK"):
            self.set_state("games", reset=False)
        elif item == "GAME" and kind in ("left", "right", "ok"):
            if self.do_wads:
                step = -1 if kind == "left" else 1
                self.do_wad = (self.do_wad + step) % len(self.do_wads)
        elif kind == "ok" and item == "PLAY":
            self.start_doom()
        elif kind == "ok" and item == "CONTROLS":
            self.set_state("do_help")

    def handle_do_help(self, presses):
        if "button1" in presses or "button2" in presses:
            self.set_state("do_main", reset=False)

    def handle_do_run(self, presses):
        self.do_presses.extend(presses)

    def update_do_run(self, dt):
        if self.doom is None:
            self.set_state("do_main", reset=False)
            return
        presses, self.do_presses = self.do_presses, []
        if self.doom.update(dt / 1000.0, presses, set(self.input.held)):
            self.doom_finished()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _doom_logo(self):
        m = self._menu_assets()
        if "logo_do_main" not in m:
            f = pygame.font.Font(None, 170)
            grad = self._gradient_text(f, "DOOM", (255, 240, 190), (200, 35, 10), 10)
            shadow = self._spaced(f, "DOOM", (40, 0, 0), 10)
            both = pygame.Surface((grad.get_width(), grad.get_height() + 8), pygame.SRCALPHA)
            both.blit(shadow, (0, 8))
            both.blit(grad, (0, 0))
            m["logo_do_main"] = [self._neon(both, (255, 70, 20), 30, 3)]
        return m

    def draw_do_main(self):
        self._doom_logo()
        self.draw_game_menu("do_main", self.menus["do_main"], top=345)
        cx = W // 2
        box = pygame.Rect(36, 610, W - 72, 150)
        problem = self.doom_problem()
        if problem:
            self.draw_glass(box, 14, RED)
        else:
            self.draw_glass(box)
        if problem:
            self.text(problem[0], self.font_small, (255, 110, 120), (cx, box.y + 28), "center")
            for i, line in enumerate(problem[1:]):
                self.text(line, self.font_tiny, WHITE, (cx, box.y + 66 + i * 26), "center")
        else:
            lines = ["B2 : FIRE + OPEN DOORS", "B1 : DOOM MENU  (QUIT GAME = BACK HERE)",
                     "HOLD B1 2 SECONDS : BACK TO THE ARCADE", "NO TOP 10 - DOOM HAS NO SCORE"]
            for i, line in enumerate(lines):
                self.text(line, self.font_tiny, GOLD if i < 3 else (170, 160, 210),
                          (cx, box.y + 26 + i * 32), "center")
        if int(self.cfg.get("rotate", 0)) % 360:
            self.text("THE ARCADE TURNS ITS OWN PICTURE: DOOM WILL BE SIDEWAYS",
                      self.font_tiny, (255, 110, 120), (cx, box.bottom + 18), "center")

    def draw_do_help(self):
        cx = W // 2
        img = self.neon_title("CONTROLS", (255, 70, 20))
        self.screen.blit(img, img.get_rect(center=(cx, 105)))
        rows = [("STICK UP / DOWN", "WALK"), ("STICK LEFT / RIGHT", "TURN"),
                ("BUTTON 2", "FIRE + OPEN DOORS"), ("", "(OK IN DOOM'S MENUS)"),
                ("BUTTON 1", "DOOM'S MENU"), ("", "QUIT GAME = BACK TO ARCADE"),
                ("HOLD BUTTON 1", "BACK TO THE ARCADE"), ("", "(AFTER 2 SECONDS)")]
        self.draw_glass(pygame.Rect(24, 190, W - 48, 470))
        y = 220
        for left, right in rows:
            if left:
                self.text(left, self.font_small, GOLD, (44, y))
            self.text(right, self.font_small, WHITE if left else (170, 160, 210),
                      (W - 44, y), "topright")
            y += 54 if not left else 40
        self.text("DOOM SAVES ITS GAMES ON THIS PI.", self.font_tiny, (190, 180, 230),
                  (cx, 700), "center")
        self.text("NO TOP 10: DOOM HAS NO SCORE.", self.font_tiny, (190, 180, 230),
                  (cx, 726), "center")
        self.text("B1 / B2 : BACK", self.font_tiny, (200, 190, 240), (cx, H - 22), "center")

    def draw_do_run(self):
        cx = W // 2
        img = self.neon_title("DOOM", (255, 70, 20))
        self.screen.blit(img, img.get_rect(center=(cx, 300)))
        self.text("DOOM IS RUNNING", self.font_med, WHITE, (cx, 400), "center")
        stopping = self.doom is not None and self.doom.stopping is not None
        self.text("GOING BACK TO THE ARCADE..." if stopping else
                  "HOLD BUTTON 1 FOR 2 SECONDS TO COME BACK",
                  self.font_small, GOLD, (cx, 450), "center")

    def draw_doom_scene(self, t):
        """Behind the DOOM menu: embers rising from a red glow."""
        scr = self.screen
        for i in range(36):
            speed = 40 + (i * 37) % 70
            x = (i * 97 + int(18 * math.sin(t * 1.3 + i))) % W
            y = 830 - ((t * speed + i * 53) % 560)
            fade = max(0.0, min(1.0, (y - 270) / 300.0))
            col = tuple(int(c * fade) for c in EMBER)
            pygame.draw.rect(scr, col, (x, int(y), 3, 3))

    def draw_doom_icon(self, box, t):
        """Card icon: a dark corridor, something red at the end, a crosshair."""
        scr = self.screen
        x, y, w, h = box.x, box.y, box.w, box.h
        cx, cy = box.centerx, y + h * 45 // 100
        pygame.draw.rect(scr, (30, 22, 20), (x, y, w, h // 2))              # ceiling
        pygame.draw.rect(scr, (52, 40, 30), (x, y + h // 2, w, h - h // 2))  # floor
        far = pygame.Rect(0, 0, w * 30 // 100, h * 30 // 100)
        far.center = (cx, cy)
        for (ax, ay), (bx, by), col in (((x, y), far.topleft, (70, 55, 45)),
                                        ((x + w, y), far.topright, (70, 55, 45)),
                                        ((x, y + h), far.bottomleft, (90, 70, 50)),
                                        ((x + w, y + h), far.bottomright, (90, 70, 50))):
            pygame.draw.line(scr, col, (ax, ay), (bx, by), 2)
        # walls
        pygame.draw.polygon(scr, (60, 46, 38), [(x, y), far.topleft, far.bottomleft, (x, y + h)])
        pygame.draw.polygon(scr, (48, 36, 30), [(x + w, y), far.topright, far.bottomright,
                                               (x + w, y + h)])
        pygame.draw.rect(scr, (12, 8, 8), far)
        # a horned red shape at the end of the corridor
        bob = int(2 * math.sin(t * 5)) if t else 0
        hx, hy = cx, far.centery + bob
        pygame.draw.circle(scr, (190, 30, 20), (hx, hy), 9)
        pygame.draw.polygon(scr, (230, 200, 160), [(hx - 8, hy - 4), (hx - 12, hy - 14), (hx - 4, hy - 7)])
        pygame.draw.polygon(scr, (230, 200, 160), [(hx + 8, hy - 4), (hx + 12, hy - 14), (hx + 4, hy - 7)])
        glow = (255, 230, 80) if not t or int(t * 3) % 2 else (255, 140, 40)
        pygame.draw.circle(scr, glow, (hx - 3, hy - 1), 2)
        pygame.draw.circle(scr, glow, (hx + 3, hy - 1), 2)
        # crosshair, and a flash at the bottom now and then
        pygame.draw.line(scr, (120, 255, 120), (cx - 9, cy + 22), (cx - 3, cy + 22), 2)
        pygame.draw.line(scr, (120, 255, 120), (cx + 3, cy + 22), (cx + 9, cy + 22), 2)
        if t and (t * 2.5) % 1.0 < 0.25:
            pygame.draw.circle(scr, (255, 220, 120), (cx, y + h - 6), 14)
            pygame.draw.circle(scr, (255, 250, 220), (cx, y + h - 6), 7)
        pygame.draw.rect(scr, (90, 90, 100), (cx - 8, y + h - 14, 16, 14))
