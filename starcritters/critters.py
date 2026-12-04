"""
Star Critters - the rules (no pygame, so they can be tested on their own).

An original monster-catching adventure for the arcade:
  * pick one of three starter critters,
  * walk around a zone; in the tall grass wild critters jump out,
  * battle them (turn based) and catch them with STAR ORBS,
  * beat the zone's GUARDIAN to open the portal to the next, harder zone,
  * once every critter in your team has fainted, the run is over.

Score: wins, catches, guardians and zones reached. The top 10 also shows how
many critters you caught.
"""
import random

# ----------------------------------------------------------------------------
# Types, moves and critters
# ----------------------------------------------------------------------------
TYPES = ("STAR", "FIRE", "LEAF", "WATER", "VOLT", "ROCK")
# a move of the key's type is strong against these types
STRONG = {"FIRE": ("LEAF",), "WATER": ("FIRE", "ROCK"), "LEAF": ("WATER", "ROCK"),
          "VOLT": ("WATER",), "ROCK": ("FIRE", "VOLT")}


def effect(move_type, target_type):
    """2.0 super effective, 0.5 not very effective, 1.0 normal."""
    if target_type in STRONG.get(move_type, ()):
        return 2.0
    if move_type in STRONG.get(target_type, ()):
        return 0.5
    return 1.0


# name: (type, power, accuracy %)
MOVES = {
    "TACKLE": ("STAR", 40, 100), "HEADBUTT": ("STAR", 60, 95),
    "EMBER": ("FIRE", 50, 100), "FLARE BURST": ("FIRE", 80, 85),
    "VINE LASH": ("LEAF", 50, 100), "PETAL STORM": ("LEAF", 80, 85),
    "SPLASH JET": ("WATER", 50, 100), "TIDAL CRASH": ("WATER", 80, 85),
    "ZAP": ("VOLT", 50, 100), "THUNDERCLAP": ("VOLT", 80, 85),
    "PEBBLE TOSS": ("ROCK", 50, 100), "BOULDER DROP": ("ROCK", 80, 85),
    "STAR BEAM": ("STAR", 75, 90),
}
BIG_MOVE_LEVEL = 9                  # the third (strongest) move is learnt here

# name: type, base stats, moves (the 3rd one from BIG_MOVE_LEVEL), evolves into
SPECIES = {
    "EMBERPUP":   dict(type="FIRE", hp=45, atk=60, df=40, spd=65,
                       moves=("TACKLE", "EMBER", "FLARE BURST"), evolve="BLAZEHOUND"),
    "BLAZEHOUND": dict(type="FIRE", hp=70, atk=90, df=60, spd=85,
                       moves=("HEADBUTT", "EMBER", "FLARE BURST")),
    "SPROUTLE":   dict(type="LEAF", hp=55, atk=50, df=60, spd=40,
                       moves=("TACKLE", "VINE LASH", "PETAL STORM"), evolve="THORNBACK"),
    "THORNBACK":  dict(type="LEAF", hp=85, atk=75, df=90, spd=55,
                       moves=("HEADBUTT", "VINE LASH", "PETAL STORM")),
    "DRIPFIN":    dict(type="WATER", hp=50, atk=55, df=50, spd=55,
                       moves=("TACKLE", "SPLASH JET", "TIDAL CRASH"), evolve="TIDESHARK"),
    "TIDESHARK":  dict(type="WATER", hp=80, atk=85, df=70, spd=75,
                       moves=("HEADBUTT", "SPLASH JET", "TIDAL CRASH")),
    "ZAPBUG":     dict(type="VOLT", hp=40, atk=55, df=40, spd=75,
                       moves=("TACKLE", "ZAP", "THUNDERCLAP"), evolve="VOLTWING"),
    "VOLTWING":   dict(type="VOLT", hp=65, atk=85, df=60, spd=100,
                       moves=("HEADBUTT", "ZAP", "THUNDERCLAP")),
    "PEBBLIT":    dict(type="ROCK", hp=50, atk=60, df=75, spd=25,
                       moves=("TACKLE", "PEBBLE TOSS", "BOULDER DROP"), evolve="CRAGMAW"),
    "CRAGMAW":    dict(type="ROCK", hp=80, atk=90, df=105, spd=35,
                       moves=("HEADBUTT", "PEBBLE TOSS", "BOULDER DROP")),
    "FLUFFLE":    dict(type="STAR", hp=60, atk=50, df=50, spd=50,
                       moves=("TACKLE", "HEADBUTT", "STAR BEAM"), evolve="NOVAFLUFF"),
    "NOVAFLUFF":  dict(type="STAR", hp=95, atk=75, df=70, spd=70,
                       moves=("HEADBUTT", "TACKLE", "STAR BEAM")),
}
EVOLVE_LEVEL = 10
STARTERS = ("EMBERPUP", "SPROUTLE", "DRIPFIN")
BASE_FORMS = [n for n, s in SPECIES.items() if "evolve" in s]
EVOLVED = [s["evolve"] for s in SPECIES.values() if "evolve" in s]
TEAM_MAX = 6
START_LEVEL = 5
START_ORBS = 5


class Critter:
    def __init__(self, species, level):
        self.species = species
        self.level = level
        self.xp = 0
        self.hp = self.maxhp

    @property
    def info(self):
        return SPECIES[self.species]

    @property
    def type(self):
        return self.info["type"]

    @property
    def maxhp(self):
        return self.info["hp"] * self.level // 20 + self.level + 10

    def _stat(self, key):
        return self.info[key] * self.level // 25 + 5

    @property
    def atk(self):
        return self._stat("atk")

    @property
    def df(self):
        return self._stat("df")

    @property
    def spd(self):
        return self._stat("spd")

    @property
    def moves(self):
        m = self.info["moves"]
        return list(m) if self.level >= BIG_MOVE_LEVEL else list(m[:2])

    @property
    def fainted(self):
        return self.hp <= 0

    def xp_needed(self):
        return self.level * 12

    def heal(self):
        self.hp = self.maxhp

    def gain_xp(self, amount):
        """Returns the messages (level up, new move, evolution)."""
        out = []
        self.xp += amount
        while self.xp >= self.xp_needed() and self.level < 50:
            self.xp -= self.xp_needed()
            old_max = self.maxhp
            self.level += 1
            self.hp += self.maxhp - old_max
            out.append("%s GREW TO LEVEL %d!" % (self.species, self.level))
            if self.level == BIG_MOVE_LEVEL:
                out.append("%s LEARNED %s!" % (self.species, self.info["moves"][2]))
            evolve = self.info.get("evolve")
            if evolve and self.level >= EVOLVE_LEVEL:
                out.append("WHAT? %s IS EVOLVING..." % self.species)
                frac = self.hp / float(self.maxhp)
                self.species = evolve
                self.hp = max(1, int(round(frac * self.maxhp)))
                out.append("IT BECAME %s!" % self.species)
        return out


# ----------------------------------------------------------------------------
# Battles
# ----------------------------------------------------------------------------
class Battle:
    """One battle. Every action adds lines to .log: (text, effect, snapshot).
    The screen shows them one by one (the snapshot is how both critters look
    at that moment, so the HP bars drop in step with the text). .result is set
    when it is over: "win", "lose", "caught" or "ran"."""

    def __init__(self, game, foes, guardian=False):
        self.game = game
        self.rng = game.rng
        self.foes = foes
        self.fi = 0
        self.guardian = guardian
        self.mi = game.first_alive()
        self.log = []
        self.result = None
        if guardian:
            self.say("THE GUARDIAN WANTS TO BATTLE!")
            self.say("THE GUARDIAN SENDS OUT %s!" % self.foe.species)
        else:
            self.say("A WILD %s APPEARED!" % self.foe.species, "appear")
        self.say("GO, %s!" % self.me.species)

    @property
    def me(self):
        return self.game.team[self.mi]

    @property
    def foe(self):
        return self.foes[self.fi]

    def snapshot(self):
        def snap(c):
            return {"species": c.species, "level": c.level, "hp": c.hp, "maxhp": c.maxhp,
                    "type": c.type}
        return {"me": snap(self.me), "foe": snap(self.foe), "mi": self.mi}

    def foe_name(self):
        return ("THE GUARDIAN'S " if self.guardian else "THE WILD ") + self.foe.species

    def say(self, text, fx=None):
        self.log.append((text, fx, self.snapshot()))

    def waiting(self):
        """True when it's your turn to pick an action."""
        return self.result is None

    # -- the four actions
    def fight(self, k):
        if self.result:
            return
        moves = self.me.moves
        if not 0 <= k < len(moves):
            return
        me = self.me

        def attack():
            if self.me is me and not me.fainted:     # not if it was knocked out first
                self._attack(me, self.foe, moves[k], "foe")
        self._turn(attack)

    def catch(self):
        if self.result:
            return
        g = self.game
        if self.guardian:
            self.say("YOU CAN'T CATCH A GUARDIAN'S CRITTER!")
            return
        if g.orbs <= 0:
            self.say("YOU HAVE NO STAR ORBS LEFT!")
            return
        g.orbs -= 1
        foe = self.foe
        chance = 0.25 + 0.6 * (1.0 - foe.hp / float(foe.maxhp))
        if foe.species in EVOLVED:
            chance -= 0.1
        self.say("YOU THROW A STAR ORB!", "orb")
        for shake in range(3):
            if self.rng.random() > chance ** (1 / 3.0):
                self.say("OH NO! %s BROKE FREE!" % foe.species, "free")
                self._foe_attacks()
                return
            self.say("..." * (shake + 1), "shake")
        g.caught += 1
        g.score += 50 + foe.level * 5
        if len(g.team) < TEAM_MAX:
            g.team.append(foe)
            self.say("GOTCHA! %s JOINED YOUR TEAM!" % foe.species, "caught")
        else:
            self.say("GOTCHA! %s WENT TO THE STAR LAB." % foe.species, "caught")
        self.result = "caught"

    def swap(self, i):
        if self.result:
            return
        team = self.game.team
        if not 0 <= i < len(team) or i == self.mi or team[i].fainted:
            return
        old = self.me.species
        self.mi = i
        self.say("COME BACK, %s! GO, %s!" % (old, self.me.species), "swap")
        self._foe_attacks()

    def run(self):
        if self.result:
            return
        if self.guardian:
            self.say("YOU CAN'T RUN FROM THE GUARDIAN!")
            return
        chance = 0.55 + 0.02 * (self.me.spd - self.foe.spd)
        if self.rng.random() < max(0.3, min(0.95, chance)):
            self.say("YOU GOT AWAY SAFELY!", "ran")
            self.result = "ran"
        else:
            self.say("YOU COULDN'T GET AWAY!")
            self._foe_attacks()

    # -- turns
    def _turn(self, my_action):
        if self.me.spd >= self.foe.spd:
            my_action()
            if not self.result and not self.foe.fainted:
                self._foe_attacks()
        else:
            self._foe_attacks()
            if not self.result and not self.me.fainted:
                my_action()

    def _foe_attacks(self):
        if self.result or self.foe.fainted:
            return
        foe = self.foe
        moves = foe.moves
        # a bit clever: mostly the move that does the most damage
        if self.rng.random() < 0.45:
            move = max(moves, key=lambda m: MOVES[m][1] * effect(MOVES[m][0], self.me.type))
        else:
            move = self.rng.choice(moves)
        self._attack(foe, self.me, move, "me")

    def damage(self, attacker, defender, move, roll=None):
        mtype, power, _acc = MOVES[move]
        base = (2 * attacker.level / 5.0 + 2) * power * attacker.atk / float(defender.df) / 40.0 + 2
        stab = 1.25 if mtype == attacker.type else 1.0
        if roll is None:
            roll = self.rng.uniform(0.85, 1.0)
        return max(1, int(base * stab * effect(mtype, defender.type) * roll))

    def _attack(self, attacker, defender, move, target):
        mtype, _power, acc = MOVES[move]
        who = attacker.species if target == "foe" else self.foe_name()
        if self.rng.randrange(100) >= acc:
            self.say("%s USED %s!" % (who, move))
            self.say("BUT IT MISSED!")
            return
        defender.hp = max(0, defender.hp - self.damage(attacker, defender, move))
        self.say("%s USED %s!" % (who, move), "hit_" + target)
        eff = effect(mtype, defender.type)
        if eff > 1:
            self.say("IT'S SUPER EFFECTIVE!")
        elif eff < 1:
            self.say("IT'S NOT VERY EFFECTIVE...")
        if defender.fainted:
            self._fainted(target)

    def _fainted(self, side):
        g = self.game
        if side == "foe":
            foe = self.foe
            self.say("%s FAINTED!" % self.foe_name(), "faint_foe")
            g.score += foe.level * (20 if self.guardian else 10)
            xp = foe.level * (22 if self.guardian else 15)
            self.say("%s GOT %d XP." % (self.me.species, xp))
            for line in self.me.gain_xp(xp):
                self.say(line, "evolve" if line.startswith("IT BECAME") else "level")
            if self.fi + 1 < len(self.foes):
                self.fi += 1
                self.say("THE GUARDIAN SENDS OUT %s!" % self.foe.species, "appear")
            else:
                if self.guardian:
                    self.say("YOU BEAT THE GUARDIAN!", "win")
                self.result = "win"
        else:
            self.say("%s FAINTED!" % self.me.species, "faint_me")
            nxt = g.first_alive()
            if nxt is None:
                self.say("YOUR WHOLE TEAM FAINTED...")
                self.result = "lose"
            else:
                self.mi = nxt
                self.say("GO, %s!" % self.me.species, "swap")


# ----------------------------------------------------------------------------
# The zone map
# ----------------------------------------------------------------------------
MAP_W, MAP_H = 15, 24
# . grass   " tall grass (wild critters)   T tree   R rock   ~ water
# H heal pad   o star orbs   G guardian   P portal
BLOCKED = "TR~G"
PORTAL = (MAP_W // 2, 1)
GUARDIAN = (MAP_W // 2, 2)
START = (MAP_W // 2, MAP_H - 2)
ENCOUNTER_CHANCE = 0.13
REST_HEAL = 0.2


def make_map(rng):
    g = [["." for _x in range(MAP_W)] for _y in range(MAP_H)]

    def free(x, y):
        return 0 < x < MAP_W - 1 and 0 < y < MAP_H - 1 and g[y][x] == "."

    for y in range(MAP_H):
        for x in range(MAP_W):
            if x in (0, MAP_W - 1) or y in (0, MAP_H - 1):
                g[y][x] = "T"
    for _ in range(rng.randint(6, 8)):                  # tall grass patches
        cx, cy = rng.randint(1, MAP_W - 2), rng.randint(4, MAP_H - 4)
        rx, ry = rng.randint(1, 3), rng.randint(1, 2)
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                if free(x, y) and rng.random() < 0.85:
                    g[y][x] = '"'
    for _ in range(rng.randint(1, 2)):                  # ponds
        cx, cy = rng.randint(2, MAP_W - 3), rng.randint(5, MAP_H - 6)
        for y in range(cy - 1, cy + 2):
            for x in range(cx - 1, cx + 2 + rng.randint(0, 1)):
                if 0 < x < MAP_W - 1 and 0 < y < MAP_H - 1:
                    g[y][x] = "~"
    for _ in range(rng.randint(18, 26)):                # trees and rocks
        x, y = rng.randint(1, MAP_W - 2), rng.randint(3, MAP_H - 3)
        if g[y][x] in '."':
            g[y][x] = "T" if rng.random() < 0.65 else "R"
    # the portal at the top, the guardian in front of it, trees around them
    px, py = PORTAL
    for x in range(px - 2, px + 3):
        g[1][x] = "T"
    g[py][px] = "P"
    g[GUARDIAN[1]][GUARDIAN[0]] = "G"
    # a heal pad and some star orbs, each reachable from the start
    spots = []
    while len(spots) < 4:
        x, y = rng.randint(1, MAP_W - 2), rng.randint(5, MAP_H - 4)
        if g[y][x] in '."' and (x, y) not in spots:
            spots.append((x, y))
    for (x, y), ch in zip(spots, "Hooo"[:rng.randint(3, 4)]):
        g[y][x] = ch

    def carve(a, b):
        """Clear a bendy path from a to b (tall grass stays)."""
        x, y = a
        while (x, y) != b:
            if x != b[0] and (y == b[1] or rng.random() < 0.5):
                x += 1 if b[0] > x else -1
            else:
                y += 1 if b[1] > y else -1
            if g[y][x] in "TR~" and 0 < x < MAP_W - 1 and 0 < y < MAP_H - 1:
                g[y][x] = "."
    sx, sy = START
    g[sy][sx] = "."
    carve(START, (GUARDIAN[0], GUARDIAN[1] + 1))
    for x, y in spots:
        carve(START, (x, y))
    return g


def reachable(grid, start=START):
    """Tiles you can walk to from start (for tests)."""
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if (nx, ny) not in seen and 0 <= nx < MAP_W and 0 <= ny < MAP_H \
                    and grid[ny][nx] not in BLOCKED:
                seen.add((nx, ny))
                todo.append((nx, ny))
    return seen


# ----------------------------------------------------------------------------
# The whole run
# ----------------------------------------------------------------------------
class StarCritters:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.phase = "starter"          # starter, world, battle, over
        self.team = []
        self.orbs = START_ORBS
        self.score = 0
        self.caught = 0
        self.wins = 0
        self.zone = 0
        self.battle = None
        self.notes = []                 # short messages for the map screen
        self.game_over = False
        self.facing = (0, -1)
        self.calm = 0                   # steps without a wild critter jumping out

    # -- start
    def pick_starter(self, i):
        if self.phase != "starter":
            return
        self.team = [Critter(STARTERS[i % len(STARTERS)], START_LEVEL)]
        self.next_zone()

    def next_zone(self):
        self.zone += 1
        self.grid = make_map(self.rng)
        self.px, self.py = START
        self.facing = (0, -1)
        self.heal_used = False
        self.guardian_beaten = False
        self.calm = 0
        if self.zone > 1:
            self.score += 100 * self.zone
            for c in self.team:                     # a fresh start in every zone
                c.heal()
        self.notes.append("ZONE %d" % self.zone)
        self.phase = "world"

    def first_alive(self):
        return next((i for i, c in enumerate(self.team) if not c.fainted), None)

    def tile(self, x, y):
        if 0 <= x < MAP_W and 0 <= y < MAP_H:
            return self.grid[y][x]
        return "T"

    # -- critters that turn up here
    def wild_level(self):
        return max(2, self.zone * 3 - 2 + self.rng.randint(-1, 1))

    def wild_critter(self):
        if self.zone >= 3 and self.rng.random() < 0.15 + 0.05 * self.zone:
            species = self.rng.choice(EVOLVED)
        else:
            species = self.rng.choice(BASE_FORMS)
        return Critter(species, self.wild_level())

    def guardian_team(self):
        n = min(3, 1 + self.zone // 2)
        pool = EVOLVED if self.zone >= 3 else BASE_FORMS
        return [Critter(self.rng.choice(pool), self.zone * 3 + 2) for _ in range(n)]

    # -- walking
    def step(self, dx, dy):
        """Try to walk one tile. Returns True if you moved."""
        if self.phase != "world":
            return False
        self.facing = (dx, dy)
        nx, ny = self.px + dx, self.py + dy
        t = self.tile(nx, ny)
        if t == "G":
            self.start_battle(self.guardian_team(), guardian=True)
            return False
        if t in BLOCKED:
            return False
        if t == "P":
            if not self.guardian_beaten:
                return False
            self.next_zone()
            return True
        self.px, self.py = nx, ny
        self.calm += 1
        if t == "o":
            self.orbs += 3
            self.grid[ny][nx] = "."
            self.notes.append("FOUND 3 STAR ORBS!")
        elif t == "H" and not self.heal_used:
            for c in self.team:
                c.heal()
            self.heal_used = True
            self.notes.append("YOUR TEAM IS HEALED!")
        elif t == '"' and self.calm >= 3 and self.rng.random() < ENCOUNTER_CHANCE:
            self.start_battle([self.wild_critter()])
        return True

    # -- battles
    def start_battle(self, foes, guardian=False):
        self.calm = 0
        self.battle = Battle(self, foes, guardian)
        self.phase = "battle"

    def end_battle(self):
        """Called once the battle's messages have all been shown."""
        b = self.battle
        if b is None or b.result is None:
            return
        self.battle = None
        if b.result == "lose":
            self.phase = "over"
            self.game_over = True
            return
        if b.result in ("win", "caught"):
            self.rest()
        if b.result == "win":
            self.wins += 1
            if b.guardian:
                self.guardian_beaten = True
                self.grid[GUARDIAN[1]][GUARDIAN[0]] = "."
                self.score += 300 * self.zone
                self.notes.append("THE PORTAL IS OPEN!")
        self.phase = "world"

    def rest(self):
        """After a won battle or a catch: every critter that is still up gets
        back a bit of HP (REST_HEAL of its max)."""
        for c in self.team:
            if not c.fainted:
                c.hp = min(c.maxhp, c.hp + max(1, int(c.maxhp * REST_HEAL)))

    def make_lead(self, i):
        """Put team member i in front (it battles first)."""
        if 0 < i < len(self.team):
            self.team.insert(0, self.team.pop(i))
