import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.parts import validate_model


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "parts.py"
PART = {"name": "Roof", "shape": "wedge", "size": [2, 1, 3], "position": [0, 4, 0],
        "color": "a423FF", "surface": "Studs", "rotation": [0, 0, 1, 0, 1, 0, -1, 0, 0]}
MODEL = {"id": "winter-73", "name": "Фонарь", "pivot": [0, 1, 0], "parts": [PART]}


class PartsTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def run_cli(self, *args, success=True):
        result = subprocess.run([sys.executable, SCRIPT, *args], cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_select_and_retarget(self):
        original = {"batch_id": "old", "place_id": 321, "revision": 7, "destination": ["Old"],
                    "models": [dict(MODEL, id="other"), dict(MODEL, digest="local")]}
        source = self.root / "source"
        source.write_text(json.dumps(original))
        self.run_cli("extract", "source", MODEL["id"], "portable")
        self.assertEqual(json.loads((self.root / "portable").read_text()), MODEL)
        self.run_cli("prepare", "portable", "local", "--batch", "new", "--revision", "2",
                     "--destination", "Scenery", "Town Square", "--place-id", "123")
        self.assertEqual(json.loads((self.root / "local").read_text()), {
            "models": [MODEL], "place_id": 123, "destination": ["Scenery", "Town Square"],
            "batch_id": "new", "revision": 2})
        self.run_cli("extract", "source", MODEL["id"], "source", success=False)
        self.assertEqual(json.loads(source.read_text()), original)

    def test_ambiguous_or_missing_model(self):
        (self.root / "source").write_text(json.dumps({"models": [MODEL, MODEL]}))
        for key in ("missing", MODEL["id"]):
            self.run_cli("extract", "source", key, "out", success=False)
            self.assertFalse((self.root / "out").exists())

    def test_invalid_geometry_and_fields(self):
        with self.assertRaises(ValueError):
            validate_model(dict(MODEL, place_id=10))
        for change in ({"collide": 1}, {"transparency": -1}, {"shape": "mesh"}, {"color": "#fff"},
                       {"size": [0, 1, 1]}, {"position": [0, float("nan"), 1]}, {"surface": "x"},
                       {"rotation": [1, 0, 0, 0, 1, 0, 0, 0, -1]}, {"script": "unexpected"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_model(dict(MODEL, parts=[dict(PART, **change)]))
