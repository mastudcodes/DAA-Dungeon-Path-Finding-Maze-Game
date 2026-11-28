"""GUI-independent game rules and a temporary terminal play mode."""
from dataclasses import dataclass, replace
from enum import Enum
from copy import copy

from algorithms import reward_constrained_dp, topological_sort
from dungeon_data import DungeonGraph, DungeonLevel, default_level


class GameStatus(str, Enum):
    PLAYING = "playing"
    VICTORY = "victory"
    DEFEAT = "defeat"


@dataclass(frozen=True)
class PlayerState:
    current_room: int
    treasure: int
    travel_cost: int
    remaining_budget: int
    visited_rooms: frozenset[int]
    route: tuple[int, ...]
    status: GameStatus = GameStatus.PLAYING
    reason: str = ""

    @property
    def rooms_explored(self) -> int:
        return len(self.visited_rooms)


@dataclass(frozen=True)
class MoveResult:
    accepted: bool
    message: str
    cost: int = 0
    treasure_gained: int = 0


class GameEngine:
    """Own a single adventure. Invalid moves leave the entire state unchanged.

    Levels must be DAGs, matching the project's reward DP. Snapshots are
    immutable; the interface changes progress only through move/restart.
    """

    def __init__(self, level: DungeonLevel | None = None, *, check_feasibility: bool = True):
        if type(check_feasibility) is not bool:
            raise ValueError("check_feasibility must be a boolean.")
        self._check_feasibility = check_feasibility
        self._level = default_level() if level is None else level
        topological_sort(self._level.graph)
        self.restart()

    @property
    def level(self) -> DungeonLevel:
        return self._level

    @property
    def state(self) -> PlayerState:
        return self._state

    def restart(self) -> PlayerState:
        start = self.level.start
        self._state = PlayerState(
            current_room=start, treasure=self.level.graph.rewards[start],
            travel_cost=0, remaining_budget=self.level.budget,
            visited_rooms=frozenset({start}), route=(start,))
        self._evaluate_outcome()
        return self.state

    def available_passages(self, affordable_only: bool = False) -> tuple[tuple[int, int], ...]:
        """Outgoing passages; terminal adventures have no playable moves."""
        if self.state.status != GameStatus.PLAYING:
            return ()
        return tuple((room, cost) for room, cost
                     in self.level.graph.adjacency[self.state.current_room]
                     if not affordable_only or cost <= self.state.remaining_budget)

    def preview_move(self, destination: int) -> tuple[MoveResult, PlayerState]:
        """Inspect entry gates using the actual rules without changing progress.

        The shallow copy shares only immutable level data and state snapshots.
        move() replaces its own snapshot, leaving this engine untouched.
        """
        preview = copy(self)
        result = preview.move(destination)
        return result, preview.state

    def move(self, destination: int) -> MoveResult:
        if self.state.status != GameStatus.PLAYING:
            return MoveResult(False, "Adventure finished. Restart to play again.")
        try:
            self.level.graph.validate_room(destination)
        except ValueError as error:
            return MoveResult(False, str(error))
        cost = next((cost for room, cost in self.available_passages()
                     if room == destination), None)
        if cost is None:
            return MoveResult(False, "No directed passage leads to that room.")
        if cost > self.state.remaining_budget:
            return MoveResult(False, "Insufficient travel budget for that passage.")
        old = self.state
        reward = (0 if destination in old.visited_rooms
                  else self.level.graph.rewards[destination])
        self._state = replace(
            old, current_room=destination, treasure=old.treasure + reward,
            travel_cost=old.travel_cost + cost,
            remaining_budget=old.remaining_budget - cost,
            visited_rooms=old.visited_rooms | {destination},
            route=old.route + (destination,))
        self._evaluate_outcome()
        return MoveResult(True, f"Entered Room {destination}: spent {cost}, collected {reward}.",
                          cost, reward)

    def _evaluate_outcome(self) -> None:
        state = self.state
        if state.current_room == self.level.destination:
            if state.treasure >= self.level.minimum_treasure:
                status, reason = GameStatus.VICTORY, "Exit reached with enough treasure!"
            else:
                status = GameStatus.DEFEAT
                reason = (f"Exit reached without sufficient treasure: {state.treasure}/"
                          f"{self.level.minimum_treasure}; short by "
                          f"{self.level.minimum_treasure - state.treasure}.")
        elif not self.available_passages(affordable_only=True):
            status = GameStatus.DEFEAT
            outgoing = self.level.graph.adjacency[state.current_room]
            reason = (f"No outgoing passage can be afforded: {state.remaining_budget} travel left; "
                      f"cheapest passage costs {min(cost for _, cost in outgoing)}."
                      if outgoing else "This room is a dead end: there are no outgoing passages.")
        elif not self._check_feasibility:
            return  # Explicit demonstration modes only; all local rules still apply.
        else:
            # Already collected treasure contributes to the current total only.
            # Zero its room rewards when asking whether a completion still exists.
            graph = self.level.graph
            remaining_graph = DungeonGraph(
                tuple(0 if room in state.visited_rooms else reward
                      for room, reward in enumerate(graph.rewards)), graph.edges)
            completion = reward_constrained_dp(
                remaining_graph, state.current_room, self.level.destination,
                state.remaining_budget,
                max(0, self.level.minimum_treasure - state.treasure)).route
            if completion is not None:
                return
            status = GameStatus.DEFEAT
            reason = "No route can now reach the exit with the required treasure within budget."
        self._state = replace(state, status=status, reason=reason)


def play_terminal(engine: GameEngine | None = None, label: str = "", instructions: str = "") -> None:
    """Temporary manual controls for testing mechanics before the pixel world."""
    engine = GameEngine() if engine is None else engine
    print("DUNGEON NAVIGATOR - Stage 3 manual play")
    print("Enter a room number to move, r to restart, or q to quit.")
    if label:
        print(label)
        print(instructions)
    while True:
        state = engine.state
        print(f"\nRoom {state.current_room} | Treasure {state.treasure}/{engine.level.minimum_treasure}"
              f" | Budget {state.remaining_budget}/{engine.level.budget}"
              f" | Cost {state.travel_cost} | Explored {state.rooms_explored}")
        print("Route:", " -> ".join(map(str, state.route)))
        if state.status == GameStatus.PLAYING:
            print("Passages:", ", ".join(
                f"Room {room} (cost {cost})" for room, cost in engine.available_passages()))
        else:
            print(f"{state.status.value.upper()}: {state.reason}")
        try:
            command = input("Move / r / q > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nAdventure closed.")
            return
        if command == "q":
            return
        if command == "r":
            engine.restart()
            print("Adventure restarted.")
            continue
        try:
            destination = int(command)
        except ValueError:
            print("Enter a room number, r, or q.")
            continue
        print(engine.move(destination).message)


if __name__ == "__main__":
    play_terminal()
