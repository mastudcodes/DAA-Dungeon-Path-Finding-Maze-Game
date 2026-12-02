"""Dungeon Navigator entry point. Run with: python main.py."""

import argparse
import sys

from levels import ADVENTURES
from interface import launch_game_window


def main(argv: list[str] | None = None) -> int:
    """Launch the current development stage and report GUI startup errors."""
    parser = argparse.ArgumentParser(description="Dungeon Navigator")
    parser.add_argument("--terminal", action="store_true",
                        help="Play the Stage 3 mechanics in the terminal")
    parser.add_argument("--scenario", choices=("normal", "treasure", "budget"), default="normal",
                        help="Select a labelled failure demonstration (default: normal rules)")
    parser.add_argument("--level",type=int,choices=range(1,len(ADVENTURES)+1),default=1,
                        help="Start at a particular campaign level for practice")
    args = parser.parse_args(argv)
    from scenarios import build_scenario
    engine, label, instructions = build_scenario(args.scenario,args.level)
    if args.terminal:
        from game import play_terminal
        play_terminal(engine, label, instructions)
        return 0
    try:
        launch_game_window(engine, label, instructions)
    except Exception as error:
        print(f"Could not launch Dungeon Navigator: {error}", file=sys.stderr)
        print("Check Tkinter with: python -m tkinter", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
