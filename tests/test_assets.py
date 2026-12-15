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
        for name in ("item.blend", "item.glb", "item.png", "item.txt"):
            (self.root / name).write_bytes(name.encode())
        self.checkout("lowpoly")

    def checkout(self, style):
        self.repo = self.root / (style or "main")
        (self.repo / "tools").mkdir(parents=True)
        for script in (Path(__file__).resolve().parents[1] / "tools").glob("*.py"):
            shutil.copyfile(script, self.repo / "tools" / script.name)
        self.assets = self.repo / "assets"
        self.assets.mkdir()
        self.catalog = self.repo / "catalog.jsonl"
        self.catalog.touch()
        self.marker = self.repo / "STYLE"
        if style:
            self.marker.write_text(style + "\n")

    def cli(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "tools/assets.py", *args], cwd=self.repo,
            capture_output=True, text=True, timeout=15,
        )
        self.assertNotIn("Traceback (most recent call last)", result.stderr)
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        return result.stdout

    def add(self, category, slug, *files, ok=True):
        self.cli("add", category, slug, "--name", slug.replace("-", " ").title(),
                 "--summary", "A small wooden prop", "--tags", "winter", "village",
                 *files, ok=ok)

    def test_isolated_style_catalogs(self):
        for style in ("lowpoly", "real", "studs"):
            with self.subTest(style=style):
                if style != "lowpoly":
                    self.checkout(style)
                self.add("props", "lamp", "--source", self.root / "item.blend")
                meta = json.loads((self.assets / "props/lamp/asset.json").read_text())
                self.assertEqual(meta["style"], style)
                self.assertEqual(json.loads(self.catalog.read_text())["style"], style)
                self.cli("index")
                self.cli("check")
                self.assertEqual(json.loads(self.cli("find", "lamp"))["style"], style)
                self.assertEqual(json.loads(self.cli("show", "lamp"))["style"], style)

    def test_reject_foreign_manifest(self):
        self.add("props", "lamp", "--source", self.root / "item.blend")
        manifest = self.assets / "props/lamp/asset.json"
        data = json.loads(manifest.read_text())
        data["style"] = "studs"
        manifest.write_text(json.dumps(data))
        before = self.catalog.read_bytes()
        self.cli("check", ok=False)
        self.cli("index", ok=False)
        self.assertEqual(self.catalog.read_bytes(), before)

    def test_unknown_style(self):
        self.marker.write_text("unknown\n")
        self.cli("check", ok=False)
        self.cli("index", ok=False)
        self.add("props", "lamp", "--source", self.root / "item.blend", ok=False)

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

    def init_style_git(self):
        self.git("init", "-q", "-b", "lowpoly")
        self.git("add", "catalog.jsonl", "STYLE")
        self.git("commit", "-qm", "Empty catalog")

    def test_main_accepts_only_an_empty_catalog(self):
        self.checkout(None)
        (self.assets / "README.md").write_text("Package guide\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "catalog.jsonl", "assets/README.md")
        self.git("commit", "-qm", "Repository guide")
        self.cli("check")
        self.add("props", "lamp", "--source", self.root / "item.blend", ok=False)
        self.cli("index", ok=False)
        self.assertEqual(self.catalog.read_bytes(), b"")
        self.catalog.write_text('{"style":"real"}\n')
        self.cli("check", ok=False)

    def test_marker_must_match_git_branch(self):
        self.init_style_git()
        self.cli("check")
        for branch in ("main", "real", "studs"):
            with self.subTest(branch=branch):
                self.git("checkout", "-qb", branch)
                self.cli("check", ok=False)
                self.add("props", "lamp", "--source", self.root / "item.blend", ok=False)
                self.assertFalse((self.assets / "props/lamp").exists())
                self.assertEqual(self.catalog.read_bytes(), b"")

    def test_search_style_branches_without_switching_or_mixing_ids(self):
        self.checkout(None)
        (self.assets / "README.md").write_text("Packages\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "catalog.jsonl", "assets/README.md")
        self.git("commit", "-qm", "Common files")
        self.cli("find", "lamp", "--style", "real", ok=False)  # missing ref, not zero hits
        styles = ["studs", "lowpoly", "real"]
        for style in styles:
            self.git("switch", "-c", style, "main")
            self.marker.write_text(style + "\n")
            self.add("props", "lamp", "--export", self.root / "item.glb", "--notes", style)
            self.git("add", "STYLE", "catalog.jsonl", "assets/props/lamp")
            self.git("commit", "-qm", style)
            self.git("update-ref", "refs/remotes/origin/" + style, "HEAD")
        self.assertEqual(json.loads(self.cli("find", "lamp"))["style"], "real")
        self.assertEqual(len(self.cli("find", "lamp", "--style", "all").splitlines()), 3)
        self.git("switch", "main")
        hits = self.cli("find", "lamp").splitlines()
        self.assertEqual([json.loads(line)["style"] for line in hits], styles)
        self.assertEqual(len(self.cli("find", "lamp", "--limit", "2").splitlines()), 2)
        self.cli("show", "lamp", ok=False)
        for style in styles:
            self.assertEqual(json.loads(self.cli("find", "lamp", "--style", style))["style"], style)
            self.assertEqual(json.loads(self.cli("show", "lamp", "--style", style))["notes"], style)
        self.assertFalse(self.marker.exists())
        self.assertFalse((self.assets / "props").exists())
        self.assertEqual(self.catalog.read_bytes(), b"")

    def test_exact_staged_batch_and_update(self):
        self.init_style_git()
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
        self.init_style_git()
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
