"""Read-only algorithm integration and actual Tk Auto-Solve lifecycle checks."""
import unittest
from unittest.mock import patch

from assistance import compare_routes, explore_routes
from dungeon_data import DungeonGraph, DungeonLevel
from game import GameEngine, GameStatus
from interface import create_game_window
from scenarios import build_scenario


class AdviceTests(unittest.TestCase):
    def test_default_results_and_unchanged_state(self):
        engine=GameEngine()
        before=engine.state
        shortest,dp=compare_routes(engine)
        self.assertEqual(shortest.route.path,(0,1,3,6,7))
        self.assertEqual((shortest.total_cost,shortest.total_treasure,shortest.feasible),(8,15,False))
        self.assertEqual(dp.route.path,(0,2,4,6,7))
        self.assertEqual((dp.total_cost,dp.total_treasure,dp.remaining_budget,dp.feasible),(10,40,2,True))
        self.assertEqual(engine.state,before)

    def test_advice_from_progress_does_not_recollect_current_room(self):
        engine=GameEngine()
        engine.move(2)
        _,dp=compare_routes(engine)
        self.assertEqual(dp.route.path,(2,4,6,7))
        self.assertEqual((dp.route.cost,dp.route.treasure,dp.total_treasure,dp.total_cost),(7,25,40,10))

    def test_advice_after_alternative_choice(self):
        engine=GameEngine()
        engine.move(2)
        engine.move(5)
        _,dp=compare_routes(engine)
        self.assertEqual(dp.route.path,(5,6,7))
        self.assertEqual((dp.total_cost,dp.total_treasure,dp.remaining_budget),(12,45,0))

    def test_dfs_keeps_distinct_routes_through_the_same_room(self):
        engine, _, _ = build_scenario("normal", 4)
        engine.move(1)
        before = engine.state
        outcomes = {advice.route.path: advice for advice in explore_routes(engine)}
        self.assertFalse(outcomes[(1, 2)].feasible)
        winner = outcomes[(1, 3, 4, 2, 10)]
        self.assertTrue(winner.feasible)
        self.assertEqual((winner.total_treasure, winner.remaining_budget), (30, 0))
        self.assertIs(engine.state, before)

    def test_no_feasible_route_and_unreachable_exit(self):
        engine,_,_=build_scenario("budget")
        self.assertIsNone(compare_routes(engine)[1].route)
        graph=DungeonGraph((0,0),())
        engine=GameEngine(DungeonLevel(graph,0,1,2,0))
        self.assertTrue(all(advice.route is None for advice in compare_routes(engine)))


class AssistanceUITests(unittest.TestCase):
    def setUp(self):
        self.root=create_game_window()
        self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.view=self.root.app.view
        self.pump(120)

    def tearDown(self):
        self.root.destroy()
        self.assertEqual(self.errors,[])

    def pump(self,delay=70):
        self.root.after(delay,self.root.quit)
        self.root.mainloop()

    def finish_leg(self):
        if self.view.motion:
            _,start,duration=self.view.motion
            with patch("visualization.perf_counter",return_value=start+duration+self.view._time_offset+1):
                for _ in range(5):
                    self.pump(85)
                    if self.view.motion is None:
                        break

    def test_dfs_selection_highlights_route_without_moving(self):
        view = self.view
        before = view.engine.state
        view.open_assistance()
        view.open_explorer()
        self.assertTrue(view.explorer)
        view.select_explored_route(0)
        self.assertFalse(view.assistance_open)
        self.assertIs(view.engine.state, before)
        self.assertEqual(view.advice.algorithm, "DFS")
        self.assertTrue(view.find_withtag("advice"))

    def test_manual_map_has_no_route_overlay_and_advice_preserves_progress(self):
        view=self.view
        before=view.engine.state
        self.assertFalse(view.find_withtag("advice"))
        view.open_assistance()
        self.assertTrue(view.paused)
        self.assertTrue(view.assistance_open)
        self.assertTrue(view.find_withtag("aid"))
        self.assertFalse(view.find_withtag("pause"))
        view.select_advice(0)
        self.assertFalse(view.assistance_open)
        self.assertFalse(view.paused)
        self.assertTrue(view.find_withtag("advice"))
        self.assertEqual(view.engine.state,before)
        self.assertIn(1,view.sealed_rooms)
        view.open_assistance()
        view.clear_advice()
        self.assertFalse(view.find_withtag("advice"))
        self.assertEqual(view.engine.state,before)

    def test_auto_solve_reaches_victory_without_restart(self):
        view=self.view
        view.open_assistance()
        view.start_auto()
        # The existing 40 ms loop owns both animation and queued travel.
        for _ in range(10):
            self.pump(70)
            if view.motion:
                points,_,duration=view.motion
                view.motion=(points,view._now()-duration-1,duration)
            if view.engine.state.status==GameStatus.VICTORY and not view.motion and not view.auto_running:
                break
        self.assertEqual(view.engine.state.status,GameStatus.VICTORY)
        self.assertEqual(view.engine.state.route,(0,2,4,6,7))
        self.assertEqual((view.engine.state.treasure,view.engine.state.remaining_budget),(40,2))
        self.assertEqual(view.control_mode,"DP AUTO-SOLVE")
        self.assertTrue(view.outcome_visible)

    def test_stop_preserves_accepted_leg_and_cancels_future_moves(self):
        view=self.view
        view.open_assistance()
        view.start_auto()
        self.pump(70)
        state=view.engine.state
        self.assertEqual(state.current_room,2)
        view.request_move(5)
        self.assertEqual(view.engine.state,state)
        view.stop_auto()
        self.assertFalse(view.auto_queue)
        self.finish_leg()
        self.pump(100)
        self.assertEqual(view.engine.state,state)
        self.assertEqual(view.control_mode,"MANUAL")

    def test_pause_and_restart_auto_solve(self):
        view=self.view
        view.open_assistance()
        view.start_auto()
        self.pump(70)
        view.pause()
        queue=tuple(view.auto_queue)
        state=view.engine.state
        self.pump(120)
        self.assertEqual(tuple(view.auto_queue),queue)
        self.assertEqual(view.engine.state,state)
        view.restart()
        self.pump(100)
        self.assertEqual(view.engine.state.route,(0,))
        self.assertFalse(view.auto_running)
        self.assertIsNone(view.advice)
        self.assertFalse(view.paused)

    def test_auto_solve_continues_manual_route(self):
        view=self.view
        view.request_move(2)
        self.finish_leg()
        view.open_assistance()
        view.start_auto()
        self.assertEqual(view.auto_queue,[4,6,7])
        self.assertEqual(view.engine.state.route,(0,2))

    def test_no_feasible_auto_solve_keeps_player_and_modal(self):
        self.root.destroy()
        engine,label,instructions=build_scenario("budget")
        self.root=create_game_window(engine,label,instructions)
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.view=self.root.app.view
        self.pump(120)
        before=engine.state
        self.view.open_assistance()
        self.view.start_auto()
        self.assertTrue(self.view.assistance_open)
        self.assertFalse(self.view.auto_running)
        self.assertEqual(engine.state,before)


if __name__ == "__main__":
    unittest.main()
