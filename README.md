# Dungeon Navigator

**Graph-Based Pathfinding and Dynamic Programming for Reward-Constrained Dungeon Navigation**

A playable Python/Tkinter pixel-art dungeon adventure for a Computer Engineering DAA project. Explore six dungeons, collect treasure, pay for one-way travel, and reach each exit within its budget. Compare the cheapest path with the cheapest path that also meets the treasure requirement.

![Dungeon Navigator gameplay](submission/screenshots/02-dungeon.jpg)

**Team:** TY-CS-H-Group 7  
**Department:** Computer Engineering  
**Guide:** Smita Mande

## Run the game

Tested on Windows with Python **3.12.10** and Tk **8.6.15**. Install Python with Tcl/Tk support and the Python launcher enabled. The game uses only the standard library: no pip packages, internet connection, downloaded sprites, or graph libraries are required.

```powershell
git clone https://github.com/mastudcodes/DAA-Dungeon-Path-Finding-Maze-Game.git
cd DAA-Dungeon-Path-Finding-Maze-Game
py -3 --version
py -3 -m tkinter
py -3 main.py
```

Close the Tkinter test window before launching the game. If `py` is unavailable but Python is on PATH, use `python` in its place. To open the project in VS Code, run `code .` from the project directory.

## How to play

Choose **Start Adventure**. The HUD shows your room, collected and required treasure, travel resources, explored rooms, and quest status. Pick an available outgoing doorway or room. Each accepted move costs the passage weight and collects that room's treasure once.

- Click a destination room, or press its digit (`0`–`9`). Keys **J, K, L, M** select rooms **10, 11, 12, 13** respectively. Arrows/WASD select a room in that direction.
- Press **P/Escape** to pause, **R** to restart the current level, and **F1** to open Aid or stop Auto-Solve.
- In Aid, **1** previews Dijkstra, **2** previews DP, **3** starts DP Auto-Solve, **4** clears the preview, **5** closes Aid, and **6** opens DFS Route Explorer. Browse with **←/→** and pick a route with **1–4** to highlight it on the map.
- After winning Levels 1 through 5, select **Next Level** or press **N**. The final level completes the campaign when all six have been cleared.
- Use **Level Select** from the title screen to replay unlocked levels. Unlocks last for the current application session.

Manual play starts without an optimal-route overlay. Corridors and doorway arrows communicate directed connections. Iron grates mark branches that cannot continue under the game rules; their unavailable outgoing passages are hidden. Assistance does not move the hero until Auto-Solve is explicitly selected. The HUD labels algorithm-controlled playback, and Stop cancels future steps while allowing an already accepted movement animation to finish.

You win by reaching the exit with enough treasure and within budget. You lose if you enter the exit without enough treasure, have no affordable outgoing passage, or the remaining objective is impossible. Visiting an empty room alone is not a failure. A failed early branch can therefore end before the exit.

## Six-level campaign

Each dungeon has a different layout and palette. Rewards and budgets reset between levels.

| Level | Dungeon | Rooms | Budget | Required treasure | Optimal feasible cost | Treasure on that route |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Sunken Keep | 8 | 12 | 35 | 10 | 40 |
| 2 | Ember Catacombs | 9 | 12 | 42 | 11 | 42 |
| 3 | Astral Citadel | 10 | 14 | 55 | 14 | 64 |
| 4 | Saltglass Harbor | 11 | 10 | 24 | 9 | 46 |
| 5 | Copper Foundry | 11 | 13 | 32 | 12 | 51 |
| 6 | Winter Observatory | 14 | 16 | 40 | 10 | 44 |

Each new dungeon has normal-play routes for victories with spare or exactly zero travel, exits reached short of gold, dead ends, unaffordable passages with zero or positive travel left, and branches where the objective becomes impossible.

The original specified eight-room graph remains Level 1. Practice a later dungeon directly with `python main.py --level 2` through `python main.py --level 6`. Starting in practice does not count skipped levels as completed.

![Ember Catacombs](submission/screenshots/07-ember-catacombs.jpg)

## Algorithms and results

**Depth-first search (DFS).** Route Explorer copies the current game state and uses a stack to follow each affordable branch until it wins or loses. Two paths through the same room can have different gold or travel totals, so DFS explores both. The picker shows the outcome, cost, and treasure for each route and highlights the selected path in green for a win or pink for a loss. Your live run stays in place. Enumerating routes can take exponential time in the number of rooms because a branching dungeon can have exponentially many paths.

All graph operations are implemented manually in [algorithms.py](algorithms.py). `heapq` provides the priority queue, and `deque` provides Kahn's FIFO queue. No NetworkX or third-party solver is used.

**Adjacency list.** A room is a vertex with a nonnegative integer reward. A passage is a directed edge with a nonnegative integer cost. Reverse travel exists only if a reverse edge is present. Graph construction validates endpoints, values and duplicate edges.

**Dijkstra.** Initialize distances and predecessors, repeatedly pop the smallest distance, relax outgoing edges, and reconstruct the exit path from predecessors. Unreachable destinations return no route. Rewards do not affect its choice.

**Kahn's topological sort.** Count indegrees, process zero-indegree vertices, and decrease their neighbors' indegrees. Processing fewer than all rooms detects a cycle. The DP rejects cyclic graphs before running.

**Reward-constrained DP.** `DP[v][c]` holds the maximum treasure obtainable at room `v` with **exact** travel cost `c`. Unreachable cells contain `None`. Initialize `DP[start][0] = reward[start]`. For edge `(u, v)` of cost `w`, with `c + w <= B`:

```text
DP[v][c+w] = max(DP[v][c+w], DP[u][c] + reward[v])
```

Process rooms in topological order and store predecessor `(room, cost)` states on strict improvements. Scan exit costs from zero upward and choose the first cell meeting the treasure target. This minimizes qualifying travel cost. A DAG prevents a route from revisiting rooms, so no visited-set dimension is needed. At the same room and cost, greater treasure dominates lower treasure. Equal-value ties keep the first predecessor under deterministic processing order.

| Method, Level 1 | Route | Cost | Treasure | Outcome |
| --- | --- | ---: | ---: | --- |
| Dijkstra | 0 → 1 → 3 → 6 → 7 | 8 | 15 | Treasure requirement fails |
| Reward DP | 0 → 2 → 4 → 6 → 7 | 10 | 40 | Wins, 2 travel left |
| Another feasible route | 0 → 2 → 5 → 6 → 7 | 12 | 45 | Feasible but more costly |

Dijkstra's complete theoretical path remains useful for comparison even if normal gameplay detects its infeasibility earlier. Aid runs from the current state using remaining budget and zeroed rewards for already collected rooms.

Let `V` be rooms, `E` passages, and `B` the numeric travel budget:

| Operation | Time | Auxiliary/result space |
| --- | --- | --- |
| Graph construction, including sorting | O(V+E log(E+1)) | O(V+E) |
| Dijkstra with lazy heap | O(V + (E+1) log(E+2)) | O(V+E) |
| Kahn topological sort | O(V+E) | O(V) |
| Reward DP | O((V+E)(B+1)) | O(V(B+1)) |
| Route reconstruction | O(V) | O(V) output |

Graph construction sorts edge and adjacency data for deterministic processing; it can take O(V+E log(E+1)) time. Dijkstra may retain O(E) stale heap entries. DP space includes both the reward table and one predecessor per cell. DP is pseudo-polynomial because memory and work depend on the numeric budget. It is designed for DAGs with integer costs, not arbitrary cyclic treasure collection.

## Test and demonstrate

Run the full suite on a Windows desktop with Tkinter available:

```powershell
python -m unittest discover -s tests -v
python algorithms.py
```

The original three-level release passed **101 tests**. Coverage includes the specified results, validation, unreachable destinations, cycles, zero-cost edges, independent exhaustive comparisons on 80 seeded small DAGs, engine rules, animation lifecycle, assistance, all three level layouts, progression, and Auto-Solve. See the [preserved test log](submission/Test_Results.txt) and [local measurements](submission/Validation.json).

GitHub Actions runs the core and campaign-data subset. GUI integration tests need a desktop and are included in the local full suite.

Two labelled diagnostic scenarios disable early whole-objective failure so the individual exit and travel failure rules can be demonstrated:

```powershell
python main.py --scenario treasure
# Start Adventure, then rooms 1, 3, 6, 7: fails at 15/35 treasure.
python main.py --scenario budget
# Start Adventure, then rooms 2, 4, 6: 40 treasure, no travel left.
python main.py --terminal
```

Both failure scenarios are available on **every level**. Use the commands and routes below after selecting Start Adventure:

| Level | Treasure failure command and route | Travel failure command and route |
| --- | --- | --- |
| 1 | `python main.py --level 1 --scenario treasure` — 1, 3, 6, 7 | `python main.py --level 1 --scenario budget` — 2, 4, 6 |
| 2 | `python main.py --level 2 --scenario treasure` — 1, 4, 7, 8 | `python main.py --level 2 --scenario budget` — 2, 6, 7 |
| 3 | `python main.py --level 3 --scenario treasure` — 1, 4, 7, 9 | `python main.py --level 3 --scenario budget` — 2, 5, 6, 8 |

Treasure scenarios reach the exit with 15/35, 18/42 and 18/55 treasure respectively. Travel scenarios reduce the starting budget to 8, 9 and 10 respectively, letting you collect enough treasure but exhaust travel before the final passage. Each displays a failure popup with Restart Level. Diagnostic runs do not unlock campaign levels. Normal campaign runs retain early failure detection, so a doomed choice may fail before either endpoint demonstration.

## Project structure

```text
main.py             CLI and GUI entry point
dungeon_data.py     Immutable graph, validation and default level
algorithms.py       Dijkstra, Kahn, exact-cost reward DP, reconstruction
game.py             Player snapshots, moves, outcomes and terminal play
levels.py           Six campaign graphs, layouts and themes
scenarios.py        Normal and diagnostic configurations
assistance.py       Read-only route comparison from current progress
visualization.py    Procedural pixel art, map, animation and playback
interface.py        Menus, instructions, level select and screen lifecycle
tests/              Algorithm, engine, GUI and campaign tests
assets/             Optional local art/sound folders; runtime art is procedural
submission/         Report, presentation, viva guide, screenshots and evidence
```

## College submission materials

- [Project report (PDF)](submission/Dungeon_Navigator_Project_Report.pdf)
- [Editable report (self-contained HTML)](submission/Dungeon_Navigator_Project_Report.html)
- [Presentation (PowerPoint, 14 slides)](submission/Dungeon_Navigator_Presentation_Final.pptx)
- [Viva preparation (PDF)](submission/Dungeon_Navigator_Viva_Guide.pdf)
- [Five-minute demo](submission/College_Demo.txt)
- [Submission checklist](submission/Submission_Checklist.txt)
- [Screenshots](submission/screenshots)

The report covers all twenty requested sections, including pseudocode, recurrence, correctness, complexity, tests, results, limitations, and references. Fill in the college name and roll numbers before submission. The HTML can be edited locally and printed to PDF. The presentation contains editable text/tables and speaker notes.

## Development stages

1. Environment and project setup.
2. Graph representation and core algorithms.
3. Game engine and mechanics.
4. Pixel-art dungeon world and directed passage rendering.
5. Menus, HUD, pause and outcome screens.
6. Algorithm assistance and Auto-Solve.
7. Automated testing and debugging.
8. Polish and three-level campaign progression.
9. Submission report, presentation and supporting materials.

Repository commits group the delivered implementation by these areas. They were prepared for publication after development and do not recreate earlier dated development snapshots.

## Limits and future work

The renderer supports the six authored layouts. Movement animates between rooms rather than allowing free tile walking. Campaign progress is session-only. Sound effects and a standalone executable are not included. Future work could add saved progress, a level editor, sparse DP states, accessibility settings and packaged distribution. Cyclic reward navigation needs a different state formulation and correctness argument.
