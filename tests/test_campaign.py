"""Campaign solvability, geometric connections, progression and control tests."""
import unittest
from unittest.mock import patch
from math import hypot

from algorithms import topological_sort, reward_constrained_dp
from assistance import compare_routes
from dungeon_data import default_level
from game import GameEngine, GameStatus
from interface import create_game_window
from levels import ADVENTURES, get_adventure, adventure_for_level
from scenarios import build_scenario


class LevelDataTests(unittest.TestCase):
    def test_six_distinct_levels_preserve_original(self):
        self.assertEqual(len(ADVENTURES),6)
        self.assertEqual(ADVENTURES[0].level,default_level())
        self.assertEqual([len(a.rooms) for a in ADVENTURES],[8,9,10,11,11,14])
        self.assertEqual(len({a.theme for a in ADVENTURES}),6)
        self.assertEqual(len({tuple(a.level.graph.edges) for a in ADVENTURES}),6)
        for a in ADVENTURES:
            self.assertEqual(adventure_for_level(a.level),a)
            self.assertEqual(set(topological_sort(a.level.graph)),set(a.rooms))

    def test_expected_routes_and_playable_victories(self):
        for a,expected in zip(ADVENTURES,((10,40,2),(11,42,1),(14,64,0),(9,46,1),(12,51,1),(10,44,6))):
            with self.subTest(level=a.number):
                engine=GameEngine(a.level)
                short,dp=compare_routes(engine)
                self.assertFalse(short.feasible)
                self.assertTrue(dp.feasible)
                self.assertEqual((dp.total_cost,dp.total_treasure,dp.remaining_budget),expected)
                for room in dp.route.path[1:]:
                    self.assertTrue(engine.move(room).accepted)
                self.assertEqual(engine.state.status,GameStatus.VICTORY)
                self.assertEqual(engine.state.treasure,expected[1])

    def test_new_levels_have_every_normal_play_outcome(self):
        # Columns are spare-budget win, exact win, short on gold, zero travel,
        # positive but insufficient travel, dead end, and early infeasibility.
        routes = {
            4: ((7,5,6,3,4,2,10),(1,3,4,2,10),(10,),(1,5),(1,3,8),(1,3,4,9),(1,2)),
            5: ((2,3,4,5,10),(1,3,4,5,10),(1,3,10),(1,6),(1,3,4,7),(2,9),(2,3,4,7)),
            6: ((1,2,7,8,13),(1,2,7,8,12,9,13),(5,6,7,8,13),(1,2,7,11),
                (5,6,7,11),(1,6,10),(1,2,3,8)),
        }
        expected = (
            (GameStatus.VICTORY, "enough treasure", False),
            (GameStatus.VICTORY, "enough treasure", True),
            (GameStatus.DEFEAT, "without sufficient treasure", False),
            (GameStatus.DEFEAT, "No outgoing passage can be afforded", True),
            (GameStatus.DEFEAT, "No outgoing passage can be afforded", False),
            (GameStatus.DEFEAT, "dead end", False),
            (GameStatus.DEFEAT, "No route can now reach", False),
        )
        for number, cases in routes.items():
            for route, (status, reason, exhausted) in zip(cases, expected):
                with self.subTest(level=number, route=route):
                    engine, _, _ = build_scenario("normal", number)
                    for room in route:
                        self.assertTrue(engine.move(room).accepted)
                    self.assertEqual(engine.state.status, status)
                    self.assertIn(reason, engine.state.reason)
                    self.assertEqual(engine.state.remaining_budget == 0, exhausted)

    def test_astral_citadel_can_exhaust_travel_before_exit(self):
        engine, _, _ = build_scenario("normal", 3)
        for room in (2, 5, 7):
            self.assertEqual(engine.state.status, GameStatus.PLAYING)
            self.assertTrue(engine.move(room).accepted)
        self.assertEqual(engine.state.travel_cost, 14)
        self.assertEqual(engine.state.remaining_budget, 0)
        self.assertEqual(engine.state.status, GameStatus.DEFEAT)
        self.assertIn("No outgoing passage can be afforded", engine.state.reason)

    def test_all_route_costs_match_exhaustive_enumeration(self):
        for a in ADVENTURES:
            g=a.level.graph
            outcomes=[]
            def visit(room,cost,reward):
                if room==a.level.destination:
                    outcomes.append((cost,reward))
                    return
                for nxt,w in g.adjacency[room]:
                    visit(nxt,cost+w,reward+g.rewards[nxt])
            visit(a.level.start,0,g.rewards[a.level.start])
            feasible=[(c,r) for c,r in outcomes if c<=a.level.budget and r>=a.level.minimum_treasure]
            route=reward_constrained_dp(g,a.level.start,a.level.destination,a.level.budget,a.level.minimum_treasure).route
            cheapest=min(c for c,_ in feasible)
            self.assertEqual((route.cost,route.treasure),(cheapest,max(r for c,r in feasible if c==cheapest)))

    def test_paths_match_graph_without_room_collisions_or_overlapping_doors(self):
        def side(center,toward):
            dx,dy=toward[0]-center[0],toward[1]-center[1]
            return ("right" if dx>0 else "left") if dx else ("bottom" if dy>0 else "top")
        for a in ADVENTURES:
            self.assertEqual(set(a.paths),{(u,v) for u,v,_ in a.level.graph.edges})
            self.assertEqual(set(a.signposts),set(a.paths))
            for (u,v),points in a.paths.items():
                self.assertEqual(points[0],a.rooms[u][:2])
                self.assertEqual(points[-1],a.rooms[v][:2])
                for p,q in zip(points,points[1:]):
                    self.assertTrue(p[0]==q[0] or p[1]==q[1])
                    self.assertGreater(hypot(q[0]-p[0],q[1]-p[1]),0)
                    for room,(x,y,_) in a.rooms.items():
                        if room in (u,v):continue
                        # A centerline must not cross an unrelated chamber.
                        crosses=(p[0]==q[0] and abs(p[0]-x)<78 and max(min(p[1],q[1]),y-58)<min(max(p[1],q[1]),y+58)) or (
                            p[1]==q[1] and abs(p[1]-y)<58 and max(min(p[0],q[0]),x-78)<min(max(p[0],q[0]),x+78))
                        self.assertFalse(crosses,(a.number,(u,v),room))
            for room in a.rooms:
                incoming=[side(a.rooms[room],p[-2]) for (_,v),p in a.paths.items() if v==room]
                outgoing=[side(a.rooms[room],p[1]) for (u,_),p in a.paths.items() if u==room]
                self.assertEqual(len(incoming+outgoing),len(set(incoming+outgoing)),(a.number,room))

    def test_practice_levels_and_diagnostic_boundaries(self):
        for number in (1,2,3):
            engine,_,_=build_scenario("normal",number)
            self.assertEqual(engine.level,ADVENTURES[number-1].level)
            for name in ("treasure", "budget"):
                diagnostic, label, _ = build_scenario(name, number)
                self.assertIn("TEST", label)
                self.assertEqual(adventure_for_level(diagnostic.level),ADVENTURES[number-1])
        for bad in (0,7,True,"2"):
            with self.assertRaises(ValueError):get_adventure(bad)


class CampaignUITests(unittest.TestCase):
    def setUp(self):
        self.root=create_game_window(start_menu=True)
        self.errors=[]
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.app=self.root.app
        self.pump(100)

    def tearDown(self):
        self.root.destroy()
        self.assertEqual(self.errors,[])

    def pump(self,delay=85):
        self.root.after(delay,self.root.quit)
        self.root.mainloop()

    def finish_leg(self):
        view=self.app.view
        if view.motion:
            points,_,duration=view.motion
            view.motion=(points,view._now()-duration-1,duration)
            for _ in range(5):
                self.pump()
                if view.motion is None:break
            self.assertIsNone(view.motion)

    def clear_current(self):
        view=self.app.view
        _,dp=compare_routes(view.engine)
        for room in dp.route.path[1:]:
            view.request_move(room)
            self.finish_leg()
        self.assertTrue(view.outcome_visible)

    def test_locks_next_level_and_full_campaign(self):
        self.assertFalse(self.app.select_level(1))
        self.app.start_adventure()
        self.assertFalse(self.app.advance_level())
        for index in range(len(ADVENTURES)):
            self.assertEqual(self.app.current_index,index)
            self.clear_current()
            self.assertIn(index,self.app.completed)
            if index<len(ADVENTURES)-1:
                old=self.app.view
                self.assertTrue(self.app.advance_level())
                self.assertTrue(old._closed)
                self.assertEqual(self.app.engine.state.route,(0,))
                self.assertEqual(self.app.engine.state.treasure,0)
            else:
                self.assertIsNone(self.app.view.on_next)
                self.assertTrue(self.app.view.campaign_complete)
                labels=[self.app.view.itemcget(i,"text") for i in self.app.view.find_withtag("outcome")
                        if self.app.view.type(i)=="text"]
                self.assertIn("CAMPAIGN COMPLETE",labels)
                self.assertFalse(self.app.advance_level())
        self.assertEqual(self.app.completed,set(range(len(ADVENTURES))))
        self.app.show_menu()
        self.app.show_levels()
        self.assertTrue(self.app.select_level(0))
        self.assertEqual(self.app.engine.state.remaining_budget,12)

    def test_click_next_and_restart_keeps_current_level(self):
        self.app.start_adventure()
        self.clear_current()
        view=self.app.view
        view.event_generate("<Button-1>",x=round(view.ox+560*view.scale),y=round(view.oy+625*view.scale))
        self.assertEqual(self.app.current_index,1)
        view=self.app.view
        view.request_move(2)
        self.finish_leg()
        view.restart()
        self.assertEqual(view.adventure.number,2)
        self.assertEqual(view.engine.state.route,(0,))
        self.assertEqual(view.engine.state.remaining_budget,12)
        self.assertEqual(self.app.unlocked,1)

    def test_every_level_auto_solve_and_dynamic_exit(self):
        self.app.start_adventure()
        for index in range(len(ADVENTURES)):
            view=self.app.view
            view.open_assistance()
            view.start_auto()
            for _ in range(25):
                if view.motion:
                    points,_,duration=view.motion
                    view.motion=(points,view._now()-duration-1,duration)
                self.pump(65)
                if view.outcome_visible and not view.auto_running:break
            self.assertEqual(view.engine.state.status,GameStatus.VICTORY)
            self.assertEqual(view.engine.state.current_room,ADVENTURES[index].level.destination)
            self.assertEqual(len(view.rooms),ADVENTURES[index].level.graph.room_count)
            if index<len(ADVENTURES)-1:self.assertTrue(self.app.advance_level())

    def test_failure_does_not_unlock_next_level(self):
        self.app.start_adventure()
        self.app.view.request_move(1)
        self.finish_leg()
        self.assertEqual(self.app.engine.state.status,GameStatus.DEFEAT)
        self.assertEqual(self.app.unlocked,0)
        self.assertFalse(self.app.advance_level())

    def test_practice_level_three_number_nine_key_and_resize(self):
        self.root.destroy()
        self.root=create_game_window(GameEngine(ADVENTURES[2].level))
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.app=self.root.app
        self.pump(120)
        self.root.geometry("900x620")
        self.pump(120)
        view=self.app.view
        for room,(x,y,_) in view.rooms.items():
            self.assertEqual(view.room_at(view.ox+x*view.scale,view.oy+y*view.scale),room)
        route=compare_routes(view.engine)[1].route.path
        for room in route[1:-1]:
            view.request_move(room)
            self.finish_leg()
        self.root.focus_force()
        view.focus_set()
        self.pump()
        view.event_generate("<KeyPress>",keysym="9")
        self.finish_leg()
        self.assertEqual(view.engine.state.status,GameStatus.VICTORY)
        self.assertFalse(view.campaign_complete)  # Practice is not a full campaign clear.

    def test_diagnostic_mode_does_not_unlock_campaign(self):
        self.root.destroy()
        engine,label,instructions=build_scenario("treasure")
        self.root=create_game_window(engine,label,instructions)
        self.root.report_callback_exception=lambda *args:self.errors.append(args)
        self.app=self.root.app
        self.assertFalse(self.app.campaign_mode)
        self.assertIsNone(self.app.view.on_next)
        self.assertFalse(self.app.select_level(1))

    def test_both_failure_popups_and_restart_on_every_map(self):
        routes = {
            1: {"treasure": (1,3,6,7), "budget": (2,4,6)},
            2: {"treasure": (1,4,7,8), "budget": (2,6,7)},
            3: {"treasure": (1,4,7,9), "budget": (2,5,6,8)},
        }
        for number, cases in routes.items():
            for scenario, route in cases.items():
                with self.subTest(level=number, scenario=scenario):
                    self.root.destroy()
                    engine,label,instructions=build_scenario(scenario,number)
                    self.root=create_game_window(engine,label,instructions)
                    self.root.report_callback_exception=lambda *args:self.errors.append(args)
                    self.app=self.root.app
                    self.pump()
                    view=self.app.view
                    for room in route:
                        view.request_move(room)
                        self.finish_leg()
                    self.assertEqual(engine.state.status,GameStatus.DEFEAT)
                    self.assertTrue(view.outcome_visible)
                    labels=[view.itemcget(i,"text") for i in view.find_withtag("outcome")
                            if view.type(i)=="text"]
                    self.assertTrue(any("RESTART" in text for text in labels))
                    self.assertFalse(self.app.advance_level())
                    view.event_generate("<Button-1>",x=round(view.ox+470*view.scale),
                                        y=round(view.oy+565*view.scale))
                    self.assertEqual(engine.state.status,GameStatus.PLAYING)
                    self.assertEqual(engine.state.route,(0,))
                    self.assertEqual(engine.state.treasure,0)
                    self.assertEqual(engine.state.remaining_budget,engine.level.budget)


if __name__=="__main__":unittest.main()
