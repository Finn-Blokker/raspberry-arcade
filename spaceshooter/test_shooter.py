"""
Tests for the Space Shooter rules (shooter.py). No pygame needed.

Run from the picade folder:   python -m unittest spaceshooter/test_shooter.py
"""
import json
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shooter as sh  # noqa: E402

DT = 1000 / 60.0
NOTHING = ((), ())


def held(*buttons):
    return (set(buttons), [])


def ready(g):
    """Skip the co-op "get ready" time."""
    while g.ready > 0:
        g.update(DT)


class ClassicModes(unittest.TestCase):
    def test_modes_unchanged(self):
        self.assertEqual(sh.MODES, ("CLASSIC", "BOSS RUSH", "ONE LIFE"))
        self.assertEqual(sh.Shooter(mode="ONE LIFE").lives, 1)
        self.assertEqual(sh.Shooter(mode="BOSS RUSH").boss_every, 1)
        self.assertEqual(sh.Shooter().lives, sh.START_LIVES)

    def test_coop_is_not_a_single_player_mode(self):
        g = sh.Shooter(mode=sh.COOP_MODE)
        self.assertEqual(g.mode, "CLASSIC")
        self.assertEqual(g.hp_mult, 1.0)

    def test_same_seed_same_game(self):
        def run():
            g = sh.Shooter(7, multiplayer=True)
            r = random.Random(1)
            for _ in range(3000):
                g.update(DT, r.random() < 0.3, r.random() < 0.3, True,
                         r.random() < 0.2, r.random() < 0.2)
            return g.score, g.kills, g.lives, g.wave, round(g.x, 6)
        self.assertEqual(run(), run())

    def test_single_player_shoots_and_scores(self):
        g = sh.Shooter(1)
        g._spawn_enemy("drone", None, True, x=g.x, y=g.y - 200)
        for _ in range(60):
            g.update(DT, False, False, True)
        self.assertGreater(g.score, 0)


class Coop(unittest.TestCase):
    def test_start(self):
        g = sh.ShooterCoop(3, ["ANNA", "BOB"])
        self.assertEqual(g.mode, sh.COOP_MODE)
        self.assertEqual(g.lives, sh.COOP_LIVES)
        self.assertEqual(len(g.ships), 2)
        self.assertLess(g.ships[0]["x"], g.ships[1]["x"])
        self.assertEqual(g.names, ["ANNA", "BOB"])

    def test_nothing_happens_while_getting_ready(self):
        g = sh.ShooterCoop(3)
        g.update(DT, held("left", "button2"), held("right"))
        self.assertEqual(g.bullets, [])
        self.assertEqual(g.ships[0]["x"], sh.COOP_STARTS[0])
        self.assertEqual(g.elapsed, 0.0)

    def test_ships_move_on_their_own(self):
        g = sh.ShooterCoop(3)
        ready(g)
        x0, x1 = g.ships[0]["x"], g.ships[1]["x"]
        y1 = g.ships[1]["y"]
        for _ in range(20):
            g.update(DT, held("left"), held("right", "up"))
        self.assertLess(g.ships[0]["x"], x0)
        self.assertGreater(g.ships[1]["x"], x1)
        self.assertLess(g.ships[1]["y"], y1)

    def test_both_players_shoot(self):
        g = sh.ShooterCoop(3)
        ready(g)
        g.update(DT, held("button2"), NOTHING)
        xs = {round(b["x"]) for b in g.bullets}
        self.assertEqual(xs, {round(g.ships[0]["x"])})
        g.update(DT, NOTHING, held("button2"))
        xs = {round(b["x"]) for b in g.bullets}
        self.assertIn(round(g.ships[1]["x"]), xs)
        self.assertEqual(len(xs), 2)

    def test_one_shared_score(self):
        g = sh.ShooterCoop(3)
        ready(g)
        g.ships[0]["x"], g.ships[1]["x"] = 100.0, 440.0
        for x in (100.0, 440.0):                         # two minis that stand still
            e = g._spawn_enemy("mini", None, True, x=x, y=g.ships[0]["y"] - 260)
            e["speed"] = 0.0
            e["hp"] = e["max"] = 1
        g.update(DT, NOTHING, held("button2"))           # only player 2 shoots
        for _ in range(40):
            g.update(DT, NOTHING, NOTHING)
        self.assertEqual(g.kills, 1)
        self.assertEqual(g.score, sh.ENEMIES["mini"]["points"])
        g.update(DT, held("button2"), NOTHING)           # now player 1
        for _ in range(40):
            g.update(DT, NOTHING, NOTHING)
        self.assertEqual(g.kills, 2)
        self.assertEqual(g.score, 2 * sh.ENEMIES["mini"]["points"])

    def test_shared_lives_and_game_over(self):
        g = sh.ShooterCoop(3)
        ready(g)
        hits = 0
        while not g.game_over:
            ship = g.ships[hits % 2]                     # both ships get hit
            ship["invuln"] = 0.0
            g.ebullets = [{"x": ship["x"], "y": ship["y"], "vx": 0.0, "vy": 0.0}]
            g.update(DT, NOTHING, NOTHING)
            hits += 1
            self.assertLess(hits, 20)
        self.assertEqual(hits, sh.COOP_LIVES)
        self.assertEqual(g.lives, 0)

    def test_hit_protects_only_that_ship(self):
        g = sh.ShooterCoop(3)
        ready(g)
        for s in g.ships:
            s["invuln"] = 0.0
        s0 = g.ships[0]
        g.ebullets = [{"x": s0["x"], "y": s0["y"], "vx": 0.0, "vy": 0.0}]
        g.update(DT, NOTHING, NOTHING)
        self.assertEqual(g.lives, sh.COOP_LIVES - 1)
        self.assertGreater(g.ships[0]["invuln"], 1.0)
        self.assertEqual(g.ships[1]["invuln"], 0.0)

    def test_upgrade_goes_to_both_ships(self):
        g = sh.ShooterCoop(3)
        ready(g)
        g.boxes = [{"k": "shield", "x": 296.0, "y": float(sh.BOX_Y), "arm": 0.0}]
        g._choose(g.boxes[0])
        self.assertEqual(g.ups["shield"], 1)
        self.assertEqual([s["shield"] for s in g.ships], [1, 1])
        g.boxes = [{"k": "wingman", "x": 296.0, "y": float(sh.BOX_Y), "arm": 0.0}]
        g._choose(g.boxes[0])
        self.assertEqual([s["wing_x"] for s in g.ships], [s["x"] for s in g.ships])

    def test_either_player_can_pick_the_box(self):
        g = sh.ShooterCoop(3)
        ready(g)
        g.elapsed = sh.WAVE_TIME + 0.01                  # end of wave 1: the boxes come
        g.update(DT, NOTHING, NOTHING)
        self.assertTrue(g.choosing)
        g.ships[1]["x"] = g.boxes[2]["x"]
        for _ in range(240):
            g.update(DT, NOTHING, held("button2"))
            if not g.choosing:
                break
        self.assertFalse(g.choosing)
        self.assertEqual(g.upgrades_taken, 1)

    def test_enemies_aim_at_the_nearest_ship(self):
        g = sh.ShooterCoop(3)
        ready(g)
        g.ships[0]["x"], g.ships[1]["x"] = 60.0, 480.0
        self.assertEqual(g._target(70, 300)[0], 60.0)
        self.assertEqual(g._target(470, 300)[0], 480.0)
        e = g._spawn_enemy("fighter", None, True, x=450.0, y=300.0)
        g._enemy_fire(e)
        self.assertGreater(g.ebullets[-1]["vx"], 0)       # towards the ship on the right

    def test_enemies_are_tougher(self):
        g = sh.ShooterCoop(3)
        e = g._spawn_enemy("tank", None, True)
        self.assertEqual(e["max"], round(sh.ENEMIES["tank"]["hp"] * sh.COOP_HP))

    def test_snapshot_round_trip(self):
        host = sh.ShooterCoop(5, ["ANNA", "BOB"])
        r = random.Random(2)
        acts = ("left", "right", "up", "down", "button2")
        for _ in range(2500):
            host.update(DT, held(*[a for a in acts if r.random() < 0.4]),
                        held(*[a for a in acts if r.random() < 0.4]))
            if host.game_over:
                break
        snap = json.loads(json.dumps(host.snapshot()))   # it goes over the network
        view = sh.ShooterCoop(5, ["ANNA", "BOB"], me=1)
        self.assertTrue(view.apply(snap))
        for k in ("score", "kills", "lives", "coins", "wave", "game_over", "boss_wave"):
            self.assertEqual(getattr(view, k), getattr(host, k), k)
        self.assertEqual(view.ups, host.ups)
        self.assertEqual(len(view.enemies), len(host.enemies))
        self.assertEqual([e["k"] for e in view.enemies], [e["k"] for e in host.enemies])
        self.assertEqual(len(view.bullets), len(host.bullets))
        self.assertAlmostEqual(view.ships[1]["x"], host.ships[1]["x"], places=0)
        self.assertEqual(view.x, view.ships[1]["x"])     # me = ship 2
        self.assertLess(len(json.dumps(snap)), 60000)

    def test_apply_ignores_broken_snapshots(self):
        view = sh.ShooterCoop(5)
        for bad in ({}, {"sp": "x"}, {"sp": [[1, 2, 3, 4, 5, 6]]}, None):
            self.assertFalse(view.apply(bad))
        self.assertEqual(view.score, 0)

    def test_each_ship_loads_the_ship(self):
        g = sh.ShooterCoop(3)
        xs = [g.x for _i in g.each_ship()]
        self.assertEqual(xs, [s["x"] for s in g.ships])


if __name__ == "__main__":
    unittest.main()
