# Working in Skrever/Roblox-Assets

A shared model library. Keep game code, place files and deployment settings in the game repository.

## Find a model

Run from the root with Python 3.9+ and Git. No packages to install.

```sh
python3 tools/assets.py find winter lamp --limit 5
python3 tools/assets.py show winter-lamp
```

Examples use illustrative IDs. Search uses all terms, ignores case and reads only [catalog.jsonl](catalog.jsonl). Each hit gives a stable ID, category, short description, tags, verification, directory and preferred file. Open only the chosen `path/asset.json`. In a sparse clone, fetch that directory first (see [README](README.md)).

- Prefer `path/file` from the hit. A `.blend` hit needs export. Use [native parts](docs/parts.md) for `.parts.json`.
- Check size in studs, pivot, collision, dependencies and verification before placement. Missing data is unknown. Review embedded scripts before use.
- Refer to assets by ID and pin the Git commit for reproducible builds. Keep game-specific edits in your game.

## Contribute

1. Ask once per finished Blender batch which models to publish unless the user already decided. Approval covers only the named models and files. Silence means local only. GitHub permission does not include publishing to Roblox.
2. Start from a clean, current, full checkout of the intended branch (default `main`). Check both remote URLs and run `python3 tools/assets.py check`.
3. Follow [the package guide](assets/README.md). One reusable model per `assets/<category>/<id>/`. Use `add` for new IDs. Replacements require specific approval and a revision bump. Run `index` after manual edits.
4. Stage only the approved folders and generated catalog. For example, from a full checkout with one new model, run

```sh
git add -- assets/props/winter-lamp catalog.jsonl
python3 tools/assets.py check --staged winter-lamp
git diff --cached --check
git diff --cached --stat
```

Pass every approved ID to `--staged`. Inspect the actual files and diff before committing. Push only the reviewed commit to the agreed branch and verify its remote SHA.

## Boundaries

Keep IDs and paths stable. Get separate approval for removals, moves, new file formats, or changes to tools and rules. Never force-push, rewrite shared history, stage unrelated work or include secrets, project-specific data, backups, or unapproved third-party content. Resolve conflicts with the latest branch before publishing. Regenerate the catalog from manifests after a merge.
