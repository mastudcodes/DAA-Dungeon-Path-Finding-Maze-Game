"""Repeatable player-facing demonstrations of each independent constraint."""
import subprocess
import sys
from pathlib import Path
import unittest

from game import GameStatus
from scenarios import build_scenario


class ScenarioTests(unittest.TestCase):
    def test_treasure_failure_on_all_three_levels(self):
        for number,route,reward,target in (
            (1,(1,3,6,7),15,35),(2,(1,4,7,8),18,42),(3,(1,4,7,9),18,55)):
            with self.subTest(level=number):
                engine,_,_=build_scenario("treasure",number)
                for room in route[:-1]:
                    self.assertTrue(engine.move(room).accepted)
                    self.assertEqual(engine.state.status,GameStatus.PLAYING)
                self.assertTrue(engine.move(route[-1]).accepted)
                self.assertEqual(engine.state.status,GameStatus.DEFEAT)
                self.assertEqual(engine.state.treasure,reward)
                self.assertIn(f"{reward}/{target}",engine.state.reason)
                self.assertGreaterEqual(engine.state.remaining_budget,0)

    def test_budget_failure_on_all_three_levels(self):
        for number,route,reward,cost in (
            (1,(2,4,6),40,8),(2,(2,6,7),42,9),(3,(2,5,6,8),64,10)):
            with self.subTest(level=number):
                engine,_,_=build_scenario("budget",number)
                for room in route[:-1]:
                    self.assertTrue(engine.move(room).accepted)
                    self.assertEqual(engine.state.status,GameStatus.PLAYING)
                self.assertTrue(engine.move(route[-1]).accepted)
                self.assertEqual(engine.state.status,GameStatus.DEFEAT)
                self.assertEqual((engine.state.treasure,engine.state.travel_cost,
                                  engine.state.remaining_budget),(reward,cost,0))
                self.assertGreaterEqual(reward,engine.level.minimum_treasure)
                self.assertIn("No outgoing passage can be afforded",engine.state.reason)
                self.assertFalse(engine.move(engine.level.destination).accepted)

    def test_restart_all_level_failure_scenarios(self):
        for number in (1,2,3):
            for name in ("treasure","budget"):
                engine,_,_=build_scenario(name,number)
                initial=engine.state
                engine.move(2)
                self.assertNotEqual(engine.state,initial)
                self.assertEqual(engine.restart(),initial)

    def test_cli_failure_scenarios_on_later_levels(self):
        root=Path(__file__).resolve().parents[1]
        for number,treasure,budget in ((2,"1\n4\n7\n8\nq\n","2\n6\n7\nq\n"),
                                       (3,"1\n4\n7\n9\nq\n","2\n5\n6\n8\nq\n")):
            for name,commands in (("treasure",treasure),("budget",budget)):
                with self.subTest(level=number,scenario=name):
                    result=subprocess.run([sys.executable,"main.py","--terminal","--level",str(number),
                        "--scenario",name],cwd=root,input=commands,capture_output=True,text=True,timeout=10)
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertIn("DEFEAT:",result.stdout)
                    self.assertIn(f"TEST L{number}",result.stdout)

    def test_normal_rules_still_end_upper_branch_early(self):
        engine, label, _ = build_scenario()
        self.assertEqual(label, "")
        engine.move(1)
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("No route", engine.state.reason)

    def test_insufficient_treasure_at_exit(self):
        engine, label, _ = build_scenario("treasure")
        self.assertIn("TEST", label)
        for room in (1, 3, 6):
            self.assertTrue(engine.move(room).accepted)
            self.assertEqual(engine.state.status, GameStatus.PLAYING)
        self.assertTrue(engine.move(7).accepted)
        state = engine.state
        self.assertEqual(state.status, GameStatus.DEFEAT)
        self.assertEqual((state.treasure, state.travel_cost, state.remaining_budget), (15, 8, 4))
        self.assertIn("short by 20", state.reason)

    def test_budget_exhausted_despite_sufficient_treasure(self):
        engine, _, _ = build_scenario("budget")
        for room in (2, 4, 6):
            self.assertTrue(engine.move(room).accepted)
        state = engine.state
        self.assertEqual(state.status, GameStatus.DEFEAT)
        self.assertEqual((state.current_room, state.treasure, state.remaining_budget), (6, 40, 0))
        self.assertIn("cheapest passage costs 2", state.reason)
        self.assertFalse(engine.move(7).accepted)
        self.assertEqual(engine.state, state)

    def test_positive_budget_can_still_be_insufficient_for_next_passage(self):
        engine, _, _ = build_scenario("budget")
        engine.move(2)
        engine.move(5)  # One travel remains; Room 6 costs three.
        state = engine.state
        self.assertEqual(state.remaining_budget, 1)
        self.assertEqual(state.status, GameStatus.DEFEAT)
        self.assertFalse(engine.move(6).accepted)
        self.assertEqual(engine.state, state)

    def test_test_mode_keeps_cost_reward_and_passage_rules(self):
        engine, _, _ = build_scenario("treasure")
        initial = engine.state
        self.assertFalse(engine.move(7).accepted)
        self.assertEqual(engine.state, initial)
        engine.move(1)
        state = engine.state
        self.assertFalse(engine.move(0).accepted)
        self.assertFalse(engine.move(1).accepted)
        self.assertEqual(engine.state, state)
        self.assertEqual((state.treasure, state.remaining_budget), (5, 10))

    def test_restart_keeps_selected_scenario(self):
        for name in ("treasure", "budget"):
            engine, _, _ = build_scenario(name)
            initial = engine.state
            engine.move(1)
            self.assertEqual(engine.restart(), initial)
            engine.move(1)
            self.assertEqual(engine.state.status, GameStatus.PLAYING)

    def test_valid_route_still_wins_in_treasure_demo(self):
        engine, _, _ = build_scenario("treasure")
        for room in (2, 4, 6, 7):
            engine.move(room)
        self.assertEqual(engine.state.status, GameStatus.VICTORY)

    def test_invalid_scenario(self):
        with self.assertRaises(ValueError):
            build_scenario("missing")

    def test_terminal_entry_point_for_both_scenarios(self):
        root = Path(__file__).resolve().parents[1]
        for name, commands, expected in (
            ("treasure", "1\n3\n6\n7\nq\n", "short by 20"),
            ("budget", "2\n4\n6\nq\n", "cheapest passage costs 2")):
            with self.subTest(scenario=name):
                result = subprocess.run([sys.executable, "main.py", "--terminal", "--scenario", name],
                    cwd=root, input=commands, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)
                self.assertIn("TEST /", result.stdout)
                self.assertIn("DEFEAT:", result.stdout)


if __name__ == "__main__":
    unittest.main()
