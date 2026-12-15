# Native parts

`model.parts.json` holds one model. Keep its native `id` stable across revisions.
It can differ from the repository slug, e.g. `winter-73` for `winter-lamp`.

## Reuse in a game

From the repository root, prepare a **local** manifest for your project's importer.
Use actual destination names below Workspace and add `--place-id N` for a known place.

```sh
python3 tools/parts.py prepare assets/props/winter-lamp/model.parts.json ../local.json \
  --batch street --revision 1 --destination Scenery "Town Square"
```

The output contains `batch_id`, `revision`, `destination`, optional `place_id` and
`models` with a single entry. Keep the batch stable and increase its revision on
updates. Check destination and ID conflicts before replacing any existing model.
Both commands only write a new JSON file. Studio import is a separate step.

## Read the geometry directly

- Each model has `id`, `name`, `pivot` and a nonempty `parts` array. Use studs and Y up.
- Each part has `name`, `shape` (`block` or `wedge`), positive XYZ `size`, and XYZ
  `position` relative to the pivot. Add the offset to your chosen pivot.
  Optional `rotation` is a right-handed 3×3 matrix in row order, default identity.
- Use anchored Plastic parts. Apply six-digit sRGB hex `color` and the same
  `surface` (`Studs` or `Universal`) to all six faces. Optional fields default to
  `role="body"`, `collide=false` and `transparency=0` (range 0–1).

## Contribute one model

Select the exact native ID from the final transfer manifest. Review the extracted
file before packaging it. Keep the manifest and any generated commands out of Git.

```sh
python3 tools/parts.py extract ../transfer.json winter-73 ../model.parts.json
```
