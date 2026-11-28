"""Validated immutable adjacency-list graph and default dungeon."""
from dataclasses import dataclass, field


def nonnegative_integer(value: int, name: str) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer.")


@dataclass(frozen=True)
class DungeonGraph:
    rewards: tuple[int, ...]
    edges: tuple[tuple[int, int, int], ...]
    adjacency: tuple[tuple[tuple[int, int], ...], ...] = field(init=False)

    def __post_init__(self) -> None:
        rewards = tuple(self.rewards)
        if not rewards:
            raise ValueError("A dungeon needs at least one room.")
        for reward in rewards:
            nonnegative_integer(reward, "Room reward")
        adjacency = [[] for _ in rewards]
        edges, seen = [], set()
        for edge in self.edges:
            if not isinstance(edge, (tuple, list)) or len(edge) != 3:
                raise ValueError("A passage needs source, destination, and cost.")
            source, destination, cost = edge
            for room in (source, destination):
                if type(room) is not int or not 0 <= room < len(rewards):
                    raise ValueError(f"Invalid passage endpoint: {room!r}.")
            nonnegative_integer(cost, "Passage cost")
            if (source, destination) in seen:
                raise ValueError("Duplicate directed passage.")
            seen.add((source, destination))
            edges.append((source, destination, cost))
            adjacency[source].append((destination, cost))
        object.__setattr__(self, "rewards", rewards)
        object.__setattr__(self, "edges", tuple(sorted(edges)))
        object.__setattr__(self, "adjacency", tuple(tuple(sorted(row)) for row in adjacency))

    @property
    def room_count(self) -> int:
        return len(self.rewards)

    def validate_room(self, room: int) -> None:
        if type(room) is not int or not 0 <= room < self.room_count:
            raise ValueError(f"Room must be an integer from 0 to {self.room_count - 1}.")


@dataclass(frozen=True)
class DungeonLevel:
    graph: DungeonGraph
    start: int
    destination: int
    budget: int
    minimum_treasure: int

    def __post_init__(self) -> None:
        self.graph.validate_room(self.start)
        self.graph.validate_room(self.destination)
        nonnegative_integer(self.budget, "Travel budget")
        nonnegative_integer(self.minimum_treasure, "Minimum treasure")


def default_level() -> DungeonLevel:
    return DungeonLevel(
        DungeonGraph((0, 5, 15, 5, 20, 25, 5, 0),
                     ((0, 1, 2), (0, 2, 3), (1, 3, 2), (1, 4, 5),
                      (2, 4, 3), (2, 5, 4), (3, 6, 2), (4, 6, 2),
                      (5, 6, 3), (6, 7, 2))),
        start=0, destination=7, budget=12, minimum_treasure=35)
