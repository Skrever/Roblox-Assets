"""Exercise the CLI in an isolated checkout with no real assets or Git remote."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class AssetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        (self.repo / "tools").mkdir(parents=True)
        for script in (Path(__file__).resolve().parents[1] / "tools").glob("*.py"):
            shutil.copyfile(script, self.repo / "tools" / script.name)
        self.assets = self.repo / "assets"
        self.assets.mkdir()
        self.catalog = self.repo / "catalog.jsonl"
        self.catalog.touch()
        for name in ("item.blend", "item.glb", "item.png", "item.txt"):
            (self.root / name).write_bytes(name.encode())

    def cli(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "tools/assets.py", *args], cwd=self.repo,
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        return result.stdout

    def add(self, category, slug, *files, ok=True):
        self.cli("add", category, slug, "--name", slug.replace("-", " ").title(),
                 "--summary", "A small wooden prop", "--tags", "winter", "village",
                 *files, ok=ok)

    def test_round_trip(self):
        self.cli("check")
        self.add("props", "snow-lamp", "--source", self.root / "item.blend",
                 "--export", self.root / "item.glb", "--preview", self.root / "item.png",
                 "--size", "1", "3", "1", "--pivot", "base", "--collision", "none")
        folder = self.assets / "props/snow-lamp"
        self.assertTrue((folder / "asset.json").is_file())
        for name in ("source.blend", "model.glb", "preview.png"):
            self.assertEqual((folder / name).read_bytes(), ("item" + Path(name).suffix).encode())
        self.add("props", "stool", "--source", self.root / "item.blend")
        self.add("furniture", "bench", "--export", self.root / "item.glb")
        self.cli("index")
        self.cli("check")
        rows = [json.loads(line) for line in self.catalog.read_text().splitlines()]
        self.assertEqual(len(rows), 3)
        hits = self.cli("find", "WINTER", "wooden", "props", "lamp")
        self.assertIn("snow-lamp", hits)
        self.assertNotIn("stool", hits)
        self.assertNotIn("bench", hits)
        limited = self.cli("find", "winter", "--limit", "1")
        self.assertEqual(sum(slug in limited for slug in ("snow-lamp", "stool", "bench")), 1)
        self.assertIn("snow-lamp", self.cli("show", "snow-lamp"))
        self.cli("show", "missing-id", ok=False)

    def test_index_is_reproducible_and_check_is_read_only(self):
        self.add("props", "lantern", "--source", self.root / "item.blend")
        self.cli("index")
        expected = self.catalog.read_bytes()
        self.catalog.write_bytes(b"")
        self.cli("check", ok=False)
        self.assertEqual(self.catalog.read_bytes(), b"")
        self.cli("index")
        self.assertEqual(self.catalog.read_bytes(), expected)
        self.cli("check")

    def test_duplicate_ids_and_invalid_inputs(self):
        source = ("--source", self.root / "item.blend")
        self.add("props", "pine", *source)
        self.add("trees", "pine", *source, ok=False)
        self.add("../outside", "lamp", *source, ok=False)
        self.assertFalse((self.repo / "outside").exists())
        self.add("props", "empty", ok=False)
        self.add("props", "wrong", "--export", self.root / "item.txt", ok=False)
        self.cli("index")
        self.assertEqual(len(self.catalog.read_text().splitlines()), 1)

    def test_reject_unlisted_files_and_symlinks(self):
        self.add("props", "crate", "--source", self.root / "item.blend")
        folder = self.assets / "props/crate"
        extra = folder / "backup.blend1"
        extra.write_bytes(b"private")
        self.cli("index", ok=False)
        extra.unlink()
        source = folder / "source.blend"
        source.unlink()
        source.symlink_to(self.root / "item.blend")
        self.cli("index", ok=False)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Local Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", *args], cwd=self.repo, check=True,
                       capture_output=True, timeout=15)

    def test_exact_staged_batch_and_update(self):
        self.git("init", "-q")
        self.git("add", "catalog.jsonl")
        self.git("commit", "-qm", "Empty catalog")
        self.add("props", "cart", "--export", self.root / "item.glb")
        self.git("add", "assets/props/cart")
        self.cli("check", "--staged", "cart", ok=False)  # index still unstaged
        self.git("add", "catalog.jsonl")
        self.cli("check", "--staged", "cart")
        self.cli("check", "--staged", "pine", ok=False)
        self.git("commit", "-qm", "Add cart")
        (self.assets / "props/cart/model.glb").write_bytes(b"revised")
        self.git("add", "assets/props/cart")
        self.cli("check", "--staged", "cart", ok=False)  # missing revision
        meta = self.assets / "props/cart/asset.json"
        data = json.loads(meta.read_text())
        data["revision"] += 1
        meta.write_text(json.dumps(data))
        self.git("add", "assets/props/cart")
        self.cli("check", "--staged", "cart")
        self.add("nature", "pine", "--source", self.root / "item.blend")
        self.git("add", "catalog.jsonl")
        self.cli("check", "--staged", "cart", ok=False)  # catalog includes an untracked pine
        self.git("add", "assets/nature/pine")
        self.cli("check", "--staged", "cart", ok=False)
        self.cli("check", "--staged", "cart", "pine")
        (self.repo / "private.txt").write_text("extra")
        self.git("add", "private.txt")
        self.cli("check", "--staged", "cart", "pine", ok=False)

    def test_source_only_texture_and_sparse_safety(self):
        self.git("init", "-q")
        self.add("props", "cart", "--source", self.root / "item.blend",
                 "--texture", self.root / "item.png")
        result = json.loads(self.cli("find", "cart"))
        self.assertEqual(result["file"], "source.blend")
        self.assertIn("textures/item.png", self.cli("show", "cart"))
        self.git("add", "assets", "catalog.jsonl", "tools/assets.py", "tools/parts.py")
        self.git("commit", "-qm", "Add cart and scripts")
        expected = self.catalog.read_bytes()
        self.git("sparse-checkout", "set", "--cone", "tools")
        self.assertIn("cart", self.cli("find", "cart"))
        self.cli("index", ok=False)
        self.assertEqual(self.catalog.read_bytes(), expected)
