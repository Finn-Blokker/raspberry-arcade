"""
Screens, menus and drawing for Orbit Run (the runner game).
This is a mixin like the other *_ui files: main.py's App inherits from it.

The tunnel is drawn in fake 3D: a thing that is z metres in front of the
player is drawn smaller and higher up, towards the horizon (see _proj).
"""
import math
import random
import time

import pygame

import orbitrun as orr
from common import W, H, WHITE, GOLD, RED

HORIZON_Y = 330                    # where the tunnel meets the horizon
BASE_Y = 840                       # screen y of the rail right under the player
CAM_D = 5.5                        # camera is this many metres behind the player
PPM = 82.0                         # pixels per metre right at the player
FAR_Z = 150.0
ARCH_EVERY = 12.0                  # metres between two neon arches
TIE_EVERY = 3.0                    # metres between the cross bars on the rails
WALL_X = orr.LANE_W * 1.5 + 1.0    # the tunnel walls (metres from the middle)
ARCH_H = 7.5                        # above the camera, so the arches pass overhead

RAIL_COL = (90, 200, 255)
ARCH_COLS = ((90, 185, 255), (255, 175, 50), (200, 110, 255))
ORB_COL = (255, 225, 90)
POWER_COLS = {"magnet": (255, 90, 120), "jet": (255, 160, 50), "shield": (110, 190, 255),
              "x2": (120, 255, 150)}
POWER_LETTER = {"magnet": "M", "jet": "J", "shield": "S", "x2": "2X"}
ZIP_BODY = (225, 235, 245)
ZIP_TRIM = (40, 200, 190)
ZIP_DARK = (30, 40, 60)


def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _scale(z):
    return CAM_D / max(0.4, z + CAM_D)


class OrbitRunUI:
    # ------------------------------------------------------------------
    # Single player flow
    # ------------------------------------------------------------------
    def start_orbit(self):
        self.game = orr.OrbitRun()
        self.__dict__.pop("_or_presses", None)
        self.set_state("or_play")

    def handle_or_main(self, presses):
        r = self.menus["or_main"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back":
            self.set_state("games", reset=False)
        elif kind == "ok":
            if idx == 0:
                self.start_orbit()
            elif idx == 1:
                self.show_scores("or_main", game="orbit")
            elif idx == 2:
                self.set_state("games", reset=False)

    def handle_or_play(self, presses):
        if "button1" in presses:           # BUTTON1 = menu (like the other games)
            self.set_state("or_pause")
            return
        self.__dict__.setdefault("_or_presses", []).extend(presses)

    def handle_or_pause(self, presses):
        r = self.menus["or_pause"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "back" or (kind == "ok" and idx == 0):
            self.set_state("or_play")
        elif kind == "ok":
            if idx == 1:
                self.start_orbit()
            elif idx == 2:
                self.show_scores("or_pause", game="orbit")
            elif idx == 3:
                self.set_state("or_main")

    def handle_or_over(self, presses):
        r = self.menus["or_over"].handle(presses)
        if not r:
            return
        kind, idx = r
        if kind == "ok":
            if idx == 0:
                self.start_orbit()
            elif idx == 1:
                self.show_scores("or_over", game="orbit")
            elif idx == 2:
                self.set_state("or_main")

    def update_or_play(self, dt):
        g = self.game
        g.update(dt, self.__dict__.pop("_or_presses", []))
        if g.game_over:
            self.finish_run("orbit", g, int(g.dist), g.orbs, "or_over")

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def draw_or_main(self):
        self.draw_game_menu("or_main", self.menus["or_main"], top=380)

    def draw_or_play(self):
        self.draw_orbit_world(self.game)

    def draw_or_pause(self):
        self.draw_orbit_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        self.draw_menu(self.menus["or_pause"], "PAUSED", top=290)

    def draw_or_over(self):
        self.draw_orbit_world(self.game)
        self.screen.blit(self.overlay, (0, 0))
        g = self.game
        self.draw_menu(self.menus["or_over"], "GAME OVER",
                       lines=["SCORE  %d" % g.score,
                              "%d M   -   %d ORBS" % (int(g.dist), g.orbs)], top=360)

    # ------------------------------------------------------------------
    # The world
    # ------------------------------------------------------------------
    def _or_bg(self):
        bg = self.__dict__.get("_or_bg_cache")
        if bg is not None:
            return bg
        bg = pygame.Surface((W, H)).convert()
        for y in range(H):
            f = min(1.0, y / float(HORIZON_Y + 40))
            pygame.draw.line(bg, _mix((2, 3, 14), (22, 20, 60), f), (0, y), (W, y))
        rng = random.Random(5)
        for _ in range(140):
            x, y = rng.uniform(0, W), rng.uniform(0, HORIZON_Y)
            b = rng.randint(90, 230)
            pygame.draw.rect(bg, (b, b, min(255, b + 25)), (int(x), int(y), rng.choice((1, 2)), 2))
        # a big ringed planet low over the horizon
        cx, cy, r = 400, HORIZON_Y - 40, 120
        for i in range(r, 0, -2):
            pygame.draw.circle(bg, _mix((40, 30, 90), (150, 120, 230), 1 - i / float(r)),
                               (cx - (r - i) // 3, cy - (r - i) // 3), i)
        pygame.draw.ellipse(bg, (190, 170, 255), (cx - 190, cy - 22, 380, 44), 3)
        pygame.draw.rect(bg, (8, 10, 26), (0, HORIZON_Y, W, H - HORIZON_Y))
        self.__dict__["_or_bg_cache"] = bg
        return bg

    def _proj(self, g, xw, z, h=0.0, cam=None):
        """World (x metres sideways, z metres ahead, h metres up) -> screen."""
        s = _scale(z)
        camx = g.x * orr.LANE_W * 0.55 if cam is None else cam
        sx = W / 2 + (xw - camx) * PPM * s
        sy = HORIZON_Y + (BASE_Y - HORIZON_Y) * s - h * PPM * s
        return sx, sy, s

    def draw_orbit_world(self, g):
        scr = self.screen
        shake = 0
        if g.crashed > 0:
            shake = int(10 * g.crashed / orr.CRASH_TIME)
        ox = random.randint(-shake, shake) if shake else 0
        scr.blit(self._or_bg(), (ox, 0))
        self._draw_tunnel(g)
        # things far -> near, the player in between
        things = sorted(g.things, key=lambda t: -t["z"])
        drawn_player = False
        for t in things:
            if t["z"] < 0 and not drawn_player:
                self._draw_player(g)
                drawn_player = True
            self._draw_thing(g, t)
        if not drawn_player:
            self._draw_player(g)
        self._draw_effects(g)
        if g.shield_flash > 0 or (g.crashed > 0 and g.crashed > orr.CRASH_TIME - 0.25):
            flash = pygame.Surface((W, H), pygame.SRCALPHA)
            flash.fill((110, 190, 255, 70) if g.shield_flash > 0 else (255, 60, 60, 90))
            scr.blit(flash, (0, 0))
        self._draw_orbit_hud(g)

    def _draw_tunnel(self, g):
        scr = self.screen
        off = g.dist % ARCH_EVERY
        # floor between the walls
        near_l = self._proj(g, -WALL_X, -1.5)
        near_r = self._proj(g, WALL_X, -1.5)
        far_l = self._proj(g, -WALL_X, FAR_Z)
        far_r = self._proj(g, WALL_X, FAR_Z)
        pygame.draw.polygon(scr, (14, 18, 40), [(near_l[0], near_l[1]), (near_r[0], near_r[1]),
                                                (far_r[0], far_r[1]), (far_l[0], far_l[1])])
        # side walls: darker panels up to the arch height
        for side in (-1, 1):
            a = self._proj(g, side * WALL_X, -1.5)
            b = self._proj(g, side * WALL_X, FAR_Z)
            at = self._proj(g, side * WALL_X, -1.5, ARCH_H)
            bt = self._proj(g, side * WALL_X, FAR_Z, ARCH_H)
            pygame.draw.polygon(scr, (10, 14, 34), [(a[0], a[1]), (b[0], b[1]), (bt[0], bt[1]),
                                                    (at[0], at[1])])
        # cross bars under the rails (they make the speed visible)
        toff = g.dist % TIE_EVERY
        z = TIE_EVERY - toff - TIE_EVERY
        while z < 70:
            if z > -1.5:
                l = self._proj(g, -WALL_X + 0.4, z)
                r = self._proj(g, WALL_X - 0.4, z)
                col = _mix((14, 18, 40), (40, 60, 110), max(0.0, 1 - z / 70.0))
                pygame.draw.line(scr, col, (l[0], l[1]), (r[0], r[1]), max(1, int(4 * l[2])))
            z += TIE_EVERY
        # the three glowing rails
        for lane in orr.LANES:
            for dx, width, col in ((0, 7, (20, 60, 110)), (0, 3, RAIL_COL)):
                a = self._proj(g, lane * orr.LANE_W, -1.5)
                b = self._proj(g, lane * orr.LANE_W, FAR_Z)
                pygame.draw.line(scr, col, (a[0], a[1]), (b[0], b[1]), width)
        # neon arches, far -> near
        z = FAR_Z - ((FAR_Z + off) % ARCH_EVERY)
        n = int((g.dist + z) // ARCH_EVERY)
        while z > -2:
            col = ARCH_COLS[n % 3]
            fade = max(0.15, min(1.0, 1.2 - z / FAR_Z))
            c = _mix((10, 14, 34), col, fade)
            pts = [self._proj(g, -WALL_X, z), self._proj(g, -WALL_X, z, ARCH_H),
                   self._proj(g, WALL_X, z, ARCH_H), self._proj(g, WALL_X, z)]
            w = max(1, int(6 * pts[0][2]))
            pygame.draw.lines(scr, c, False, [(p[0], p[1]) for p in pts], w)
            z -= ARCH_EVERY
            n -= 1

    # ------------------------------------------------------------------
    def _box(self, g, xw, z, depth, w, h, front, side, top):
        """A box standing on the floor: front face at z, going back `depth` metres."""
        scr = self.screen
        z0 = max(-0.9, z)
        z1 = max(z0 + 0.05, z + depth)
        fl = self._proj(g, xw - w / 2, z0)
        fr = self._proj(g, xw + w / 2, z0)
        ftl = self._proj(g, xw - w / 2, z0, h)
        ftr = self._proj(g, xw + w / 2, z0, h)
        bl = self._proj(g, xw - w / 2, z1, h)
        br = self._proj(g, xw + w / 2, z1, h)
        # the side you can see (towards the middle of the screen)
        if fr[0] < W / 2:
            bsr = self._proj(g, xw + w / 2, z1)
            pygame.draw.polygon(scr, side, [(fr[0], fr[1]), (bsr[0], bsr[1]), (br[0], br[1]),
                                            (ftr[0], ftr[1])])
        elif fl[0] > W / 2:
            bsl = self._proj(g, xw - w / 2, z1)
            pygame.draw.polygon(scr, side, [(fl[0], fl[1]), (bsl[0], bsl[1]), (bl[0], bl[1]),
                                            (ftl[0], ftl[1])])
        pygame.draw.polygon(scr, top, [(ftl[0], ftl[1]), (ftr[0], ftr[1]), (br[0], br[1]),
                                       (bl[0], bl[1])])
        rect = pygame.Rect(int(ftl[0]), int(ftl[1]), max(1, int(fr[0] - fl[0])),
                           max(1, int(fl[1] - ftl[1])))
        pygame.draw.rect(scr, front, rect)
        return rect, fl[2]

    def _draw_thing(self, g, t):
        scr = self.screen
        k = t["k"]
        xw = t["lane"] * orr.LANE_W
        z = t["z"]
        if z > FAR_Z:
            return
        if k == "crate":
            rect, s = self._box(g, xw, z, t["len"], 1.6, orr.CRATE_H, (210, 120, 40),
                                (150, 80, 30), (240, 160, 70))
            # warning stripes
            if rect.w > 8:
                for i in range(4):
                    x = rect.x + (i + 0.5) * rect.w / 4
                    pygame.draw.line(scr, (40, 25, 10), (x - rect.h * 0.3, rect.bottom - 2),
                                     (x + rect.h * 0.3, rect.y + 2), max(1, int(5 * s)))
                pygame.draw.rect(scr, (255, 210, 120), rect, max(1, int(3 * s)))
        elif k == "gate":
            s = _scale(z)
            for side in (-1, 1):
                a = self._proj(g, xw + side * 0.95, z)
                b = self._proj(g, xw + side * 0.95, z, 2.0)
                pygame.draw.line(scr, (120, 130, 160), (a[0], a[1]), (b[0], b[1]), max(2, int(10 * s)))
                pygame.draw.circle(scr, (255, 80, 80), (int(b[0]), int(b[1])), max(2, int(7 * s)))
            pulse = 0.6 + 0.4 * math.sin(time.monotonic() * 20)
            for hh in (0.95, 1.3, 1.65):
                a = self._proj(g, xw - 0.95, z, hh)
                b = self._proj(g, xw + 0.95, z, hh)
                pygame.draw.line(scr, _mix((120, 0, 20), (255, 70, 90), pulse),
                                 (a[0], a[1]), (b[0], b[1]), max(2, int(9 * s)))
                pygame.draw.line(scr, (255, 220, 220), (a[0], a[1]), (b[0], b[1]), max(1, int(3 * s)))
        elif k == "tram":
            drive = t.get("drive")
            body = (200, 215, 230) if not drive else (230, 200, 205)
            rect, s = self._box(g, xw, z, t["len"], 1.9, orr.TRAM_H, body,
                                _mix(body, (40, 50, 80), 0.45), _mix(body, (255, 255, 255), 0.2))
            if rect.w > 6:
                # windscreen, stripe and lights
                ws = pygame.Rect(rect.x + rect.w * 0.12, rect.y + rect.h * 0.16,
                                 rect.w * 0.76, rect.h * 0.3)
                pygame.draw.rect(scr, (30, 60, 100), ws, border_radius=max(1, int(8 * s)))
                stripe = (40, 200, 190) if not drive else (230, 60, 70)
                pygame.draw.rect(scr, stripe, (rect.x, rect.y + rect.h * 0.58, rect.w, rect.h * 0.08))
                on = not drive or int(time.monotonic() * 8) % 2
                lc = (255, 250, 200) if not drive else ((255, 60, 60) if on else (90, 20, 20))
                for fx in (0.2, 0.8):
                    pygame.draw.circle(scr, lc, (int(rect.x + rect.w * fx), int(rect.y + rect.h * 0.8)),
                                       max(2, int(10 * s)))
                pygame.draw.rect(scr, (60, 70, 100), rect, max(1, int(3 * s)))
        elif k == "orb":
            x, y, s = self._proj(g, t["lane"] * orr.LANE_W, z, t["h"] + 0.3)
            r = max(2, int(15 * s))
            spin = abs(math.sin(time.monotonic() * 5 + t["z"] * 0.3))
            pygame.draw.circle(scr, (110, 80, 10), (int(x), int(y)), r + max(1, int(4 * s)))
            pygame.draw.ellipse(scr, ORB_COL, (x - r * max(0.3, spin), y - r, 2 * r * max(0.3, spin), 2 * r))
            pygame.draw.circle(scr, WHITE, (int(x - r * 0.2), int(y - r * 0.3)), max(1, r // 3))
        elif k == "power":
            x, y, s = self._proj(g, xw, z, t["h"] + 0.4)
            r = max(3, int(30 * s))
            col = POWER_COLS[t["p"]]
            bob = int(5 * s * math.sin(time.monotonic() * 4))
            pygame.draw.circle(scr, _mix(col, (0, 0, 0), 0.6), (int(x), int(y) + bob), r + max(1, int(5 * s)))
            pygame.draw.circle(scr, col, (int(x), int(y) + bob), r)
            pygame.draw.circle(scr, WHITE, (int(x), int(y) + bob), r, max(1, int(3 * s)))
            if r > 10:
                f = self.font_small if r > 18 else self.font_tiny
                self.text(POWER_LETTER[t["p"]], f, (20, 20, 40), (int(x), int(y) + bob), "center")

    # ------------------------------------------------------------------
    def _draw_player(self, g):
        x, y, s = self._proj(g, g.x * orr.LANE_W, 0.0, 0.0)
        # shadow on the rail
        pygame.draw.ellipse(self.screen, (5, 8, 20), (x - 34, y - 8, 68, 16))
        lift = g.h * PPM * s
        t = g.run_anim
        if g.crashed > 0:
            tumble = (orr.CRASH_TIME - g.crashed) * 9
            self.draw_zip(x, y - lift, 1.0, t, tilt=tumble)
            return
        self.draw_zip(x, y - lift, 1.0, t, slide=g.slide > 0 and not g.jumping,
                      jet=g.power_on("jet"), air=g.jumping, magnet=g.power_on("magnet"))
        if g.powers.get("shield"):
            r = 62
            pygame.draw.circle(self.screen, (110, 190, 255), (int(x), int(y - lift - 50)), r, 3)

    def draw_zip(self, x, y, scale, t, slide=False, jet=False, air=False, tilt=0.0, magnet=False):
        """Zip, the courier robot. (x, y) = between the feet."""
        scr = self.screen
        u = scale
        if slide:                                   # low and leaning back
            body = pygame.Rect(0, 0, int(70 * u), int(40 * u))
            body.midbottom = (int(x), int(y - 6 * u))
            pygame.draw.rect(scr, ZIP_BODY, body, border_radius=int(18 * u))
            pygame.draw.rect(scr, ZIP_TRIM, (body.x, body.centery - 3 * u, body.w, 7 * u))
            visor = pygame.Rect(0, 0, int(30 * u), int(12 * u))
            visor.center = (body.right - int(20 * u), body.y + int(12 * u))
            pygame.draw.rect(scr, ZIP_DARK, visor, border_radius=int(6 * u))
            pygame.draw.circle(scr, (90, 255, 230), visor.center, max(2, int(4 * u)))
            # sparks from the skid
            for i in range(3):
                sx = body.x - (i * 9 + (t * 60) % 9) * u
                pygame.draw.line(scr, GOLD, (sx, y - 2), (sx - 8 * u, y - 6 * u), 2)
            return
        # legs: two pistons that swing while running
        swing = 0.0 if air else math.sin(t * 2.4)
        for side, ph in ((-1, swing), (1, -swing)):
            hip = (x + side * 12 * u, y - 34 * u)
            foot = (x + side * 12 * u + ph * 10 * u, y - (2 if not air else 10) * u - max(0, ph) * 8 * u)
            pygame.draw.line(scr, (120, 130, 160), hip, foot, max(2, int(8 * u)))
            pygame.draw.ellipse(scr, ZIP_DARK, (foot[0] - 10 * u, foot[1] - 5 * u, 20 * u, 10 * u))
            if jet:
                fl = 14 + 8 * abs(math.sin(time.monotonic() * 30 + side))
                pygame.draw.polygon(scr, (255, 160, 40), [(foot[0] - 6 * u, foot[1] + 3 * u),
                                                          (foot[0] + 6 * u, foot[1] + 3 * u),
                                                          (foot[0], foot[1] + fl * u)])
        # body: a rounded capsule with a teal band
        bob = 0 if air else abs(math.sin(t * 2.4)) * 4 * u
        body = pygame.Rect(0, 0, int(56 * u), int(62 * u))
        body.midbottom = (int(x), int(y - 30 * u - bob))
        if tilt:
            surf = pygame.Surface((body.w + 40, body.h + 60), pygame.SRCALPHA)
            r = pygame.Rect(20, 30, body.w, body.h)
            pygame.draw.rect(surf, ZIP_BODY, r, border_radius=int(22 * u))
            pygame.draw.rect(surf, ZIP_TRIM, (r.x, r.centery, r.w, 9 * u))
            rot = pygame.transform.rotate(surf, math.degrees(tilt) % 360)
            scr.blit(rot, rot.get_rect(center=body.center))
            return
        pygame.draw.rect(scr, ZIP_BODY, body, border_radius=int(22 * u))
        pygame.draw.rect(scr, ZIP_TRIM, (body.x, body.centery + 2 * u, body.w, 9 * u))
        # backpack (the parcel it delivers)
        pygame.draw.rect(scr, (210, 140, 60), (body.x - 8 * u, body.y + 14 * u, 12 * u, 26 * u),
                         border_radius=int(3 * u))
        # visor with one big eye (seen from behind: a glow on the sides)
        visor = pygame.Rect(0, 0, int(44 * u), int(16 * u))
        visor.center = (body.centerx, body.y + int(18 * u))
        pygame.draw.rect(scr, ZIP_DARK, visor, border_radius=int(8 * u))
        eye_x = visor.centerx + int(10 * u * math.sin(t * 0.7))
        pygame.draw.circle(scr, (90, 255, 230), (eye_x, visor.centery), max(2, int(5 * u)))
        # antenna
        tip = (body.centerx + 6 * u, body.y - 16 * u)
        pygame.draw.line(scr, (150, 160, 190), (body.centerx + 4 * u, body.y + 2 * u), tip, max(1, int(3 * u)))
        glow = (255, 90, 120) if magnet else GOLD
        pygame.draw.circle(scr, glow, (int(tip[0]), int(tip[1])), max(2, int(5 * u)))
        pygame.draw.rect(scr, (60, 70, 100), body, max(1, int(2 * u)), border_radius=int(22 * u))

    def _draw_effects(self, g):
        for lane, z, h, age, kind in g.effects:
            x, y, s = self._proj(g, lane * orr.LANE_W, max(z, 0.2), h + 0.5)
            r = int(10 + 60 * age)
            col = {"orb": ORB_COL, "power": (255, 255, 255), "shield": (110, 190, 255),
                   "crash": (255, 90, 60)}[kind]
            pygame.draw.circle(self.screen, col, (int(x), int(y)), r, 3)

    def _draw_orbit_hud(self, g):
        self.text("%d" % g.score, self.font_big, WHITE, (16, 10))
        self.text("%d M" % int(g.dist), self.font_small, (150, 180, 240), (18, 58))
        # orbs on the right
        pygame.draw.circle(self.screen, ORB_COL, (W - 26, 30), 11)
        self.text("%d" % g.orbs, self.font_med, ORB_COL, (W - 44, 30), "midright")
        # power-ups with a bar for the time left
        y = 64
        for k in orr.POWER_KINDS:
            if k not in g.powers:
                continue
            col = POWER_COLS[k]
            pygame.draw.circle(self.screen, col, (W - 26, y + 10), 11)
            self.text(POWER_LETTER[k], self.font_tiny, (20, 20, 40), (W - 26, y + 10), "center")
            if k != "shield":
                frac = max(0.0, g.powers[k] / orr.POWER_TIME)
                pygame.draw.rect(self.screen, (40, 40, 70), (W - 130, y + 6, 90, 8))
                pygame.draw.rect(self.screen, col, (W - 130, y + 6, int(90 * frac), 8))
            y += 28
        if g.banner:
            self.text(g.banner[0], self.font_med, GOLD, (W // 2, 200), "center")
        if g.time < 4.0 and not g.crashed:
            self.text("LEFT / RIGHT : CHANGE RAIL", self.font_small, WHITE, (W // 2, 140), "center")
            self.text("UP or B2 : JUMP      DOWN : SLIDE", self.font_small, WHITE, (W // 2, 168), "center")

    # ------------------------------------------------------------------
    # Start screen card and menu picture
    # ------------------------------------------------------------------
    def draw_orbit_icon(self, box, t):
        scr = self.screen
        cx, base = box.centerx, box.bottom - 14
        for dx in (-30, 0, 30):
            pygame.draw.line(scr, RAIL_COL, (cx + dx * 1.6, box.bottom), (cx + dx * 0.4, box.y + 20), 2)
        self.draw_zip(cx, base, 0.75, (t or 1.0) * 6)

    def draw_orbit_scene(self, t):
        """Orbit Run menu: Zip running on the rails near the bottom."""
        scr = self.screen
        cx = W // 2
        for dx in (-1, 0, 1):
            pygame.draw.line(scr, (20, 60, 110), (cx + dx * 260, 960), (cx + dx * 40, 600), 7)
            pygame.draw.line(scr, RAIL_COL, (cx + dx * 260, 960), (cx + dx * 40, 600), 3)
        off = (t * 3) % 1.0
        for i in range(8):
            f = ((i + off) / 8.0) ** 2
            y = 600 + 360 * f
            w = 80 + 440 * f
            pygame.draw.line(scr, (40, 60, 110), (cx - w / 2, y), (cx + w / 2, y), 2)
        self.draw_zip(cx, 830, 1.2, t * 9)
