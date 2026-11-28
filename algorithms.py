"""Manual graph algorithms; run this module for a terminal demonstration."""
from collections import deque
from dataclasses import dataclass
import heapq
from math import inf
from dungeon_data import DungeonGraph, default_level, nonnegative_integer


class CycleError(ValueError):
    """The graph cannot be processed as a DAG."""


@dataclass(frozen=True)
class Route:
    path: tuple[int, ...]
    cost: int
    treasure: int


@dataclass
class DijkstraResult:
    route: Route | None
    distances: list[int | float]
    predecessors: list[int | None]


@dataclass
class DPResult:
    route: Route | None
    treasure_table: list[list[int | None]]
    predecessors: list[list[tuple[int, int] | None]]
    topological_order: tuple[int, ...]


def reconstruct_path(predecessors: list[int | None], start: int,
                     destination: int) -> tuple[int, ...] | None:
    """Follow predecessors; reject malformed/cyclic chains, return None if absent."""
    size = len(predecessors)
    if any(type(v) is not int or not 0 <= v < size for v in (start, destination)):
        raise ValueError("Invalid reconstruction endpoint.")
    path, seen = [], set()
    room = destination
    while room is not None:
        if type(room) is not int or not 0 <= room < size or room in seen:
            raise ValueError("Invalid or cyclic predecessor chain.")
        seen.add(room)
        path.append(room)
        if room == start:
            return tuple(reversed(path))
        room = predecessors[room]
    return None


def dijkstra(graph: DungeonGraph, start: int, destination: int) -> DijkstraResult:
    """Compute cheapest paths; rewards never influence selection."""
    graph.validate_room(start)
    graph.validate_room(destination)
    distances = [inf] * graph.room_count
    predecessors = [None] * graph.room_count
    distances[start] = 0
    queue = [(0, start)]
    while queue:
        cost, room = heapq.heappop(queue)
        if cost != distances[room]:
            continue  # Stale heap entry after a better distance was found.
        for neighbor, weight in graph.adjacency[room]:
            candidate = cost + weight
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                predecessors[neighbor] = room
                heapq.heappush(queue, (candidate, neighbor))
    path = reconstruct_path(predecessors, start, destination)
    route = None if path is None else Route(
        path, int(distances[destination]), sum(graph.rewards[v] for v in path))
    return DijkstraResult(route, distances, predecessors)


def topological_sort(graph: DungeonGraph) -> tuple[int, ...]:
    """Kahn's algorithm with a deterministic FIFO queue; reject every cycle."""
    indegrees = [0] * graph.room_count
    for row in graph.adjacency:
        for neighbor, _ in row:
            indegrees[neighbor] += 1
    ready = deque(v for v, degree in enumerate(indegrees) if degree == 0)
    order = []
    while ready:
        room = ready.popleft()
        order.append(room)
        for neighbor, _ in graph.adjacency[room]:
            indegrees[neighbor] -= 1
            if indegrees[neighbor] == 0:
                ready.append(neighbor)
    if len(order) != graph.room_count:
        raise CycleError("Reward DP requires a DAG; the dungeon contains a cycle.")
    return tuple(order)


def reward_constrained_dp(graph: DungeonGraph, start: int, destination: int,
                          budget: int, minimum_treasure: int) -> DPResult:
    """Minimize feasible cost using maximum reward per (room, exact cost).

    None denotes unreachable. Equal reward ties retain the first predecessor
    encountered in deterministic Kahn order, increasing cost, sorted adjacency.
    The DAG prevents repeated rooms and therefore duplicate rewards.
    """
    graph.validate_room(start)
    graph.validate_room(destination)
    nonnegative_integer(budget, "Travel budget")
    nonnegative_integer(minimum_treasure, "Minimum treasure")
    order = topological_sort(graph)  # Reject cycles before table allocation.
    table = [[None] * (budget + 1) for _ in range(graph.room_count)]
    parents = [[None] * (budget + 1) for _ in range(graph.room_count)]
    table[start][0] = graph.rewards[start]
    for room in order:
        if room == destination:
            continue  # Reaching the exit terminates a route.
        for cost, treasure in enumerate(table[room]):
            if treasure is None:
                continue
            for neighbor, weight in graph.adjacency[room]:
                next_cost = cost + weight
                if next_cost > budget:
                    continue
                next_treasure = treasure + graph.rewards[neighbor]
                old = table[neighbor][next_cost]
                if old is None or next_treasure > old:
                    table[neighbor][next_cost] = next_treasure
                    parents[neighbor][next_cost] = (room, cost)
    result = DPResult(None, table, parents, order)
    for cost, treasure in enumerate(table[destination]):
        if treasure is None or treasure < minimum_treasure:
            continue
        state = (destination, cost)
        path = []
        while state is not None:
            room, exact_cost = state
            path.append(room)
            state = parents[room][exact_cost]
        result.route = Route(tuple(reversed(path)), cost, treasure)
        break  # Lowest feasible cost, not maximum reward across all costs.
    return result


def demo() -> None:
    level = default_level()
    print("Dungeon Navigator - Stage 2 algorithm verification")
    print("Topological order:", topological_sort(level.graph))
    shortest = dijkstra(level.graph, level.start, level.destination).route
    feasible = reward_constrained_dp(level.graph, level.start, level.destination,
                                     level.budget, level.minimum_treasure).route
    for name, route in (("Dijkstra", shortest), ("Reward DP", feasible)):
        if route is None:
            print(f"{name}: no route found")
            continue
        print(f"{name}: {' -> '.join(map(str, route.path))}")
        print(f"  cost={route.cost}, treasure={route.treasure}, "
              f"remaining budget={level.budget - route.cost}")
        print("  Objective:", "SATISFIED" if route.cost <= level.budget
              and route.treasure >= level.minimum_treasure else "NOT SATISFIED")


if __name__ == "__main__":
    demo()
