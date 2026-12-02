"""
Orbit Run - an endless runner on the rails of a space station.

Zip, a little courier robot, runs along three glowing rails. Stuff comes at
you from the far end of the tunnel and you dodge it:

* cargo crates (low)   -> JUMP over them
* laser gates (high)   -> SLIDE under them
* hover trams (long)   -> switch to another rail (some trams drive at you!)

Collect energy orbs (+5 points each). Power-up capsules:
* MAGNET  - pulls in orbs from all rails for a while
* JET     - jet boots: much higher, longer jumps
* SHIELD  - takes one hit for you
* 2X      - double points for a while

You get faster the further you run. One hit and the run is over (unless you
have a shield). Score = metres run + orbs, doubled while 2X is on.

Controls: LEFT / RIGHT switch rail, UP or B2 jump, DOWN slide (in the air:
drop down fast). This file has no drawing - see orbitrun_ui.py.

World units are metres: x is sideways (rails at -LANE_W, 0, +LANE_W), z is the
distance in front of the player, h is the height above the rail.
"""
import random

LANES = (-1, 0, 1)
LANE_W = 2.2                     # metres between two rails
LANE_SWITCH = 11.0               # rails per second when switching
START_SPEED = 17.0               # metres per second
MAX_SPEED = 44.0
SPEED_UP = 1 / 95.0              # extra m/s per metre run
SPAWN_AHEAD = 150.0              # things appear this far in front of you

GRAVITY = 36.0
JUMP_V = 11.0                    # -> about 1.7 m high, 0.6 s in the air
JET_JUMP_V = 15.5                # jet boots: about 3.3 m high
DROP_V = -22.0                   # DOWN in the air: fall fast
SLIDE_TIME = 0.62

PLAYER_DEPTH = 0.7               # how long the player is (z) for hits
CRATE_H = 1.0                    # you must be higher than this to clear a crate
GATE_LOW = 0.75                  # laser gate: standing up hits it, sliding doesn't
TRAM_LEN = 16.0
TRAM_H = 3.4
TRAM_DRIVE = 9.0                 # driving trams come at you this much faster

ORB_POINTS = 5
POWER_TIME = 10.0
POWER_KINDS = ("magnet", "jet", "shield", "x2")
MAGNET_RANGE = 14.0
CRASH_TIME = 1.1                 # the crash plays this long before game over


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class OrbitRun:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.lane = 0                    # the rail you are going to
        self.x = 0.0                     # where you are now (in rails, -1..1)
        self.h = 0.0                     # height above the rail
        self.vh = 0.0
        self.slide = 0.0                 # > 0 while sliding
        self.speed = START_SPEED
        self.dist = 0.0                  # metres run
        self.orbs = 0
        self.bonus = 0                   # points from orbs
        self.time = 0.0
        self.powers = {}                 # kind -> seconds left (shield: 1 = ready)
        self.things = []                 # obstacles, orbs and capsules in front of you
        self.next_row = 40.0             # z of the next row of obstacles
        self.lane_free_at = {l: 0.0 for l in LANES}   # trams fill a rail until this z
        self.crashed = 0.0               # > 0: crash animation is playing
        self.game_over = False
        self.effects = []                # [x, z, h, age, kind] little flashes
        self.banner = None               # (text, seconds left)
        self.shield_flash = 0.0
        self.run_anim = 0.0              # for the legs
        # a calm start: just orbs for the first metres
        self._orb_line(0, 16.0, 6, 0.0)

    # ------------------------------------------------------------------
    @property
    def score(self):
        return int(self.dist) + self.bonus

    @property
    def jumping(self):
        return self.h > 0.01 or self.vh > 0

    def power_on(self, kind):
        return self.powers.get(kind, 0) > 0

    # ------------------------------------------------------------------
    # input
    # ------------------------------------------------------------------
    def press(self, action):
        if self.crashed or self.game_over:
            return
        if action == "left":
            self.lane = max(-1, self.lane - 1)
        elif action == "right":
            self.lane = min(1, self.lane + 1)
        elif action in ("up", "button2"):
            if not self.jumping:
                self.vh = JET_JUMP_V if self.power_on("jet") else JUMP_V
                self.slide = 0.0
        elif action == "down":
            if self.jumping:
                self.vh = DROP_V                 # quick drop, then slide on landing
                self.slide = SLIDE_TIME
            else:
                self.slide = SLIDE_TIME

    # ------------------------------------------------------------------
    # main step
    # ------------------------------------------------------------------
    def update(self, dt_ms, presses=()):
        dt = min(0.05, dt_ms / 1000.0)
        for a in presses:
            self.press(a)
        self._update_effects(dt)
        if self.game_over:
            return
        if self.crashed:
            self.crashed -= dt
            if self.crashed <= 0:
                self.game_over = True
            return
        self.time += dt
        if self.banner:
            self.banner = (self.banner[0], self.banner[1] - dt)
            if self.banner[1] <= 0:
                self.banner = None
        self.shield_flash = max(0.0, self.shield_flash - dt)

        # speed and distance
        self.speed = min(MAX_SPEED, START_SPEED + self.dist * SPEED_UP)
        step = self.speed * dt
        self.dist += step
        self.run_anim += step

        # sideways: glide to the chosen rail
        d = self.lane - self.x
        move = LANE_SWITCH * dt
        self.x = self.lane if abs(d) <= move else self.x + move * (1 if d > 0 else -1)

        # jumping and sliding
        if self.jumping:
            self.vh -= GRAVITY * dt
            self.h += self.vh * dt
            if self.h <= 0:
                self.h, self.vh = 0.0, 0.0
        self.slide = max(0.0, self.slide - dt) if not self.jumping else self.slide

        # power-ups run out
        for k in list(self.powers):
            if k != "shield":
                self.powers[k] -= dt
                if self.powers[k] <= 0:
                    del self.powers[k]

        # everything comes closer
        for t in self.things:
            t["z"] -= step + (TRAM_DRIVE * dt if t.get("drive") else 0.0)
        self.things = [t for t in self.things if t["z"] + t.get("len", 1.0) > -4]
        for l in LANES:
            self.lane_free_at[l] -= step
        self.next_row -= step
        while self.next_row < SPAWN_AHEAD:
            self._spawn_row(self.next_row)
            self.next_row += self._row_gap()

        self._magnet(dt)
        self._collide()

    # ------------------------------------------------------------------
    # spawning
    # ------------------------------------------------------------------
    def _row_gap(self):
        """Metres between two rows of obstacles: closer together further on."""
        base = max(11.0, 26.0 - self.dist / 120.0)
        return base * self.rng.uniform(0.85, 1.3)

    def _spawn_row(self, z):
        rng = self.rng
        far = self.dist + z                       # how far into the run this row is
        tram_p = min(0.45, 0.12 + far / 4000.0)
        drive_p = 0.0 if far < 600 else min(0.35, (far - 600) / 3000.0)
        kinds = {}
        for l in LANES:
            if self.lane_free_at[l] > z:          # a tram is still in this rail
                kinds[l] = "busy"
                continue
            r = rng.random()
            if r < tram_p:
                kinds[l] = "tram"
            elif r < tram_p + 0.22:
                kinds[l] = "crate"
            elif r < tram_p + 0.22 + (0.18 if far > 150 else 0.0):
                kinds[l] = "gate"
            else:
                kinds[l] = None
        # never block all three rails with trams: you'd have no way out
        blocked = [l for l in LANES if kinds[l] in ("tram", "busy")]
        if len(blocked) == 3:
            free = [l for l in LANES if kinds[l] == "tram"] or [rng.choice(LANES)]
            kinds[rng.choice(free)] = rng.choice((None, "crate", "gate"))
        placed_any = False
        for l in LANES:
            k = kinds[l]
            if k == "tram":
                drive = rng.random() < drive_p
                self.things.append({"k": "tram", "lane": l, "z": z, "len": TRAM_LEN,
                                    "drive": drive})
                # a driving tram closes in faster: keep the rail clear longer
                self.lane_free_at[l] = z + TRAM_LEN * (1.8 if drive else 1.0) + 4.0
                placed_any = True
            elif k == "crate":
                self.things.append({"k": "crate", "lane": l, "z": z, "len": 1.2})
                if rng.random() < 0.6:            # orbs in an arc over the crate
                    for i in range(5):
                        self._orb(l, z - 4.0 + i * 2.0, (0.6, 1.5, 2.0, 1.5, 0.6)[i])
                placed_any = True
            elif k == "gate":
                self.things.append({"k": "gate", "lane": l, "z": z, "len": 0.6})
                placed_any = True
        # orbs and capsules in the free rails
        free = [l for l in LANES if kinds[l] is None]
        if free and rng.random() < 0.55:
            l = rng.choice(free)
            self._orb_line(l, z - 2.0, rng.randint(4, 8), 0.0)
        if free and rng.random() < 0.06 and far > 200:
            self.things.append({"k": "power", "p": rng.choice(POWER_KINDS),
                                "lane": rng.choice(free), "z": z + 3.0, "h": 0.6, "len": 0.8})

    def _orb(self, lane, z, h):
        self.things.append({"k": "orb", "lane": lane, "z": z, "h": h, "len": 0.6})

    def _orb_line(self, lane, z, n, h):
        for i in range(n):
            self._orb(lane, z + i * 2.6, h)

    # ------------------------------------------------------------------
    # collisions
    # ------------------------------------------------------------------
    def _magnet(self, dt):
        if not self.power_on("magnet"):
            return
        for t in self.things:
            if t["k"] == "orb" and 0 < t["z"] < MAGNET_RANGE:
                # fly to the player
                t["lane"] += (self.x - t["lane"]) * min(1.0, 10 * dt)
                t["h"] += (self.h + 0.8 - t["h"]) * min(1.0, 10 * dt)
                t["z"] -= 30 * dt

    def _collide(self):
        keep = []
        for t in self.things:
            near = t["z"] < PLAYER_DEPTH and t["z"] + t.get("len", 1.0) > 0
            same = abs(t["lane"] - self.x) < 0.55
            k = t["k"]
            if near and same and k == "orb" and abs(t["h"] - (self.h + 0.6)) < 1.3:
                self.orbs += 1
                self.bonus += ORB_POINTS * (2 if self.power_on("x2") else 1)
                self.effects.append([t["lane"], 0.0, t["h"], 0.0, "orb"])
                continue
            if near and same and k == "power":
                self._pick_power(t["p"])
                self.effects.append([t["lane"], 0.0, t["h"], 0.0, "power"])
                continue
            if near and same and not t.get("hit") and self._hits(t):
                t["hit"] = True
                if self.powers.get("shield"):
                    del self.powers["shield"]
                    self.shield_flash = 0.6
                    self.effects.append([self.x, 0.0, 1.0, 0.0, "shield"])
                    if k != "tram":           # smash the crate / gate
                        continue
                    # a tram: bounce to a free rail if there is one
                    self._dodge_tram()
                else:
                    self.crashed = CRASH_TIME
                    self.effects.append([self.x, 0.0, 1.0, 0.0, "crash"])
            keep.append(t)
        self.things = keep

    def _hits(self, t):
        k = t["k"]
        if k == "crate":
            return self.h < CRATE_H
        if k == "gate":
            return self.slide <= 0 or self.h > GATE_LOW
        if k == "tram":
            return self.h < TRAM_H
        return False

    def _dodge_tram(self):
        for l in sorted(LANES, key=lambda l: abs(l - self.lane)):
            if not any(t["k"] == "tram" and t["lane"] == l and t["z"] < 3 < t["z"] + t["len"] + 3
                       for t in self.things):
                self.lane = l
                self.x = float(l)
                return

    def _pick_power(self, p):
        if p == "shield":
            self.powers["shield"] = 1
        else:
            self.powers[p] = POWER_TIME
        self.banner = ({"magnet": "MAGNET!", "jet": "JET BOOTS!", "shield": "SHIELD!",
                        "x2": "DOUBLE POINTS!"}[p], 1.6)

    def _update_effects(self, dt):
        for e in self.effects:
            e[3] += dt
        self.effects = [e for e in self.effects if e[3] < 0.5]
