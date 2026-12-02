"""
Void Crawl - a room-by-room dungeon shooter on a wrecked space station.

You are Pip, a small astronaut. Every floor of the station is a map of rooms.
When you walk into a room the doors lock until every enemy in it is gone.
Find the treasure room (an upgrade on a pedestal), then the boss room. Beat
the boss and a hatch opens to the next, harder floor. How deep can you go?

Controls (the arcade's stick + 2 buttons):
* stick       walk (8 directions)
* B2 (hold)   shoot in the direction you are facing. While you hold B2 your
              facing is locked, so you can walk backwards while shooting.
* B1          menu

Health: energy cells, counted in halves (hp 6 = 3 full cells).
Score: 10 per kill, 25 per cleared room, 50 per upgrade, 300 per floor.

This file has no drawing - see voidcrawl_ui.py. Units are screen pixels.
"""
import math
import random

# ---------------------------------------------------------------- the room
TILE = 56
COLS, ROWS = 9, 13                       # tiles inside one room
ROOM_X0, ROOM_Y0 = 18, 150               # top-left of the room's floor on screen
ROOM_W, ROOM_H = COLS * TILE, ROWS * TILE
ROOM_X1, ROOM_Y1 = ROOM_X0 + ROOM_W, ROOM_Y0 + ROOM_H
MID_COL, MID_ROW = COLS // 2, ROWS // 2  # the door lanes stay free of rocks
DOOR_W = 76
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

# ---------------------------------------------------------------- the player
PLAYER_R = 15
BASE_SPEED = 215.0
BASE_COOL = 0.36                          # seconds between shots
BASE_DMG = 3.5
BASE_SHOT_SPEED = 430.0
BASE_RANGE = 360.0
SHOT_R = 7
START_HP = 6                              # in halves: 3 full energy cells
MAX_HP_CAP = 24
INVULN = 1.0
ENTER_CALM = 0.6                          # enemies wait a moment when you come in

ENEMIES = {
    # hp, speed, radius, contact damage (halves), points
    "blob":    {"hp": 8,  "speed": 70.0,  "r": 18, "dmg": 1, "points": 10},
    "spitter": {"hp": 10, "speed": 0.0,   "r": 19, "dmg": 1, "points": 15},
    "flyer":   {"hp": 5,  "speed": 125.0, "r": 13, "dmg": 1, "points": 10},
    "charger": {"hp": 14, "speed": 60.0,  "r": 19, "dmg": 2, "points": 20},
    "boss":    {"hp": 130, "speed": 55.0, "r": 46, "dmg": 2, "points": 200},
}
ENEMY_SHOT_SPEED = 210.0
ENEMY_SHOT_R = 8

ITEMS = {
    # key: (name, what it does)
    "power":   ("OVERCHARGE",   "+DAMAGE"),
    "rapid":   ("RAPID COIL",   "+FIRE RATE"),
    "boots":   ("THRUSTERS",    "+SPEED"),
    "tri":     ("TRI-SHOT",     "3 SHOTS"),
    "phase":   ("PHASE ROUNDS", "SHOTS GO THROUGH"),
    "seeker":  ("SEEKER CHIP",  "HOMING SHOTS"),
    "big":     ("BIG BANG",     "BIG SHOTS"),
    "bounce":  ("RICOCHET",     "SHOTS BOUNCE"),
    "cell":    ("EXTRA CELL",   "+1 ENERGY CELL"),
    "barrel":  ("LONG BARREL",  "+RANGE"),
}
ITEM_KINDS = tuple(ITEMS)
HEART_DROP = 0.32                         # chance a cleared room drops energy


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def tile_rect(c, r):
    return (ROOM_X0 + c * TILE, ROOM_Y0 + r * TILE, TILE, TILE)


def tile_center(c, r):
    return ROOM_X0 + c * TILE + TILE / 2.0, ROOM_Y0 + r * TILE + TILE / 2.0


def door_pos(d):
    """Middle of the doorway on that wall."""
    cx, cy = ROOM_X0 + ROOM_W / 2.0, ROOM_Y0 + ROOM_H / 2.0
    return {"up": (cx, ROOM_Y0), "down": (cx, ROOM_Y1),
            "left": (ROOM_X0, cy), "right": (ROOM_X1, cy)}[d]


OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}


class Room:
    def __init__(self, gx, gy):
        self.gx, self.gy = gx, gy
        self.kind = "normal"             # start / normal / treasure / boss
        self.doors = {}                  # direction -> (gx, gy) of the next room
        self.rocks = set()               # (col, row)
        self.enemies = []
        self.shots = []
        self.pickups = []                # {"k": "heart"/"item", ...}
        self.visited = False
        self.cleared = False
        self.seen = False                # shown on the map (next to a visited room)
        self.hatch = False


class VoidCrawl:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.floor = 1
        self.score = 0
        self.kills = 0
        self.items = []
        self.hp = START_HP
        self.max_hp = START_HP
        self.stats = {"dmg": BASE_DMG, "cool": BASE_COOL, "speed": BASE_SPEED,
                      "shot_speed": BASE_SHOT_SPEED, "range": BASE_RANGE, "size": 1.0}
        self.flags = set()               # tri, phase, seeker, bounce
        self.x, self.y = 0.0, 0.0
        self.face = (0, -1)
        self.moving = False
        self.cool = 0.0
        self.invuln = 0.0
        self.calm = 0.0
        self.time = 0.0
        self.walk = 0.0                  # for the walking animation
        self.shots = []                  # your shots
        self.effects = []                # [x, y, age, max_age, kind]
        self.banner = None               # (big text, small text, seconds left)
        self.game_over = False
        self.dead_time = 0.0
        self._new_floor()

    # ------------------------------------------------------------------
    # floors and rooms
    # ------------------------------------------------------------------
    def _new_floor(self):
        rng = self.rng
        want = min(15, 7 + self.floor * 2)
        rooms = {(3, 3): Room(3, 3)}
        tries = 0
        while len(rooms) < want and tries < 2000:
            tries += 1
            gx, gy = rng.choice(list(rooms))
            d = rng.choice(tuple(DIRS))
            nx, ny = gx + DIRS[d][0], gy + DIRS[d][1]
            if not (0 <= nx < 7 and 0 <= ny < 7) or (nx, ny) in rooms:
                continue
            # few loops: a new room may only touch one existing room
            touching = sum((nx + dx, ny + dy) in rooms for dx, dy in DIRS.values())
            if touching > 1:
                continue
            rooms[(nx, ny)] = Room(nx, ny)
        for (gx, gy), room in rooms.items():
            for d, (dx, dy) in DIRS.items():
                if (gx + dx, gy + dy) in rooms:
                    room.doors[d] = (gx + dx, gy + dy)
        # boss: the dead end furthest away; treasure: another dead end
        dist = self._distances(rooms, (3, 3))
        ends = [k for k, r in rooms.items() if len(r.doors) == 1 and k != (3, 3)]
        ends.sort(key=lambda k: -dist[k])
        boss = ends[0] if ends else max(rooms, key=lambda k: dist[k])
        rooms[boss].kind = "boss"
        rest = [k for k in ends[1:]] or [k for k in rooms if k not in ((3, 3), boss)]
        if rest:
            rooms[rng.choice(rest)].kind = "treasure"
        rooms[(3, 3)].kind = "start"
        for room in rooms.values():
            self._fill_room(room)
        self.rooms = rooms
        self.room = rooms[(3, 3)]
        self.x, self.y = ROOM_X0 + ROOM_W / 2.0, ROOM_Y0 + ROOM_H * 0.62
        self._enter(self.room)

    @staticmethod
    def _distances(rooms, start):
        dist = {start: 0}
        todo = [start]
        while todo:
            k = todo.pop(0)
            for nk in rooms[k].doors.values():
                if nk not in dist:
                    dist[nk] = dist[k] + 1
                    todo.append(nk)
        return dist

    def _fill_room(self, room):
        rng = self.rng
        if room.kind in ("normal",):
            pattern = rng.randrange(5)
            rocks = set()
            if pattern == 1:                       # four blocks of rocks
                for c, r in ((1, 2), (7, 2), (1, 10), (7, 10)):
                    rocks |= {(c, r), (c, r + 1)}
            elif pattern == 2:                     # two walls with gaps
                for c in range(1, COLS - 1):
                    if c != MID_COL and c not in (MID_COL - 1, MID_COL + 1):
                        rocks |= {(c, 3), (c, ROWS - 4)}
            elif pattern == 3:                     # a scatter
                for _ in range(rng.randint(5, 9)):
                    rocks.add((rng.randrange(1, COLS - 1), rng.randrange(1, ROWS - 1)))
            elif pattern == 4:                     # pillars
                for c in (2, 6):
                    for r in (3, 6, 9):
                        rocks.add((c, r))
            room.rocks = {(c, r) for c, r in rocks if c != MID_COL and r != MID_ROW}
        elif room.kind == "treasure":
            room.pickups.append({"k": "item", "item": rng.choice(ITEM_KINDS),
                                 "x": ROOM_X0 + ROOM_W / 2.0, "y": ROOM_Y0 + ROOM_H / 2.0})
            room.cleared = True
        elif room.kind == "start":
            room.cleared = True

    def _spawn_enemies(self, room, came_from):
        rng = self.rng
        f = self.floor
        hp_mul = 1 + 0.28 * (f - 1)
        sp_mul = 1 + 0.06 * (f - 1)
        if room.kind == "boss":
            spec = ENEMIES["boss"]
            hp = spec["hp"] * (1 + 0.45 * (f - 1))
            room.enemies.append({"k": "boss", "x": ROOM_X0 + ROOM_W / 2.0, "y": ROOM_Y0 + 190,
                                 "hp": hp, "max": hp, "vx": 70.0, "vy": 40.0, "t": 0.0,
                                 "shot_t": 2.0, "spawn_t": 4.5, "speed_mul": sp_mul})
            return
        n = rng.randint(3, 4) + min(5, f)
        pool = ["blob", "blob", "flyer"] + (["spitter"] if f >= 1 else []) + \
               (["charger"] if f >= 2 else []) + (["flyer", "charger", "spitter"] if f >= 3 else [])
        free = [(c, r) for c in range(COLS) for r in range(ROWS)
                if (c, r) not in room.rocks]
        # not right next to the door you came in through
        ex, ey = door_pos(came_from) if came_from else (self.x, self.y)
        free = [t for t in free if math.hypot(tile_center(*t)[0] - ex, tile_center(*t)[1] - ey) > 230]
        rng.shuffle(free)
        for i in range(min(n, len(free))):
            k = rng.choice(pool)
            x, y = tile_center(*free[i])
            spec = ENEMIES[k]
            hp = spec["hp"] * hp_mul
            room.enemies.append({"k": k, "x": x, "y": y, "hp": hp, "max": hp, "t": rng.uniform(0, 3),
                                 "vx": 0.0, "vy": 0.0, "shot_t": rng.uniform(1.2, 2.4),
                                 "dash": 0.0, "speed_mul": sp_mul})

    def _enter(self, room, came_from=None):
        room.visited = True
        room.seen = True
        for nk in room.doors.values():
            self.rooms[nk].seen = True
        self.shots = []
        self.effects = []
        if not room.cleared and not room.enemies:
            self._spawn_enemies(room, came_from)
        self.calm = ENTER_CALM

    # ------------------------------------------------------------------
    # main step
    # ------------------------------------------------------------------
    def update(self, dt_ms, left, right, up, down, fire):
        dt = min(0.05, dt_ms / 1000.0)
        self._update_effects(dt)
        if self.game_over:
            return
        if self.hp <= 0:
            self.dead_time += dt
            if self.dead_time > 1.2:
                self.game_over = True
            return
        self.time += dt
        self.calm = max(0.0, self.calm - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.cool = max(0.0, self.cool - dt)
        if self.banner:
            self.banner = (self.banner[0], self.banner[1], self.banner[2] - dt)
            if self.banner[2] <= 0:
                self.banner = None

        # walking
        mx = (1 if right else 0) - (1 if left else 0)
        my = (1 if down else 0) - (1 if up else 0)
        self.moving = bool(mx or my)
        if self.moving:
            n = math.hypot(mx, my)
            if not fire:                    # holding fire keeps the facing locked
                self.face = (mx / n, my / n)
            step = self.stats["speed"] * dt
            self._move_player(mx / n * step, my / n * step)
            self.walk += dt
        if fire and self.cool <= 0:
            self._shoot()
            self.cool = self.stats["cool"]

        room = self.room
        self._move_shots(dt)
        if self.calm <= 0:
            self._move_enemies(room, dt)
        self._move_enemy_shots(room, dt)
        self._touch(room)
        if not room.cleared and not room.enemies:
            self._room_cleared(room)
        self._doors(room)

    # ------------------------------------------------------------------
    # moving and walls
    # ------------------------------------------------------------------
    def _blocked(self, x, y, r, room, flying=False):
        """True if a circle at (x, y) hits a wall or (unless flying) a rock."""
        if x - r < ROOM_X0 or x + r > ROOM_X1 or y - r < ROOM_Y0 or y + r > ROOM_Y1:
            return True
        if flying:
            return False
        c0, c1 = int((x - r - ROOM_X0) // TILE), int((x + r - ROOM_X0) // TILE)
        r0, r1 = int((y - r - ROOM_Y0) // TILE), int((y + r - ROOM_Y0) // TILE)
        for c in range(c0, c1 + 1):
            for rr in range(r0, r1 + 1):
                if (c, rr) in room.rocks:
                    tx, ty, tw, th = tile_rect(c, rr)
                    nx, ny = _clamp(x, tx, tx + tw), _clamp(y, ty, ty + th)
                    if (nx - x) ** 2 + (ny - y) ** 2 < r * r:
                        return True
        return False

    def _move_player(self, dx, dy):
        room = self.room
        # a doorway that is open lets you walk a bit into the wall
        nx = self.x + dx
        if not self._blocked(nx, self.y, PLAYER_R, room) or self._in_doorway(nx, self.y):
            self.x = nx
        ny = self.y + dy
        if not self._blocked(self.x, ny, PLAYER_R, room) or self._in_doorway(self.x, ny):
            self.y = ny
        self.x = _clamp(self.x, ROOM_X0 - 30, ROOM_X1 + 30)
        self.y = _clamp(self.y, ROOM_Y0 - 30, ROOM_Y1 + 30)

    def _in_doorway(self, x, y):
        if not self.room.cleared:
            return False
        for d in self.room.doors:
            px, py = door_pos(d)
            if d in ("up", "down") and abs(x - px) < DOOR_W / 2 - PLAYER_R + 6 and abs(y - py) < 40:
                return True
            if d in ("left", "right") and abs(y - py) < DOOR_W / 2 - PLAYER_R + 6 and abs(x - px) < 40:
                return True
        return False

    def _doors(self, room):
        if not room.cleared:
            return
        for d, key in room.doors.items():
            px, py = door_pos(d)
            through = ((d == "up" and self.y < ROOM_Y0 - 4) or (d == "down" and self.y > ROOM_Y1 + 4) or
                       (d == "left" and self.x < ROOM_X0 - 4) or (d == "right" and self.x > ROOM_X1 + 4))
            if through:
                nxt = self.rooms[key]
                self.room = nxt
                # come out of the opposite door, a little inside
                ox, oy = door_pos(OPPOSITE[d])
                ix, iy = DIRS[d]
                self.x, self.y = ox + ix * (PLAYER_R + 22), oy + iy * (PLAYER_R + 22)
                self._enter(nxt, OPPOSITE[d])
                return

    # ------------------------------------------------------------------
    # shooting
    # ------------------------------------------------------------------
    def _shoot(self):
        fx, fy = self.face
        angles = [0.0]
        if "tri" in self.flags:
            angles = [-0.22, 0.0, 0.22]
        base = math.atan2(fy, fx)
        sp = self.stats["shot_speed"]
        dmg = self.stats["dmg"] * (0.8 if "tri" in self.flags else 1.0)
        for a in angles:
            ang = base + a
            self.shots.append({"x": self.x + fx * 18, "y": self.y + fy * 18,
                               "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp,
                               "life": self.stats["range"] / sp, "dmg": dmg,
                               "r": SHOT_R * self.stats["size"], "hit": set(),
                               "bounce": 1 if "bounce" in self.flags else 0})

    def _move_shots(self, dt):
        room = self.room
        keep = []
        for s in self.shots:
            if "seeker" in self.flags and room.enemies:
                e = min(room.enemies, key=lambda e: (e["x"] - s["x"]) ** 2 + (e["y"] - s["y"]) ** 2)
                dx, dy = e["x"] - s["x"], e["y"] - s["y"]
                d = math.hypot(dx, dy) or 1.0
                sp = math.hypot(s["vx"], s["vy"])
                s["vx"] += dx / d * 900 * dt
                s["vy"] += dy / d * 900 * dt
                k = sp / (math.hypot(s["vx"], s["vy"]) or 1.0)
                s["vx"] *= k
                s["vy"] *= k
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["life"] -= dt
            if s["life"] <= 0:
                self.effects.append([s["x"], s["y"], 0.0, 0.2, "pop"])
                continue
            hit_wall = self._blocked(s["x"], s["y"], 2, room, flying="phase" in self.flags)
            if hit_wall:
                if s["bounce"] > 0:
                    s["bounce"] -= 1
                    if s["x"] < ROOM_X0 or s["x"] > ROOM_X1 or self._blocked(
                            s["x"], s["y"] - s["vy"] * dt, 2, room):
                        s["vx"] = -s["vx"]
                    else:
                        s["vy"] = -s["vy"]
                    s["x"] += s["vx"] * dt
                    s["y"] += s["vy"] * dt
                else:
                    self.effects.append([s["x"], s["y"], 0.0, 0.2, "pop"])
                    continue
            gone = False
            for e in room.enemies:
                if id(e) in s["hit"]:
                    continue
                r = ENEMIES[e["k"]]["r"]
                if (e["x"] - s["x"]) ** 2 + (e["y"] - s["y"]) ** 2 < (r + s["r"]) ** 2:
                    self._damage(e, s["dmg"])
                    s["hit"].add(id(e))
                    # a little push back
                    if e["k"] != "boss":
                        sp = math.hypot(s["vx"], s["vy"]) or 1.0
                        e["x"] += s["vx"] / sp * 6
                        e["y"] += s["vy"] / sp * 6
                    if "phase" not in self.flags:
                        gone = True
                        break
            room.enemies = [e for e in room.enemies if e["hp"] > 0]
            if not gone:
                keep.append(s)
        self.shots = keep

    def _damage(self, e, amount):
        e["hp"] -= amount
        e["flash"] = 0.1
        if e["hp"] <= 0:
            self.kills += 1
            self.score += ENEMIES[e["k"]]["points"]
            self.effects.append([e["x"], e["y"], 0.0, 0.45, "boom" if e["k"] == "boss" else "die"])
            if e["k"] == "boss":
                self._boss_beaten()

    # ------------------------------------------------------------------
    # enemies
    # ------------------------------------------------------------------
    def _move_enemies(self, room, dt):
        for e in list(room.enemies):
            k = e["k"]
            spec = ENEMIES[k]
            e["t"] += dt
            e["flash"] = max(0.0, e.get("flash", 0.0) - dt)
            sp = spec["speed"] * e["speed_mul"]
            dx, dy = self.x - e["x"], self.y - e["y"]
            d = math.hypot(dx, dy) or 1.0
            if k == "blob":
                self._step_enemy(e, dx / d * sp * dt, dy / d * sp * dt, room)
            elif k == "flyer":
                wob = math.sin(e["t"] * 6) * 0.9
                vx = dx / d + -dy / d * wob
                vy = dy / d + dx / d * wob
                n = math.hypot(vx, vy) or 1.0
                self._step_enemy(e, vx / n * sp * dt, vy / n * sp * dt, room, flying=True)
            elif k == "spitter":
                e["shot_t"] -= dt
                if e["shot_t"] <= 0:
                    e["shot_t"] = max(1.0, 2.2 - 0.12 * self.floor)
                    if self.floor >= 3 and int(e["t"]) % 2:
                        for a in range(4):            # a cross of 4 shots
                            ang = a * math.pi / 2
                            self._enemy_shot(room, e, math.cos(ang), math.sin(ang))
                    else:
                        self._enemy_shot(room, e, dx / d, dy / d)
            elif k == "charger":
                if e["dash"] > 0:
                    e["dash"] -= dt
                    if not self._step_enemy(e, e["vx"] * dt, e["vy"] * dt, room):
                        e["dash"] = 0.0
                else:
                    # wander, and dash when lined up with you
                    if abs(dx) < 24 or abs(dy) < 24:
                        dash = 340 * e["speed_mul"]
                        if abs(dx) < 24:
                            e["vx"], e["vy"] = 0.0, dash * (1 if dy > 0 else -1)
                        else:
                            e["vx"], e["vy"] = dash * (1 if dx > 0 else -1), 0.0
                        e["dash"] = 0.9
                    else:
                        ang = e["t"] * 0.9 + id(e) % 7
                        self._step_enemy(e, math.cos(ang) * sp * dt, math.sin(ang) * sp * dt, room)
            elif k == "boss":
                self._boss(e, room, dt, dx / d, dy / d)

    def _step_enemy(self, e, mx, my, room, flying=False):
        r = ENEMIES[e["k"]]["r"]
        moved = False
        if not self._blocked(e["x"] + mx, e["y"], r, room, flying):
            e["x"] += mx
            moved = True
        if not self._blocked(e["x"], e["y"] + my, r, room, flying):
            e["y"] += my
            moved = True
        return moved

    def _boss(self, e, room, dt, ux, uy):
        sp = e["speed_mul"]
        e["x"] += e["vx"] * sp * dt
        e["y"] += e["vy"] * sp * dt
        r = ENEMIES["boss"]["r"]
        if e["x"] < ROOM_X0 + r or e["x"] > ROOM_X1 - r:
            e["vx"] = -e["vx"]
            e["x"] = _clamp(e["x"], ROOM_X0 + r, ROOM_X1 - r)
        if e["y"] < ROOM_Y0 + r or e["y"] > ROOM_Y0 + ROOM_H * 0.6:
            e["vy"] = -e["vy"]
            e["y"] = _clamp(e["y"], ROOM_Y0 + r, ROOM_Y0 + ROOM_H * 0.6)
        angry = e["hp"] < e["max"] / 2
        e["shot_t"] -= dt
        if e["shot_t"] <= 0:
            e["shot_t"] = 1.6 if angry else 2.4
            n = 10 + 2 * min(4, self.floor - 1)
            turn = e["t"] * 0.7
            for i in range(n):                     # a ring of shots
                a = turn + i * math.tau / n
                self._enemy_shot(room, e, math.cos(a), math.sin(a))
            if angry:                              # plus three aimed at you
                for a in (-0.25, 0.0, 0.25):
                    b = math.atan2(uy, ux) + a
                    self._enemy_shot(room, e, math.cos(b), math.sin(b), 1.3)
        e["spawn_t"] -= dt
        if e["spawn_t"] <= 0:
            e["spawn_t"] = 5.0
            small = sum(1 for o in room.enemies if o["k"] != "boss")
            for _ in range(2 if small < 5 else 0):
                hp = ENEMIES["blob"]["hp"] * (1 + 0.28 * (self.floor - 1))
                room.enemies.append({"k": "blob", "x": e["x"] + self.rng.uniform(-40, 40),
                                     "y": e["y"] + 50, "hp": hp, "max": hp, "t": 0.0, "vx": 0.0,
                                     "vy": 0.0, "shot_t": 9.0, "dash": 0.0,
                                     "speed_mul": e["speed_mul"]})

    def _enemy_shot(self, room, e, ux, uy, speed=1.0):
        sp = ENEMY_SHOT_SPEED * speed * (1 + 0.05 * (self.floor - 1))
        r = ENEMIES[e["k"]]["r"]
        room.shots.append({"x": e["x"] + ux * r, "y": e["y"] + uy * r, "vx": ux * sp, "vy": uy * sp})

    def _move_enemy_shots(self, room, dt):
        keep = []
        for s in room.shots:
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            if self._blocked(s["x"], s["y"], 2, room):
                continue
            if (s["x"] - self.x) ** 2 + (s["y"] - self.y) ** 2 < (PLAYER_R + ENEMY_SHOT_R - 4) ** 2:
                self._hurt(1)
                continue
            keep.append(s)
        room.shots = keep

    # ------------------------------------------------------------------
    # touching things
    # ------------------------------------------------------------------
    def _touch(self, room):
        for e in room.enemies:
            spec = ENEMIES[e["k"]]
            if (e["x"] - self.x) ** 2 + (e["y"] - self.y) ** 2 < (spec["r"] + PLAYER_R - 4) ** 2:
                self._hurt(spec["dmg"])
        keep = []
        for p in room.pickups:
            if (p["x"] - self.x) ** 2 + (p["y"] - self.y) ** 2 < (PLAYER_R + 22) ** 2:
                if p["k"] == "heart":
                    if self.hp < self.max_hp:
                        self.hp = min(self.max_hp, self.hp + p["amount"])
                        self.effects.append([p["x"], p["y"], 0.0, 0.4, "heal"])
                        continue
                elif p["k"] == "item":
                    self._take_item(p["item"])
                    self.effects.append([p["x"], p["y"], 0.0, 0.6, "item"])
                    continue
            keep.append(p)
        room.pickups = keep
        if room.hatch and math.hypot(self.x - (ROOM_X0 + ROOM_W / 2.0),
                                     self.y - (ROOM_Y0 + ROOM_H / 2.0)) < 30:
            self._next_floor()

    def _hurt(self, halves):
        if self.invuln > 0 or self.hp <= 0:
            return
        self.hp -= halves
        self.invuln = INVULN
        self.effects.append([self.x, self.y, 0.0, 0.4, "hurt"])
        if self.hp <= 0:
            self.hp = 0
            self.effects.append([self.x, self.y, 0.0, 0.8, "boom"])

    def _take_item(self, k):
        self.items.append(k)
        self.score += 50
        st = self.stats
        if k == "power":
            st["dmg"] += 1.2
        elif k == "rapid":
            st["cool"] = max(0.1, st["cool"] * 0.78)
        elif k == "boots":
            st["speed"] = min(360.0, st["speed"] * 1.18)
        elif k == "big":
            st["size"] = min(2.2, st["size"] + 0.4)
            st["dmg"] *= 1.15
        elif k == "cell":
            self.max_hp = min(MAX_HP_CAP, self.max_hp + 2)
            self.hp = self.max_hp
        elif k == "barrel":
            st["range"] *= 1.4
            st["shot_speed"] *= 1.15
        else:
            self.flags.add(k)
        name, what = ITEMS[k]
        self.banner = (name, what, 2.5)

    def _room_cleared(self, room):
        room.cleared = True
        room.shots = []
        if room.kind != "boss":
            self.score += 25
        if room.kind == "normal" and self.rng.random() < HEART_DROP:
            room.pickups.append({"k": "heart", "amount": 2 if self.rng.random() < 0.35 else 1,
                                 "x": ROOM_X0 + ROOM_W / 2.0, "y": ROOM_Y0 + ROOM_H / 2.0 + 60})

    def _boss_beaten(self):
        room = self.room
        room.enemies = []
        room.shots = []
        room.cleared = True
        room.hatch = True
        self.score += 300
        cx, cy = ROOM_X0 + ROOM_W / 2.0, ROOM_Y0 + ROOM_H / 2.0
        room.pickups.append({"k": "item", "item": self.rng.choice(ITEM_KINDS), "x": cx, "y": cy - 140})
        room.pickups.append({"k": "heart", "amount": 2, "x": cx, "y": cy + 120})
        self.banner = ("FLOOR %d CLEAR!" % self.floor, "JUMP IN THE HATCH", 3.0)

    def _next_floor(self):
        self.floor += 1
        self.hp = min(self.max_hp, self.hp + 2)
        self._new_floor()
        self.invuln = 1.0
        self.banner = ("FLOOR %d" % self.floor, "IT GETS HARDER...", 2.5)

    def _update_effects(self, dt):
        for fx in self.effects:
            fx[2] += dt
        self.effects = [fx for fx in self.effects if fx[2] < fx[3]]
