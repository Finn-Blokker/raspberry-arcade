"""
Screens, menus and drawing for Star Critters (the monster-catching game).
This is a mixin like the other *_ui files: main.py's App inherits from it.

Controls:
    map      stick = walk, B1 = menu
    battle   stick = choose, B2 = OK (and skip the text), B1 = back / menu
"""
import math
import time

import pygame

import critters as cr
from common import W, H, WHITE, GOLD, RED, GREEN

TILE = 36
MAP_Y = H - cr.MAP_H * TILE          # the map sits at the bottom, the HUD above it
STEP_MS = 165                        # time to walk one tile
TEXT_MS = 1700                       # battle text moves on by itself after this
FLASH_MS = 600                       # the flash when a battle starts

TYPE_COLS = {"FIRE": (240, 110, 50), "LEAF": (90, 190, 90), "WATER": (70, 140, 240),
             "VOLT": (240, 210, 60), "ROCK": (170, 140, 100), "STAR": (220, 150, 240)}
STARTER_TEXT = {"EMBERPUP": "BRAVE AND QUICK - BURNS LEAF CRITTERS",
                "SPROUTLE": "TOUGH SHELL - GROWS OVER WATER AND ROCK",
                "DRIPFIN": "CALM AND STRONG - PUTS OUT FIRE"}

# Pixel art, 12 x 12. 1 = body, 2 = dark, 3 = accent, k = black, w = white.
ART = {
    "EMBERPUP": ["....3....3..", "...313..313.", "...11111111.", "..1111111111",
                 "..11kw11kw11", "..1111111111", "...11122111.", "....111111..",
                 "..2111111112", ".21111111123", ".2112..2112.", "..22....22.."],
    "SPROUTLE": [".....3.3....", "......3.....", ".....222....", "...2222222..",
                 "..232232232.", ".22222222222", ".1111111111.", "11kw1111kw11",
                 "111111111111", ".111222111..", "..11....11..", "..22....22.."],
    "DRIPFIN":  ["............", "......33....", ".....3113...", "...1111111..",
                 "..111111111.", ".1kw11111111", ".11111111113", "..111122113.",
                 "...1111113..", "....2222.3..", "......22....", "............"],
    "ZAPBUG":   ["..k......k..", "...k....k...", "....1111....", "..33111133..",
                 ".3331111333.", ".331kw1kw13.", "..31111113..", "...122221...",
                 "...111111...", "..2.1..1.2..", ".2..2..2..2.", "............"],
    "PEBBLIT":  ["............", "....2222....", "...211112...", "..21111112..",
                 ".2111111112.", ".21kw11kw12.", ".2111111112.", ".2113333112.",
                 "..21111112..", "...222222...", "..22....22..", "............"],
    "FLUFFLE":  ["...3....3...", "..313..313..", "..11111111..", ".1111111111.",
                 "111kw11kw111", "111111111111", "111113311111", ".1111111111.",
                 "..11111111..", "...222222...", "..22....22..", "............"],
}
CREST = ".3..3..3..3."                     # evolved critters get spikes on top
PALETTES = {
    "EMBERPUP": ((240, 120, 50), (170, 60, 30), (255, 220, 90)),
    "BLAZEHOUND": ((210, 50, 40), (120, 25, 25), (255, 190, 60)),
    "SPROUTLE": ((120, 200, 110), (60, 120, 60), (230, 90, 140)),
    "THORNBACK": ((70, 160, 80), (40, 90, 40), (250, 210, 80)),
    "DRIPFIN": ((80, 160, 240), (40, 80, 160), (180, 230, 255)),
    "TIDESHARK": ((40, 90, 200), (20, 40, 110), (120, 240, 255)),
    "ZAPBUG": ((250, 220, 70), (170, 130, 30), (140, 200, 255)),
    "VOLTWING": ((255, 180, 40), (150, 90, 20), (90, 140, 255)),
    "PEBBLIT": ((160, 150, 140), (95, 85, 80), (200, 120, 90)),
    "CRAGMAW": ((120, 105, 100), (60, 50, 50), (240, 120, 60)),
    "FLUFFLE": ((240, 200, 240), (170, 120, 190), (255, 150, 190)),
    "NOVAFLUFF": ((190, 150, 250), (100, 70, 170), (255, 230, 120)),
}
BASE_OF = {s["evolve"]: n for n, s in cr.SPECIES.items() if "evolve" in s}


def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def art_rows(species):
    base = BASE_OF.get(species)
    if base:
        return [CREST] + ART[base][1:]
    return ART[species]


class CrittersUI:
    # ------------------------------------------------------------------
    # Flow
    # ------------------------------------------------------------------
    def start_critters(self):
        self.game = cr.StarCritters()
        self.cr_sel = 0                     # starter pick / battle menu choice
        self.cr_menu = "root"               # battle menu: root, fight, team
        self.cr_walk = 0.0                  # ms left of the walking animation
        self.cr_from = (0, 0)
        self.cr_msg_age = 0.0
        self.cr_note_age = 0.0
        self.cr_flash = 0.0
        self.cr_presses = []
        self.cr_team_sel = 0
        self.set_state("cr_play")

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def handle_cr_main(self, presses):
        r = self.menus["cr_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 2):
            self.set_state("games", reset=False)
        elif kind == "ok" and idx == 0:
            self.start_critters()
        elif kind == "ok" and idx == 1:
            self.show_scores("cr_main", game="critters")

    def handle_cr_play(self, presses):
        g = self.game
        in_submenu = g.phase == "battle" and self.cr_menu != "root"   # there B1 = back
        if "button1" in presses and not in_submenu:
            self.set_state("cr_pause")
            return
        self.cr_presses.extend(presses)

    def handle_cr_pause(self, presses):
        r = self.menus["cr_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state("cr_play")
        elif kind == "ok" and idx == 1:
            if self.game.team:
                self.cr_team_sel = 0
                self.set_state("cr_team")
        elif kind == "ok" and idx == 2:
            self.start_critters()
        elif kind == "ok" and idx == 3:
            self.show_scores("cr_pause", game="critters")
        elif kind == "ok" and idx == 4:
            self.set_state("cr_main")

    def handle_cr_team(self, presses):
        team = self.game.team
        for a in presses:
            if a == "up":
                self.cr_team_sel = (self.cr_team_sel - 1) % len(team)
            elif a == "down":
                self.cr_team_sel = (self.cr_team_sel + 1) % len(team)
            elif a == "button2":
                self.game.make_lead(self.cr_team_sel)
                self.cr_team_sel = 0
            elif a == "button1":
                self.set_state("cr_pause", reset=False)

    def handle_cr_over(self, presses):
        r = self.menus["cr_over"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok" and idx == 0:
            self.start_critters()
        elif kind == "ok" and idx == 1:
            self.show_scores("cr_over", game="critters")
        elif kind == "back" or (kind == "ok" and idx == 2):
            self.set_state("cr_main")

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update_cr_play(self, dt):
        g = self.game
        presses, self.cr_presses = self.cr_presses, []
        self.cr_flash = max(0.0, self.cr_flash - dt)
        if g.notes:
            self.cr_note_age += dt
            if self.cr_note_age > 1800:
                g.notes.pop(0)
                self.cr_note_age = 0.0
        if g.phase == "starter":
            for a in presses:
                if a == "up":
                    self.cr_sel = (self.cr_sel - 1) % len(cr.STARTERS)
                elif a == "down":
                    self.cr_sel = (self.cr_sel + 1) % len(cr.STARTERS)
                elif a == "button2":
                    g.pick_starter(self.cr_sel)
                    self.cr_note_age = 0.0
                    return
        elif g.phase == "world":
            self.cr_update_world(dt, presses)
        elif g.phase == "battle":
            self.cr_update_battle(dt, presses)

    def cr_update_world(self, dt, presses):
        g = self.game
        self.cr_walk = max(0.0, self.cr_walk - dt)
        if self.cr_walk > 0:
            return
        dirs = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
        want = next((dirs[a] for a in presses if a in dirs), None)
        if want is None:
            want = next((d for a, d in dirs.items() if a in self.input.held), None)
        if want is None:
            return
        before, zone = (g.px, g.py), g.zone
        if g.step(*want) and g.zone == zone:
            self.cr_from = before
            self.cr_walk = STEP_MS
        if g.phase == "battle":
            self.cr_battle_begins()

    def cr_battle_begins(self):
        self.cr_flash = FLASH_MS
        self.cr_menu = "root"
        self.cr_sel = 0
        self.cr_msg_age = 0.0
        self.cr_walk = 0.0

    def cr_update_battle(self, dt, presses):
        g = self.game
        b = g.battle
        if self.cr_flash > 0:
            return
        if b.log:                                   # showing the story of the turn
            self.cr_msg_age += dt
            if "button2" in presses or self.cr_msg_age > TEXT_MS:
                b.log.pop(0)
                self.cr_msg_age = 0.0
            if not b.log and b.result:
                g.end_battle()
                self.cr_walk = 0.0
                if g.game_over:
                    self.finish_run("critters", g, g.caught, g.zone, "cr_over")
            return
        options = self.cr_options()
        for a in presses:
            n = len(options)
            if self.cr_menu == "team":
                if a == "up":
                    self.cr_sel = (self.cr_sel - 1) % n
                elif a == "down":
                    self.cr_sel = (self.cr_sel + 1) % n
            else:                                   # 2 x 2 grid
                if a in ("up", "down"):
                    self.cr_sel = (self.cr_sel + 2) % 4
                elif a in ("left", "right"):
                    self.cr_sel = self.cr_sel ^ 1
                self.cr_sel = min(self.cr_sel, n - 1)
            if a == "button1" and self.cr_menu != "root":
                self.cr_menu, self.cr_sel = "root", 0 if self.cr_menu == "fight" else 2
            elif a == "button2":
                self.cr_choose(options[self.cr_sel])
                return

    def cr_options(self):
        b = self.game.battle
        if self.cr_menu == "fight":
            return [("move", m) for m in b.me.moves] + [("back", None)]
        if self.cr_menu == "team":
            return [("swap", i) for i in range(len(self.game.team))] + [("back", None)]
        return [("fight", None), ("catch", None), ("team", None), ("run", None)]

    def cr_choose(self, option):
        b = self.game.battle
        kind, arg = option
        self.cr_msg_age = 0.0
        if kind == "fight":
            self.cr_menu, self.cr_sel = "fight", 0
        elif kind == "team":
            self.cr_menu, self.cr_sel = "team", 0
        elif kind == "back":
            self.cr_menu, self.cr_sel = "root", 0
        elif kind == "move":
            b.fight(b.me.moves.index(arg))
            self.cr_menu, self.cr_sel = "root", 0
        elif kind == "swap":
            c = self.game.team[arg]
            if arg == b.mi or c.fainted:
                return
            b.swap(arg)
            self.cr_menu, self.cr_sel = "root", 0
        elif kind == "catch":
            b.catch()
        elif kind == "run":
            b.run()

    # ------------------------------------------------------------------
    # Pixel art
    # ------------------------------------------------------------------
    def critter_sprite(self, species, size, flip=False, white=False):
        cache = self.__dict__.setdefault("_cr_sprites", {})
        key = (species, size, flip, white)
        img = cache.get(key)
        if img is None:
            pal = PALETTES[species]
            cols = {"1": pal[0], "2": pal[1], "3": pal[2], "k": (20, 20, 30), "w": (250, 250, 255)}
            small = pygame.Surface((12, 12), pygame.SRCALPHA)
            for y, row in enumerate(art_rows(species)):
                for x, ch in enumerate(row[:12]):
                    if ch in cols:
                        small.set_at((x, y), (255, 255, 255) if white else cols[ch])
            img = pygame.transform.scale(small, (size, size))
            if flip:
                img = pygame.transform.flip(img, True, False)
            cache[key] = img
        return img

    def cr_type_badge(self, typ, x, y, anchor="topleft"):
        img = self.font_tiny.render(typ, True, (20, 20, 30))
        box = img.get_rect()
        box.inflate_ip(14, 6)
        setattr(box, anchor, (x, y))
        pygame.draw.rect(self.screen, TYPE_COLS[typ], box, border_radius=8)
        self.screen.blit(img, img.get_rect(center=box.center))
        return box

    def cr_hp_bar(self, rect, hp, maxhp):
        frac = max(0.0, min(1.0, hp / float(maxhp)))
        col = GREEN if frac > 0.5 else GOLD if frac > 0.2 else RED
        pygame.draw.rect(self.screen, (25, 25, 40), rect, border_radius=5)
        if frac > 0:
            pygame.draw.rect(self.screen, col, (rect.x, rect.y, max(4, int(rect.w * frac)), rect.h),
                             border_radius=5)
        pygame.draw.rect(self.screen, (200, 200, 220), rect, 1, border_radius=5)

    def cr_orb(self, cx, cy, r, wobble=0.0):
        scr = self.screen
        pygame.draw.circle(scr, (40, 30, 80), (cx, cy), r + 2)
        pygame.draw.circle(scr, (90, 70, 200), (cx, cy), r)
        pygame.draw.circle(scr, (255, 215, 80), (cx, cy), r, max(2, r // 5))
        a = wobble
        for k in range(5):                          # a little star in the middle
            ang = a + k * math.tau / 5
            pygame.draw.line(scr, (255, 245, 200), (cx, cy),
                             (cx + int(math.cos(ang) * r * 0.55), cy + int(math.sin(ang) * r * 0.55)), 2)
        pygame.draw.circle(scr, (255, 255, 255), (cx - r // 3, cy - r // 3), max(2, r // 5))

    def cr_wrap(self, text, font, width):
        lines, line = [], ""
        for word in text.split():
            test = (line + " " + word).strip()
            if font.size(test)[0] > width and line:
                lines.append(line)
                line = word
            else:
                line = test
        if line:
            lines.append(line)
        return lines

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def _cr_logo(self):
        m = self._menu_assets()
        if "logo_cr_main" not in m:
            f = pygame.font.Font(None, 118)
            words = []
            for word, top, bottom, glow in (("STAR", (255, 252, 220), (255, 190, 50), (255, 120, 200)),
                                            ("CRITTERS", (230, 255, 230), (90, 210, 120), (80, 220, 255))):
                grad = self._gradient_text(f, word, top, bottom, 4)
                shadow = self._spaced(f, word, (40, 0, 50), 4)
                both = pygame.Surface((grad.get_width(), grad.get_height() + 6), pygame.SRCALPHA)
                both.blit(shadow, (0, 6))
                both.blit(grad, (0, 0))
                words.append(self._neon(both, glow, 26, 3))
            m["logo_cr_main"] = words
        return m

    def draw_cr_main(self):
        self._cr_logo()
        self.draw_game_menu("cr_main", self.menus["cr_main"], top=380)

    def draw_cr_play(self):
        g = self.game
        if g.phase == "starter":
            self.cr_draw_starter()
        elif g.phase == "battle" and g.battle is not None:
            if self.cr_flash > 0:
                self.cr_draw_world()
                self.cr_draw_flash()
            else:
                self.cr_draw_battle()
        else:
            self.cr_draw_world()

    def draw_cr_pause(self):
        self.draw_cr_play()
        self.screen.blit(self.overlay, (0, 0))
        g = self.game
        self.draw_menu(self.menus["cr_pause"], "PAUSED",
                       lines=["ZONE %d   SCORE %d" % (max(1, g.zone), g.score)], top=290)

    def draw_cr_over(self):
        self.cr_draw_world()
        self.screen.blit(self.overlay, (0, 0))
        g = self.game
        self.draw_menu(self.menus["cr_over"], "GAME OVER",
                       lines=["SCORE  %d" % g.score,
                              "ZONE %d  -  %d CAUGHT  -  %d WINS" % (g.zone, g.caught, g.wins)],
                       top=360)

    def draw_cr_team(self):
        self.draw_cr_play()
        self.screen.blit(self.overlay, (0, 0))
        cx = W // 2
        img = self.neon_title("YOUR TEAM", (90, 210, 120))
        self.screen.blit(img, img.get_rect(center=(cx, 90)))
        for i, c in enumerate(self.game.team):
            self.cr_team_row(c, i, 160 + i * 108, i == self.cr_team_sel, lead=i == 0)
        self.text("B2 : PUT IN FRONT     B1 : BACK", self.font_tiny, (200, 190, 240),
                  (cx, H - 22), "center")

    def cr_team_row(self, c, i, y, sel, lead=False, active=False, h=96):
        rect = pygame.Rect(30, y, W - 60, h)
        self.draw_glass(rect, 14, None if sel else (55, 45, 100))
        if sel:
            self.draw_neon_frame(rect, 3, 14)
        size = h - 16
        spr = self.critter_sprite(c.species, size)
        if c.fainted:
            spr = spr.copy()
            spr.set_alpha(90)
        self.screen.blit(spr, (rect.x + 10, rect.y + 8))
        tx = rect.x + size + 24
        self.text(c.species, self.font_small, WHITE if not c.fainted else (140, 130, 160),
                  (tx, rect.y + 10))
        self.text("LV %d" % c.level, self.font_tiny, GOLD, (rect.right - 14, rect.y + 12), "topright")
        bar_y = rect.y + h // 2 + (2 if h > 70 else -2)
        self.cr_hp_bar(pygame.Rect(tx, bar_y, rect.right - tx - 110, 12), c.hp, c.maxhp)
        self.text("%d/%d" % (c.hp, c.maxhp), self.font_tiny, WHITE, (rect.right - 14, bar_y - 3),
                  "topright")
        tag = "FAINTED" if c.fainted else "IN BATTLE" if active else "LEAD" if lead else ""
        badge = self.cr_type_badge(c.type, tx, rect.bottom - 26) if h > 70 else None
        if tag:
            self.text(tag, self.font_tiny, RED if c.fainted else (120, 220, 255),
                      ((badge.right + 12) if badge else tx + 150, rect.bottom - (24 if h > 70 else 20)))

    # -- choosing a starter
    def cr_draw_starter(self):
        cx = W // 2
        t = time.monotonic()
        self.draw_backdrop(grid=True)
        img = self.neon_title("CHOOSE YOUR", (90, 210, 120), 64)
        self.screen.blit(img, img.get_rect(center=(cx, 70)))
        img = self.neon_title("FIRST CRITTER", (255, 190, 50), 64)
        self.screen.blit(img, img.get_rect(center=(cx, 130)))
        for i, name in enumerate(cr.STARTERS):
            sel = i == self.cr_sel
            rect = pygame.Rect(30, 190 + i * 210, W - 60, 190)
            self.draw_glass(rect, 18, None if sel else (55, 45, 100))
            if sel:
                self.draw_neon_frame(rect, 3, 18)
            hop = int(abs(math.sin(t * 5)) * 10) if sel else 0
            self.screen.blit(self.critter_sprite(name, 144), (rect.x + 14, rect.y + 22 - hop))
            tx = rect.x + 176
            self.text(name, self.font_big, WHITE if sel else (195, 190, 225), (tx, rect.y + 24))
            self.cr_type_badge(cr.SPECIES[name]["type"], tx, rect.y + 80)
            for k, line in enumerate(self.cr_wrap(STARTER_TEXT[name], self.font_small, rect.right - tx - 14)):
                self.text(line, self.font_small, GOLD if sel else (150, 130, 80),
                          (tx, rect.y + 116 + k * 26))
        self.text("UP / DOWN : CHOOSE     B2 : PICK", self.font_tiny, (200, 190, 240),
                  (cx, H - 22), "center")

    # -- the map
    def cr_map_layer(self):
        """The ground, trees, rocks and water of this zone (made once per zone)."""
        g = self.game
        key = (id(g.grid), g.zone, g.heal_used)
        cache = self.__dict__.get("_cr_map")
        if cache and cache[0] == key:
            return cache[1]
        surf = pygame.Surface((W, cr.MAP_H * TILE)).convert()
        hue = (g.zone * 47) % 360                    # every zone a slightly different ground
        base = _mix((70, 150, 80), (150, 120, 70), (math.sin(math.radians(hue)) + 1) / 4)
        for y in range(cr.MAP_H):
            for x in range(cr.MAP_W):
                self.cr_draw_tile(surf, g.grid[y][x], x * TILE, y * TILE, base, (x * 7 + y * 13) % 5)
        self.__dict__["_cr_map"] = (key, surf)
        return surf

    def cr_draw_tile(self, surf, ch, px, py, base, n):
        r = pygame.Rect(px, py, TILE, TILE)
        pygame.draw.rect(surf, base, r)
        dark = _mix(base, (0, 0, 0), 0.2)
        for k in range(3):                           # little specks in the grass
            pygame.draw.rect(surf, dark, (px + (n * 7 + k * 11) % 30 + 2, py + (n * 5 + k * 13) % 30 + 2, 2, 2))
        if ch == '"':
            tall = _mix(base, (20, 90, 40), 0.55)
            light = _mix(base, (150, 230, 140), 0.35)
            for k in range(4):
                bx = px + 4 + k * 8 + (n % 3)
                pygame.draw.polygon(surf, tall, [(bx, py + TILE - 3), (bx + 4, py + 6 + k % 2 * 4),
                                                 (bx + 8, py + TILE - 3)])
                pygame.draw.line(surf, light, (bx + 4, py + 9 + k % 2 * 4), (bx + 4, py + TILE - 8), 1)
        elif ch == "T":
            pygame.draw.rect(surf, (90, 60, 35), (px + 15, py + 22, 7, 12))
            pygame.draw.circle(surf, (25, 85, 45), (px + 18, py + 15), 15)
            pygame.draw.circle(surf, (45, 125, 60), (px + 14, py + 12), 9)
            pygame.draw.circle(surf, (80, 165, 85), (px + 12, py + 9), 4)
        elif ch == "R":
            pygame.draw.ellipse(surf, (60, 55, 60), (px + 3, py + 8, 31, 25))
            pygame.draw.ellipse(surf, (130, 125, 135), (px + 4, py + 6, 28, 22))
            pygame.draw.ellipse(surf, (180, 175, 185), (px + 9, py + 9, 10, 6))
        elif ch == "~":
            pygame.draw.rect(surf, (45, 100, 190), r)
            for k in range(2):
                wx = px + 4 + (n * 5 + k * 15) % 20
                wy = py + 9 + k * 14
                pygame.draw.arc(surf, (140, 200, 255), (wx, wy, 12, 8), 0.2, 2.9, 2)
        elif ch == "H":
            used = self.game.heal_used
            pygame.draw.circle(surf, (120, 120, 140) if used else (235, 235, 250), r.center, 15)
            col = (150, 120, 130) if used else (255, 80, 130)
            pygame.draw.rect(surf, col, (r.centerx - 3, r.centery - 10, 6, 20))
            pygame.draw.rect(surf, col, (r.centerx - 10, r.centery - 3, 20, 6))
        elif ch == "P":
            pygame.draw.circle(surf, (20, 10, 40), r.center, 17)

    def cr_draw_world(self):
        g = self.game
        scr = self.screen
        t = time.monotonic()
        scr.blit(self.cr_map_layer(), (0, MAP_Y))
        # things that move: orbs, the portal, the guardian
        for y, row in enumerate(g.grid):
            for x, ch in enumerate(row):
                cx, cy = x * TILE + TILE // 2, MAP_Y + y * TILE + TILE // 2
                if ch == "o":
                    self.cr_orb(cx, cy + int(3 * math.sin(t * 4 + x)), 10, t * 2)
                elif ch == "P":
                    for k in range(3):
                        rr = 6 + k * 5
                        col = (120, 220, 255) if g.guardian_beaten else (110, 60, 90)
                        a0 = t * (3 - k) + k
                        pygame.draw.arc(scr, col, (cx - rr, cy - rr, rr * 2, rr * 2), a0, a0 + 4, 2)
                    if not g.guardian_beaten:
                        pygame.draw.line(scr, RED, (cx - 9, cy - 9), (cx + 9, cy + 9), 3)
                        pygame.draw.line(scr, RED, (cx + 9, cy - 9), (cx - 9, cy + 9), 3)
                elif ch == "G":
                    self.cr_draw_guardian(cx, cy, t)
        # you
        px, py = g.px, g.py
        if self.cr_walk > 0:
            f = self.cr_walk / float(STEP_MS)
            px = g.px + (self.cr_from[0] - g.px) * f
            py = g.py + (self.cr_from[1] - g.py) * f
        self.cr_draw_player(int(px * TILE + TILE // 2), int(MAP_Y + py * TILE + TILE // 2),
                            g.facing, self.cr_walk > 0, t)
        self.cr_draw_hud()
        if g.notes:
            text = g.notes[0]
            img = self.font_med.render(text, True, GOLD)
            box = img.get_rect(center=(W // 2, MAP_Y + cr.MAP_H * TILE // 2)).inflate(40, 22)
            self.draw_glass(box, 14)
            scr.blit(img, img.get_rect(center=box.center))

    def cr_draw_player(self, cx, cy, facing, walking, t):
        scr = self.screen
        bob = int(abs(math.sin(t * 18)) * 2) if walking else 0
        cy -= bob
        pygame.draw.ellipse(scr, (35, 70, 45), (cx - 11, cy + 12 + bob, 22, 7))
        pygame.draw.rect(scr, (230, 235, 245), (cx - 8, cy - 1, 16, 14), border_radius=5)   # suit
        pygame.draw.rect(scr, (255, 120, 60), (cx - 8, cy + 4, 16, 3))                     # stripe
        pygame.draw.circle(scr, (240, 240, 250), (cx, cy - 7), 9)                           # helmet
        fx, fy = facing
        if fy >= 0 or fx:                                                                  # visor
            pygame.draw.ellipse(scr, (60, 200, 255), (cx - 6 + fx * 3, cy - 10 + max(0, fy), 12, 7))
        pygame.draw.rect(scr, (120, 120, 140), (cx - 7, cy + 12, 5, 4))
        pygame.draw.rect(scr, (120, 120, 140), (cx + 2, cy + 12, 5, 4))

    def cr_draw_guardian(self, cx, cy, t):
        scr = self.screen
        pygame.draw.rect(scr, (70, 70, 100), (cx - 13, cy - 6, 26, 22), border_radius=6)
        pygame.draw.rect(scr, (110, 110, 150), (cx - 10, cy - 18, 20, 14), border_radius=5)
        eye = (255, 60, 60) if int(t * 2) % 2 else (255, 150, 60)
        pygame.draw.rect(scr, eye, (cx - 7, cy - 14, 14, 4))
        pygame.draw.line(scr, (200, 200, 230), (cx, cy - 18), (cx, cy - 24), 2)
        pygame.draw.circle(scr, GOLD, (cx, cy - 25), 3)

    def cr_draw_hud(self):
        g = self.game
        scr = self.screen
        pygame.draw.rect(scr, (8, 10, 26), (0, 0, W, MAP_Y))
        pygame.draw.line(scr, (60, 90, 150), (0, MAP_Y - 1), (W, MAP_Y - 1), 2)
        self.text("ZONE %d" % g.zone, self.font_med, (120, 220, 255), (14, 8))
        self.text("SCORE %d" % g.score, self.font_med, GOLD, (W // 2 + 20, 8), "midtop")
        self.cr_orb(W - 92, 22, 10)
        self.text("x%d" % g.orbs, self.font_med, WHITE, (W - 74, 8))
        if g.team:
            c = g.team[0]
            self.screen.blit(self.critter_sprite(c.species, 40), (12, 42))
            self.text("%s  LV %d" % (c.species, c.level), self.font_small, WHITE, (60, 46))
            self.cr_hp_bar(pygame.Rect(60, 72, 190, 10), c.hp, c.maxhp)
            alive = sum(1 for k in g.team if not k.fainted)
            for i, k in enumerate(g.team):            # one dot per team member
                col = (90, 220, 120) if not k.fainted else (90, 60, 70)
                pygame.draw.circle(scr, col, (290 + i * 22, 66), 7)
            self.text("%d/%d OK" % (alive, len(g.team)), self.font_tiny, (170, 170, 200),
                      (W - 14, 60), "topright")

    def cr_draw_flash(self):
        f = self.cr_flash / float(FLASH_MS)
        bars = pygame.Surface((W, H), pygame.SRCALPHA)
        n = 10
        for i in range(n):
            h = int(H / n * (1 - f))
            pygame.draw.rect(bars, (10, 5, 25, 255), (0, i * H // n, W, h))
        if int(f * 8) % 2:
            bars.fill((255, 255, 255, 90), special_flags=pygame.BLEND_RGBA_ADD)
        self.screen.blit(bars, (0, 0))

    # -- battles
    def cr_draw_battle(self):
        g = self.game
        b = g.battle
        scr = self.screen
        t = time.monotonic()
        # sky and ground
        scr.fill((24, 52, 40))
        for y in range(0, 600, 6):
            pygame.draw.rect(scr, _mix((10, 12, 40), (70, 50, 120), y / 600.0), (0, y, W, 6))
        for i in range(30):
            sx, sy = (i * 131) % W, (i * 71) % 300
            b_ = 120 + int(100 * math.sin(t * 2 + i))
            pygame.draw.rect(scr, (b_, b_, min(255, b_ + 30)), (sx, sy, 2, 2))
        pygame.draw.rect(scr, (40, 80, 60), (0, 360, W, H - 360))
        pygame.draw.ellipse(scr, (60, 120, 80), (270, 285, 240, 60))
        pygame.draw.ellipse(scr, (60, 120, 80), (20, 520, 280, 70))

        text, fx, snap = b.log[0] if b.log else (None, None, b.snapshot())
        age = self.cr_msg_age
        fresh = age < 450
        me, foe = snap["me"], snap["foe"]
        # the foe
        hide_foe = (foe["hp"] <= 0 and fx != "hit_foe") or fx in ("orb", "shake", "caught")
        if fx == "faint_foe" and fresh:
            hide_foe = False
        if not hide_foe:
            spr = self.critter_sprite(foe["species"], 144, white=fx == "free" and fresh)
            x, y = 318, 160
            if fx == "hit_foe" and fresh:
                x += int(math.sin(age / 25.0) * 8)
                if int(age / 70) % 2:
                    spr = None
            if fx == "appear" and fresh:
                x += int((1 - age / 450.0) * 260)
            if fx == "faint_foe" and fresh:
                y += int(age / 450.0 * 120)
            if spr is not None:
                scr.blit(spr, (x, y))
        if fx in ("orb", "shake", "caught"):
            wob = math.sin(age / 60.0) * 0.5 if fx == "shake" else 0
            ox = 390 + int(math.sin(age / 60.0) * 8) if fx == "shake" else 390
            self.cr_orb(ox, 300, 18, wob)
            if fx == "caught":
                for k in range(6):
                    a = t * 3 + k
                    pygame.draw.circle(scr, GOLD, (390 + int(math.cos(a) * 36), 300 + int(math.sin(a) * 24)), 3)
        # you
        hide_me = me["hp"] <= 0 and fx != "hit_me"
        if fx == "faint_me" and fresh:
            hide_me = False
        if not hide_me:
            white = fx == "evolve" and fresh and int(age / 80) % 2
            spr = self.critter_sprite(me["species"], 168, flip=True, white=bool(white))
            x, y = 70, 368
            if fx == "hit_me" and fresh:
                x += int(math.sin(age / 25.0) * 8)
                if int(age / 70) % 2:
                    spr = None
            if fx == "faint_me" and fresh:
                y += int(age / 450.0 * 140)
            if fx == "swap" and fresh:
                x -= int((1 - age / 450.0) * 260)
            if spr is not None:
                scr.blit(spr, (x, y))
        # info boxes
        self.cr_info_box(pygame.Rect(18, 30, 290, 92), foe, show_numbers=False,
                         title=("GUARDIAN" if b.guardian else "WILD"))
        self.cr_info_box(pygame.Rect(W - 290 - 18, 400, 290, 100), me, show_numbers=True)
        # bottom: the text, or the menu
        panel = pygame.Rect(16, 612, W - 32, 330)
        self.draw_glass(panel, 18)
        if text:
            for k, line in enumerate(self.cr_wrap(text, self.font_med, panel.w - 40)):
                self.text(line, self.font_med, WHITE, (panel.x + 22, panel.y + 26 + k * 40))
            if int(t * 3) % 2:
                pygame.draw.polygon(scr, GOLD, [(panel.right - 34, panel.bottom - 34),
                                                (panel.right - 18, panel.bottom - 34),
                                                (panel.right - 26, panel.bottom - 24)])
        else:
            self.cr_draw_battle_menu(panel, b, t)

    def cr_info_box(self, rect, c, show_numbers, title=None):
        self.draw_glass(rect, 14)
        self.text(c["species"], self.font_small, WHITE, (rect.x + 14, rect.y + 10))
        self.text("LV %d" % c["level"], self.font_small, GOLD, (rect.right - 14, rect.y + 10), "topright")
        self.cr_type_badge(c["type"], rect.x + 14, rect.y + 40)
        if title:
            self.text(title, self.font_tiny, (170, 160, 210), (rect.right - 14, rect.y + 44), "topright")
        self.cr_hp_bar(pygame.Rect(rect.x + 14, rect.y + 70, rect.w - 28, 12), c["hp"], c["maxhp"])
        if show_numbers:
            self.text("HP %d / %d" % (c["hp"], c["maxhp"]), self.font_tiny, WHITE,
                      (rect.right - 14, rect.y + 42), "topright")

    def cr_draw_battle_menu(self, panel, b, t):
        options = self.cr_options()
        cx = W // 2
        if self.cr_menu == "team":                  # the whole screen: who comes in?
            self.screen.blit(self.overlay, (0, 0))
            img = self.neon_title("SWAP IN WHO?", (90, 210, 120), 64)
            self.screen.blit(img, img.get_rect(center=(cx, 70)))
            for i, (kind, arg) in enumerate(options):
                if kind == "back":
                    self.draw_menu_button("BACK", i == self.cr_sel, 870, t, self._menu_assets())
                else:
                    self.cr_team_row(self.game.team[arg], arg, 128 + i * 120, i == self.cr_sel,
                                     active=arg == b.mi, h=108)
            self.text("UP / DOWN : CHOOSE   B2 : SWAP IN   B1 : BACK", self.font_tiny,
                      (200, 190, 240), (cx, H - 22), "center")
            return
        if self.cr_menu == "fight":
            prompt = "PICK A MOVE"
        else:
            prompt = "WHAT WILL %s DO?" % b.me.species
        self.text(prompt, self.font_med, WHITE, (cx, panel.y + 22), "midtop")
        for i, (kind, arg) in enumerate(options):
            col, row = i % 2, i // 2
            rect = pygame.Rect(panel.x + 18 + col * (panel.w - 36) // 2, panel.y + 86 + row * 110,
                               (panel.w - 36) // 2 - 12, 96)
            sel = i == self.cr_sel
            self.draw_glass(rect, 14, None if sel else (60, 90, 150))
            if sel:
                self.draw_neon_frame(rect, 3, 14)
            if kind == "move":
                mtype, power, acc = cr.MOVES[arg]
                self.text(arg, self.font_small, GOLD if sel else WHITE, (rect.centerx, rect.y + 16), "midtop")
                badge = self.cr_type_badge(mtype, rect.x + 12, rect.bottom - 34)
                eff = cr.effect(mtype, b.foe.type)
                hint = "STRONG!" if eff > 1 else "WEAK" if eff < 1 else "POWER %d" % power
                self.text(hint, self.font_tiny, (120, 255, 150) if eff > 1 else (255, 130, 130)
                          if eff < 1 else (190, 180, 230), (rect.right - 12, rect.bottom - 30), "topright")
            else:
                label = {"fight": "FIGHT", "catch": "CATCH  x%d" % self.game.orbs, "team": "TEAM",
                         "run": "RUN", "back": "BACK"}[kind]
                dim = (kind in ("catch", "run") and b.guardian) or (kind == "catch" and not self.game.orbs)
                self.text(label, self.font_med, (120, 110, 140) if dim else GOLD if sel else WHITE,
                          rect.center, "center")
        hint = "STICK : CHOOSE   B2 : OK" + ("   B1 : BACK" if self.cr_menu != "root" else "   B1 : MENU")
        self.text(hint, self.font_tiny, (200, 190, 240), (cx, panel.bottom - 24), "center")

    # -- start screen and menu art
    def draw_critters_icon(self, box, t):
        cx, cy = box.centerx, box.centery
        hop = int(abs(math.sin(t * 4)) * 8) if t else 0
        self.screen.blit(self.critter_sprite("EMBERPUP", 60), (cx - 40, cy - 22 - hop))
        self.cr_orb(cx + 26, cy + 26, 12, t * 2)

    def draw_critters_scene(self, t):
        """Behind the STAR CRITTERS menu: critters hopping along the ground."""
        names = list(cr.SPECIES)
        for i in range(5):
            name = names[(i * 5 + 1) % len(names)]
            speed = 30 + i * 9
            x = int((t * speed + i * 140) % (W + 80)) - 60
            y = 770 - int(abs(math.sin(t * 3 + i)) * 26)
            self.screen.blit(self.critter_sprite(name, 48, flip=True), (x, y))
