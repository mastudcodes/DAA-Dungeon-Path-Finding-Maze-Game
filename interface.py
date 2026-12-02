"""Title screen, instructions, algorithm guide, and application navigation."""

import tkinter as tk
from time import perf_counter
from math import sin

from game import GameEngine
from visualization import DungeonView
from levels import ADVENTURES, adventure_for_level


GUIDE_PAGES = (
    ("01 / THE DUNGEON AS A GRAPH", (
        ("ROOMS AND PASSAGES", "A room is a vertex. A directed passage is an edge: it permits travel only in its arrow's direction. Its weight is the travel cost."),
        ("ADJACENCY LIST", "Each room stores a list of (next room, cost) pairs. A separate reward value belongs to each room. Storage is O(V + E)."),
        ("THE QUEST", "The default quest: reach Room 7, collect at least 35 treasure, and spend at most 12 travel. Treasure is collected once per room; it is not a key or entry fee."),
        ("WHY A DAG?", "The level has no directed cycles. A path cannot revisit a room, so the DP can count each room's reward without a visited-set dimension."))),
    ("02 / DIJKSTRA'S SHORTEST PATH", (
        ("QUESTION", "What route reaches the exit with the smallest sum of passage costs? Treasure does not affect Dijkstra's selection."),
        ("HOW IT WORKS", "Set the start distance to zero and all others to infinity. Repeatedly pop the smallest distance from a heap; relax outgoing edges and record improved predecessors. Skip stale heap entries."),
        ("RECONSTRUCTION", "Follow predecessors backward from the exit, then reverse that sequence. An unreachable exit returns no route. Costs must be nonnegative."),
        ("COST AND LIMIT", "Our lazy-heap implementation uses O(V + (E+1) log(E+2)) time and O(V+E) auxiliary space. The cheapest route can collect too little treasure."))),
    ("03 / KAHN'S TOPOLOGICAL SORT", (
        ("QUESTION", "In what order can we process rooms so every incoming dependency is handled first?"),
        ("HOW IT WORKS", "Count indegrees. Queue all zero-indegree rooms. Remove one, append it to the order, and decrement its outgoing neighbors' indegrees. Queue a neighbor when its indegree becomes zero."),
        ("CYCLE DETECTION", "If fewer than V rooms are removed, a cycle exists. The reward DP rejects that graph instead of using an invalid ordering."),
        ("COST AND PURPOSE", "Time O(V+E); auxiliary space O(V). This ordering ensures all incoming reward states are finalized before a room's DP states are expanded."))),
    ("04 / REWARD-CONSTRAINED DP", (
        ("STATE AND INITIALIZATION", "DP[v][c] is the maximum treasure at room v with exact travel cost c. None means unreachable. Initialize DP[start][0] = reward[start]."),
        ("TRANSITION", "Process rooms in topological order. For u -> v with cost w, if c+w <= B: DP[v][c+w] = max(DP[v][c+w], DP[u][c] + reward[v]). Record the parent (u,c) on improvement."),
        ("CHOOSE AND RECONSTRUCT", "Scan exit costs from 0 upward. Choose the first state with treasure >= target, then follow its parent states backward. Equal rewards keep the first deterministic predecessor."),
        ("COMPLEXITY", "Time O((V+E)(B+1)); space O(V(B+1)). Reconstruction is O(V). This is pseudo-polynomial in the numeric budget B, and requires a DAG."))),
    ("05 / WHAT THE RESULTS TEACH US", (
        ("DIJKSTRA", "0 > 1 > 3 > 6 > 7: travel 8, treasure 15. Cheapest, but it fails the minimum treasure requirement."),
        ("REWARD DP", "0 > 2 > 4 > 6 > 7: travel 10, treasure 40, budget left 2. This is the cheapest route that satisfies the objective."),
        ("WHY NOT JUST MAXIMIZE TREASURE?", "0 > 2 > 5 > 6 > 7 collects 45 treasure but costs 12. It is feasible, yet more expensive. Our objective minimizes qualifying cost."),
        ("TRY THE NAVIGATOR'S AID", "During play, open AID / F1 to compare both routes. Choose a preview explicitly, or start DP Auto-Solve. Close/Clear returns to manual play; viewing advice never applies a route."))),
)


class MenuScreen(tk.Canvas):
    """Keyboard-accessible pixel-style menu or book page with one animation timer."""
    def __init__(self, master, app, page="menu", guide_index=0):
        super().__init__(master,bg="#090d18",highlightthickness=0,takefocus=True)
        self.app, self.page, self.guide_index = app, page, guide_index
        self.scale, self.ox, self.oy = 1.0, 0.0, 0.0
        self.selected = 0
        self.buttons = []
        self._timer = None
        self._closed = False
        self.bind("<Configure>",self._resize)
        self.bind("<Button-1>",self._click)
        self.bind("<Motion>",self._hover)
        self.bind("<KeyPress>",self._key)
        self.bind("<Destroy>",self._destroy)
        self.paint()
        self._timer = self.after(120,self._animate)

    def rect(self,x1,y1,x2,y2,color,outline="",width=1,tag="page"):
        return self.create_rectangle(self.ox+x1*self.scale,self.oy+y1*self.scale,
            self.ox+x2*self.scale,self.oy+y2*self.scale,fill=color,outline=outline,
            width=max(1,width*self.scale),tags=tag)

    def text(self,x,y,value,color="#c5cfe0",size=15,anchor="center",width=None):
        options = {} if width is None else {"width":width*self.scale}
        return self.create_text(self.ox+x*self.scale,self.oy+y*self.scale,text=value,
            fill=color,font=("Consolas",-max(9,round(size*self.scale)),"bold"),
            anchor=anchor,tags="page",**options)

    def _resize(self,event):
        self.scale = min(event.width/1120,event.height/760)
        self.ox,self.oy=(event.width-1120*self.scale)/2,(event.height-760*self.scale)/2
        self.paint()

    def _destroy(self,event):
        if event.widget == self:
            self._closed=True
            if self._timer is not None:
                self.after_cancel(self._timer)

    def button(self,x1,y1,x2,y2,label,callback):
        index = len(self.buttons)
        self.buttons.append(((x1,y1,x2,y2),callback))
        focused = index == self.selected
        self.rect(x1+4,y1+4,x2+4,y2+4,"#040812")
        self.rect(x1,y1,x2,y2,"#303346" if focused else "#1b2334",
                  "#e2c27c" if focused else "#5c5677",2)
        self.text((x1+x2)/2,(y1+y2)/2,label,"#f0d79f" if focused else "#b4bdd2",15)

    def paint(self):
        self.delete("all")
        self.buttons=[]
        self.rect(0,0,1120,760,"#090d18")
        for side in (80,930):
            self.rect(side,100,side+110,675,"#131b2b","#303449",3)
            for y in range(105,670,28):
                for x in range(side+5,side+105,35):
                    self.rect(x,y,min(x+31,side+106),y+23,"#20283a","#282e43")
        margin = 30 if self.page == "levels" else 224
        self.rect(margin,72,1120-margin,710,"#101726","#34334e",2)
        if self.page == "menu":
            self._title()
        elif self.page == "instructions":
            self._instructions()
        elif self.page == "levels":
            self._levels()
        else:
            self._guide()
        self.text(560,737,"DUNGEON NAVIGATOR  /  SIX RIFTS CAMPAIGN","#6d7794",11)
        self._draw_flames()

    def _title(self):
        self.text(560,116,"THE SIX RIFTS CAMPAIGN","#8d85af",12)
        self.text(564,187,"DUNGEON","#352f4f",57)
        self.text(560,183,"DUNGEON","#edcc80",57)
        self.text(563,239,"NAVIGATOR","#352f4f",47)
        self.text(560,235,"NAVIGATOR","#b9b3e0",47)
        self.text(560,294,"CLAIM THE GOLD. FIND THE RIFT.","#9abcb8",14)
        for i,(label,callback) in enumerate((("START ADVENTURE",self.app.start_adventure),
                ("HOW TO PLAY",self.app.show_instructions),
                ("ALGORITHM GUIDE",self.app.show_guide),
                ("LEVEL SELECT",self.app.show_levels),("EXIT GAME",self.app.root.destroy))):
            y=350+i*65
            self.button(365,y,755,y+48,label,callback)
        level=self.app.engine.level
        self.text(560,323,f"{level.graph.room_count} ROOMS   /   {level.minimum_treasure} GOLD   /   {level.budget} TRAVEL","#9a91b4",12)
        adventure=ADVENTURES[self.app.current_index]
        self.text(560,674,self.app.label or f"LEVEL {adventure.number} / {adventure.title.upper()}","#c3a66b",11)
        self.text(560,690,"UP / DOWN TO SELECT   |   ENTER TO OPEN","#707d98",10)

    def _levels(self):
        self.text(560,121,"THE SIX RIFTS","#e5cb90",30)
        self.text(560,160,"Clear each rift to unlock the next. Progress lasts for this session.","#aab7d0",12)
        for index,adventure in enumerate(ADVENTURES):
            x=45+535*(index%2)
            y=205+135*(index//2)
            unlocked=self.app.campaign_mode and index<=self.app.unlocked
            state="CLEARED" if index in self.app.completed else "UNLOCKED" if unlocked else "LOCKED"
            self.button(x,y,x+495,y+44,f"{adventure.number}  {adventure.title.upper()}  /  {state}",
                        lambda i=index:self.app.select_level(i))
            self.text(x+8,y+62,f"{adventure.difficulty} / {len(adventure.rooms)} ROOMS / {adventure.level.minimum_treasure} GOLD / {adventure.level.budget} TRAVEL",
                      "#b9c3d7",11,"w")
            self.text(x+8,y+89,adventure.description,"#969fb7",11,"w",width=475)
        self.button(440,650,680,694,"BACK",self.app.show_menu)
        if not self.app.campaign_mode:
            self.text(560,623,"DIAGNOSTIC MODE - CAMPAIGN PROGRESSION DISABLED","#d3b98d",11)

    def _blocks(self,blocks,y=190):
        for heading,body in blocks:
            self.text(268,y,heading,"#e1bf78",15,"nw")
            item=self.text(268,y+27,body,"#bac6dc",14,"nw",width=584)
            bottom=self.bbox(item)[3]
            y=(bottom-self.oy)/self.scale+27

    def _instructions(self):
        self.text(560,121,"HOW TO PLAY","#e5cb90",30)
        self._blocks((
            ("YOUR QUEST",f"Enter the rift in Room {self.app.engine.level.destination} with at least {self.app.engine.level.minimum_treasure} treasure, spending no more than {self.app.engine.level.budget} travel. Passage plaques show costs; arrows show direction."),
            ("MOVE AND COLLECT","Click a connected room or press 0-9 for rooms 0-9 or J-M for rooms 10-13. Arrows/WASD select by direction. Separate doors lead to separate branches; iron grates mark sealed exits. Chests award treasure once."),
            ("PAUSE AND ASSISTANCE","P/Escape pauses; R restarts. AID/F1 compares routes without moving you. Choose a preview or DP Auto-Solve explicitly. STOP/F1 ends playback after its current passage. Help is available from Pause."),
            ("CLEAR THE CAMPAIGN","Meet the treasure target and reach the exit within budget. Victory unlocks Next Level (N). Level Select replays unlocked maps. Failure offers Restart. Each level starts with fresh treasure and travel.")),y=185)
        self.button(440,650,680,694,"BACK",self.app.return_from_info)

    def _guide(self):
        self.text(560,111,"THE CARTOGRAPHER'S NOTES","#a89bcf",14)
        title,blocks=GUIDE_PAGES[self.guide_index]
        self.text(560,149,title,"#e5cb90",22)
        self._blocks(blocks,y=194)
        previous = (self.guide_index-1)%len(GUIDE_PAGES)
        following = (self.guide_index+1)%len(GUIDE_PAGES)
        self.button(260,650,425,694,"< PREVIOUS",lambda:self.app.show_guide(previous))
        self.button(450,650,670,694,"BACK",self.app.return_from_info)
        self.button(695,650,860,694,"NEXT >",lambda:self.app.show_guide(following))
        self.text(560,717,f"{self.guide_index+1} / {len(GUIDE_PAGES)}   |   LEFT / RIGHT TURN PAGES   |   ESC BACK","#7d87a3",10)

    def _hit(self,x,y):
        x,y=(x-self.ox)/self.scale,(y-self.oy)/self.scale
        return next((i for i,(box,_) in enumerate(self.buttons)
                     if box[0]<=x<=box[2] and box[1]<=y<=box[3]),None)

    def _click(self,event):
        self.focus_set()
        index=self._hit(event.x,event.y)
        if index is not None:
            self.buttons[index][1]()

    def _hover(self,event):
        index=self._hit(event.x,event.y)
        self.configure(cursor="hand2" if index is not None else "")
        if index is not None and self.selected != index:
            self.selected=index
            self.paint()

    def _key(self,event):
        key=event.keysym.lower()
        if key=="escape" and self.page!="menu":
            self.app.return_from_info()
        elif self.page=="guide" and key in ("left","right"):
            self.app.show_guide((self.guide_index+(-1 if key=="left" else 1))%len(GUIDE_PAGES))
        elif key in ("up","down","tab","iso_left_tab"):
            step=-1 if key in ("up","iso_left_tab") else 1
            self.selected=(self.selected+step)%len(self.buttons)
            self.paint()
        elif key in ("return","kp_enter","space"):
            self.buttons[self.selected][1]()
        return "break"

    def _draw_flames(self):
        self.delete("embers")
        frame=int(perf_counter()*7)%3
        for x in ((22,1098) if self.page=="levels" else (135,985)):
            for y in (244,500):
                self.rect(x-12,y-15,x+12,y+23,"#483632","#6b4b3a",tag="embers")
                self.rect(x-4,y,x+4,y+21,"#7c5b42",tag="embers")
                self.rect(x-8,y-6-frame,x+8,y+5,"#b96a41",tag="embers")
                self.rect(x-4,y-17+frame,x+4,y+1,"#f6ce7a",tag="embers")
                self.rect(x-2,y-9,x+3,y+1,"#fff0ae",tag="embers")
        if self.page=="menu":
            for i in range(9):
                x=320+i*59+sin(perf_counter()+i)*6
                y=90+(perf_counter()*12+i*33)%220
                self.rect(x,y,x+2,y+2,"#655471",tag="embers")

    def _animate(self):
        if not self._closed:
            self._draw_flames()
            self._timer=self.after(120,self._animate)


class DungeonApplication:
    """Keep a paused run while reading help; discard it on Main Menu."""
    def __init__(self,root,engine,label,instructions,*,start_menu=True):
        self.root=root
        self.engine=engine if engine is not None else GameEngine()
        self.current_index=adventure_for_level(self.engine.level).number-1
        self.unlocked=self.current_index
        self.completed=set()
        self.completed_runs={}
        self.campaign_mode=not bool(label)
        self.label,self.instructions=label,instructions
        self.view=None
        self.screen=None
        self.screen_name=""
        self.info_return="menu"
        self.show_menu() if start_menu else self.start_adventure(reset=False)

    def _clear_screen(self):
        if self.screen is not None:
            self.screen.destroy()
            self.screen=None

    def show_menu(self):
        self._clear_screen()
        if self.view is not None:
            self.view.destroy()
            self.view=None
        self.screen_name="menu"
        self.screen=MenuScreen(self.root,self)
        self.screen.pack(expand=True,fill="both")
        self.screen.focus_set()

    def start_adventure(self,reset=True):
        self._clear_screen()
        if self.view is not None:
            self.view.destroy()
        if reset:
            self.engine.restart()
        self.screen_name="game"
        self.view=DungeonView(self.root,self.engine,self.label,self.instructions,
            on_menu=self.show_menu,
            on_instructions=lambda:self.show_instructions(origin="pause"),
            on_guide=lambda:self.show_guide(origin="pause"),
            on_victory=self.record_victory if self.campaign_mode else None,
            on_next=self.advance_level if self.campaign_mode and self.current_index<len(ADVENTURES)-1 else None)
        self.view.pack(expand=True,fill="both")
        self.view.focus_set()

    def record_victory(self):
        if self.engine.state.status.value!="victory":
            return False
        self.completed.add(self.current_index)
        self.completed_runs[self.current_index]=self.engine.state
        self.unlocked=max(self.unlocked,min(self.current_index+1,len(ADVENTURES)-1))
        return self.current_index==len(ADVENTURES)-1 and len(self.completed)==len(ADVENTURES)

    def advance_level(self):
        if (not self.campaign_mode or self.view is None or self.view.motion is not None
                or self.engine.state.status.value!="victory" or self.current_index>=len(ADVENTURES)-1):
            return False
        self.record_victory()
        return self.select_level(self.current_index+1)

    def select_level(self,index):
        if (not self.campaign_mode or type(index) is not int or not 0<=index<len(ADVENTURES)
                or index>self.unlocked):
            return False
        self.current_index=index
        self.engine=GameEngine(ADVENTURES[index].level)
        self.label,self.instructions="",""
        self.start_adventure()
        return True

    def show_levels(self):
        self.info_return="menu"
        self._clear_screen()
        self.screen_name="levels"
        self.screen=MenuScreen(self.root,self,"levels")
        self.screen.pack(expand=True,fill="both")
        self.screen.focus_set()

    def _show_info(self,page,index=0,origin=None):
        if origin is not None:
            self.info_return=origin
        if self.view is not None:
            self.view.pause()
            self.view.pack_forget()
        self._clear_screen()
        self.screen_name=page
        self.screen=MenuScreen(self.root,self,page,index)
        self.screen.pack(expand=True,fill="both")
        self.screen.focus_set()

    def show_instructions(self,origin="menu"):
        self._show_info("instructions",origin=origin)

    def show_guide(self,index=0,origin=None):
        if not 0 <= index < len(GUIDE_PAGES):
            raise ValueError("Invalid algorithm guide page.")
        if origin is None and self.screen_name=="menu":
            origin="menu"
        self._show_info("guide",index,origin)

    def return_from_info(self):
        if self.info_return=="pause" and self.view is not None:
            self._clear_screen()
            self.screen_name="game"
            self.view.pack(expand=True,fill="both")
            self.view.focus_set()
        else:
            self.show_menu()


def create_game_window(engine=None, label: str = "", instructions: str = "", *, start_menu=False) -> tk.Tk:
    """Create the app; direct-world mode is retained for rendering integration tests."""
    root = tk.Tk()
    root.title(f"Dungeon Navigator | {label or 'The Sunken Keep'}")
    width = min(1180, root.winfo_screenwidth() - 80)
    height = min(810, root.winfo_screenheight() - 110)
    root.geometry(f"{width}x{height}")
    root.minsize(840, 580)
    root.configure(bg="#090d18")
    root.app = DungeonApplication(root,engine,label,instructions,start_menu=start_menu)
    return root


def launch_game_window(engine=None, label: str = "", instructions: str = "") -> None:
    root = create_game_window(engine, label, instructions,start_menu=True)
    root.mainloop()


def create_setup_window() -> tk.Tk:
    """Create a temporary launch screen; this is not the finished game UI."""
    root = tk.Tk()
    root.title("Dungeon Navigator | Stage 1 Setup")
    root.geometry("760x460")
    root.minsize(640, 400)
    root.configure(bg="#101322")

    content = tk.Frame(root, bg="#101322", padx=36, pady=36)
    content.pack(expand=True, fill="both")
    tk.Label(
        content, text="DUNGEON NAVIGATOR", font=("Consolas", 28, "bold"),
        bg="#101322", fg="#e5bb62",
    ).pack(pady=(24, 20))
    tk.Label(
        content, text="STAGE 1  /  ENVIRONMENT READY",
        font=("Consolas", 15, "bold"), bg="#101322", fg="#85d6a1",
    ).pack(pady=(0, 20))
    tk.Label(
        content,
        text=("Python and Tkinter are working.\n\n"
              "This temporary screen verifies application startup.\n"
              "Algorithms and gameplay will be built in later stages."),
        font=("Consolas", 12), justify="center", wraplength=620,
        bg="#101322", fg="#d4d9ed",
    ).pack(pady=(0, 24))
    tk.Button(
        content, text="Close setup check", command=root.destroy,
        font=("Consolas", 12, "bold"), bg="#373252", fg="#ffffff",
        activebackground="#514676", activeforeground="#ffffff",
        relief="flat", padx=24, pady=10, cursor="hand2",
    ).pack()
    root.bind("<Escape>", lambda _event: root.destroy())
    return root


def launch_setup_window() -> None:
    """Keep the desktop window responsive until the user closes it."""
    root = create_setup_window()
    root.mainloop()
