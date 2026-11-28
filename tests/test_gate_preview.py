"""A gate preview must obey actual entry rules without changing progress."""
import unittest

from game import GameEngine, GameStatus
from scenarios import build_scenario


class GatePreviewTests(unittest.TestCase):
    def test_upper_room_preview_fails_without_applying_move(self):
        engine=GameEngine()
        before=engine.state
        result,arrival=engine.preview_move(1)
        self.assertTrue(result.accepted)
        self.assertEqual(arrival.status,GameStatus.DEFEAT)
        self.assertEqual((arrival.current_room,arrival.treasure,arrival.remaining_budget),(1,5,10))
        self.assertEqual(engine.state,before)

    def test_lower_room_preview_remains_playable(self):
        engine=GameEngine()
        result,arrival=engine.preview_move(2)
        self.assertTrue(result.accepted)
        self.assertEqual(arrival.status,GameStatus.PLAYING)
        self.assertEqual(engine.state.route,(0,))

    def test_invalid_preview_keeps_state(self):
        engine=GameEngine()
        before=engine.state
        for room in (-1,7,"2",True):
            result,arrival=engine.preview_move(room)
            self.assertFalse(result.accepted)
            self.assertEqual(arrival,before)
            self.assertEqual(engine.state,before)

    def test_treasure_scenario_upper_room_is_not_sealed(self):
        engine,_,_=build_scenario("treasure")
        result,arrival=engine.preview_move(1)
        self.assertTrue(result.accepted)
        self.assertEqual(arrival.status,GameStatus.PLAYING)
        self.assertEqual(engine.state.route,(0,))

    def test_budget_preview_detects_no_affordable_exit(self):
        engine,_,_=build_scenario("budget")
        engine.move(2)
        before=engine.state
        result,arrival=engine.preview_move(5)
        self.assertTrue(result.accepted)
        self.assertEqual(arrival.remaining_budget,1)
        self.assertEqual(arrival.status,GameStatus.DEFEAT)
        self.assertEqual(engine.state,before)


if __name__ == "__main__":
    unittest.main()
