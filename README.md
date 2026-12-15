# Roblox Assets

Reusable Blender models, mesh exports and native parts for Roblox. Start with [AGENTS.md](AGENTS.md) for the repository rules and [the package guide](assets/README.md) to add a model.

## Search without fetching the models

```sh
git clone --filter=blob:none --sparse git@github.com:Skrever/Roblox-Assets.git
cd Roblox-Assets
git sparse-checkout set tools
python3 tools/assets.py find pine --limit 5
```

Search [the index](catalog.jsonl) by ID, category, description, tag or format. An empty index means no models have been added. Use a matching path and ID in place of the example below.

```sh
git sparse-checkout add assets/nature/snow-pine
python3 tools/assets.py show snow-pine
```

The manifest lists the available files and integration notes. For a full checkout before contributing, run `git sparse-checkout disable`.

## Maintain the library

Run `python3 tools/assets.py check` to validate the asset tree and catalog. Run `python3 -m unittest discover -s tests` for the offline tests. The tools use Python 3.9+ and the standard library. They never commit, push or upload to Roblox.
