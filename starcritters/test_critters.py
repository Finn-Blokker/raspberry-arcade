"""Tests for the Star Critters rules (no pygame needed):
    python -m unittest starcritters/test_critters.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import critters as cr  # noqa: E402


def new_game(seed=1, starter=0):
    g = cr.StarCritters(seed)
    g.pick_starter(starter)
    return g


class TestTypes(unittest.TestCase):
    def test_effects(self):
        self.assertEqual(cr.effect("WATER", "FIRE"), 2.0)
        self.assertEqual(cr.effect("FIRE", "WATER"), 0.5)
        self.assertEqual(cr.effect("STAR", "ROCK"), 1.0)
        self.assertEqual(cr.effect("VOLT", "ROCK"), 0.5)

    def test_species_data(self):
        for name, s in cr.SPECIES.items():
            self.assertIn(s["type"], cr.TYPES, name)
            self.assertEqual(len(s["moves"]), 3, name)
            for m in s["moves"]:
                self.assertIn(m, cr.MOVES, name)
            if "evolve" in s:
                self.assertIn(s["evolve"], cr.SPECIES)
        for s in cr.STARTERS:
            self.assertIn(s, cr.BASE_FORMS)


class TestCritter(unittest.TestCase):
    def test_big_move_and_evolution(self):
        c = cr.Critter("EMBERPUP", 8)
        self.assertEqual(len(c.moves), 2)
        lines = c.gain_xp(10000)
        self.assertGreaterEqual(c.level, cr.EVOLVE_LEVEL)
        self.assertEqual(c.species, "BLAZEHOUND")
        self.assertEqual(len(c.moves), 3)
        self.assertTrue(any("EVOLVING" in l for l in lines))
        self.assertTrue(0 < c.hp <= c.maxhp)


class TestMap(unittest.TestCase):
    def test_everything_reachable(self):
        for seed in range(200):
            g = cr.StarCritters(seed)
            g.pick_starter(0)
            grid = g.grid
            reach = cr.reachable(grid)
            gx, gy = cr.GUARDIAN
            self.assertIn((gx, gy + 1), reach, seed)
            for y, row in enumerate(grid):
                for x, ch in enumerate(row):
                    if ch in "Ho":
                        self.assertIn((x, y), reach, (seed, ch))
            self.assertEqual(grid[cr.PORTAL[1]][cr.PORTAL[0]], "P")


class TestRun(unittest.TestCase):
    def test_walk_and_blocked(self):
        g = new_game()
        x, y = g.px, g.py
        self.assertFalse(g.step(0, 1))          # the border below the start
        self.assertEqual((g.px, g.py), (x, y))

    def test_orbs_and_heal(self):
        g = new_game()
        g.grid[g.py - 1][g.px] = "o"
        g.step(0, -1)
        self.assertEqual(g.orbs, cr.START_ORBS + 3)
        g.team[0].hp = 1
        g.grid[g.py - 1][g.px] = "H"
        g.step(0, -1)
        self.assertEqual(g.team[0].hp, g.team[0].maxhp)
        g.team[0].hp = 1                         # the pad works once per zone
        g.step(0, 1)
        g.step(0, -1)
        self.assertEqual(g.team[0].hp, 1)

    def test_wild_battle_win(self):
        g = new_game()
        g.start_battle([cr.Critter("SPROUTLE", 2)])
        b = g.battle
        for _ in range(50):
            if b.result:
                break
            b.fight(1)                           # EMBER vs a leaf critter
        self.assertEqual(b.result, "win")
        g.end_battle()
        self.assertEqual(g.phase, "world")
        self.assertGreater(g.score, 0)
        self.assertEqual(g.wins, 1)

    def test_catch(self):
        g = new_game(seed=3)
        foe = cr.Critter("ZAPBUG", 2)
        g.start_battle([foe])
        foe.hp = 1
        b = g.battle
        while not b.result and g.orbs:
            b.catch()
        if b.result == "caught":
            self.assertIn(foe, g.team)
            self.assertEqual(g.caught, 1)

    def test_guardian_opens_portal(self):
        g = new_game()
        g.team[0].level = 40
        g.team[0].heal()
        g.px, g.py = cr.GUARDIAN[0], cr.GUARDIAN[1] + 1
        self.assertFalse(g.step(0, -1))
        b = g.battle
        self.assertTrue(b.guardian)
        b.catch()
        b.run()
        self.assertIsNone(b.result)
        for _ in range(100):
            if b.result:
                break
            b.fight(0)
        self.assertEqual(b.result, "win")
        g.end_battle()
        self.assertTrue(g.guardian_beaten)
        self.assertTrue(g.step(0, -1))           # onto the guardian's old spot
        self.assertTrue(g.step(0, -1))           # into the portal
        self.assertEqual(g.zone, 2)

    def test_lose_ends_run(self):
        g = new_game()
        g.team[0].hp = 1
        g.start_battle([cr.Critter("CRAGMAW", 30)])
        b = g.battle
        for _ in range(20):
            if b.result:
                break
            b.fight(0)
        self.assertEqual(b.result, "lose")
        g.end_battle()
        self.assertTrue(g.game_over)

    def test_swap_and_lead(self):
        g = new_game()
        g.team.append(cr.Critter("PEBBLIT", 5))
        g.make_lead(1)
        self.assertEqual(g.team[0].species, "PEBBLIT")
        g.start_battle([cr.Critter("FLUFFLE", 2)])
        g.battle.swap(1)
        self.assertEqual(g.battle.me.species, "EMBERPUP")

    def test_log_snapshots(self):
        g = new_game()
        g.start_battle([cr.Critter("SPROUTLE", 3)])
        b = g.battle
        b.fight(1)
        for text, fx, snap in b.log:
            self.assertIsInstance(text, str)
            self.assertIn("me", snap)
            self.assertLessEqual(snap["foe"]["hp"], snap["foe"]["maxhp"])


if __name__ == "__main__":
    unittest.main()
