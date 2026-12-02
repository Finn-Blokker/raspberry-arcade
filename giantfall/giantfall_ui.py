"""
Screens, menus and drawing for Giantfall (the grappling-hook giant slayer).
This is a mixin like the other *_ui files: main.py's App inherits from it.

The camera follows Wren through a wide world: the city wall on the left,
roofs in the middle and the fields (where the giants come from) on the right.
"""
import math
import random

import pygame

import giantfall as gf
from common import W, H, WHITE, GOLD, RED

SKY_TOP = (40, 46, 96)
SKY_LOW = (250, 150, 110)
STONE = (128, 118, 108)
STONE_DARK = (80, 72, 68)
RUNE = (255, 150, 40)
WREN_CLOAK = (40, 110, 80)
WREN_SCARF = (220, 60, 60)
ROPE = (230, 220, 190)
CAM_Y_FOLLOW = 430


def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


class GiantfallUI:
    # ------------------------------------------------------------------
    # Single player flow
    # ------------------------------------------------------------------
    def start_giantfall(self):
        self.game = gf.Giantfall()
        self.set_state("gf_play")

    def handle_gf_main(self, presses):
        r = self.menus["gf_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back":
            self.set_state("games", reset=False)
        elif kind == "ok":
            if idx == 0:
                self.start_giantfall()
            elif idx == 1:
                self.show_scores("gf_main", game="giant")
            elif idx == 2:
                self.set_state("games", reset=False)

    def handle_gf_play(self, presses):
        if "button1" in presses:           # BUTTON1 = menu (like the other games)
            self.set_state("gf_pause")

    def handle_gf_pause(self, presses):
        r = self.menus["gf_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state("gf_play")
        elif kind == "ok":
            if idx == 1:
                self.start_giantfall()
            elif idx == 2:
                self.show_scores("gf_pause", game="giant")
            elif idx == 3:
                self.set_state("gf_main")

    def handle_gf_over(self, presses):
        r = self.menus["gf_over"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok":
            if idx == 0:
                self.start_giantfall()
            elif idx == 1:
                self.show_scores("gf_over", game="giant")
            elif idx == 2:
                self.set_state("gf_main")

    def update_gf_play(self, dt):
        g = self.game
        held = self.input.held
        g.update(dt, "left" in held, "right" in held, "up" in held, "down" in held,
                 "button2" in held)
        if g.game_over:
            self.finish_run("giant", g, g.wave, g.kills, "gf_over")

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def draw_gf_main(self):
        self.draw_game_menu("gf_main", self.menus["gf_main"], top=380)

    def draw_gf_play(self):
        self.draw_giant_world(self.game)

    def draw_gf_pause(self):
        self.draw_giant_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["gf_pause"], "PAUSED", top=290)

    def draw_gf_over(self):
        self.draw_giant_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        g = self.game
        self.draw_menu(self.menus["gf_over"], "GAME OVER",
                       lines=["SCORE  %d" % g.score,
                              "WAVE %d   -   %d GIANTS" % (g.wave, g.kills)], top=360)

    # ------------------------------------------------------------------
    # The world
    # ------------------------------------------------------------------
    def _gf_sky(self):
        sky = self.__dict__.get("_gf_sky_cache")
        if sky is None:
            sky = pygame.Surface((W, H)).convert()
            for y in range(H):
                pygame.draw.line(sky, _mix(SKY_TOP, SKY_LOW, (y / float(H)) ** 1.4), (0, y), (W, y))
            rng = random.Random(3)
            for _ in range(70):
                x, y = rng.randrange(W), rng.randrange(H // 3)
                b = rng.randint(150, 240)
                sky.fill((b, b, b), (x, y, 2, 2))
            pygame.draw.circle(sky, (255, 220, 160), (380, 610), 70)
            pygame.draw.circle(sky, (255, 240, 200), (380, 610), 56)
            self.__dict__["_gf_sky_cache"] = sky
            rng = random.Random(9)
            self.__dict__["_gf_hills"] = [
                [(i * 60, rng.randint(560, 700)) for i in range(0, 60)],
                [(i * 45, rng.randint(680, 780)) for i in range(0, 90)]]
        return sky

    def _gf_cam(self, g):
        cx = max(0, min(gf.WORLD_W - W, int(g.x - W / 2)))
        cy = min(0, int(g.y - CAM_Y_FOLLOW))
        return cx, cy

    def draw_giant_world(self, g):
        scr = self.screen
        scr.blit(self._gf_sky(), (0, 0))
        cx, cy = self._gf_cam(g)
        hills = self.__dict__["_gf_hills"]
        for layer, (pts, par, col) in enumerate(((hills[0], 0.15, (90, 70, 120)),
                                                 (hills[1], 0.35, (70, 60, 95)))):
            poly = [(x - cx * par, y - cy * (par + 0.2)) for x, y in pts]
            poly = [(poly[0][0], H)] + poly + [(poly[-1][0], H)]
            pygame.draw.polygon(scr, col, poly)
        ox, oy = -cx, -cy
        # trees in the fields
        for tx, top in g.trees:
            x = tx + ox
            if -80 < x < W + 80:
                pygame.draw.rect(scr, (70, 50, 40), (x - 6, top + oy + 20, 12, gf.GROUND_Y - top - 20))
                for i, (dx, dy, r) in enumerate(((0, 30, 42), (-26, 60, 34), (26, 60, 34), (0, 70, 36))):
                    pygame.draw.circle(scr, _mix((40, 90, 60), (70, 130, 80), i / 4.0),
                                       (int(x + dx), int(top + oy + dy)), r)
        # roofs
        for bx, top, w in g.buildings:
            x = bx + ox
            if x > W or x + w < 0:
                continue
            body = pygame.Rect(x, top + oy, w, gf.GROUND_Y - top)
            pygame.draw.rect(scr, (150, 120, 100), body)
            pygame.draw.rect(scr, (110, 85, 75), body, 2)
            pygame.draw.polygon(scr, (160, 70, 60), [(x - 6, top + oy), (x + w + 6, top + oy),
                                                     (x + w - 4, top + oy - 14), (x + 4, top + oy - 14)])
            pygame.draw.line(scr, (200, 110, 90), (x - 6, top + oy), (x + w + 6, top + oy), 3)
            for px in (x + 14, x + w - 14):              # hook poles
                pygame.draw.line(scr, (90, 80, 80), (px, top + oy - 12), (px, top + oy - gf.POLE_H), 3)
                pygame.draw.circle(scr, (220, 200, 120), (px, int(top + oy - gf.POLE_H)), 4)
            for wy in range(int(top) + 30, gf.GROUND_Y - 40, 46):
                for wx in range(bx + 16, bx + w - 20, 34):
                    lit = (wx * 7 + wy) % 5 == 0
                    pygame.draw.rect(scr, (255, 210, 120) if lit else (70, 55, 60),
                                     (wx + ox, wy + oy, 14, 20), border_radius=3)
        # the wall
        wall = pygame.Rect(ox - 20, gf.WALL_TOP + oy, gf.WALL_X + 20, gf.GROUND_Y - gf.WALL_TOP)
        if wall.right > 0:
            pygame.draw.rect(scr, (150, 145, 135), wall)
            for yy in range(gf.WALL_TOP + 20, gf.GROUND_Y, 40):
                pygame.draw.line(scr, (115, 110, 104), (wall.x, yy + oy), (wall.right, yy + oy), 2)
            for xx in range(-20, gf.WALL_X, 24):
                pygame.draw.rect(scr, (150, 145, 135), (xx + ox, gf.WALL_TOP + oy - 14, 14, 14))
            dmg = 1 - g.wall_hp / gf.WALL_HP
            rng = random.Random(4)
            for i in range(int(dmg * 12)):
                y = rng.randint(gf.WALL_TOP + 30, gf.GROUND_Y - 30) + oy
                x = rng.randint(10, gf.WALL_X - 10) + ox
                pygame.draw.lines(scr, (60, 55, 50), False, [(x, y), (x + 8, y + 14), (x - 4, y + 28)], 3)
        # ground
        pygame.draw.rect(scr, (70, 110, 60), (0, gf.GROUND_Y + oy, W, H))
        pygame.draw.rect(scr, (60, 45, 40), (0, gf.GROUND_Y + oy + 14, W, H))
        # the giants, in front of the roofs
        for gi in g.giants:
            self._gf_giant(g, gi, ox, oy)
            if gi.state != "fall":
                self._gf_arm(gi, ox, oy, front=True)
        # the aim ring and the rope
        if g.aim and not g.dead:
            ax, ay, _ = g.aim
            r = 10 + int(3 * math.sin(g.time * 10))
            pygame.draw.circle(scr, (255, 255, 255), (int(ax + ox), int(ay + oy)), r, 2)
        if g.hook:
            ax, ay = g._anchor_pos(g.hook)
            pygame.draw.line(scr, (60, 50, 40), (g.x + ox, g.y + oy + 2), (ax + ox, ay + oy + 2), 3)
            pygame.draw.line(scr, ROPE, (g.x + ox, g.y + oy), (ax + ox, ay + oy), 2)
            pygame.draw.circle(scr, (200, 200, 210), (int(ax + ox), int(ay + oy)), 5)
        blink = g.invuln > 0 and int(g.invuln * 12) % 2 == 0
        if not blink:
            self.draw_wren(g.x + ox, g.y + oy, g.vx, g.vy, g.face, g.standing, g.run_anim, g.slash_t)
        self._gf_effects(g, ox, oy)
        self._gf_hud(g, cx, cy)

    # ------------------------------------------------------------------
    def _gf_pt(self, gi, lx, ly, ox, oy):
        """Giant local point (units of its height, y up = negative) -> screen."""
        h = gi.h
        a = 0.0
        sink = 0.0
        if gi.state == "fall":
            a = min(1.45, (gi.fall * 1.25) ** 2)
            sink = max(0.0, gi.fall - 1.2) * 0.4 * h
        dx, dy = lx * h, ly * h
        x = dx * math.cos(a) + dy * math.sin(a)
        y = -dx * math.sin(a) + dy * math.cos(a)
        return gi.x + x + ox, gf.GROUND_Y + y + oy + sink

    def _gf_giant(self, g, gi, ox, oy):
        scr = self.screen
        sx = gi.x + ox
        if sx < -gi.h or sx > W + gi.h:
            return
        P = lambda lx, ly: self._gf_pt(gi, lx, ly, ox, oy)
        base = _mix(STONE, (255, 255, 255), 0.6) if gi.flash > 0 else \
            tuple(max(0, min(255, int(c + gi.shade))) for c in STONE)
        dark = _mix(base, (0, 0, 0), 0.35)
        if gi.k == "sprinter":
            base = _mix(base, (150, 110, 90), 0.4)
        elif gi.k == "colossus":
            base = _mix(base, (90, 100, 120), 0.4)
        walking = gi.state == "walk"
        stride = math.sin(gi.t * (4 + gi.speed / 12)) * 0.07 if walking else 0.0
        # back arm (behind the body)
        if gi.state != "fall":
            self._gf_arm(gi, ox, oy, front=False)
        # legs
        for s, st in ((-1, stride), (1, -stride)):
            hip = (s * 0.06, -0.44)
            foot = (s * 0.05 + st, 0.0)
            w = 0.045
            pygame.draw.polygon(scr, dark if s > 0 else base,
                                [P(hip[0] - w, hip[1]), P(hip[0] + w, hip[1]),
                                 P(foot[0] + w, foot[1] - 0.02), P(foot[0] - w, foot[1] - 0.02)])
            pygame.draw.polygon(scr, dark, [P(foot[0] - 0.07, 0), P(foot[0] + 0.05, 0),
                                            P(foot[0] + 0.04, -0.04), P(foot[0] - 0.05, -0.04)])
        # body
        pygame.draw.polygon(scr, base, [P(-0.16, -0.76), P(0.16, -0.76), P(0.12, -0.42), P(-0.12, -0.42)])
        pygame.draw.polygon(scr, dark, [P(-0.16, -0.76), P(0.16, -0.76), P(0.12, -0.42), P(-0.12, -0.42)],
                            max(2, int(gi.h / 120)))
        # cracks and moss
        pygame.draw.lines(scr, dark, False, [P(-0.05, -0.7), P(0.0, -0.62), P(-0.03, -0.52)],
                          max(1, int(gi.h / 150)))
        pygame.draw.circle(scr, (90, 130, 70), [int(v) for v in P(0.1, -0.74)], max(3, int(gi.h * 0.025)))
        # head
        hx, hy = P(-0.02, -0.90)
        hr = int(0.085 * gi.h)
        pygame.draw.circle(scr, base, (int(hx), int(hy)), hr)
        pygame.draw.circle(scr, dark, (int(hx), int(hy)), hr, max(2, int(gi.h / 120)))
        # glowing eyes (on the front = left)
        for ex in (-0.075, -0.04):
            e = P(ex, -0.915)
            pygame.draw.circle(scr, (255, 220, 120), (int(e[0]), int(e[1])), max(2, int(gi.h * 0.012)))
        pygame.draw.line(scr, dark, P(-0.08, -0.86), P(-0.03, -0.865), max(1, int(gi.h / 150)))
        # the rune on the back of the neck
        if gi.state != "fall":
            nx, ny = P(0.085, -0.81)
            pulse = 0.5 + 0.5 * math.sin(g.time * 6 + gi.t)
            r = int(0.04 * gi.h + 4)
            gr = int(r * (1.5 + 0.5 * pulse)) + 4
            glow = pygame.Surface((gr * 2, gr * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, RUNE + (int(50 + 50 * pulse),), (gr, gr), gr)
            scr.blit(glow, (nx - gr, ny - gr))
            pygame.draw.circle(scr, RUNE, (int(nx), int(ny)), r)
            pygame.draw.circle(scr, (255, 240, 200), (int(nx), int(ny)), max(2, r // 2))
            if gi.armor > 0:                          # a metal plate covers it
                plate = pygame.Rect(0, 0, r * 2 + 8, r * 2 + 8)
                plate.center = (int(nx), int(ny))
                pygame.draw.rect(scr, (150, 160, 180), plate, border_radius=4)
                pygame.draw.rect(scr, (80, 90, 110), plate, 2, border_radius=4)
                pygame.draw.circle(scr, (80, 90, 110), plate.center, 3)
        else:
            nx, ny = P(0.085, -0.81)
            pygame.draw.circle(scr, (60, 40, 30), (int(nx), int(ny)), int(0.04 * gi.h))

    def _gf_arm(self, gi, ox, oy, front):
        """Arms: the one on the player's side is drawn in front."""
        scr = self.screen
        side = gi.swipe_side
        arms = (side,) if front else (-side,)
        for s in arms:
            shx, shy = gi.shoulder(s)
            if s == side:
                hx, hy = gi.hand()
            else:
                hx, hy = shx + s * 0.05 * gi.h, shy + 0.42 * gi.h
            w = max(6, int(0.06 * gi.h))
            col = STONE if s == side else _mix(STONE, (0, 0, 0), 0.35)
            if s == side and gi.hand_dangerous():
                col = (200, 120, 110)
            pygame.draw.line(scr, col, (shx + ox, shy + oy), (hx + ox, hy + oy), w)
            pygame.draw.circle(scr, col, (int(hx + ox), int(hy + oy)), int(0.06 * gi.h + 4))
            pygame.draw.circle(scr, _mix(col, (0, 0, 0), 0.3), (int(hx + ox), int(hy + oy)),
                               int(0.06 * gi.h + 4), 2)

    def draw_wren(self, x, y, vx, vy, face, standing, run, slash):
        """Wren: a small rope-runner with a red scarf and a blade."""
        scr = self.screen
        x, y = int(x), int(y)
        sp = math.hypot(vx, vy)
        # scarf and cloak trail behind the movement
        if sp > 30:
            bx, by = -vx / sp, -vy / sp
        else:
            bx, by = -face * 0.8, 0.4
        wave = math.sin(pygame.time.get_ticks() / 60.0) * 3
        pygame.draw.polygon(scr, WREN_CLOAK, [(x - 6, y - 6), (x + 6, y - 6),
                                              (x + bx * 22 - by * 6, y + by * 22 + 8 + wave),
                                              (x + bx * 22 + by * 6, y + by * 22 + 2 - wave)])
        pygame.draw.line(scr, WREN_SCARF, (x, y - 9), (x + bx * 26, y - 9 + by * 26 + wave), 4)
        # legs
        step = math.sin(run * 16) * 5 if standing and abs(vx) > 10 else 3
        pygame.draw.line(scr, (50, 45, 60), (x - 2, y + 4), (x - 4 + step, y + 12), 3)
        pygame.draw.line(scr, (50, 45, 60), (x + 2, y + 4), (x + 4 - step, y + 12), 3)
        # body and head
        pygame.draw.rect(scr, (70, 60, 50), (x - 5, y - 7, 10, 13), border_radius=3)
        pygame.draw.line(scr, (200, 170, 120), (x - 5, y + 1), (x + 5, y + 1), 2)
        pygame.draw.circle(scr, (240, 200, 170), (x, y - 13), 6)
        pygame.draw.arc(scr, (60, 40, 30), (x - 7, y - 21, 14, 12), 0, math.pi, 4)
        pygame.draw.circle(scr, (30, 30, 40), (x + face * 3, y - 13), 1)
        # gas tanks on the hip
        pygame.draw.rect(scr, (170, 175, 190), (x - face * 8 - 3, y - 2, 6, 9), border_radius=2)
        # blade
        if slash > 0:
            a = (1 - slash / 0.25) * math.pi
            for i in range(3):
                ang = a - i * 0.4
                pygame.draw.line(scr, (240, 250, 255), (x, y),
                                 (x + face * math.cos(ang) * 26, y - math.sin(ang) * 26), 3 - i)
        else:
            pygame.draw.line(scr, (220, 230, 240), (x + face * 6, y), (x + face * 18, y + 6), 2)

    def _gf_effects(self, g, ox, oy):
        scr = self.screen
        for x, y, age, life, kind, extra in g.effects:
            f = age / life
            sx, sy = int(x + ox), int(y + oy)
            if kind == "hook":
                pygame.draw.circle(scr, WHITE, (sx, sy), int(6 + 20 * f), 2)
            elif kind == "cut":
                pygame.draw.circle(scr, RUNE, (sx, sy), int(10 + 90 * f), max(1, int(6 * (1 - f))))
                for i in range(10):
                    a = i * math.tau / 10
                    d = 10 + 70 * f
                    pygame.draw.circle(scr, (255, 200, 120), (int(sx + math.cos(a) * d), int(sy + math.sin(a) * d)),
                                       max(1, int(5 * (1 - f))))
                self.text("+%d" % extra, self.font_med, GOLD, (sx, sy - 40 - int(40 * f)), "center")
            elif kind == "armor":
                pygame.draw.circle(scr, (200, 210, 230), (sx, sy), int(8 + 40 * f), 3)
                self.text("CRACK!", self.font_small, WHITE, (sx, sy - 30 - int(30 * f)), "center")
            elif kind == "slow":
                self.text("TOO SLOW!", self.font_small, (255, 160, 160), (sx, sy - 30 - int(20 * f)), "center")
            elif kind == "hurt":
                pygame.draw.circle(scr, (255, 60, 60), (sx, sy), int(12 + 40 * f), 3)
            elif kind == "dust":
                w = int(extra * (0.6 + f))
                dust = pygame.Surface((w * 2, 80), pygame.SRCALPHA)
                pygame.draw.ellipse(dust, (200, 180, 150, int(150 * (1 - f))), (0, 0, w * 2, 80))
                scr.blit(dust, (sx - w, sy - 50))

    def _gf_hud(self, g, cx, cy):
        scr = self.screen
        bar = pygame.Surface((W, 112), pygame.SRCALPHA)
        bar.fill((10, 10, 30, 150))
        scr.blit(bar, (0, 0))
        # hearts
        for i in range(gf.MAX_HEARTS):
            x, y = 22 + i * 30, 22
            col = (255, 80, 100) if i < g.hearts else (70, 60, 90)
            pygame.draw.circle(scr, col, (x - 5, y), 7)
            pygame.draw.circle(scr, col, (x + 5, y), 7)
            pygame.draw.polygon(scr, col, [(x - 12, y + 2), (x + 12, y + 2), (x, y + 15)])
        # gas
        self.text("GAS", self.font_tiny, (180, 200, 230), (14, 46))
        pygame.draw.rect(scr, (40, 40, 70), (60, 48, 110, 12), border_radius=4)
        pygame.draw.rect(scr, (120, 220, 255), (60, 48, int(110 * g.gas / gf.GAS_MAX), 12), border_radius=4)
        # wall
        self.text("WALL", self.font_tiny, (180, 200, 230), (W - 180, 46))
        pygame.draw.rect(scr, (40, 40, 70), (W - 122, 48, 110, 12), border_radius=4)
        wc = (120, 230, 120) if g.wall_hp > 50 else (255, 200, 80) if g.wall_hp > 25 else (255, 80, 80)
        pygame.draw.rect(scr, wc, (W - 122, 48, int(110 * g.wall_hp / gf.WALL_HP), 12), border_radius=4)
        self.text("%d" % g.score, self.font_med, WHITE, (W // 2, 22), "center")
        self.text("WAVE %d" % max(1, g.wave), self.font_tiny, (180, 200, 240), (W - 14, 14), "topright")
        if g.combo >= 2:
            self.text("COMBO x%d" % min(5, g.combo), self.font_small, GOLD, (W // 2, 140), "center")
        # the map: wall on the left, giants as red marks
        mx0, mx1, my = 20, W - 20, 90
        pygame.draw.line(scr, (90, 90, 130), (mx0, my), (mx1, my), 3)
        pygame.draw.rect(scr, (180, 180, 170), (mx0 - 4, my - 9, 6, 18))
        k = (mx1 - mx0) / float(gf.WORLD_W)
        pygame.draw.rect(scr, (255, 255, 255), (mx0 + cx * k, my - 7, W * k, 14), 1)
        for gi in g.giants:
            if gi.state != "fall":
                pygame.draw.circle(scr, (255, 110, 80), (int(mx0 + gi.x * k), my), 3 + int(gi.h / 150))
        pygame.draw.circle(scr, (120, 255, 180), (int(mx0 + g.x * k), my), 4)
        # arrows to giants that are off screen
        for gi in g.giants:
            if gi.state == "fall":
                continue
            sx = gi.x - cx
            if sx > W + 30 or sx < -30:
                right = sx > W
                ay = max(150, min(H - 80, int(gi.nape()[1] - cy)))
                ax = W - 16 if right else 16
                d = int(abs(gi.x - g.x) / 10)
                s = 1 if right else -1
                pygame.draw.polygon(scr, (255, 120, 80), [(ax, ay), (ax - s * 18, ay - 12), (ax - s * 18, ay + 12)])
                self.text("%dm" % d, self.font_tiny, (255, 200, 170), (ax - s * 24, ay),
                          "midright" if right else "midleft")
        if g.banner:
            big, small, left = g.banner
            self.text(big, self.font_big, GOLD, (W // 2, 200), "center")
            if small:
                self.text(small, self.font_small, WHITE, (W // 2, 246), "center")
        elif g.wave <= 1 and g.time < 9:
            for i, line in enumerate(("HOLD B2 : HOOK + SWING", "LET GO OF B2 : FLY",
                                      "STICK : PUSH    UP : REEL IN",
                                      "FLY FAST THROUGH THE GLOWING", "RUNE ON THE BACK OF THE NECK!")):
                self.text(line, self.font_small, WHITE if i < 3 else GOLD, (W // 2, 170 + i * 28), "center")

    # ------------------------------------------------------------------
    # Start screen card and menu picture
    # ------------------------------------------------------------------
    def draw_giant_icon(self, box, t):
        scr = self.screen
        t = t or 0.0
        cx, b = box.centerx, box.bottom
        pygame.draw.circle(scr, STONE, (cx + 6, b - 34), 10)
        pygame.draw.rect(scr, STONE, (cx - 6, b - 26, 24, 26))
        pygame.draw.circle(scr, RUNE, (cx + 14, b - 26), 4)
        wx = cx - 22 + int(math.sin(t * 3) * 6)
        pygame.draw.line(scr, ROPE, (box.x + 6, box.y + 6), (wx, b - 30), 1)
        pygame.draw.circle(scr, WREN_SCARF, (wx, b - 30), 4)

    def draw_giant_scene(self, t):
        """Giantfall menu: a giant walks behind the roofs, Wren swings above."""
        scr = self.screen
        pygame.draw.rect(scr, (70, 110, 60), (0, 900, W, 60))
        dummy = gf.Giant("brute", 380, 1.0, random.Random(1))
        dummy.h = 300
        dummy.t = t
        dummy.swipe_side = -1
        oy = 0

        class _G:
            time = t
        self._gf_giant(_G, dummy, 0, oy)
        self._gf_arm(dummy, 0, oy, front=True)
        for bx, top, w in ((10, 720, 110), (150, 770, 90), (270, 800, 120)):
            pygame.draw.rect(scr, (150, 120, 100), (bx, top, w, 900 - top))
            pygame.draw.polygon(scr, (160, 70, 60), [(bx - 6, top), (bx + w + 6, top),
                                                     (bx + w - 4, top - 14), (bx + 4, top - 14)])
        # Wren swinging on a rope from the left roof
        ax, ay = 120, 600
        a = math.sin(t * 2.2) * 0.9
        px, py = ax + math.sin(a) * 140, ay + math.cos(a) * 140
        pygame.draw.line(scr, ROPE, (ax, ay), (px, py), 2)
        pygame.draw.circle(scr, (200, 200, 210), (ax, ay), 5)
        self.draw_wren(px, py, math.cos(a) * 300, -math.sin(a) * 100, 1, False, 0, 0)
