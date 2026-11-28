"""Real Tk integration checks for input, animation, resize, and lifecycle."""
from unittest.mock import patch
import unittest

from game import GameStatus
from interface import create_game_window
from visualization import DungeonView, PATHS, ROOMS, point_on_path


class VisualizationTests(unittest.TestCase):
    def setUp(self):
        self.root = create_game_window()
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(args)
        self.pump_events(120)
        self.view = next(w for w in self.root.winfo_children() if isinstance(w, DungeonView))

    def tearDown(self):
        self.root.destroy()
        self.assertEqual(self.errors, [])

    def pump_events(self, milliseconds=60):
        # A bounded mainloop remains deterministic even if Windows continuously
        # supplies expose/animation events; update() drains an unbounded queue.
        self.root.after(milliseconds, self.root.quit)
        self.root.mainloop()

    def finish_movement(self):
        # Advance only the view's clock, with actual Tk drawing and callbacks.
        if self.view.motion:
            _, start, duration = self.view.motion
            with patch("visualization.perf_counter", return_value=start+duration+1):
                # Let the existing scheduled tick finish; do not create a second loop.
                for _ in range(5):
                    self.pump_events(90)
                    if self.view.motion is None:
                        break
                self.assertIsNone(self.view.motion)

    def test_map_matches_graph_and_turns(self):
        graph = self.view.engine.level.graph
        self.assertEqual(set(PATHS), {(u,v) for u,v,_ in graph.edges})
        for (u,v), path in PATHS.items():
            self.assertEqual(path[0], ROOMS[u][:2])
            self.assertEqual(path[-1], ROOMS[v][:2])
            for a,b in zip(path,path[1:]):
                self.assertTrue(a[0] == b[0] or a[1] == b[1])
        self.assertEqual(point_on_path(((0,0),(10,0),(10,10)),.75), (10,5))

    def test_click_move_animation_and_busy_input(self):
        view = self.view
        x,y,_ = ROOMS[2]
        view.event_generate("<Button-1>", x=round(view.ox+x*view.scale), y=round(view.oy+y*view.scale))
        self.pump_events()
        self.assertEqual(view.engine.state.current_room, 2)
        self.assertIsNotNone(view.motion)
        view.request_move(5)
        self.assertEqual(view.engine.state.route, (0,2))
        self.finish_movement()
        self.assertIsNone(view.motion)
        self.assertEqual(view.engine.state.treasure, 15)

    def test_restart_during_animation_cancels_travel(self):
        view = self.view
        view.request_move(2)
        view.restart()
        self.assertIsNone(view.motion)
        self.assertEqual(view.engine.state.route, (0,))
        self.root.after(100, self.root.quit)
        self.root.mainloop()
        self.assertEqual(view.engine.state.treasure, 0)

    def test_victory_and_defeat_display(self):
        view = self.view
        for room in (2,4,6,7):
            view.request_move(room)
            self.finish_movement()
        self.assertEqual(view.engine.state.status, GameStatus.VICTORY)
        labels = [view.itemcget(item,"text") for item in view.find_all() if view.type(item)=="text"]
        self.assertIn("VICTORY", labels)
        view.restart()
        view.request_move(1)
        self.finish_movement()
        self.assertEqual(view.engine.state.status, GameStatus.DEFEAT)
        labels = [view.itemcget(item,"text") for item in view.find_all() if view.type(item)=="text"]
        self.assertIn("ADVENTURE ENDED",labels)

    def test_resize_preserves_hit_testing_and_invalid_click(self):
        self.root.geometry("900x620")
        self.pump_events()
        for room,(x,y,_) in ROOMS.items():
            view = self.view
            self.assertEqual(view.room_at(view.ox+x*view.scale,view.oy+y*view.scale),room)
        before = self.view.engine.state
        self.view.event_generate("<Button-1>",x=1,y=1)
        self.assertEqual(self.view.engine.state,before)

    def test_keyboard_number_and_direction(self):
        self.root.focus_force()
        self.view.focus_set()
        self.pump_events()
        self.view.event_generate("<KeyPress>",keysym="Down")
        self.assertEqual(self.view.engine.state.current_room,2)
        self.finish_movement()
        self.view.event_generate("<KeyPress>",keysym="4")
        self.assertEqual(self.view.engine.state.current_room,4)
        self.view.event_generate("<KeyPress>",keysym="r")
        self.assertEqual(self.view.engine.state.current_room,0)

    def test_animation_does_not_accumulate_canvas_items(self):
        count = len(self.view.find_all())
        for _ in range(20):
            self.view.draw_animation()
        self.assertEqual(len(self.view.find_all()),count)

    def test_branching_rooms_have_distinct_physical_doorways(self):
        def side(center,toward):
            dx,dy=toward[0]-center[0],toward[1]-center[1]
            return ("right" if dx>0 else "left") if dx else ("bottom" if dy>0 else "top")
        for room in ROOMS:
            exits=[side(ROOMS[room],path[1]) for (source,_),path in PATHS.items() if source==room]
            entrances=[side(ROOMS[room],path[-2]) for (_,dest),path in PATHS.items() if dest==room]
            self.assertEqual(len(exits),len(set(exits)),f"Overlapping exits at {room}")
            self.assertEqual(len(entrances),len(set(entrances)),f"Overlapping entrances at {room}")
            self.assertFalse(set(exits)&set(entrances),f"Entry/exit overlap at {room}")

    def test_normal_closed_exits_hidden_without_route_advice(self):
        view=self.view
        self.assertIn(1,view.sealed_rooms)
        self.assertFalse(view.passage_visible(1,3))
        self.assertFalse(view.passage_visible(1,4))
        self.assertTrue(view.passage_visible(0,1))
        labels=[view.itemcget(i,"text") for i in view.find_all() if view.type(i)=="text"]
        self.assertIn("EXITS SEALED",labels)
        self.assertNotIn("VIABLE - ENTER",labels)
        self.assertNotIn("! NO WINNING EXIT",labels)
        before=view.engine.state
        view.redraw()
        self.assertEqual(view.engine.state,before)
        view.request_move(2)
        self.finish_movement()
        self.assertTrue(view.passage_visible(2,4))
        self.assertTrue(view.passage_visible(2,5))

    def test_treasure_demo_keeps_upper_connections_open(self):
        from scenarios import build_scenario
        self.root.destroy()
        engine,label,instructions=build_scenario("treasure")
        self.root=create_game_window(engine,label,instructions)
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.pump_events(120)
        self.view=self.root.app.view
        self.assertNotIn(1,self.view.sealed_rooms)
        self.assertTrue(self.view.passage_visible(1,3))
        self.assertTrue(self.view.passage_visible(1,4))
        self.view.request_move(1)
        self.finish_movement()
        self.assertEqual(engine.state.status,GameStatus.PLAYING)

    def test_failure_scenarios_display_and_restart(self):
        from scenarios import build_scenario
        for name, route, expected in (("treasure", (1,3,6,7), "short by 20"),
                                      ("budget", (2,4,6), "cheapest passage costs 2")):
            self.root.destroy()
            engine, label, instructions = build_scenario(name)
            self.root = create_game_window(engine, label, instructions)
            self.root.report_callback_exception = lambda *args: self.errors.append(args)
            self.pump_events(120)
            self.view = next(w for w in self.root.winfo_children() if isinstance(w, DungeonView))
            for room in route:
                self.view.request_move(room)
                self.finish_movement()
            self.assertEqual(engine.state.status, GameStatus.DEFEAT)
            self.assertTrue(self.view.outcome_visible)
            self.assertTrue(self.view.find_withtag("outcome"))
            labels = [self.view.itemcget(item,"text") for item in self.view.find_all()
                      if self.view.type(item)=="text"]
            self.assertIn(label, labels)
            self.assertIn("LEVEL FAILED", labels)
            self.assertIn("RESTART LEVEL", labels)
            self.assertTrue(any(expected in text for text in labels))
            self.view.restart()
            self.assertEqual(engine.state.current_room,0)
            self.assertEqual(engine.state.status,GameStatus.PLAYING)
            self.assertEqual(self.view.message,instructions)
            self.assertFalse(self.view.find_withtag("outcome"))

    def test_popup_waits_for_arrival_and_blocks_background_clicks(self):
        view = self.view
        view.request_move(1)
        self.assertFalse(view.outcome_visible)
        self.assertFalse(view.find_withtag("outcome"))
        self.finish_movement()
        self.assertTrue(view.outcome_visible)
        before = view.engine.state
        x,y,_ = ROOMS[3]
        view.event_generate("<Button-1>",x=round(view.ox+x*view.scale),y=round(view.oy+y*view.scale))
        self.assertEqual(view.engine.state,before)
        view.draw_animation()
        items = view.find_all()
        overlay = view.find_withtag("outcome")
        self.assertGreater(min(items.index(i) for i in overlay),
                           max(items.index(i) for i in view.find_withtag("motion")))

    def test_popup_restart_button_after_resize(self):
        view = self.view
        view.request_move(1)
        self.finish_movement()
        self.root.geometry("900x620")
        self.pump_events(120)
        self.assertTrue(view.find_withtag("outcome"))
        view.event_generate("<Button-1>", x=round(view.ox+560*view.scale),
                            y=round(view.oy+567*view.scale))
        self.assertFalse(view.outcome_visible)
        self.assertFalse(view.find_withtag("outcome"))
        self.assertEqual(view.engine.state.route,(0,))
        self.assertEqual(view.engine.state.remaining_budget,12)

    def test_victory_popup_and_enter_restart(self):
        view = self.view
        for room in (2,4,6,7):
            view.request_move(room)
            self.finish_movement()
        self.assertTrue(view.outcome_visible)
        labels = [view.itemcget(item,"text") for item in view.find_withtag("outcome")
                  if view.type(item)=="text"]
        self.assertIn("VICTORY",labels)
        self.assertIn("LEVEL CLEARED",labels)
        self.assertIn("40 / 35",labels)
        self.assertIn("0 > 2 > 4 > 6 > 7",labels)
        self.root.focus_force()
        view.focus_set()
        self.pump_events()
        view.event_generate("<KeyPress>",keysym="Return")
        self.assertFalse(view.outcome_visible)
        self.assertEqual(view.engine.state.status,GameStatus.PLAYING)


if __name__ == "__main__":
    unittest.main()
