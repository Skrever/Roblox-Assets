# Roblox Assets

Choose a visual style first. Each Git branch owns a separate catalog. The same model ID can have a different version in each style.

| Branch | Look | Index |
| --- | --- | --- |
| [`studs`](https://github.com/Skrever/Roblox-Assets/tree/studs) | Classic Roblox blocks and wedges, visible studs or Universal surfaces | [Studs catalog](https://github.com/Skrever/Roblox-Assets/blob/studs/catalog.jsonl) |
| [`lowpoly`](https://github.com/Skrever/Roblox-Assets/tree/lowpoly) | Stylized silhouettes, simple facets and deliberate color blocks | [Low-poly catalog](https://github.com/Skrever/Roblox-Assets/blob/lowpoly/catalog.jsonl) |
| [`real`](https://github.com/Skrever/Roblox-Assets/tree/real) | Realistic proportions, material detail and surface response | [Realistic catalog](https://github.com/Skrever/Roblox-Assets/blob/real/catalog.jsonl) |

## Search from main

Use Python 3.9+ and Git. A sparse clone can search the catalogs and inspect individual manifests before fetching any models.

```sh
git clone --filter=blob:none --sparse git@github.com:Skrever/Roblox-Assets.git
cd Roblox-Assets
git sparse-checkout set tools
python3 tools/assets.py find pine --limit 5
python3 tools/assets.py find pine --style lowpoly
```

On an existing clone, run `git fetch origin` for current results. Search matches all words across ID, style, category, description, tags and format. The limit applies across branches. Example using a matching ID and path from the results:

```sh
python3 tools/assets.py show snow-pine --style lowpoly
git switch lowpoly
git sparse-checkout add assets/nature/snow-pine
```

On a style branch, `find` defaults to its working catalog. Use `--style all` for a wider search. An empty style catalog means no models are available there yet.

## Contribute

Read [AGENTS.md](AGENTS.md) and [the package guide](assets/README.md). Use a full checkout of the chosen style for edits. Each branch has its own `STYLE`, `catalog.jsonl` and `assets/` tree. Keep `main` for shared tools and rules. Its empty catalog is unused.

Run `python3 tools/assets.py check` to validate the current checkout or `python3 -m unittest discover -s tests` for the offline tests. The tools never commit, push or upload to Roblox.
