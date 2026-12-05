"""Read-only algorithm advice based on the current adventure snapshot."""
from copy import copy
from dataclasses import dataclass

from algorithms import Route, dijkstra, reward_constrained_dp
from dungeon_data import DungeonGraph
from game import GameEngine, GameStatus


@dataclass(frozen=True)
class Advice:
    algorithm: str
    route: Route | None
    total_treasure: int | None
    total_cost: int | None
    remaining_budget: int | None
    feasible: bool
    explanation: str


def compare_routes(engine: GameEngine) -> tuple[Advice, Advice]:
    """Return Dijkstra and DP advice; never modify or reset the engine.

    Routes describe only the remaining trip. Already collected room rewards
    are zero in this calculation, while current treasure remains in the total.
    Dijkstra is theoretical: it ignores reward and early-failure gates.
    """
    state, level = engine.state, engine.level
    graph = DungeonGraph(tuple(0 if v in state.visited_rooms else reward
                               for v, reward in enumerate(level.graph.rewards)),
                         level.graph.edges)
    shortest = dijkstra(graph, state.current_room, level.destination).route
    qualifying = reward_constrained_dp(
        graph, state.current_room, level.destination, state.remaining_budget,
        max(0, level.minimum_treasure-state.treasure)).route

    def describe(name, route):
        if route is None:
            return Advice(name,None,None,None,None,False,
                "No reachable exit." if name=="Dijkstra" else
                "No route satisfies the remaining treasure and travel constraints.")
        treasure=state.treasure+route.treasure
        cost=state.travel_cost+route.cost
        remaining=state.remaining_budget-route.cost
        feasible=treasure>=level.minimum_treasure and remaining>=0
        if feasible:
            explanation=("Cheapest route also satisfies this quest." if name=="Dijkstra"
                         else "Minimum-cost completion meeting both constraints.")
        else:
            reasons=[]
            if treasure<level.minimum_treasure:
                reasons.append(f"short by {level.minimum_treasure-treasure} treasure")
            if remaining<0:
                reasons.append(f"over budget by {-remaining}")
            explanation="Fails: "+"; ".join(reasons)+". Normal early defeat may stop this route."
        return Advice(name,route,treasure,cost,remaining,feasible,explanation)

    return describe("Dijkstra",shortest),describe("Reward DP",qualifying)

def explore_routes(engine: GameEngine) -> tuple[Advice, ...]:
    """Enumerate playable outcomes in depth-first order from the current room."""
    start = engine.state
    routes = []
    stack = [engine]
    while stack:
        branch = stack.pop()
        state = branch.state
        if state.status == GameStatus.PLAYING:
            # Reverse the push order so DFS visits passages in map order.
            for room, _ in reversed(branch.available_passages(affordable_only=True)):
                child = copy(branch)
                child.move(room)
                stack.append(child)
            continue

        route = Route(state.route[len(start.route)-1:],
                      state.travel_cost - start.travel_cost,
                      state.treasure - start.treasure)
        routes.append(Advice("DFS", route, state.treasure, state.travel_cost,
                             state.remaining_budget, state.status == GameStatus.VICTORY,
                             state.reason))
    return tuple(routes)
