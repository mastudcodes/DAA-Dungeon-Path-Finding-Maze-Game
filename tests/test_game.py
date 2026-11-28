"""Mechanics tests independent of Tkinter and final artwork."""
from dataclasses import FrozenInstanceError
import unittest

from algorithms import CycleError
from dungeon_data import DungeonGraph, DungeonLevel
from game import GameEngine, GameStatus


def level(rewards, edges, budget=12, target=0, start=0, exit=None):
    return DungeonLevel(DungeonGraph(tuple(rewards), tuple(edges)), start,
                        len(rewards) - 1 if exit is None else exit, budget, target)


class GameTests(unittest.TestCase):
    def test_default_initial_state(self):
        engine = GameEngine()
        state = engine.state
        self.assertEqual((state.current_room, state.remaining_budget, state.treasure), (0, 12, 0))
        self.assertEqual(state.route, (0,))
        self.assertEqual(state.rooms_explored, 1)
        self.assertEqual(state.status, GameStatus.PLAYING)
        self.assertEqual(engine.available_passages(), ((1, 2), (2, 3)))

    def test_room_one_cost_reward_and_early_impossibility(self):
        engine = GameEngine()
        result = engine.move(1)
        self.assertTrue(result.accepted)
        self.assertEqual((result.cost, result.treasure_gained), (2, 5))
        self.assertEqual((engine.state.remaining_budget, engine.state.treasure), (10, 5))
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("No route", engine.state.reason)

    def test_default_victory(self):
        engine = GameEngine()
        for room in (2, 4, 6):
            self.assertTrue(engine.move(room).accepted)
            self.assertEqual(engine.state.status, GameStatus.PLAYING)
        self.assertTrue(engine.move(7).accepted)
        state = engine.state
        self.assertEqual(state.status, GameStatus.VICTORY)
        self.assertEqual((state.treasure, state.travel_cost, state.remaining_budget), (40, 10, 2))
        self.assertEqual(state.route, (0, 2, 4, 6, 7))
        self.assertEqual(state.rooms_explored, 5)

    def test_second_feasible_route(self):
        engine = GameEngine()
        for room in (2, 5, 6, 7):
            self.assertTrue(engine.move(room).accepted)
        self.assertEqual(engine.state.status, GameStatus.VICTORY)
        self.assertEqual((engine.state.treasure, engine.state.travel_cost), (45, 12))

    def test_invalid_moves_leave_state_unchanged(self):
        engine = GameEngine()
        original = engine.state
        for room in (-1, 8, True, 1.5, "2", None, 0, 7):
            with self.subTest(room=room):
                self.assertFalse(engine.move(room).accepted)
                self.assertEqual(engine.state, original)

    def test_one_way_passages_and_no_duplicate_collection(self):
        engine = GameEngine(level((3, 5, 0), ((0, 1, 1), (1, 2, 1))))
        self.assertEqual(engine.state.treasure, 3)
        engine.move(1)
        before = engine.state
        for room in (1, 0):
            self.assertFalse(engine.move(room).accepted)
            self.assertEqual(engine.state, before)
        engine.move(2)
        self.assertEqual(engine.state.treasure, 8)

    def test_insufficient_budget_rejects_move_without_spending(self):
        engine = GameEngine(level((0, 0, 0), ((0, 1, 4), (0, 2, 1)), budget=2))
        before = engine.state
        result = engine.move(1)
        self.assertFalse(result.accepted)
        self.assertIn("Insufficient", result.message)
        self.assertEqual(engine.state, before)
        self.assertEqual(engine.available_passages(True), ((2, 1),))

    def test_empty_room_does_not_cause_defeat(self):
        engine = GameEngine(level((0, 0, 8), ((0, 1, 1), (1, 2, 1)), target=8))
        engine.move(1)
        self.assertEqual(engine.state.treasure, 0)
        self.assertEqual(engine.state.status, GameStatus.PLAYING)
        engine.move(2)
        self.assertEqual(engine.state.status, GameStatus.VICTORY)

    def test_exit_without_treasure_loses(self):
        # A rewarding detour keeps the initial state feasible; direct exit loses.
        engine = GameEngine(level((0, 10, 0), ((0, 2, 1), (0, 1, 1), (1, 2, 1)), target=10))
        self.assertTrue(engine.move(2).accepted)
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("Exit reached without", engine.state.reason)

    def test_dead_end_defeat(self):
        engine = GameEngine(level((0, 0, 0), ((0, 1, 1), (0, 2, 1))))
        engine.move(1)
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("dead end", engine.state.reason)

    def test_no_affordable_passages_defeat(self):
        engine = GameEngine(level((0, 0, 0), ((0, 1, 1),), budget=0))
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("afforded", engine.state.reason)

    def test_initial_objective_impossible(self):
        for custom in (level((0, 0), ((0, 1, 1),), target=1),
                       level((0, 0, 0), ((0, 1, 0),)),
                       level((0, 0, 0), ((0, 1, 1), (1, 2, 2)), budget=2)):
            engine = GameEngine(custom)
            self.assertEqual(engine.state.status, GameStatus.DEFEAT)

    def test_treasure_not_counted_twice_during_feasibility_check(self):
        engine = GameEngine(level((5, 5, 0, 0),
                           ((0, 1, 1), (1, 3, 1), (0, 2, 1), (2, 3, 1)), target=10))
        engine.move(2)
        self.assertEqual(engine.state.treasure, 5)
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)

    def test_terminal_states_block_moves(self):
        for chosen in (1, 2):
            engine = GameEngine(level((0, 10, 0), ((0, 2, 1), (0, 1, 1), (1, 2, 1)), target=10))
            engine.move(chosen)
            if chosen == 1:
                engine.move(2)
            before = engine.state
            self.assertFalse(engine.move(0).accepted)
            self.assertFalse(engine.move(2).accepted)
            self.assertEqual(engine.state, before)
            self.assertEqual(engine.available_passages(), ())

    def test_restart_after_progress_victory_and_defeat(self):
        for route in ((2,), (2, 4, 6, 7), (1,)):
            engine = GameEngine()
            initial = engine.state
            for room in route:
                engine.move(room)
            self.assertNotEqual(engine.state, initial)
            self.assertEqual(engine.restart(), initial)
            self.assertEqual(engine.state, initial)

    def test_zero_cost_and_start_is_exit(self):
        engine = GameEngine(level((5, 3), ((0, 1, 0),), budget=0, target=8))
        engine.move(1)
        self.assertEqual(engine.state.status, GameStatus.VICTORY)
        self.assertEqual(engine.state.remaining_budget, 0)
        self.assertEqual(GameEngine(level((5,), (), budget=0, target=5)).state.status, GameStatus.VICTORY)
        self.assertEqual(GameEngine(level((5,), (), budget=0, target=6)).state.status, GameStatus.DEFEAT)

    def test_cyclic_level_rejected(self):
        with self.assertRaises(CycleError):
            GameEngine(level((0, 5), ((0, 1, 1), (1, 0, 1))))

    def test_snapshot_cannot_be_mutated(self):
        engine = GameEngine()
        with self.assertRaises(FrozenInstanceError):
            engine.state.treasure = 999
        snapshot = engine.state
        engine.move(2)
        self.assertEqual(snapshot.current_room, 0)
        self.assertIsInstance(engine.state.visited_rooms, frozenset)


if __name__ == "__main__":
    unittest.main()
