"""Stage 1 checks, including an actual Tkinter window creation."""

import importlib
from pathlib import Path
import unittest

from interface import create_setup_window


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class EnvironmentTests(unittest.TestCase):
    def test_required_structure_exists(self):
        files = (
            "main.py", "dungeon_data.py", "algorithms.py", "game.py",
            "interface.py", "visualization.py", "requirements.txt", "README.md",
            "tests/test_algorithms.py",
        )
        for name in files:
            with self.subTest(file=name):
                self.assertTrue((PROJECT_ROOT / name).is_file())
        for name in ("sprites", "backgrounds", "sounds"):
            with self.subTest(asset_folder=name):
                self.assertTrue((PROJECT_ROOT / "assets" / name).is_dir())

    def test_modules_import_without_launching_a_window(self):
        for name in (
            "main", "dungeon_data", "algorithms", "game", "interface",
            "visualization",
        ):
            with self.subTest(module=name):
                self.assertIsNotNone(importlib.import_module(name))

    def test_setup_window_can_start_and_close(self):
        root = create_setup_window()
        try:
            root.withdraw()
            root.update()
            self.assertEqual(root.title(), "Dungeon Navigator | Stage 1 Setup")
            self.assertGreater(len(root.winfo_children()), 0)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
