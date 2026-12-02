"""
Screens, menus and drawing for Void Crawl (the room-by-room dungeon shooter).
This is a mixin like the other *_ui files: main.py's App inherits from it.

Same buttons as every other game: the stick walks, B2 shoots (hold it to keep
facing one way), B1 opens the menu.
"""
import math
import random

import pygame

import voidcrawl as vc
from common import W, H, WHITE, GOLD, RED

FLOOR_A = (26, 30, 48)
FLOOR_B = (30, 35, 55)
WALL = (52, 60, 92)
WALL_DARK = (24, 28, 46)
WALL_LINE = (90, 110, 170)
ROCK = (78, 84, 112)
ROCK_TOP = (120, 128, 160)
CELL_COL = (80, 230, 255)
SHOT_COL = (120, 230, 255)
ENEMY_SHOT_COL = (255, 90, 140)
PIP_SUIT = (235, 240, 250)
PIP_VISOR = (255, 170, 60)
ITEM_COLS = {"power": (255, 90, 90), "rapid": (255, 220, 80), "boots": (120, 255, 150),
             "tri": (120, 200, 255), "phase": (200, 140, 255), "seeker": (255, 140, 220),
             "big": (255, 150, 60), "bounce": (140, 255, 230), "cell": CELL_COL,
             "barrel": (210, 210, 230)}
ITEM_LETTER = {"power": "D", "rapid": "R", "boots": "S", "tri": "3", "phase": "P",
               "seeker": "H", "big": "B", "bounce": "~", "cell": "+", "barrel": "L"}
WALL_T = 18                        # wall thickness around the room


def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


class VoidCrawlUI:
    # ------------------------------------------------------------------
    # Single player flow
    # ------------------------------------------------------------------
    def start_void(self):
        self.game = vc.VoidCrawl()
        self.set_state("vc_play")

    def handle_vc_main(self, presses):
        r = self.menus["vc_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back":
            self.set_state("games", reset=False)
        elif kind == "ok":
            if idx == 0:
                self.start_void()
            elif idx == 1:
                self.show_scores("vc_main", game="void")
            elif idx == 2:
                self.set_state("games", reset=False)

    def handle_vc_play(self, presses):
        if "button1" in presses:           # BUTTON1 = menu (like the other games)
            self.set_state("vc_pause")

    def handle_vc_pause(self, presses):
        r = self.menus["vc_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state("vc_play")
        elif kind == "ok":
            if idx == 1:
                self.start_void()
            elif idx == 2:
                self.show_scores("vc_pause", game="void")
            elif idx == 3:
                self.set_state("vc_main")

    def handle_vc_over(self, presses):
        r = self.menus["vc_over"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok":
            if idx == 0:
                self.start_void()
            elif idx == 1:
                self.show_scores("vc_over", game="void")
            elif idx == 2:
                self.set_state("vc_main")

    def update_vc_play(self, dt):
        g = self.game
        held = self.input.held
        g.update(dt, "left" in held, "right" in held, "up" in held, "down" in held,
                 "button2" in held)
        if g.game_over:
            self.finish_run("void", g, g.floor, g.kills, "vc_over")

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def draw_vc_main(self):
        self.draw_game_menu("vc_main", self.menus["vc_main"], top=380)

    def draw_vc_play(self):
        self.draw_void_world(self.game)

    def draw_vc_pause(self):
        self.draw_void_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["vc_pause"], "PAUSED", top=290)

    def draw_vc_over(self):
        self.draw_void_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        g = self.game
        self.draw_menu(self.menus["vc_over"], "GAME OVER",
                       lines=["SCORE  %d" % g.score,
                              "FLOOR %d   -   %d KILLS" % (g.floor, g.kills)], top=360)

    # ------------------------------------------------------------------
    # The world
    # ------------------------------------------------------------------
    def _vc_room_bg(self, g, room):
        """The floor, walls and rocks of one room (cached per room)."""
        key = (id(g), room.gx, room.gy, g.floor)
        cache = self.__dict__.setdefault("_vc_bg", {})
        if key in cache:
            return cache[key]
        if len(cache) > 40:
            cache.clear()
        bg = pygame.Surface((W, H)).convert()
        bg.fill((6, 7, 16))
        rng = random.Random(room.gx * 31 + room.gy * 7 + g.floor * 101)
        for _ in range(60):
            b = rng.randint(60, 160)
            bg.fill((b, b, b + 20), (rng.randrange(W), rng.randrange(H), 2, 2))
        x0, y0 = vc.ROOM_X0, vc.ROOM_Y0
        # walls
        outer = pygame.Rect(x0 - WALL_T, y0 - WALL_T, vc.ROOM_W + 2 * WALL_T, vc.ROOM_H + 2 * WALL_T)
        tint = {"boss": (70, 34, 52), "treasure": (66, 58, 34)}.get(room.kind, WALL)
        pygame.draw.rect(bg, tint, outer, border_radius=10)
        pygame.draw.rect(bg, WALL_LINE, outer, 2, border_radius=10)
        # floor tiles
        for c in range(vc.COLS):
            for r in range(vc.ROWS):
                col = FLOOR_A if (c + r) % 2 else FLOOR_B
                if room.kind == "boss":
                    col = _mix(col, (60, 20, 30), 0.35)
                tx, ty, tw, th = vc.tile_rect(c, r)
                pygame.draw.rect(bg, col, (tx, ty, tw, th))
                pygame.draw.rect(bg, _mix(col, (0, 0, 0), 0.3), (tx, ty, tw, th), 1)
                if rng.random() < 0.08:          # bolts and scratches
                    pygame.draw.circle(bg, _mix(col, WHITE, 0.15), (tx + 8, ty + 8), 2)
        pygame.draw.rect(bg, WALL_DARK, (x0, y0, vc.ROOM_W, vc.ROOM_H), 3)
        # rocks: station debris
        for c, r in room.rocks:
            tx, ty, tw, th = vc.tile_rect(c, r)
            box = pygame.Rect(tx + 3, ty + 3, tw - 6, th - 6)
            pygame.draw.rect(bg, (12, 14, 24), box.move(0, 4), border_radius=8)
            pygame.draw.rect(bg, ROCK, box, border_radius=8)
            pygame.draw.rect(bg, ROCK_TOP, (box.x + 4, box.y + 4, box.w - 8, box.h // 2 - 2),
                             border_radius=6)
            pygame.draw.line(bg, (60, 64, 90), (box.x + 10, box.bottom - 10), (box.right - 12, box.y + 22), 2)
        cache[key] = bg
        return bg

    def draw_void_world(self, g):
        scr = self.screen
        room = g.room
        scr.blit(self._vc_room_bg(g, room), (0, 0))
        t = g.time
        self._vc_doors(g, room)
        if room.hatch:
            cx, cy = vc.ROOM_X0 + vc.ROOM_W // 2, vc.ROOM_Y0 + vc.ROOM_H // 2
            pygame.draw.circle(scr, (90, 110, 170), (cx, cy), 34)
            pygame.draw.circle(scr, (0, 0, 0), (cx, cy), 28)
            glow = int(120 + 100 * math.sin(t * 4))
            pygame.draw.circle(scr, (glow // 3, glow, 255), (cx, cy), 28, 3)
        for p in room.pickups:
            self._vc_pickup(p, t)
        for e in room.enemies:
            self._vc_enemy(g, e, t)
        for s in g.shots:
            r = int(s["r"])
            pygame.draw.circle(scr, (30, 80, 120), (int(s["x"]), int(s["y"]) + 5), r)
            pygame.draw.circle(scr, SHOT_COL, (int(s["x"]), int(s["y"])), r)
            pygame.draw.circle(scr, WHITE, (int(s["x"]) - r // 3, int(s["y"]) - r // 3), max(2, r // 3))
        for s in room.shots:
            pygame.draw.circle(scr, (120, 20, 60), (int(s["x"]), int(s["y"])), vc.ENEMY_SHOT_R + 2)
            pygame.draw.circle(scr, ENEMY_SHOT_COL, (int(s["x"]), int(s["y"])), vc.ENEMY_SHOT_R)
        if g.hp > 0:
            blink = g.invuln > 0 and int(g.invuln * 14) % 2 == 0
            if not blink:
                self.draw_pip(g.x, g.y, 1.0, g.face, g.walk if g.moving else 0.0)
        self._vc_effects(g)
        self._vc_hud(g)

    def _vc_doors(self, g, room):
        scr = self.screen
        for d in room.doors:
            px, py = vc.door_pos(d)
            other = g.rooms[room.doors[d]]
            trim = {"boss": (255, 70, 90), "treasure": GOLD}.get(other.kind, WALL_LINE)
            half = vc.DOOR_W // 2
            if d in ("up", "down"):
                rect = pygame.Rect(px - half, py - WALL_T - 2 if d == "up" else py - 2, vc.DOOR_W, WALL_T + 4)
            else:
                rect = pygame.Rect(px - WALL_T - 2 if d == "left" else px - 2, py - half, WALL_T + 4, vc.DOOR_W)
            pygame.draw.rect(scr, (4, 4, 10), rect)
            pygame.draw.rect(scr, trim, rect.inflate(6, 6), 3, border_radius=4)
            if not room.cleared:                 # locked: energy bars
                for i in range(1, 4):
                    if d in ("up", "down"):
                        x = rect.x + rect.w * i // 4
                        pygame.draw.line(scr, (255, 80, 80), (x, rect.y), (x, rect.bottom), 3)
                    else:
                        y = rect.y + rect.h * i // 4
                        pygame.draw.line(scr, (255, 80, 80), (rect.x, y), (rect.right, y), 3)

    def _vc_pickup(self, p, t):
        scr = self.screen
        x, y = int(p["x"]), int(p["y"] + math.sin(t * 3) * 3)
        if p["k"] == "heart":
            self.draw_cell(x - 10, y - 14, 20, 28, 1.0 if p["amount"] >= 2 else 0.5)
        else:
            # a pedestal with the item glowing on top
            pygame.draw.rect(scr, (70, 76, 110), (x - 26, int(p["y"]) + 8, 52, 26), border_radius=5)
            pygame.draw.rect(scr, (120, 128, 170), (x - 26, int(p["y"]) + 8, 52, 8), border_radius=4)
            col = ITEM_COLS[p["item"]]
            glow = pygame.Surface((80, 80), pygame.SRCALPHA)
            pygame.draw.circle(glow, col + (60,), (40, 40), int(32 + 4 * math.sin(t * 5)))
            scr.blit(glow, (x - 40, y - 52))
            pygame.draw.circle(scr, col, (x, y - 12), 18)
            pygame.draw.circle(scr, WHITE, (x, y - 12), 18, 2)
            self.text(ITEM_LETTER[p["item"]], self.font_small, (20, 20, 40), (x, y - 12), "center")
            name, what = vc.ITEMS[p["item"]]
            self.text(name, self.font_tiny, col, (x, int(p["y"]) + 50), "center")

    def _vc_enemy(self, g, e, t):
        scr = self.screen
        k = e["k"]
        r = vc.ENEMIES[k]["r"]
        x, y = int(e["x"]), int(e["y"])
        hit = e.get("flash", 0) > 0
        pygame.draw.ellipse(scr, (8, 8, 16), (x - r, y + r - 6, 2 * r, 12))
        if k == "blob":
            wob = math.sin(e["t"] * 7) * 3
            col = WHITE if hit else (110, 220, 90)
            pygame.draw.ellipse(scr, col, (x - r - wob, y - r + wob, 2 * r + 2 * wob, 2 * r - wob))
            pygame.draw.ellipse(scr, _mix(col, WHITE, 0.4), (x - r // 2, y - r + 4, r, r // 2))
            self._vc_eyes(x, y - 2, g, e, 6)
        elif k == "spitter":
            col = WHITE if hit else (170, 90, 230)
            pygame.draw.circle(scr, (60, 40, 90), (x, y), r + 3)
            pygame.draw.circle(scr, col, (x, y), r)
            dx, dy = g.x - x, g.y - y
            d = math.hypot(dx, dy) or 1
            mx, my = x + dx / d * 9, y + dy / d * 9
            pygame.draw.circle(scr, (30, 10, 40), (int(mx), int(my)), 8)
            charge = 1 - max(0.0, min(1.0, e["shot_t"] / 1.0))
            pygame.draw.circle(scr, ENEMY_SHOT_COL, (int(mx), int(my)), max(2, int(6 * charge)))
        elif k == "flyer":
            col = WHITE if hit else (255, 160, 60)
            flap = abs(math.sin(e["t"] * 18)) * 10
            for s in (-1, 1):
                pygame.draw.polygon(scr, (255, 220, 160), [(x + s * 6, y - 2), (x + s * (r + 10), y - 6 - flap),
                                                           (x + s * (r + 6), y + 6)])
            pygame.draw.circle(scr, col, (x, y), r)
            self._vc_eyes(x, y - 1, g, e, 4)
        elif k == "charger":
            col = WHITE if hit else ((255, 80, 60) if e["dash"] > 0 else (200, 70, 60))
            box = pygame.Rect(x - r, y - r, 2 * r, 2 * r)
            pygame.draw.rect(scr, col, box, border_radius=7)
            pygame.draw.rect(scr, (90, 30, 30), box, 3, border_radius=7)
            for s in (-1, 1):                   # two spikes on top
                pygame.draw.polygon(scr, (240, 230, 220), [(x + s * 6, y - r), (x + s * 14, y - r - 10),
                                                           (x + s * 16, y - r + 2)])
            self._vc_eyes(x, y, g, e, 5)
        elif k == "boss":
            self._vc_boss(g, e, t, hit)
        if k != "boss" and e["hp"] < e["max"]:
            w = 2 * r
            pygame.draw.rect(scr, (40, 10, 20), (x - r, y - r - 12, w, 5))
            pygame.draw.rect(scr, (255, 80, 100), (x - r, y - r - 12, int(w * e["hp"] / e["max"]), 5))

    def _vc_eyes(self, x, y, g, e, size):
        dx, dy = g.x - e["x"], g.y - e["y"]
        d = math.hypot(dx, dy) or 1
        ox, oy = dx / d * size * 0.4, dy / d * size * 0.4
        for s in (-1, 1):
            ex = x + s * int(size * 1.3)
            pygame.draw.circle(self.screen, WHITE, (ex, y), size)
            pygame.draw.circle(self.screen, (10, 10, 20), (int(ex + ox), int(y + oy)), max(2, size // 2))

    def _vc_boss(self, g, e, t, hit):
        scr = self.screen
        x, y = int(e["x"]), int(e["y"])
        r = vc.ENEMIES["boss"]["r"]
        angry = e["hp"] < e["max"] / 2
        pulse = math.sin(t * (8 if angry else 4)) * 4
        # a ring of pods turning around the core
        for i in range(8):
            a = e["t"] * 1.2 + i * math.tau / 8
            px, py = x + math.cos(a) * (r + 12), y + math.sin(a) * (r + 12)
            pygame.draw.circle(scr, (120, 40, 90), (int(px), int(py)), 11)
            pygame.draw.circle(scr, (220, 90, 160), (int(px), int(py)), 7)
        core = WHITE if hit else ((255, 70, 110) if angry else (200, 60, 140))
        pygame.draw.circle(scr, (60, 10, 40), (x, y), int(r + pulse) + 4)
        pygame.draw.circle(scr, core, (x, y), int(r + pulse))
        pygame.draw.circle(scr, (255, 220, 240), (x, y), int(r * 0.45))
        dx, dy = g.x - x, g.y - y
        d = math.hypot(dx, dy) or 1
        pygame.draw.circle(scr, (20, 0, 20), (int(x + dx / d * 8), int(y + dy / d * 8)), int(r * 0.25))
        # boss health bar over the room
        bx, by, bw = 60, vc.ROOM_Y0 - 40, W - 120
        pygame.draw.rect(scr, (40, 10, 30), (bx, by, bw, 14), border_radius=5)
        pygame.draw.rect(scr, (255, 70, 120), (bx, by, int(bw * max(0, e["hp"]) / e["max"]), 14), border_radius=5)
        pygame.draw.rect(scr, WHITE, (bx, by, bw, 14), 2, border_radius=5)
        self.text("HIVE CORE", self.font_tiny, (255, 200, 220), (W // 2, by - 12), "center")

    def draw_pip(self, x, y, scale, face, walk):
        """Pip the astronaut, looking in the direction `face`."""
        scr = self.screen
        u = scale
        fx, fy = face
        x, y = int(x), int(y)
        step = math.sin(walk * 14) * 4 * u if walk else 0
        pygame.draw.ellipse(scr, (8, 8, 16), (x - 16 * u, y + 12 * u, 32 * u, 10 * u))
        # feet
        pygame.draw.circle(scr, (150, 160, 190), (int(x - 7 * u), int(y + 14 * u + step)), int(5 * u))
        pygame.draw.circle(scr, (150, 160, 190), (int(x + 7 * u), int(y + 14 * u - step)), int(5 * u))
        # backpack (behind, opposite of where you look)
        if fy <= 0.3:
            pygame.draw.rect(scr, (120, 130, 160), (x - 12 * u, y - 2 * u, 24 * u, 16 * u), border_radius=int(4 * u))
        # body and helmet
        pygame.draw.ellipse(scr, PIP_SUIT, (x - 13 * u, y - 4 * u, 26 * u, 22 * u))
        pygame.draw.circle(scr, PIP_SUIT, (x, int(y - 10 * u)), int(16 * u))
        pygame.draw.circle(scr, (150, 160, 190), (x, int(y - 10 * u)), int(16 * u), max(1, int(2 * u)))
        if fy < -0.7 and abs(fx) < 0.5:
            # looking up: you see the back of the helmet
            pygame.draw.rect(scr, (120, 130, 160), (x - 10 * u, y - 2 * u, 20 * u, 14 * u), border_radius=int(4 * u))
            pygame.draw.circle(scr, (255, 90, 90), (x, int(y - 20 * u)), int(3 * u))
        else:
            vx, vy = x + fx * 6 * u, y - 10 * u + max(0, fy) * 3 * u
            visor = pygame.Rect(0, 0, 22 * u, 14 * u)
            visor.center = (int(vx), int(vy))
            pygame.draw.ellipse(scr, PIP_VISOR, visor)
            pygame.draw.ellipse(scr, (255, 230, 170), (visor.x + 4 * u, visor.y + 2 * u, 7 * u, 4 * u))
        # antenna
        pygame.draw.line(scr, (180, 190, 210), (x + 9 * u, y - 22 * u), (x + 12 * u, y - 31 * u), max(1, int(2 * u)))
        pygame.draw.circle(scr, CELL_COL, (int(x + 12 * u), int(y - 32 * u)), int(3 * u))

    def draw_cell(self, x, y, w, h, fill):
        """One energy cell (a battery). fill = 0, 0.5 or 1."""
        scr = self.screen
        pygame.draw.rect(scr, (150, 170, 200), (x + w // 3, y - 4, w // 3, 5), border_radius=2)
        pygame.draw.rect(scr, (20, 26, 44), (x, y, w, h), border_radius=4)
        if fill > 0:
            fh = int((h - 6) * fill)
            pygame.draw.rect(scr, CELL_COL, (x + 3, y + h - 3 - fh, w - 6, fh), border_radius=2)
        pygame.draw.rect(scr, (150, 170, 200), (x, y, w, h), 2, border_radius=4)

    def _vc_effects(self, g):
        scr = self.screen
        for x, y, age, life, kind in g.effects:
            f = age / life
            if kind == "pop":
                pygame.draw.circle(scr, SHOT_COL, (int(x), int(y)), int(4 + 10 * f), 2)
            elif kind == "die":
                for i in range(8):
                    a = i * math.tau / 8
                    d = 6 + 34 * f
                    pygame.draw.circle(scr, (180, 255, 140), (int(x + math.cos(a) * d), int(y + math.sin(a) * d)),
                                       max(1, int(5 * (1 - f))))
            elif kind == "boom":
                pygame.draw.circle(scr, (255, 200, 90), (int(x), int(y)), int(10 + 90 * f), max(1, int(8 * (1 - f))))
                pygame.draw.circle(scr, (255, 90, 120), (int(x), int(y)), int(5 + 60 * f), max(1, int(5 * (1 - f))))
            elif kind == "hurt":
                pygame.draw.circle(scr, (255, 60, 60), (int(x), int(y)), int(18 + 30 * f), 3)
            elif kind in ("heal", "item"):
                col = CELL_COL if kind == "heal" else GOLD
                pygame.draw.circle(scr, col, (int(x), int(y)), int(10 + 60 * f), 3)

    def _vc_hud(self, g):
        scr = self.screen
        # energy cells, top left (2 halves per cell)
        cells = g.max_hp // 2
        for i in range(cells):
            fill = max(0.0, min(1.0, (g.hp - i * 2) / 2.0))
            row, col = divmod(i, 6)
            self.draw_cell(16 + col * 28, 20 + row * 40, 20, 30, fill)
        self.text("%d" % g.score, self.font_med, WHITE, (W // 2, 30), "center")
        self.text("FLOOR %d" % g.floor, self.font_small, (160, 180, 240), (W // 2, 66), "center")
        self._vc_minimap(g)
        # your upgrades along the bottom
        x = 20
        for k in g.items[-14:]:
            col = ITEM_COLS[k]
            pygame.draw.circle(scr, col, (x + 12, H - 34), 13)
            self.text(ITEM_LETTER[k], self.font_tiny, (20, 20, 40), (x + 12, H - 34), "center")
            x += 32
        if g.banner:
            big, small, left = g.banner
            a = min(1.0, left * 2)
            box = pygame.Surface((W - 60, 90), pygame.SRCALPHA)
            box.fill((0, 0, 0, int(170 * a)))
            scr.blit(box, (30, vc.ROOM_Y0 + 90))
            self.text(big, self.font_med, GOLD, (W // 2, vc.ROOM_Y0 + 120), "center")
            self.text(small, self.font_small, WHITE, (W // 2, vc.ROOM_Y0 + 158), "center")
        elif g.floor == 1 and g.time < 5.0 and g.room.kind == "start":
            self.text("STICK : WALK", self.font_small, WHITE, (W // 2, vc.ROOM_Y0 + 120), "center")
            self.text("HOLD B2 : SHOOT (KEEPS YOUR AIM)", self.font_small, WHITE, (W // 2, vc.ROOM_Y0 + 150), "center")
            self.text("B1 : MENU", self.font_small, WHITE, (W // 2, vc.ROOM_Y0 + 180), "center")

    def _vc_minimap(self, g):
        scr = self.screen
        cw, ch = 17, 12
        x0, y0 = W - 7 * cw - 14, 12
        box = pygame.Surface((7 * cw + 8, 7 * ch + 8), pygame.SRCALPHA)
        box.fill((0, 0, 0, 140))
        scr.blit(box, (x0 - 4, y0 - 4))
        for (gx, gy), room in g.rooms.items():
            if not room.seen:
                continue
            rect = pygame.Rect(x0 + gx * cw, y0 + gy * ch, cw - 2, ch - 2)
            if room is g.room:
                col = WHITE
            elif room.visited:
                col = (110, 120, 160)
            else:
                col = (50, 56, 80)
            pygame.draw.rect(scr, col, rect, border_radius=2)
            mark = {"boss": (255, 70, 90), "treasure": GOLD}.get(room.kind)
            if mark:
                pygame.draw.circle(scr, mark, rect.center, 3)

    # ------------------------------------------------------------------
    # Start screen card and menu picture
    # ------------------------------------------------------------------
    def draw_void_icon(self, box, t):
        scr = self.screen
        t = t or 0.0
        pygame.draw.rect(scr, FLOOR_B, box.inflate(-6, -6), border_radius=6)
        self.draw_pip(box.centerx - 14, box.bottom - 16, 0.6, (1, 0), t)
        sx = box.centerx + 6 + int((t * 60) % 24)
        pygame.draw.circle(scr, SHOT_COL, (sx, box.bottom - 24), 4)

    def draw_void_scene(self, t):
        """Void Crawl menu: Pip shooting at a blob in a room near the bottom."""
        scr = self.screen
        top = 640
        for c in range(10):
            for r in range(6):
                col = FLOOR_A if (c + r) % 2 else FLOOR_B
                pygame.draw.rect(scr, col, (c * 54, top + r * 54, 54, 54))
        pygame.draw.rect(scr, WALL, (0, top - 14, W, 14))
        pygame.draw.line(scr, WALL_LINE, (0, top - 14), (W, top - 14), 2)
        bx = 400 + math.sin(t * 2) * 30
        wob = math.sin(t * 7) * 3
        pygame.draw.ellipse(scr, (110, 220, 90), (bx - 24 - wob, 800 - 24 + wob, 48 + 2 * wob, 48 - wob))
        for s in (-1, 1):
            pygame.draw.circle(scr, WHITE, (int(bx + s * 8), 796), 7)
            pygame.draw.circle(scr, (10, 10, 20), (int(bx + s * 8 - 3), 797), 3)
        for i in range(3):
            sx = 170 + ((t * 300 + i * 80) % 220)
            if sx < bx - 20:
                pygame.draw.circle(scr, SHOT_COL, (int(sx), 790), 7)
        self.draw_pip(130, 800, 1.6, (1, 0), t)
