#!/usr/bin/env python3
"""Build a style catalog or query the style branches. Never commits or pushes."""

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from parts import unique_keys, validate_model

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
INDEX = ROOT / "catalog.jsonl"
MARKER = ROOT / "STYLE"
STYLES = ("studs", "lowpoly", "real")
FORMATS = ("glb", "fbx", "rbxm", "rbxmx", "parts.json")
PREVIEWS = ("png", "jpg", "webp")
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
TEXTURE = r"textures/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\.(?:png|jpg|jpeg|webp|tga)"
FIELDS = ("name", "summary", "pivot", "collision", "notes", "origin")
CHECKS = ("unverified", "local", "studio", "play")
MAX_BYTES = 100 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    require(isinstance(value, str) and re.fullmatch(SLUG, value),
            f"Expected a lowercase kebab-case slug, got {value!r}")
    return value


def file_ok(path):
    require(not path.is_symlink() and path.is_file(), f"Expected a regular file: {path}")
    require(0 < path.stat().st_size < MAX_BYTES, f"Empty file or file >= 100 MiB: {path}")


def folder_ok(path):
    require(not path.is_symlink() and path.is_dir(), f"Expected a directory: {path}")


def read_json(path):
    file_ok(path)
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def encode(data, *, pretty=False):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2 if pretty else None,
                      separators=None if pretty else (",", ":")) + "\n"


def checkout_style():
    style = None
    if MARKER.exists() or MARKER.is_symlink():
        file_ok(MARKER)
        style = MARKER.read_text(encoding="utf-8").strip()
        require(style in STYLES, f"Unknown STYLE: {style!r}")
    if (ROOT / ".git").exists():
        branch = git("branch", "--show-current").strip()
        if branch in STYLES or branch == "main":
            expected = None if branch == "main" else branch
            require(style == expected, f"Branch {branch} disagrees with STYLE ({style!r})")
    return style


def validate(folder, category, key, style):
    meta = read_json(folder / "asset.json")
    required = {"style", "id", "category", "revision", "name", "summary", "tags", "verification", "files"}
    optional = {"size_studs", *FIELDS}
    require(isinstance(meta, dict) and required <= meta.keys() <= required | optional,
            "Check the required and optional keys in assets/README.md")
    require(meta["id"] == key and meta["category"] == category, "ID or category differs from folder")
    require(meta["style"] == style, f"Expected style {style}")
    require(type(meta["revision"]) is int and meta["revision"] > 0, "Invalid revision")
    require(meta["verification"] in CHECKS, f"Expected verification in {CHECKS}")
    for field in FIELDS:
        if field in meta:
            val = meta[field]
            require(isinstance(val, str) and val.strip() and val.isprintable(), f"Invalid {field}")
    require(len(meta["summary"]) <= 160, "Keep summary to 160 characters")
    tags = meta["tags"]
    require(isinstance(tags, list) and tags and all(slug(tag) for tag in tags)
            and len(set(tags)) == len(tags), "Use distinct tags")
    if "size_studs" in meta:
        size = meta["size_studs"]
        require(isinstance(size, list) and len(size) == 3 and
                all(type(n) in (float, int) and 0 < n < math.inf for n in size),
                "size_studs needs positive X Y Z values")
    files = meta["files"]
    require(isinstance(files, dict) and files.keys() <= {"source", "export", "preview", "textures"}
            and ("export" in files or "source" in files), "Specify a source or export")
    allowed = {"source": ["source.blend"], "export": ["model." + ext for ext in FORMATS],
               "preview": ["preview." + ext for ext in PREVIEWS]}
    expected = {"asset.json"}
    for role, choices in allowed.items():
        if role in files:
            require(files[role] in choices, f"Bad {role}, expected one of {choices}")
            expected.add(files[role])
    textures = files.get("textures", [])
    require(isinstance(textures, list) and all(isinstance(t, str) and re.fullmatch(TEXTURE, t)
                                              for t in textures), "Invalid texture paths")
    require(len(set(t.lower() for t in textures)) == len(textures), "Duplicate textures")
    if textures:
        expected.add("textures")
        folder_ok(folder / "textures")
        require({f"textures/{p.name}" for p in (folder / "textures").iterdir()} == set(textures),
                "Texture list differs from disk")
    require({p.name for p in folder.iterdir()} == expected, "Missing or unlisted package file")
    for name in (expected - {"textures"}) | set(textures):
        file_ok(folder / name)
    if files.get("export") == "model.parts.json":
        validate_model(read_json(folder / "model.parts.json"))
    return meta


def scan(style):
    if (ROOT / ".git").exists():
        require(not any(row.startswith("S ") for row in git("ls-files", "-t", "--", "assets").splitlines()),
                "Incomplete asset tree. Use a full checkout to build or check the catalog.")
    folder_ok(ASSETS)
    records = {}
    for group in sorted(ASSETS.iterdir()):
        if group.name == "README.md":
            file_ok(group)
            continue
        require(style, "Model packages belong on a style branch")
        folder_ok(group)
        category = slug(group.name)
        for folder in sorted(group.iterdir()):
            folder_ok(folder)
            key = slug(folder.name)
            require(key not in records, f"Duplicate ID: {key}")
            try:
                records[key] = validate(folder, category, key, style)
            except ValueError as exc:
                raise ValueError(f"{category}/{key}: {exc}") from exc
    return records


def catalog(records):
    for key in sorted(records):
        meta = records[key]
        row = {k: meta[k] for k in ("style", "id", "category", "name", "summary", "tags", "verification")}
        row["path"] = f'assets/{meta["category"]}/{key}'
        row["file"] = meta["files"].get("export", "source.blend")
        yield encode(row)


def write_catalog(records):
    require(not INDEX.is_symlink(), "Refusing a linked catalog")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        path = Path(temp) / INDEX.name
        path.write_bytes("".join(catalog(records)).encode("utf-8"))
        path.replace(INDEX)


def check_catalog(records):
    require(not INDEX.is_symlink() and INDEX.is_file() and
            INDEX.read_bytes() == "".join(catalog(records)).encode("utf-8"),
            "Stale catalog. Run python3 tools/assets.py index")


def add(args, style):
    category, key = slug(args.category), slug(args.id)
    records = scan(style)
    check_catalog(records)
    require(key not in records, f"ID already exists: {key}")
    target = ASSETS / category / key
    require(not target.exists(), f"Path already exists: {target}")
    inputs = {}
    files = {}
    for role, prefix, choices in (("source", "source", ("blend",)), ("export", "model", FORMATS),
                                  ("preview", "preview", PREVIEWS)):
        path = getattr(args, role)
        if path:
            ext = next((ext for ext in choices if path.name.lower().endswith("." + ext)), None)
            require(ext, f"Unsupported {role}: {path}")
            files[role] = prefix + "." + ext
            inputs[files[role]] = path
    if args.texture:
        files["textures"] = []
        for path in args.texture:
            dest = "textures/" + path.name
            require(re.fullmatch(TEXTURE, dest), f"Invalid texture name: {path.name}")
            files["textures"].append(dest)
            inputs[dest] = path

    meta = dict(style=style, id=key, category=category, revision=1, tags=args.tags,
                verification=args.verification, files=files)
    meta.update({field: getattr(args, field) for field in FIELDS if getattr(args, field) is not None})
    if args.size:
        meta["size_studs"] = args.size
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        package = Path(temp) / key
        package.mkdir()
        for name, src in inputs.items():
            file_ok(src)
            dest = package / name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, dest)
        (package / "asset.json").write_text(encode(meta, pretty=True), encoding="utf-8")
        records[key] = validate(package, category, key, style)
        target.parent.mkdir(exist_ok=True)
        package.rename(target)
    write_catalog(records)
    print(target.relative_to(ROOT))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8")


def check_staged(records, approved, style):
    """Match the exact staged batch to the validated working copy."""
    require(git("show", "HEAD:STYLE").strip() == style, "STYLE must match the base commit")
    permitted = {INDEX.name}
    for key in approved:
        require(key in records, f"Unknown ID: {key}")
        meta = records[key]
        prefix = f'assets/{meta["category"]}/{key}/'
        permitted.update(path.relative_to(ROOT).as_posix()
                         for path in (ROOT / prefix).rglob("*") if path.is_file())
    changed = set(git("diff", "--cached", "--name-only", "--no-renames", "-z").split("\0")) - {""}
    require(not changed - permitted, f"Outside approved scope: {sorted(changed - permitted)}")
    require(not git("diff", "--name-only", "--", "assets", INDEX.name),
            "Stage all reviewed asset and index changes first")
    tracked = set(git("ls-files", "-z").split("\0"))
    # An untracked second model can leak into the generated catalog without
    # appearing in either Git diff. Account for the entire indexed library.
    indexed = {path.relative_to(ROOT).as_posix() for path in ASSETS.rglob("*") if path.is_file()}
    missing = (indexed | permitted) - tracked
    require(not missing, f"Untracked files: {sorted(missing)}")
    for key in approved:
        path = f'assets/{records[key]["category"]}/{key}/asset.json'
        require(path in changed, f"Missing staged metadata for {key}")
        if git("ls-tree", "--name-only", "HEAD", "--", path):
            old = json.loads(git("show", "HEAD:" + path))
            require(records[key]["revision"] == old["revision"] + 1, f"Increment revision for {key}")
        else:
            require(records[key]["revision"] == 1, f"New asset {key} must start at revision 1")


def catalog_lines(style, local):
    """Use the working catalog locally and a single immutable commit elsewhere."""
    if style == local:
        require(INDEX.is_file() and not INDEX.is_symlink(), "Missing or linked catalog")
        with INDEX.open(encoding="utf-8") as lines:
            for line in lines:
                yield None, line
        return
    ref = f"refs/remotes/origin/{style}"
    try:
        commit = git("rev-parse", "--verify", ref).strip()
        require(git("show", f"{commit}:STYLE").strip() == style, f"Wrong STYLE on {ref}")
        for line in git("show", f"{commit}:catalog.jsonl").splitlines():
            yield commit, line
    except subprocess.CalledProcessError:
        raise ValueError(f"Cannot read origin/{style}. Fetch the style branches first.") from None


def show_manifest(item, commit):
    key, category = slug(item["id"]), slug(item["category"])
    folder = ASSETS / category / key
    if commit:
        meta = json.loads(git("show", f"{commit}:assets/{category}/{key}/asset.json"),
                          object_pairs_hook=unique_keys)
    else:
        for parent in (ASSETS, folder.parent, folder):
            folder_ok(parent)
        meta = read_json(folder / "asset.json")
    require(all(meta.get(k) == item[k] for k in ("style", "category", "id")),
            "Catalog and manifest disagree")
    print(encode(meta, pretty=True), end="")


def query(args, local):
    selection = args.style or local
    if args.command == "show":
        require(selection in STYLES, "Select a model with show ID --style studs|lowpoly|real")
    styles = STYLES if selection in (None, "all") else (selection,)
    count = 0
    for style in styles:
        for commit, line in catalog_lines(style, local):
            item = json.loads(line, object_pairs_hook=unique_keys)
            require(item.get("style") == style, f"Unexpected style in {style} catalog")
            if args.command == "show":
                if item["id"] == args.id:
                    show_manifest(item, commit)
                    return
            else:
                terms = " ".join([style, item["name"], item["summary"], item["path"], item["file"],
                                  item["verification"], *item["tags"]]).casefold()
                if not all(term.casefold() in terms for term in args.terms):
                    continue
                print(line.rstrip())
                count += 1
                if count == args.limit:
                    return
    if args.command == "show":
        raise ValueError(f"Unknown ID: {selection}/{args.id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("add", help="Create one new package and rebuild the catalog")
    create.add_argument("category")
    create.add_argument("id")
    for field in FIELDS:
        create.add_argument("--" + field, required=field in ("name", "summary"))
    create.add_argument("--tags", nargs="+", required=True)
    create.add_argument("--size", type=float, nargs=3, metavar=("X", "Y", "Z"))
    create.add_argument("--verification", choices=CHECKS, default="unverified")
    create.add_argument("--source", type=Path, help="Blender file")
    create.add_argument("--export", type=Path, help=", ".join(FORMATS))
    create.add_argument("--preview", type=Path, help=", ".join(PREVIEWS))
    create.add_argument("--texture", type=Path, action="append", help="Repeat per texture")
    search = commands.add_parser("find", help="Print matching catalog lines")
    search.add_argument("terms", nargs="*")
    search.add_argument("--limit", type=int, default=10)
    search.add_argument("--style", choices=(*STYLES, "all"),
                        help="Default: all on main, current style on a style branch")
    show = commands.add_parser("show", help="Print one manifest")
    show.add_argument("id")
    show.add_argument("--style", choices=STYLES, help="Required on main")
    commands.add_parser("index", help="Validate packages and regenerate catalog.jsonl")
    check = commands.add_parser("check", help="Validate without changing files")
    check.add_argument("--staged", nargs="+", metavar="ID", help="Verify staged scope and revisions")
    args = parser.parse_args()
    try:
        style = checkout_style()
        if args.command in ("add", "index") or getattr(args, "staged", None):
            require(style, "Choose a style checkout first: studs, lowpoly or real")
        if args.command == "add":
            add(args, style)
        elif args.command in ("find", "show"):
            if args.command == "find":
                require(args.limit > 0, "Limit must be positive")
            query(args, style)
        else:
            records = scan(style)
            if args.command == "index":
                write_catalog(records)
            else:
                check_catalog(records)
                if args.staged:
                    check_staged(records, set(args.staged), style)
            print(f"{style or 'main'}: {len(records)} assets, catalog OK")
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
