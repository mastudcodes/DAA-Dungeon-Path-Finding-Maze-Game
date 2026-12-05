"""Procedural pixel dungeon, mouse/keyboard controls, and timed animation.

All coordinates describe a 1120 x 760 world. Drawing and hit testing share
one letterbox transform. Static artwork redraws only on state/size changes;
the short animation loop updates only the hero, torches, and portal.
"""
from math import hypot, sin
import random
from time import perf_counter
import tkinter as tk

from game import GameEngine, GameStatus
from assistance import compare_routes, explore_routes
from levels import ADVENTURES, adventure_for_level


WIDTH, HEIGHT = 1120, 760
ROUTES_PER_PAGE = 4
# Backwards-compatible references for the original academic map.
ROOMS, PATHS, SIGNPOSTS = ADVENTURES[0].rooms, ADVENTURES[0].paths, ADVENTURES[0].signposts

def point_on_path(points, fraction):
    """Interpolate by arc length, preserving every right-angle corridor turn."""
    lengths = [hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    remaining = max(0, min(1, fraction)) * sum(lengths)
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if remaining <= length and length:
            t = remaining / length
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        remaining -= length
    return points[-1]


class DungeonView(tk.Canvas):
    def __init__(self, master, engine=None, label="", instructions="", *,
                 on_menu=None, on_instructions=None, on_guide=None,
                 on_victory=None, on_next=None):
        super().__init__(master, bg="#090d18", highlightthickness=0, takefocus=True)
        self.engine = GameEngine() if engine is None else engine
        self.adventure=adventure_for_level(self.engine.level)
        self.rooms,self.paths,self.signposts=self.adventure.rooms,self.adventure.paths,self.adventure.signposts
        self.theme=self.adventure.theme
        self.on_victory,self.on_next=on_victory,on_next
        self._victory_notified=False
        self.campaign_complete=False
        self.floor_color={"harbor":"#224744","copper":"#4d3229","frost":"#28445c","keep":"#263143","ember":"#3a2c32","astral":"#2c2e4b"}[self.theme]
        self.wall_color={"harbor":"#50716a","copper":"#896451","frost":"#66859b","keep":"#3a3d51","ember":"#665052","astral":"#555379"}[self.theme]
        self.scale, self.ox, self.oy = 1.0, 0.0, 0.0
        self.layer = "world"
        self.motion = None
        self.assistance_open = False
        self.advice = None
        self.comparison = None
        self.explorer = ()
        self.explorer_page = 0
        self.auto_running = False
        self.auto_queue = []
        self.control_mode = "MANUAL"
        self.paused = False
        self._paused_at = None
        self._time_offset = 0.0
        self.on_menu = on_menu
        self.on_instructions = on_instructions
        self.on_guide = on_guide
        self.scenario_label = label
        self.initial_message = instructions or (
            f"The rift awaits. Gather {self.engine.level.minimum_treasure} gold and reach "
            f"Room {self.engine.level.destination} within {self.engine.level.budget} travel.")
        self.message = self.initial_message
        self._tick_id = None
        self._resize_id = None
        self._closed = False
        self._gate_state = None
        self.sealed_rooms = set()
        self.bind("<Configure>", self._resize)
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", lambda event: self.configure(cursor=""))
        self.bind("<KeyPress>", self._key)
        self.bind("<Destroy>", self._destroy)
        self.redraw()
        self._tick_id = self.after(40, self._tick)

    def rect(self, x1, y1, x2, y2, fill, outline="", width=1):
        return self.create_rectangle(self.ox + x1*self.scale, self.oy + y1*self.scale,
            self.ox + x2*self.scale, self.oy + y2*self.scale,
            fill=fill, outline=outline, width=max(1, width*self.scale), tags=self.layer)

    def line(self, points, fill, width=1, **kwargs):
        coords = [value for x, y in points
                  for value in (self.ox+x*self.scale, self.oy+y*self.scale)]
        return self.create_line(*coords, fill=fill, width=max(1, width*self.scale),
                                tags=self.layer, **kwargs)

    def text(self, x, y, text, color="#cad0e3", size=12, anchor="center", **kwargs):
        return self.create_text(self.ox+x*self.scale, self.oy+y*self.scale,
            text=text, fill=color, font=("Consolas", -max(8, round(size*self.scale)), "bold"),
            anchor=anchor, tags=self.layer, **kwargs)

    def _resize(self, event):
        self.scale = min(event.width / WIDTH, event.height / HEIGHT)
        self.ox = (event.width - WIDTH*self.scale)/2
        self.oy = (event.height - HEIGHT*self.scale)/2
        if self._resize_id is not None:
            self.after_cancel(self._resize_id)
        self._resize_id = self.after(60, self._flush_resize)

    def _flush_resize(self):
        self._resize_id = None
        self.redraw()

    def to_world(self, x, y):
        return (x-self.ox)/self.scale, (y-self.oy)/self.scale

    def room_at(self, x, y):
        x, y = self.to_world(x, y)
        return next((v for v, (cx, cy, _) in self.rooms.items()
                     if abs(x-cx) <= 74 and abs(y-cy) <= 55), None)

    def _click(self, event):
        self.focus_set()
        x, y = self.to_world(event.x, event.y)
        if self.assistance_open:
            if self.explorer:
                if 194 <= x <= 926 and 235 <= y < 555:
                    self.select_explored_route(int((y-235)//80))
                elif 560 <= y <= 608:
                    if 194 <= x <= 354:
                        self.change_explorer_page(-1)
                    elif 766 <= x <= 926:
                        self.change_explorer_page(1)
                    elif 470 <= x <= 650:
                        self.close_explorer()
                return
            if 390 <= x <= 730 and 611 <= y <= 650:
                self.open_explorer()
                return
            if 194 <= x <= 926 and 557 <= y <= 602:
                for index, (_, action) in enumerate(self.aid_actions()):
                    if 194+index*148 <= x <= 334+index*148:
                        action()
                        break
            return
        if self.paused:
            for index, (_, action) in enumerate(self.pause_actions()):
                if 390 <= x <= 730 and 340+index*51 <= y <= 381+index*51:
                    action()
                    break
            return
        if self.outcome_visible:
            if self.engine.state.status==GameStatus.VICTORY and self.on_next and 350<=x<=780 and 604<=y<=648:
                self.on_next()
                return
            if self._over_restart(event.x, event.y):
                self.restart()
            elif self.on_menu and 640 <= x <= 780 and 544 <= y <= 590:
                self.on_menu()
            return
        if 950 <= x <= 1094 and 10 <= y <= 40:
            self.pause()
            return
        if 790 <= x <= 936 and 10 <= y <= 40:
            self.stop_auto() if self.auto_running else self.open_assistance()
            return
        room = self.room_at(event.x, event.y)
        if room is not None:
            self.request_move(room)

    def _hover(self, event):
        x,y = self.to_world(event.x,event.y)
        if self.assistance_open:
            if self.explorer:
                over = 194 <= x <= 926 and 235 <= y <= 608
            else:
                over = (194 <= x <= 926 and 557 <= y <= 602 or
                        390 <= x <= 730 and 611 <= y <= 650)
            self.configure(cursor="hand2" if over else "")
            return
        if self.paused:
            over = any(390 <= x <= 730 and 340+i*51 <= y <= 381+i*51
                       for i in range(len(self.pause_actions())))
            self.configure(cursor="hand2" if over else "")
            return
        if self.outcome_visible:
            over = self._over_restart(event.x,event.y) or (
                self.on_menu and 640 <= x <= 780 and 544 <= y <= 590) or (
                self.on_next and self.engine.state.status==GameStatus.VICTORY and 350<=x<=780 and 604<=y<=648)
            self.configure(cursor="hand2" if over else "")
            return
        room = self.room_at(event.x, event.y)
        available = dict(self.engine.available_passages())
        self.configure(cursor="hand2" if (room in available and not self.motion)
                       or (790 <= x <= 1094 and 10 <= y <= 40) else "")

    def _key(self, event):
        key = event.keysym.lower()
        if self.assistance_open:
            if self.explorer:
                if key == "escape":
                    self.close_explorer()
                elif key in ("left", "right"):
                    self.change_explorer_page(-1 if key == "left" else 1)
                elif key in ("1", "2", "3", "4"):
                    self.select_explored_route(int(key)-1)
                return "break"
            actions={"escape":self.close_assistance,"1":lambda:self.select_advice(0),
                     "2":lambda:self.select_advice(1),"3":self.start_auto,
                     "4":self.clear_advice,"5":self.close_assistance,"6":self.open_explorer}
            if actions.get(key):
                actions[key]()
            return "break"
        if key=="f1":
            if self.auto_running:
                self.stop_auto()
            elif not self.paused:
                self.open_assistance()
            return "break"
        if key in ("escape", "p"):
            self.resume() if self.paused else self.pause()
            return "break"
        if self.paused:
            actions = {"return": self.resume, "kp_enter": self.resume,
                       "r": self.restart, "m": self.on_menu,
                       "h": self.on_instructions, "g": self.on_guide}
            if actions.get(key):
                actions[key]()
            return "break"
        if self.outcome_visible and key == "m" and self.on_menu:
            self.on_menu()
            return "break"
        if self.outcome_visible and key=="n" and self.on_next and self.engine.state.status==GameStatus.VICTORY:
            self.on_next()
            return "break"
        if key == "r" or (self.outcome_visible and key in ("return", "kp_enter")):
            self.restart()
        elif self.outcome_visible:
            return "break"
        elif key in ("j", "k", "l", "m") and 10 + ord(key) - ord("j") in self.rooms:
            self.request_move(10 + ord(key) - ord("j"))
        elif key.isdigit() and len(key) == 1:
            self.request_move(int(key))
        elif key in ("up", "down", "left", "right", "w", "a", "s", "d"):
            dx, dy = {"up": (0,-1), "w": (0,-1), "down": (0,1), "s": (0,1),
                      "left": (-1,0), "a": (-1,0), "right": (1,0), "d": (1,0)}[key]
            x, y, _ = self.rooms[self.engine.state.current_room]
            choices = []
            for room, _ in self.engine.available_passages():
                rx, ry, _ = self.rooms[room]
                score = ((rx-x)*dx + (ry-y)*dy) / hypot(rx-x, ry-y)
                if score > 0.1:
                    choices.append((-score, room))
            if choices:
                self.request_move(min(choices)[1])
            else:
                self.message = "No outgoing passage in that direction. Click a room or use its number."
                self.redraw()
        return "break"

    def request_move(self, room, *, automatic=False):
        if self.auto_running and not automatic:
            return
        if self.motion is not None or self.outcome_visible or self.paused:
            return  # Do not queue key repeats while the hero is travelling.
        source = self.engine.state.current_room
        result = self.engine.move(room)
        self.message = result.message
        if result.accepted:
            self.control_mode="DP AUTO-SOLVE" if automatic else "MANUAL"
            if not automatic:
                self.advice = None  # Advice never remains stale after a manual move.
            points = self.paths[(source, room)]
            distance = sum(hypot(b[0]-a[0], b[1]-a[1]) for a,b in zip(points,points[1:]))
            self.motion = (points, self._now(), max(0.45, distance/420))
        self.redraw()

    def restart(self):
        self.motion = None
        self.paused = False
        self._paused_at = None
        self._time_offset = 0.0
        self.assistance_open = False
        self.advice = None
        self.comparison = None
        self.explorer = ()
        self.explorer_page = 0
        self.auto_running = False
        self.auto_queue.clear()
        self.control_mode = "MANUAL"
        self._victory_notified=False
        self.sealed_rooms.clear()
        self._gate_state = None
        self.engine.restart()
        self.message = self.initial_message
        self.redraw()

    def _now(self):
        return (self._paused_at if self.paused else perf_counter()) - self._time_offset

    def pause(self):
        if self.paused or self.outcome_visible:
            return
        self._paused_at = perf_counter()
        self.paused = True
        self.redraw()

    def open_assistance(self):
        if self.paused or self.outcome_visible or self.auto_running:
            return
        if self.motion is not None:
            self.message="Wait for arrival before requesting algorithm advice."
            self.redraw()
            return
        self.comparison=compare_routes(self.engine)
        self.pause()
        self.assistance_open=True
        self.redraw()

    def close_assistance(self):
        self.assistance_open=False
        self.explorer=()
        self.resume()

    def open_explorer(self):
        if not self.assistance_open:
            return
        self.explorer = explore_routes(self.engine)
        self.explorer_page = 0
        self.redraw()

    def close_explorer(self):
        self.explorer = ()
        self.redraw()

    def change_explorer_page(self, step):
        page = self.explorer_page + step
        if 0 <= page * ROUTES_PER_PAGE < len(self.explorer):
            self.explorer_page = page
            self.redraw()

    def select_explored_route(self, slot):
        index = self.explorer_page * ROUTES_PER_PAGE + slot
        if index >= len(self.explorer):
            return
        self.advice = self.explorer[index]
        self.message = "DFS preview | " + self.advice.explanation
        self.close_assistance()

    def _draw_explorer(self):
        start = self.explorer_page * ROUTES_PER_PAGE
        wins = sum(advice.feasible for advice in self.explorer)
        self.text(560,177,"DFS ROUTE EXPLORER","#e6c886",27)
        self.text(560,211,f"FROM ROOM {self.engine.state.current_room:02}  |  "
                  f"{wins} WINS  /  {len(self.explorer)-wins} LOSSES","#a6b4cd",13)
        for slot, advice in enumerate(self.explorer[start:start+ROUTES_PER_PAGE]):
            y = 235 + slot*80
            color = "#8fd3b2" if advice.feasible else "#dfa0a5"
            result = "WIN" if advice.feasible else "LOSS"
            path = " > ".join(map(str,advice.route.path))
            self.rect(194,y,926,y+75,"#1d2940","#47546e")
            self.text(208,y+15,f"{slot+1}  {result}  |  {path}",color,13,"w")
            self.text(208,y+36,f"TRAVEL +{advice.route.cost}  |  LEFT {advice.remaining_budget}"
                      f"  |  GOLD {advice.total_treasure}/{self.engine.level.minimum_treasure}",
                      "#becae0",11,"w")
            self.text(208,y+57,advice.explanation,"#becae0",11,"w")
        pages = (len(self.explorer)+ROUTES_PER_PAGE-1)//ROUTES_PER_PAGE
        previous = self.explorer_page > 0
        following = self.explorer_page+1 < pages
        for x,width,label,enabled in ((194,160,"< PREVIOUS",previous),
                                      (470,180,"BACK TO AID",True),
                                      (766,160,"NEXT >",following)):
            self.rect(x,560,x+width,608,"#2a2c43" if enabled else "#161e30","#7b7299")
            self.text(x+width/2,584,label,"#ecdbac" if enabled else "#838da4",12)
        self.text(560,620,f"PAGE {self.explorer_page+1}/{pages}  |  SELECT A ROUTE TO HIGHLIGHT IT","#a6b4cd",11)

    def select_advice(self,index):
        if self.comparison is None:
            return
        self.advice=self.comparison[index]
        self.message=(self.advice.algorithm+": "+self.advice.explanation)
        self.close_assistance()

    def clear_advice(self):
        self.advice=None
        self.message="Route preview cleared. Manual exploration."
        self.close_assistance()

    def start_auto(self):
        self.comparison=compare_routes(self.engine)
        advice=self.comparison[1]
        if advice.route is None:
            self.message=advice.explanation
            # Keep the modal open to explain why Auto-Solve cannot start.
            self.redraw()
            return
        self.advice=advice
        self.auto_queue=list(advice.route.path[1:])
        self.auto_running=bool(self.auto_queue)
        self.control_mode="DP AUTO-SOLVE"
        self.close_assistance()
        self.message="DP AUTO-SOLVE: following the qualifying route. F1 / STOP ends playback."
        self.redraw()

    def stop_auto(self):
        self.auto_running=False
        self.auto_queue.clear()
        self.advice=None
        self.control_mode="MANUAL"
        self.message="Auto-Solve stopped. Manual control resumes after the current passage."
        self.redraw()

    def aid_actions(self):
        return (("1 DIJKSTRA",lambda:self.select_advice(0)),
                ("2 REWARD DP",lambda:self.select_advice(1)),
                ("3 AUTO-SOLVE",self.start_auto),("4 CLEAR",self.clear_advice),
                ("5 CLOSE",self.close_assistance))

    def _draw_assistance(self):
        self.delete("aid")
        if not self.assistance_open:
            return
        self.layer="aid"
        veil=self.rect(0,0,WIDTH,HEIGHT,"#030610")
        self.itemconfigure(veil,stipple="gray50")
        self.rect(170,137,950,665,"#111a2b","#b5a0d5",3)
        if self.explorer:
            self._draw_explorer()
            self.layer="world"
            return
        self.text(560,177,"THE NAVIGATOR'S AID","#e6c886",27)
        self.text(560,212,"Advice from your current room. Your progress is preserved.","#a6b4cd",13)
        for index,advice in enumerate(self.comparison or ()):
            y=253+index*140
            color="#8fd3b2" if advice.feasible else "#dfa0a5"
            self.text(202,y,advice.algorithm.upper(),"#d8c3ef",17,"w")
            if advice.route:
                self.text(202,y+29," > ".join(map(str,advice.route.path)),"#e4d7b7",15,"w")
                self.text(202,y+57,f"TRAVEL +{advice.route.cost} (TOTAL {advice.total_cost})  |  GOLD {advice.total_treasure}/{self.engine.level.minimum_treasure}"
                          f"  |  BUDGET LEFT {advice.remaining_budget}","#becae0",12,"w")
            self.text(202,y+88,advice.explanation,color,12,"w",width=714*self.scale)
        self.text(560,526,"PREVIEWS DO NOT OPEN SEALED GATES. AUTO-SOLVE USES ONLY THE DP ROUTE.","#929eb9",11)
        for i,(label,_) in enumerate(self.aid_actions()):
            x=194+i*148
            self.rect(x,557,x+140,602,"#2a2c43","#7b7299",2)
            self.text(x+70,580,label,"#ecdbac",12)
        self.rect(390,611,730,650,"#2a2c43","#7b7299",2)
        self.text(560,630,"6 DFS ROUTE EXPLORER","#ecdbac",12)
        self.layer="world"

    def resume(self):
        if not self.paused:
            return
        self._time_offset += perf_counter() - self._paused_at
        self._paused_at = None
        self.paused = False
        self.redraw()

    def pause_actions(self):
        actions = [("RESUME  /  ESC", self.resume), ("RESTART LEVEL  /  R", self.restart)]
        for label,callback in (("HOW TO PLAY  /  H",self.on_instructions),
                               ("ALGORITHM GUIDE  /  G",self.on_guide),
                               ("MAIN MENU  /  M",self.on_menu)):
            if callback:
                actions.append((label,callback))
        return actions

    def _draw_pause(self):
        self.delete("pause")
        if not self.paused or self.assistance_open:
            return
        self.layer = "pause"
        veil = self.rect(0,0,WIDTH,HEIGHT,"#030610")
        self.itemconfigure(veil,stipple="gray50")
        self.rect(300,165,820,640,"#111a2b","#9688c6",3)
        self.rect(308,173,812,632,"","#3b415b")
        self.text(560,222,"PAUSED","#d0b9f0",36)
        self.text(560,268,"TAKE A BREATH, TRAVELLER.","#e3cc94",13)
        self.text(560,298,"Progress and animation are frozen.","#a2aec7",13)
        for index,(label,_) in enumerate(self.pause_actions()):
            y = 340+index*51
            self.rect(390,y,730,y+41,"#25283f","#625778")
            self.text(560,y+21,label,"#ddd8ee",14)
        self.text(560,617,"MAIN MENU ENDS THIS RUN.","#8e98b3",10)
        self.layer = "world"

    def _destroy(self, event):
        if event.widget != self:
            return
        self._closed = True
        for callback in (self._tick_id, self._resize_id):
            if callback is not None:
                self.after_cancel(callback)

    def _tick(self):
        if self._closed:
            return
        self._tick_id = None
        if self.paused:
            self._tick_id = self.after(40, self._tick)
            return
        if self.motion is not None:
            _, start, duration = self.motion
            if self._now() - start >= duration:
                self.motion = None
                self.redraw()
        if self.auto_running and self.motion is None:
            if self.engine.state.status != GameStatus.PLAYING or not self.auto_queue:
                self.auto_running=False
                self.redraw()
            else:
                self.request_move(self.auto_queue.pop(0),automatic=True)
        self.draw_animation()
        self._tick_id = self.after(40, self._tick)

    def redraw(self):
        if self._resize_id is not None:
            self.after_cancel(self._resize_id)
        self._resize_id = None
        self.delete("all")
        self.layer = "world"
        self.rect(0, 0, WIDTH, HEIGHT, {"harbor":"#0b1919","copper":"#191210","frost":"#0b1724","keep":"#090d18","ember":"#160f18","astral":"#0c1028"}[self.theme])
        rng = random.Random(82)
        for _ in range(280):
            x, y = rng.randrange(15, 1105), rng.randrange(93, 675)
            self.rect(x, y, x+2, y+2, rng.choice(("#121827", "#171b30", "#101523")))
        self.text(26, 25, "DUNGEON NAVIGATOR", "#e8c77b", 23, "w")
        self.text(760, 25, self.scenario_label or f"{self.adventure.number}/{len(ADVENTURES)} {self.adventure.title.upper()}", "#a99abb", 11, "e")
        self.rect(790,10,936,40,"#22283a","#5d5875")
        self.text(863,25,"STOP / F1" if self.auto_running else "AID / F1","#ddc996",12)
        self.rect(950,10,1094,40,"#22283a","#5d5875")
        self.text(1022,25,"II  PAUSE","#d8c8ec",12)
        state = self.engine.state
        if state != self._gate_state:
            if state.status == GameStatus.DEFEAT:
                self.sealed_rooms.add(state.current_room)
            elif state.status == GameStatus.PLAYING:
                # A different approach may reach this room with enough gold and travel.
                self.sealed_rooms.discard(state.current_room)
            for room,_ in self.engine.available_passages(affordable_only=True):
                accepted, arrival = self.engine.preview_move(room)
                if accepted.accepted:
                    if arrival.status == GameStatus.DEFEAT:
                        self.sealed_rooms.add(room)
                    else:
                        self.sealed_rooms.discard(room)
            if self.adventure.number == 3:
                # Keep both North Sentinel passages visible even when travel runs out.
                self.sealed_rooms.discard(7)
            self._gate_state = state
        self.text(26, 59, f"ROOM {state.current_room:02}   |   GOLD {state.treasure:02}/{self.engine.level.minimum_treasure}",
                  "#e4d3a7", 14, "w")
        self.text(1090, 59, f"TRAVEL {state.remaining_budget:02}/{self.engine.level.budget}  |  COST {state.travel_cost:02}  |  EXPLORED {state.rooms_explored}/{len(self.rooms)}",
                  "#9dc8cf", 14, "e")
        self.line(((24, 80), (1096, 80)), "#303148", 2)
        paths = {edge:path for edge,path in self.paths.items() if self.passage_visible(*edge)}
        # Draw every wall first, then every floor: overlapping wall strokes
        # cannot cover another corridor's junction or create a false barrier.
        self._corridor_network(paths.values())
        if self.advice is not None and self.advice.route is not None:
            if self.advice.algorithm == "DFS":
                color = "#8fd3b2" if self.advice.feasible else "#dfa0a5"
            else:
                color = "#d8ad61" if self.advice.algorithm == "Dijkstra" else "#8caee8"
            self.layer="advice"
            for edge in zip(self.advice.route.path,self.advice.route.path[1:]):
                self.line(self.paths[edge],color,4,dash=(max(1,int(5*self.scale)),max(1,int(4*self.scale))))
            self.layer="world"
        for room in self.rooms:
            self._room(room)
        for source, destination, cost in self.engine.level.graph.edges:
            path=self.paths[(source,destination)]
            if (source,destination) not in paths:
                if source in self.sealed_rooms:
                    self._door(source,path[1],locked=True)
                continue
            color="#9ca7be"
            self._door(source,path[1])
            self._door(destination,path[-2])
            sx, sy = self.signposts[(source,destination)]
            self.rect(sx-21, sy-12, sx+21, sy+12, "#101521", color,2)
            self.text(sx+9, sy, str(cost),"#d8c2a0",14)
            # Give direction its own space on the plaque, even on short corridors.
            for (x1,y1),(x2,y2) in zip(path,path[1:]):
                if min(x1,x2)<=sx<=max(x1,x2) and min(y1,y2)<=sy<=max(y1,y2):
                    length=hypot(x2-x1,y2-y1)
                    dx,dy=(x2-x1)/length,(y2-y1)/length
                    cx=sx-9
                    self.line(((cx-7*dx,sy-7*dy),(cx+7*dx,sy+7*dy)),
                              "#f2e7ce",2,arrow="last",
                              arrowshape=(6*self.scale,8*self.scale,4*self.scale))
                    break
            # Repeat actual arrowheads along exposed corridor segments.
            for a,b in zip(path,path[1:]):
                length=hypot(b[0]-a[0],b[1]-a[1])
                dx,dy=(b[0]-a[0])/length,(b[1]-a[1])/length
                for step in range(32,int(length),48):
                    ax,ay=a[0]+dx*step,a[1]+dy*step
                    if (any(abs(ax-rx)<83 and abs(ay-ry)<63 for rx,ry,_ in self.rooms.values())
                            or hypot(ax-sx,ay-sy)<30):
                        continue
                    self.line(((ax-dx*7,ay-dy*7),(ax+dx*7,ay+dy*7)),color,2,
                              arrow="last",arrowshape=(7*self.scale,9*self.scale,4*self.scale))
        self._footer()
        if state.status == GameStatus.PLAYING:
            quest = (f"GATHER {self.engine.level.minimum_treasure-state.treasure} MORE GOLD"
                     if state.treasure < self.engine.level.minimum_treasure else "GOLD SECURED - REACH THE RIFT")
        else:
            quest = "LEVEL CLEARED" if state.status == GameStatus.VICTORY else "LEVEL FAILED"
        self.text(26,671,f"QUEST / {quest}","#89c6ac" if state.treasure >= self.engine.level.minimum_treasure
                  else "#c5ac79",11,"w")
        self.text(1094,671,f"{self.control_mode}  |  P / ESC PAUSE", "#8c93ae",11,"e")
        self.draw_animation()
        self._draw_outcome()
        self._draw_pause()
        self._draw_assistance()

    def passage_visible(self,source,destination):
        return source not in self.sealed_rooms

    @property
    def outcome_visible(self):
        return self.engine.state.status != GameStatus.PLAYING and self.motion is None and not self.paused

    def _over_restart(self, x, y):
        x, y = self.to_world(x, y)
        return 350 <= x <= 620 and 544 <= y <= 590

    def _draw_outcome(self):
        """An in-game modal popup; it scales and blocks input to the map."""
        self.delete("outcome")
        if not self.outcome_visible:
            return
        self.layer = "outcome"
        state = self.engine.state
        won = state.status == GameStatus.VICTORY
        if won and not self._victory_notified:
            self._victory_notified=True
            if self.on_victory:
                self.campaign_complete=bool(self.on_victory())
        next_available=won and self.on_next is not None
        bottom=682 if next_available else 628
        accent = "#8bd6ab" if won else "#ed969a"
        veil = self.rect(0, 0, WIDTH, HEIGHT, "#030610")
        self.itemconfigure(veil, stipple="gray50")
        self.rect(290,168,850,bottom+10,"#030711")
        self.rect(280,158,840,bottom,"#111a2b",accent,3)
        self.rect(288,166,832,bottom-8,"","#3a425a")
        for x,y in ((280,158),(830,158),(280,bottom-10),(830,bottom-10)):
            self.rect(x,y,x+10,y+10,accent)
        self.text(560,197,self.scenario_label or ("DP AUTO-SOLVE" if self.control_mode=="DP AUTO-SOLVE"
                  else "THE SUNKEN KEEP"), "#9b9ab8",12)
        self.text(560,242,"CAMPAIGN COMPLETE" if won and self.campaign_complete else "VICTORY" if won else "LEVEL FAILED",accent,30 if self.campaign_complete else 36)
        self.text(560,278,"ALL SIX RIFTS RESTORED" if won and self.campaign_complete else "LEVEL CLEARED" if won else "YOUR ADVENTURE HAS ENDED", "#e3cc94",12)
        self.text(560,319,state.reason,"#d1d6e7",14,
                  width=480*self.scale,justify="center")
        self.line(((310,352),(810,352)),"#3b4259")
        rows = (("TREASURE COLLECTED",f"{state.treasure} / {self.engine.level.minimum_treasure}"),
                ("TOTAL TRAVEL COST",f"{state.travel_cost} / {self.engine.level.budget}"),
                ("BUDGET REMAINING",str(state.remaining_budget)),
                ("ROOMS EXPLORED",f"{state.rooms_explored} / {self.engine.level.graph.room_count}"))
        for index,(label,value) in enumerate(rows):
            y = 376 + index*28
            self.text(314,y,label,"#8e9ab5",12,"w")
            self.text(806,y,value,"#ebd49e",14,"e")
        self.text(560,484,"ROUTE TAKEN","#8693ad",10)
        self.text(560,510," > ".join(map(str,state.route)),"#d4dced",14)
        self.rect(350,544,620,590,"#263b40" if won else "#42303f",accent,2)
        self.text(485,567,"RESTART LEVEL", "#f4e5bc",17)
        if self.on_menu:
            self.rect(640,544,780,590,"#24283d","#7b789b",2)
            self.text(710,567,"MAIN MENU", "#d8d0e8",12)
        if next_available:
            self.rect(350,604,780,648,"#30414b",accent,2)
            self.text(565,626,"NEXT LEVEL  /  N","#f4e5bc",17)
        self.text(560,668 if next_available else 610,"ENTER / R RESTART  |  M MAIN MENU", "#8994af",10)
        self.layer = "world"

    def _corridor_network(self, paths):
        paths=tuple(paths)
        for color,width in (("#040810",42),(self.wall_color,34),(self.floor_color,26)):
            for path in paths:
                self.line(path,color,width,capstyle="projecting",joinstyle="miter")
        for points in paths:
            for a,b in zip(points,points[1:]):
                length=int(hypot(b[0]-a[0],b[1]-a[1]))
                for step in range(12,length,19):
                    x,y=point_on_path((a,b),step/length)
                    if a[0]==b[0]:
                        self.line(((x-10,y),(x+10,y)),"#354153")
                    else:
                        self.line(((x,y-10),(x,y+10)),"#354153")

    def _room(self, room):
        x, y, name = self.rooms[room]
        state = self.engine.state
        visited = room in state.visited_rooms
        current = room == state.current_room
        border = "#73c7ba" if current else "#555069" if visited else "#333348"
        self.rect(x-79,y-60,x+80,y+62,"#030810")
        self.rect(x-75,y-56,x+75,y+56,"#32384b",border,2)
        self.rect(x-67,y-43,x+67,y+48,"#222b3a" if visited else "#1b2231")
        rng = random.Random(room+200)
        for ty in range(-42, 46, 15):
            for tx in range(-66, 65, 19):
                palette={"harbor":("#294743","#31514a","#25403d"),
                         "copper":("#49372c","#563f31","#453329"),
                         "frost":("#354d60","#304657","#395369"),
                         "keep":("#283344","#2c3546","#252e3f"),
                         "ember":("#473339","#3a2c32","#423039"),
                         "astral":("#363654","#30354f","#3d3a5b")}[self.theme]
                if not visited:
                    palette=tuple("#"+"".join(f"{int(c[i:i+2],16)*4//5:02x}" for i in (1,3,5)) for c in palette)
                self.rect(x+tx,y+ty,x+tx+17,y+ty+13,rng.choice(palette))
                if rng.random() < .15:
                    self.line(((x+tx+3,y+ty+3),(x+tx+8,y+ty+5),(x+tx+6,y+ty+9)),"#131c2c")
        for ty in (-54, -47):
            for tx in range(-73, 73, 20):
                self.rect(x+tx,y+ty,x+min(tx+18,73),y+ty+5,"#44465a" if visited else "#33374a")
        # Put captions inside the chamber, clear of top/bottom door openings.
        self.text(x,y-36,f"{room:02}  {name}","#dfc889" if current else "#9ba1b8",9)
        if room == 0:
            self.rect(x-20,y-35,x+19,y+33,"#233d50","#37556a")
            for dy in (-29,26):
                self.line(((x-16,y+dy),(x+15,y+dy)),"#80a5a2",2)
            self.text(x,y+4,"+","#4d7181",22)
        elif room == 1:
            for dx in (-38,0,38):
                self.rect(x+dx-13,y-29,x+dx+12,y-12,"#433047","#6b5361")
                for i, color in enumerate(("#b37b69","#6f90a1","#a39259")):
                    self.rect(x+dx-10+i*7,y-26,x+dx-6+i*7,y-15,color)
        elif room == 2:
            self.rect(x-42,y-10,x+18,y+23,"#182e39","#294853")
            for dx,dy in ((-43,20),(-24,-17),(17,23)):
                self.rect(x+dx,y+dy,x+dx+3,y+dy+8,"#638882")
                self.rect(x+dx-4,y+dy-3,x+dx+8,y+dy+2,"#6ca7a0")
                self.rect(x+dx-1,y+dy-5,x+dx+5,y+dy-2,"#8fc7a8")
        elif room == 3:
            for dx in (-28,10):
                self.rect(x+dx-10,y-25,x+dx+13,y+20,"#151c2a","#4e5161",2)
                self.rect(x+dx-6,y-20,x+dx+9,y+15,"#383d4e")
                self.text(x+dx+1,y-3,"+","#707084",16)
        elif room == 4:
            self.rect(x-26,y-25,x+25,y+25,"#51402c","#9b7842")
            self.rect(x-21,y-20,x+20,y+20,"#293340","#6c6655")
            for dx,dy in ((-37,17),(28,21),(-25,-9)):
                self.rect(x+dx,y+dy,x+dx+5,y+dy+3,"#d9ad53")
        elif room == 5:
            for dx,dy in ((-37,11),(-10,-19),(24,19)):
                self.rect(x+dx-4,y+dy-12,x+dx+6,y+dy+9,"#554987")
                self.rect(x+dx-1,y+dy-20,x+dx+3,y+dy+5,"#968cdb")
                self.rect(x+dx-4,y+dy-7,x+dx-1,y+dy+3,"#726dba")
        elif room == 6:
            for size in (31,22):
                self.rect(x-size,y-size,x+size,y+size,"","#454268")
            self.rect(x-14,y-16,x+14,y+14,"#44435b","#79708d")
            self.text(x,y-1,"X","#a48aab",18)
        elif room != self.engine.level.destination:
            self.rect(x-21,y-21,x+21,y+21,"#282742","#706791")
            self.text(x,y,"*","#b9ace5",30)
        if self.engine.level.graph.rewards[room] > 0:
            self._chest(x+38,y+5,visited)
        label="YOU ARE HERE" if current else "EXPLORED" if visited else "UNEXPLORED"
        label_color="#89d6ba" if current else "#687c86" if visited else "#6f7890"
        if room in self.sealed_rooms:
            label="EXITS SEALED"
            label_color="#aaa2a0"
        self.text(x,y+35,label,label_color,9)
        if self.engine.level.graph.rewards[room]:
            self.text(x+40,y+25, "EMPTY" if visited else f"+{self.engine.level.graph.rewards[room]}",
                      "#6c7b85" if visited else "#d6b86a",10)

    def _door(self, room, toward, locked=False):
        """Carve a floor opening with stone posts, or draw a closed iron grate."""
        x,y,_ = self.rooms[room]
        dx,dy = toward[0]-x,toward[1]-y
        if abs(dx) > abs(dy):
            px = x + (71 if dx>0 else -71)
            self.rect(px-10,y-13,px+10,y+13,self.floor_color)
            for dy in (-16,13):
                self.rect(px-10,y+dy,px+10,y+dy+3,"#717184")
            if locked:
                self.rect(px-5,y-12,px+5,y+12,"#111827","#777481")
                for dy in (-8,-2,4,10):
                    self.line(((px-5,y+dy),(px+5,y+dy)),"#a4a0a6",2)
        else:
            py = y + (51 if dy>0 else -51)
            self.rect(x-13,py-10,x+13,py+10,self.floor_color)
            for dx in (-16,13):
                self.rect(x+dx,py-10,x+dx+3,py+10,"#717184")
            if locked:
                self.rect(x-12,py-5,x+12,py+5,"#111827","#777481")
                for dx in (-8,-2,4,10):
                    self.line(((x+dx,py-5),(x+dx,py+5)),"#a4a0a6",2)

    def _chest(self,x,y,opened):
        self.rect(x-12,y+3,x+13,y+12,"#0c1421")
        self.rect(x-10,y-5,x+10,y+8,"#755134","#bf9757",2)
        if opened:
            self.rect(x-10,y-14,x+10,y-7,"#594737","#9d8654")
            self.rect(x-7,y-5,x+7,y-1,"#131a24")
        else:
            self.rect(x-10,y-11,x+10,y-2,"#a47e40","#e5be69")
            self.rect(x-2,y-4,x+2,y+2,"#ffe3a0")

    def _footer(self):
        self.rect(24,686,1096,738,"#111827","#30384c")
        state = self.engine.state
        if state.status != GameStatus.PLAYING and not self.motion:
            label = "VICTORY" if state.status == GameStatus.VICTORY else "ADVENTURE ENDED"
            self.text(40,701,label,"#89d6a1" if state.status == GameStatus.VICTORY else "#e68c91",13,"w")
            self.text(40,723,state.reason,"#c7cbda",11,"w")
            self.text(1080,701,"R / RESTART","#e4c477",12,"e")
        else:
            self.text(40,704,self.message,"#c9cedf",12,"w")
            high_keys = " / J-M FOR 10-13" if len(self.rooms) > 10 else ""
            self.text(40,724,f"CLICK A CONNECTED ROOM / DIGITS 0-9{high_keys} / WASD OR ARROWS / R RESTART",
                      "#939fb8",11,"w")
        self.text(26,752,"ARROWS ARE ONE-WAY. PLAQUES SHOW COST. IRON GRATES MEAN SEALED EXITS.","#858ca6",10,"w")
        self.text(1094,752,self.adventure.difficulty,"#8b7fa4",10,"e")

    def draw_animation(self):
        self.delete("motion")
        self.layer = "motion"
        now = self._now()
        for room,(x,y,_) in self.rooms.items():
            for side in (-1,1):
                tx,ty = x+side*53,y-27
                flicker = int(now*7+room+side)%3
                self.rect(tx-13,ty-14,tx+13,ty+15,"","#50402f")
                self.rect(tx-8,ty-9,tx+8,ty+10,"","#6b4b32")
                self.rect(tx-3,ty+2,tx+3,ty+12,"#63504a")
                self.rect(tx-5,ty-4-flicker,tx+5,ty+3,"#d78643")
                self.rect(tx-2,ty-9+flicker,tx+3,ty+1,"#ffd87e")
        px,py,_ = self.rooms[self.engine.level.destination]
        self.rect(px-23,py-31,px+23,py+29,"#17172f","#40385f",3)
        self.rect(px-18,py-35,px+18,py+33,"#272341","#7163a6",3)
        portal_color={"harbor":"#76ddba","copper":"#ffc182","frost":"#abddff","keep":"#958acb","ember":"#eaa177","astral":"#78d7e3"}[self.theme]
        self.rect(px-13,py-28,px+13,py+26,"#39335d",portal_color,2)
        self.rect(px-7,py-21,px+7,py+19,"#191d36")
        for i in range(7):
            dx = int(sin(now*1.5+i*2)*12)
            dy = int((now*17+i*11)%48)-24
            self.rect(px+dx-1,py+dy-1,px+dx+2,py+dy+2,"#b2acfb")
        if self.motion:
            points,start,duration = self.motion
            x,y = point_on_path(points,(now-start)/duration)
            bob = int(sin(now*22)*2)
        else:
            x,y,_ = self.rooms[self.engine.state.current_room]
            bob = int(sin(now*3)>0)
        self._hero(x,y+bob)
        self.tag_raise("outcome")  # Torches and the hero stay behind the modal.
        self.tag_raise("pause")
        self.tag_raise("aid")
        self.layer = "world"

    def _hero(self,x,y):
        # Original 12 x 16 pixel sprite at 2x scale, built from rectangles.
        sprite = (
            "....hhhh....", "...hhhhhh...", "..hhllllhh..", "..hllffllh..",
            "..hffffffh..", "...fefeff...", "...ffffff...", "..cccccccc..",
            ".ccccggcccc.", ".cccggggcccs", ".accggggccss", "..ccbbbbccs.",
            "..ccggggcc..", "...gg..gg...", "...bb..bb...", "..bbb..bbb..")
        colors = {"h":"#182b39","l":"#589e9c","f":"#e9c994","e":"#20283a",
                  "c":"#356b76","g":"#75b5a3","b":"#263347","a":"#d5b77b","s":"#ccd7df"}
        self.rect(x-13,y+14,x+14,y+19,"#0e1522")
        for row, pixels in enumerate(sprite):
            for col, pixel in enumerate(pixels):
                if pixel != ".":
                    xx,yy=x-12+col*2,y-17+row*2
                    self.rect(xx,yy,xx+2,yy+2,colors[pixel])
