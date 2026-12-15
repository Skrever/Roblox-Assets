# Working in Skrever/Roblox-Assets

Choose one Git branch per visual style. Keep game code, place files and deployment settings in the game repository.

| Branch | Choose it for |
| --- | --- |
| `studs` | Block-built Roblox models with Studs or Universal surfaces |
| `lowpoly` | Stylized shapes, visible facets and simplified materials |
| `real` | Lifelike proportions and realistic materials |

Use the intended look, independent of file extension or polygon count. Follow the user's stated style. Clarify ambiguous cases together with the publication choice.

## Find a model

From the repository root with Python 3.9+ and Git, use the following examples with your own terms and IDs.

```sh
git fetch origin
python3 tools/assets.py find winter lamp --style studs --limit 5
python3 tools/assets.py show winter-lamp --style studs
```

- On `main`, `find` searches all three branches and `show` requires a style. On a style branch the default is its working catalog. Select another style or `--style all` for wider searches. Other branches use fetched `origin/<style>` refs.
- Read one matching manifest. Switch to its style before opening `path/file` from the hit. For [sparse clones](README.md), fetch the selected directory first. A `.blend` hit needs export. See [native parts](docs/parts.md) for `.parts.json`.
- Check size in studs, pivot, collision, dependencies and verification. Missing data is unknown. Review embedded content. Record style, ID and commit for reproducible builds.

## Publish approved models

1. Ask once per finished Blender batch which models and files to publish, grouped by style, unless already decided. Silence means local only. GitHub approval does not include publishing to Roblox.
2. Use a clean full checkout of each selected `origin/<style>` separately. Verify both remote URLs, the current branch and matching `STYLE`. Run `python3 tools/assets.py check`.
3. Follow [the package guide](assets/README.md). Use `add` for new IDs. Replacements require specific approval and a revision bump. Run `index` after manual edits.
4. Stage only approved folders and the branch catalog. Example for `studs`:

```sh
git add -- assets/props/winter-lamp catalog.jsonl
python3 tools/assets.py check --staged winter-lamp
git diff --cached --check
git diff --cached --stat
```

Pass every approved ID on that branch to `--staged`. Inspect the files and diff. Push one reviewed commit per style to the matching branch and verify each remote SHA.

## Boundaries

Keep `main` for shared rules and tools. Keep `STYLE` fixed. Never merge style branches into each other or into `main`. Apply shared tooling changes from `main` separately. Get approval for removals, moves, new formats or rule changes. Never force-push, rewrite history or include unrelated work, secrets, backups, project data or unapproved third-party content.
