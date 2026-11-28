"""Explicit demonstration modes; the normal level keeps all original rules."""
from algorithms import dijkstra, reward_constrained_dp
from dungeon_data import DungeonLevel
from game import GameEngine
from levels import get_adventure


def build_scenario(name: str = "normal", level_number: int = 1) -> tuple[GameEngine, str, str]:
    level = get_adventure(level_number).level
    if name == "normal":
        return GameEngine(level), "", ""
    if name == "treasure":
        route = dijkstra(level.graph, level.start, level.destination).route
        steps = " > ".join(map(str, route.path[1:]))
        return (GameEngine(level, check_feasibility=False), "TEST / TREASURE",
                f"TEST L{level_number}: take {steps}. Exit with {route.treasure}/"
                f"{level.minimum_treasure} gold. Early defeat check is off.")
    if name == "budget":
        route = reward_constrained_dp(level.graph, level.start, level.destination,
                                     level.budget, level.minimum_treasure).route
        before_exit = route.path[-2]
        exit_cost = next(cost for room, cost in level.graph.adjacency[before_exit]
                         if room == level.destination)
        budget = route.cost - exit_cost
        steps = " > ".join(map(str, route.path[1:-1]))
        reduced = DungeonLevel(level.graph, level.start, level.destination, budget, level.minimum_treasure)
        return (GameEngine(reduced, check_feasibility=False), "TEST / TRAVEL BUDGET",
                f"TEST L{level_number}: take {steps}. Spend all {budget} travel; "
                f"the exit costs {exit_cost}. Early defeat check is off.")
    raise ValueError(f"Unknown scenario: {name}. Use normal, treasure, or budget.")
