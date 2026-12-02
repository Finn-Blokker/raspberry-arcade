"""
Giantfall - swing on grappling hooks and topple stone giants.

You are Wren, a rope-runner of a walled city. Stone giants walk in from the
fields to smash the city wall. Your only weapon: twin grappling hooks and a
blade. Swing between rooftops, trees and even the giants themselves, and fly
FAST through the glowing rune on the back of a giant's neck to cut it.
Hitting a giant anywhere else just bounces you off. Watch out for their hands.

Controls (the arcade's stick + 2 buttons):
* B2 (hold)       shoot a hook to the best anchor above you and swing on it.
                  Let go of B2 to let go of the rope and fly.
* stick L / R     run on roofs, push while swinging or flying (uses gas)
* stick up        reel the rope in (uses gas)   stick down: let rope out
* B1              menu

Gas refills by itself, faster when you stand on something.
Kills in one flight (without touching the ground) build a combo.
The game ends when the wall breaks or you run out of hearts.

This file has no drawing - see giantfall_ui.py. Units: world pixels, y down.
"""
import math
import random

WORLD_W = 2300
GROUND_Y = 900
WALL_X = 70                       # the city wall is from x 0 to here
WALL_TOP = 430
WALL_HP = 100.0

GRAVITY = 950.0
RUN_SPEED = 270.0
ROPE_RANGE = 430.0
ROPE_MIN = 50.0
REEL_SPEED = 300.0
AUTO_REEL = 90.0                  # the gear always pulls the rope in a bit
HOOK_PULL = 520.0                 # speed toward the anchor when the hook bites
SWING_PUSH = 520.0                # sideways push on the rope
AIR_PUSH = 260.0
MAX_SPEED = 950.0
GAS_MAX = 100.0
GAS_REGEN = 12.0                  # per second, always
GAS_REGEN_STAND = 45.0            # extra when standing
GAS_PUSH = 22.0                   # per second of pushing
GAS_REEL = 30.0
POLE_H = 38                       # roof hook poles stick up this far
SLASH_SPEED = 300.0
ASSIST_RANGE = 150.0              # the blade assist starts this close to a rune               # you must be this fast to cut a rune
PLAYER_R = 12
START_HEARTS = 3
MAX_HEARTS = 5
INVULN = 1.5

GIANTS = {
    # height, walk speed, points, armour (extra hits on the rune), colour seed
    "runt":     {"h": 230, "speed": 38.0, "points": 100, "armor": 0},
    "sprinter": {"h": 270, "speed": 85.0, "points": 150, "armor": 0},
    "brute":    {"h": 390, "speed": 26.0, "points": 200, "armor": 0},
    "colossus": {"h": 530, "speed": 17.0, "points": 400, "armor": 1},
}
WALL_DPS = {"runt": 1.2, "sprinter": 1.5, "brute": 2.5, "colossus": 4.0}


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Giant:
    def __init__(self, kind, x, speed_mul, rng):
        spec = GIANTS[kind]
        self.k = kind
        self.x = float(x)                # feet (middle)
        self.h = spec["h"] * rng.uniform(0.92, 1.08)
        self.speed = spec["speed"] * speed_mul * rng.uniform(0.9, 1.1)
        self.armor = spec["armor"]
        self.t = rng.uniform(0, 10)
        self.state = "walk"              # walk / bash / fall
        self.fall = 0.0
        self.swipe = 0.0                 # > 0 while swiping (counts down)
        self.swipe_side = -1
        self.swipe_cool = rng.uniform(1.0, 2.5)
        self.flash = 0.0
        self.shade = rng.uniform(-12, 12)

    # body parts (world coordinates) --------------------------------------
    @property
    def top(self):
        return GROUND_Y - self.h

    def head(self):
        return self.x - 0.02 * self.h, self.top + 0.10 * self.h, 0.085 * self.h

    def nape(self):
        """The rune: back of the neck. Giants walk left, so the back is right."""
        return self.x + 0.085 * self.h, self.top + 0.19 * self.h

    def torso(self):
        """(x0, y0, x1, y1) of the chest and belly."""
        h = self.h
        return self.x - 0.13 * h, self.top + 0.22 * h, self.x + 0.13 * h, self.top + 0.6 * h

    def shoulder(self, side):
        return self.x + side * 0.15 * self.h, self.top + 0.25 * self.h

    def hand(self):
        """Where the swiping hand is now (or the resting hand)."""
        sx, sy = self.shoulder(self.swipe_side)
        arm = 0.45 * self.h
        if self.swipe > 0:
            # 0..0.45 s: wind up (arm goes up), then a fast sweep down/across
            p = 1.0 - self.swipe / 1.0
            if p < 0.45:
                a = math.pi / 2 + (p / 0.45) * 1.9          # down -> up behind
            else:
                a = math.pi / 2 + 1.9 - ((p - 0.45) / 0.55) * 3.0
            ang = a if self.swipe_side < 0 else math.pi - a
        else:
            ang = math.pi / 2 + math.sin(self.t * 3) * 0.25 * -self.swipe_side
        return sx + math.cos(ang) * arm, sy + math.sin(ang) * arm

    def hand_dangerous(self):
        p = 1.0 - self.swipe / 1.0
        return self.swipe > 0 and p >= 0.45

    def anchors(self):
        return [self.shoulder(-1), self.shoulder(1), (self.x, self.top + 0.02 * self.h)]


class Giantfall:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self._build_city()
        self.x, self.y = 240.0, 0.0
        b = self._roof_at(self.x)
        self.y = (b[1] if b else GROUND_Y) - PLAYER_R
        self.vx, self.vy = 0.0, 0.0
        self.face = 1
        self.hook = None                 # {"x","y"} or {"g": giant, "dx", "dy"} plus "len"
        self.aim = None                  # the anchor B2 would pick now
        self.gas = GAS_MAX
        self.hearts = START_HEARTS
        self.wall_hp = WALL_HP
        self.invuln = 0.0
        self.standing = True
        self.on_ground = False
        self.score = 0
        self.kills = 0
        self.combo = 0
        self.best_combo = 0
        self.wave = 0
        self.to_spawn = []
        self.spawn_t = 0.0
        self.break_t = 2.5               # calm before wave 1
        self.giants = []
        self.effects = []                # [x, y, age, life, kind, extra]
        self.banner = None               # (big, small, seconds left)
        self.time = 0.0
        self.run_anim = 0.0
        self.slash_t = 0.0               # > 0: blade swing animation
        self.dead = 0.0
        self.game_over = False
        self.prev_fire = False

    # ------------------------------------------------------------------
    # the city
    # ------------------------------------------------------------------
    def _build_city(self):
        rng = self.rng
        self.buildings = []              # (x, top, w)
        x = 130
        while x < 1450:
            w = rng.randint(90, 150)
            h = rng.randint(170, 400)
            self.buildings.append((x, GROUND_Y - h, w))
            x += w + rng.randint(50, 120)
        self.trees = []                  # (x, top)
        x = 1560
        while x < WORLD_W - 120:
            self.trees.append((x, GROUND_Y - rng.randint(300, 470)))
            x += rng.randint(150, 230)
        self.fixed_anchors = [(WALL_X - 6, WALL_TOP)]
        for bx, top, w in self.buildings:            # hook poles on the roofs
            self.fixed_anchors += [(bx + 14, top - POLE_H), (bx + w - 14, top - POLE_H)]
        self.fixed_anchors += [(tx, top) for tx, top in self.trees]

    def _roof_at(self, x):
        for b in self.buildings:
            if b[0] <= x <= b[0] + b[2]:
                return b
        return None

    # ------------------------------------------------------------------
    # main step
    # ------------------------------------------------------------------
    def update(self, dt_ms, left, right, up, down, fire):
        dt = min(0.033, dt_ms / 1000.0)
        self._update_effects(dt)
        if self.game_over:
            return
        if self.dead:
            self.dead += dt
            self.vy += GRAVITY * dt
            self.y = min(GROUND_Y - PLAYER_R, self.y + self.vy * dt)
            self._move_giants(dt)
            if self.dead > 1.6:
                self.game_over = True
            return
        self.time += dt
        self.invuln = max(0.0, self.invuln - dt)
        self.slash_t = max(0.0, self.slash_t - dt)
        if self.banner:
            self.banner = (self.banner[0], self.banner[1], self.banner[2] - dt)
            if self.banner[2] <= 0:
                self.banner = None

        self._waves(dt)
        self._move_giants(dt)
        self._player(dt, left, right, up, down, fire)
        self._slash_and_bump()
        self.prev_fire = fire
        if self.hearts <= 0 or self.wall_hp <= 0:
            self.hearts = max(0, self.hearts)
            self.wall_hp = max(0.0, self.wall_hp)
            self.hook = None
            self.dead = 0.001
            self.banner = ("THE WALL HAS FALLEN" if self.wall_hp <= 0 else "YOU FELL", "", 3.0)

    # ------------------------------------------------------------------
    # the player
    # ------------------------------------------------------------------
    def _anchor_pos(self, hook):
        if "g" in hook:
            g = hook["g"]
            return g.x + hook["dx"], g.top + hook["dy"]
        return hook["x"], hook["y"]

    def _pick_anchor(self, sx):
        best, best_s = None, 1e9
        dirx = sx if sx else (1 if self.vx > 40 else -1 if self.vx < -40 else self.face)
        cands = [(x, y, None) for x, y in self.fixed_anchors]
        for g in self.giants:
            if g.state != "fall":
                cands += [(x, y, g) for x, y in g.anchors()]
        for ax, ay, g in cands:
            dx, dy = ax - self.x, ay - self.y
            d = math.hypot(dx, dy)
            if d > ROPE_RANGE or d < 80 or ay > self.y - 25:
                continue
            s = d - 170 * dirx * dx / d + 60 * abs(dx) / d * (0 if dirx * dx > 0 else 1)
            if s < best_s:
                best, best_s = (ax, ay, g), s
        return best

    def _player(self, dt, left, right, up, down, fire):
        sx = (1 if right else 0) - (1 if left else 0)
        if sx:
            self.face = sx
        # gas
        regen = GAS_REGEN + (GAS_REGEN_STAND if self.standing else 0.0)
        self.gas = min(GAS_MAX, self.gas + regen * dt)

        # hooks
        self.aim = None if self.hook else self._pick_anchor(sx)
        if fire and not self.hook and (not self.prev_fire or self.aim):
            a = self.aim
            if a:
                ax, ay, g = a
                d = math.hypot(ax - self.x, ay - self.y)
                if g:
                    self.hook = {"g": g, "dx": ax - g.x, "dy": ay - g.top, "len": d}
                else:
                    self.hook = {"x": ax, "y": ay, "len": d}
                self.hook["len"] = max(ROPE_MIN, d * 0.96)
                self.effects.append([ax, ay, 0.0, 0.25, "hook", None])
                # the gear yanks you toward the anchor: that starts the swing
                ux, uy = (ax - self.x) / (d or 1.0), (ay - self.y) / (d or 1.0)
                self.vx += ux * HOOK_PULL
                self.vy = min(self.vy, 0.0) + uy * HOOK_PULL
        if not fire:
            self.hook = None
        if self.hook and "g" in self.hook and self.hook["g"].state == "fall":
            self.hook = None

        # forces
        self.vy += GRAVITY * dt
        if self.hook:
            if sx and self.gas > 0:
                self.vx += sx * SWING_PUSH * dt
                self.gas = max(0.0, self.gas - GAS_PUSH * dt)
            if up and self.gas > 0:
                self.hook["len"] = max(ROPE_MIN, self.hook["len"] - REEL_SPEED * dt)
                self.gas = max(0.0, self.gas - GAS_REEL * dt)
            elif down:
                self.hook["len"] = min(ROPE_RANGE, self.hook["len"] + 220 * dt)
            else:
                self.hook["len"] = max(ROPE_MIN, self.hook["len"] - AUTO_REEL * dt)
        elif self.standing:
            self.vx = sx * RUN_SPEED
            if sx:
                self.run_anim += dt
        else:
            if sx and self.gas > 0:
                self.vx += sx * AIR_PUSH * dt
                self.gas = max(0.0, self.gas - GAS_PUSH * 0.6 * dt)
            if up and self.gas > 0 and self.vy > -200:       # a little gas lift
                self.vy -= 700 * dt
                self.gas = max(0.0, self.gas - GAS_REEL * dt)
            self.vx *= (1 - 0.15 * dt)

        sp = math.hypot(self.vx, self.vy)
        if sp > MAX_SPEED:
            self.vx *= MAX_SPEED / sp
            self.vy *= MAX_SPEED / sp
        ox, oy = self.x, self.y
        self.x += self.vx * dt
        self.y += self.vy * dt

        # the rope keeps you on a circle around the anchor
        if self.hook:
            ax, ay = self._anchor_pos(self.hook)
            dx, dy = self.x - ax, self.y - ay
            d = math.hypot(dx, dy) or 1.0
            L = self.hook["len"]
            if d > L:
                nx, ny = dx / d, dy / d
                self.x, self.y = ax + nx * L, ay + ny * L
                out = self.vx * nx + self.vy * ny
                if out > 0:
                    self.vx -= out * nx
                    self.vy -= out * ny

        self._collide(ox, oy)

    def _collide(self, ox, oy):
        r = PLAYER_R
        was_standing = self.standing
        self.standing = False
        self.on_ground = False
        solids = [(0, WALL_TOP, WALL_X)] + self.buildings
        for bx, top, w in solids:
            if self.x + r <= bx or self.x - r >= bx + w or self.y + r <= top:
                continue
            # landing on the roof?
            if oy + r <= top + 2 and self.vy >= 0:
                self.y = top - r
                self.vy = 0.0
                self.standing = True
            elif ox + r <= bx:
                self.x = bx - r
                self.vx = min(0.0, self.vx) * -0.2
            elif ox - r >= bx + w:
                self.x = bx + w + r
                self.vx = max(0.0, self.vx) * -0.2
            else:                              # inside somehow: pop to the roof
                self.y = top - r
                self.vy = 0.0
                self.standing = True
        if self.y + r >= GROUND_Y:
            self.y = GROUND_Y - r
            self.vy = 0.0
            self.standing = True
            self.on_ground = True
        if self.x < WALL_X + r and self.y > WALL_TOP:
            self.x = WALL_X + r
        self.x = _clamp(self.x, r, WORLD_W - r)
        self.y = max(-700.0, self.y)
        if self.standing:
            if self.hook is None:
                self.vx *= 0.5 if not was_standing else 1.0
            if self.on_ground and self.combo:
                self.combo = 0

    # ------------------------------------------------------------------
    # cutting and getting hit
    # ------------------------------------------------------------------
    def _slash_and_bump(self):
        sp = math.hypot(self.vx, self.vy)
        # blade assist: flying fast roughly at a rune pulls you onto it
        if sp >= SLASH_SPEED * 0.9:
            for g in self.giants:
                if g.state == "fall":
                    continue
                nx, ny = g.nape()
                dx, dy = nx - self.x, ny - self.y
                d = math.hypot(dx, dy)
                if 1.0 < d < ASSIST_RANGE and (self.vx * dx + self.vy * dy) / (sp * d) > 0.6:
                    self.vx, self.vy = dx / d * sp, dy / d * sp
                    break
        for g in self.giants:
            if g.state == "fall":
                continue
            nx, ny = g.nape()
            reach = 0.05 * g.h + 20
            if (self.x - nx) ** 2 + (self.y - ny) ** 2 < reach * reach:
                if sp >= SLASH_SPEED:
                    self._cut(g)
                    continue
                elif self.slash_t <= 0:
                    self.effects.append([nx, ny, 0.0, 0.3, "slow", None])
                    self.slash_t = 0.3
            # bumping into the body
            x0, y0, x1, y1 = g.torso()
            hx, hy, hr = g.head()
            in_torso = x0 - PLAYER_R < self.x < x1 + PLAYER_R and y0 - PLAYER_R < self.y < y1 + PLAYER_R
            in_head = (self.x - hx) ** 2 + (self.y - hy) ** 2 < (hr + PLAYER_R) ** 2
            if in_torso or in_head:
                cx, cy = (hx, hy) if in_head else ((x0 + x1) / 2, (y0 + y1) / 2)
                dx, dy = self.x - cx, self.y - cy
                d = math.hypot(dx, dy) or 1.0
                self.vx = dx / d * max(220.0, sp * 0.45)
                self.vy = dy / d * max(220.0, sp * 0.45)
                self.x += dx / d * 6
                self.y += dy / d * 6
            # the hand
            if g.hand_dangerous() and self.invuln <= 0:
                hx, hy = g.hand()
                hr = 0.07 * g.h + 10
                if (self.x - hx) ** 2 + (self.y - hy) ** 2 < (hr + PLAYER_R) ** 2:
                    self.hearts -= 1
                    self.invuln = INVULN
                    self.hook = None
                    self.vx = (self.x - g.x) / (abs(self.x - g.x) or 1.0) * 420
                    self.vy = 260.0
                    self.combo = 0
                    self.effects.append([self.x, self.y, 0.0, 0.5, "hurt", None])

    def _cut(self, g):
        nx, ny = g.nape()
        self.slash_t = 0.25
        if g.armor > 0:
            g.armor -= 1
            g.flash = 0.25
            self.effects.append([nx, ny, 0.0, 0.5, "armor", None])
            # bounce back the way you came
            self.vx, self.vy = -self.vx * 0.5, -abs(self.vy) * 0.3 - 200
            self.score += 50
            return
        g.state = "fall"
        g.fall = 0.0
        self.kills += 1
        self.combo += 1
        self.best_combo = max(self.best_combo, self.combo)
        pts = GIANTS[g.k]["points"] * min(5, self.combo)
        self.score += pts
        self.effects.append([nx, ny, 0.0, 0.7, "cut", pts])
        self.gas = min(GAS_MAX, self.gas + 30)       # a cut gives you gas back
        if self.hook and self.hook.get("g") is g:
            self.hook = None

    # ------------------------------------------------------------------
    # giants and waves
    # ------------------------------------------------------------------
    def _waves(self, dt):
        if self.break_t > 0:
            self.break_t -= dt
            if self.break_t <= 0:
                self._start_wave()
            return
        self.spawn_t -= dt
        if self.to_spawn and self.spawn_t <= 0:
            k = self.to_spawn.pop(0)
            mul = 1 + 0.06 * (self.wave - 1)
            self.giants.append(Giant(k, WORLD_W + 80, mul, self.rng))
            self.spawn_t = max(2.2, 7.0 - 0.45 * self.wave) * self.rng.uniform(0.7, 1.2)
        if not self.to_spawn and not self.giants:
            self.score += 250 * self.wave
            self.hearts = min(MAX_HEARTS, self.hearts + 1)
            self.wall_hp = min(WALL_HP, self.wall_hp + 15)
            self.banner = ("WAVE %d CLEAR!" % self.wave, "+1 HEART   WALL REPAIRED", 3.0)
            self.break_t = 4.0

    def _start_wave(self):
        self.wave += 1
        w = self.wave
        n = 2 + w
        pool = ["runt", "runt"] + (["sprinter"] if w >= 2 else []) + \
               (["brute"] if w >= 3 else []) + (["sprinter", "brute"] if w >= 5 else [])
        self.to_spawn = [self.rng.choice(pool) for _ in range(n)]
        if w >= 4:
            for i in range(1 + (w - 4) // 3):
                self.to_spawn.insert(self.rng.randrange(len(self.to_spawn) + 1), "colossus")
        self.spawn_t = 0.5
        self.banner = ("WAVE %d" % w, "%d GIANTS COMING" % len(self.to_spawn), 2.5)

    def _move_giants(self, dt):
        keep = []
        for g in self.giants:
            g.t += dt
            g.flash = max(0.0, g.flash - dt)
            if g.state == "fall":
                g.fall += dt
                if g.fall < 1.8:
                    keep.append(g)
                elif g.fall < 1.85:
                    self.effects.append([g.x, GROUND_Y, 0.0, 0.8, "dust", g.h])
                continue
            keep.append(g)
            front = g.x - 0.16 * g.h
            if front > WALL_X + 6:
                g.state = "walk"
                g.x -= g.speed * dt
            else:
                g.state = "bash"
                self.wall_hp -= WALL_DPS[g.k] * dt
            # swipe at you when you are close
            g.swipe = max(0.0, g.swipe - dt)
            g.swipe_cool -= dt
            if g.swipe <= 0 and g.swipe_cool <= 0 and not self.dead:
                dx, dy = self.x - g.x, self.y - g.top
                if abs(dx) < 0.6 * g.h and -0.1 * g.h < dy < 0.85 * g.h:
                    g.swipe = 1.0
                    g.swipe_side = 1 if dx > 0 else -1
                    g.swipe_cool = self.rng.uniform(1.6, 2.8) / (1 + 0.05 * self.wave)
        self.giants = keep

    def _update_effects(self, dt):
        for fx in self.effects:
            fx[2] += dt
        self.effects = [fx for fx in self.effects if fx[2] < fx[3]]
