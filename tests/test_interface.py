"""Stage 5 navigation, pause clock, guide content, and callback lifecycle."""
from unittest.mock import patch
import unittest

from game import GameStatus
from interface import GUIDE_PAGES, create_game_window
from scenarios import build_scenario


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.root=create_game_window(start_menu=True)
        self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.pump()
        self.app=self.root.app

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass  # The Exit Game test intentionally destroys the window first.
        self.assertEqual(self.errors,[])

    def pump(self,delay=80):
        self.root.after(delay,self.root.quit)
        self.root.mainloop()

    def texts(self,canvas):
        return [canvas.itemcget(i,"text") for i in canvas.find_all() if canvas.type(i)=="text"]

    def finish_movement(self,view):
        if view.motion:
            _,start,duration=view.motion
            with patch("visualization.perf_counter",return_value=start+duration+view._time_offset+1):
                for _ in range(5):
                    self.pump(90)
                    if view.motion is None:
                        break
                self.assertIsNone(view.motion,"Travel callback did not finish within the bounded event loops")

    def test_title_options_and_keyboard_start(self):
        self.assertEqual(self.app.screen_name,"menu")
        screen=self.app.screen
        labels=self.texts(screen)
        for title in ("START ADVENTURE","HOW TO PLAY","ALGORITHM GUIDE","EXIT GAME"):
            self.assertIn(title,labels)
        self.root.focus_force()
        screen.focus_set()
        self.pump()
        screen.event_generate("<KeyPress>",keysym="Return")
        self.assertEqual(self.app.screen_name,"game")
        self.assertEqual(self.app.engine.state.current_room,0)
        self.assertEqual(self.app.engine.state.status,GameStatus.PLAYING)

    def test_mouse_instructions_back_and_guide_all_pages(self):
        screen=self.app.screen
        screen.event_generate("<Button-1>",x=round(screen.ox+560*screen.scale),
                              y=round(screen.oy+439*screen.scale))
        self.pump()
        self.assertEqual(self.app.screen_name,"instructions")
        self.assertIn("HOW TO PLAY",self.texts(self.app.screen))
        self.app.return_from_info()
        self.assertEqual(self.app.screen_name,"menu")
        for i,(title,_) in enumerate(GUIDE_PAGES):
            self.app.show_guide(i)
            self.pump()
            self.assertIn(title,self.texts(self.app.screen))
            # Body content must fit above the navigation buttons.
            for item in self.app.screen.find_all():
                if self.app.screen.type(item)=="text" and self.app.screen.itemcget(item,"anchor")=="nw":
                    bottom=self.app.screen.bbox(item)[3]
                    self.assertLess(bottom,self.app.screen.oy+635*self.app.screen.scale)
        self.app.return_from_info()
        self.assertEqual(self.app.screen_name,"menu")

    def test_pause_freezes_clock_movement_and_animation_then_resumes(self):
        self.app.start_adventure()
        view=self.app.view
        with patch("visualization.perf_counter",return_value=100):
            view.request_move(2)
        with patch("visualization.perf_counter",return_value=100.25):
            view.pause()
            frozen=view._now()
        state=view.engine.state
        motion=view.motion
        with patch("visualization.perf_counter",return_value=200.25):
            self.pump(120)
            self.assertEqual(view._now(),frozen)
            view.request_move(4)
            self.assertEqual(view.engine.state,state)
            self.assertEqual(view.motion,motion)
            self.assertTrue(view.find_withtag("pause"))
            view.resume()
            self.assertEqual(view._now(),frozen)
        with patch("visualization.perf_counter",return_value=201.25):
            self.pump(90)
        self.assertIsNone(view.motion)
        self.assertFalse(view.paused)
        self.assertEqual(view.engine.state,state)

    def test_guide_and_instructions_return_to_same_paused_run(self):
        self.app.start_adventure()
        view=self.app.view
        view.request_move(2)
        self.finish_movement(view)
        state=view.engine.state
        view.pause()
        for callback,page in ((view.on_guide,"guide"),(view.on_instructions,"instructions")):
            callback()
            self.pump()
            self.assertEqual(self.app.screen_name,page)
            self.app.return_from_info()
            self.pump()
            self.assertIs(self.app.view,view)
            self.assertTrue(view.paused)
            self.assertEqual(view.engine.state,state)
        view.resume()
        self.assertFalse(view.paused)

    def test_pause_restart_and_main_menu_cancel_old_view(self):
        self.app.start_adventure()
        view=self.app.view
        view.request_move(2)
        view.pause()
        view.restart()
        self.assertFalse(view.paused)
        self.assertIsNone(view.motion)
        self.assertEqual(view.engine.state.route,(0,))
        view.request_move(2)
        view.pause()
        view.on_menu()
        self.assertTrue(view._closed)
        self.assertIsNone(self.app.view)
        self.pump(150)
        self.app.start_adventure()
        self.assertEqual(self.app.view.engine.state.route,(0,))
        self.assertFalse(self.app.view.paused)

    def test_click_pause_resume_and_keyboard_escape(self):
        self.app.start_adventure()
        self.pump()
        view=self.app.view
        view.event_generate("<Button-1>",x=round(view.ox+1022*view.scale),
                            y=round(view.oy+25*view.scale))
        self.assertTrue(view.paused)
        before=view.engine.state
        view.event_generate("<Button-1>",x=round(view.ox+330*view.scale),
                            y=round(view.oy+530*view.scale))
        self.assertEqual(view.engine.state,before)
        view.event_generate("<Button-1>",x=round(view.ox+560*view.scale),
                            y=round(view.oy+360*view.scale))
        self.assertFalse(view.paused)
        self.root.focus_force()
        view.focus_set()
        self.pump()
        view.event_generate("<KeyPress>",keysym="Escape")
        self.assertTrue(view.paused)
        view.event_generate("<KeyPress>",keysym="Escape")
        self.assertFalse(view.paused)

    def test_quest_hud_changes_when_gold_target_is_met(self):
        self.app.start_adventure()
        view=self.app.view
        self.assertIn("QUEST / GATHER 35 MORE GOLD",self.texts(view))
        for room in (2,4):
            view.request_move(room)
            self.finish_movement(view)
        self.assertIn("QUEST / GOLD SECURED - REACH THE RIFT",self.texts(view))
        self.assertTrue(any("COST 06" in text for text in self.texts(view)))

    def test_selected_scenario_survives_menu_and_restart(self):
        self.root.destroy()
        engine,label,instructions=build_scenario("budget")
        self.root=create_game_window(engine,label,instructions,start_menu=True)
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.app=self.root.app
        self.app.start_adventure()
        self.app.view.request_move(2)
        self.app.show_menu()
        self.app.start_adventure()
        self.assertEqual(engine.state.remaining_budget,8)
        self.assertEqual(self.app.view.scenario_label,label)
        self.assertEqual(self.app.view.message,instructions)

    def test_menu_keyboard_selection_and_exit_cleans_timers(self):
        screen=self.app.screen
        self.root.focus_force()
        screen.focus_set()
        self.pump()
        screen.event_generate("<KeyPress>",keysym="Up")
        self.assertEqual(screen.selected,len(screen.buttons)-1)
        screen.event_generate("<KeyPress>",keysym="Return")
        self.assertTrue(screen._closed)

    def test_pause_on_final_trip_delays_victory_popup_until_resumed_arrival(self):
        self.app.start_adventure()
        view=self.app.view
        for room in (2,4,6):
            view.request_move(room)
            self.finish_movement(view)
        view.request_move(7)
        self.assertEqual(view.engine.state.status,GameStatus.VICTORY)
        view.pause()
        with patch("visualization.perf_counter",return_value=view._paused_at+100):
            self.pump(90)
            self.assertIsNotNone(view.motion)
            self.assertFalse(view.outcome_visible)
            self.assertFalse(view.find_withtag("outcome"))
            view.resume()
        self.finish_movement(view)
        self.assertTrue(view.outcome_visible)
        self.assertTrue(view.find_withtag("outcome"))

    def test_outcome_main_menu_button_ends_run(self):
        self.app.start_adventure()
        self.pump(120)
        view=self.app.view
        view.request_move(1)
        self.finish_movement(view)
        self.assertTrue(view.outcome_visible)
        view.event_generate("<Button-1>",x=round(view.ox+710*view.scale),
                            y=round(view.oy+567*view.scale))
        self.assertEqual(self.app.screen_name,"menu")
        self.assertTrue(view._closed)
        self.app.start_adventure()
        self.assertEqual(self.app.engine.state.route,(0,))


if __name__ == "__main__":
    unittest.main()
