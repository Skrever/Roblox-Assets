#!/usr/bin/env python3
"""Extract one native model or prepare a local, single-model transfer manifest."""

import argparse
import json
from pathlib import Path
import re
import sys


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _name(value):
    return isinstance(value, str) and value.strip() and "\0" not in value


def _number(value):
    return type(value) in (float, int) and abs(value) <= sys.float_info.max


def _vector(value, length=3):
    return isinstance(value, list) and len(value) == length and all(map(_number, value))


def _rotation(matrix):
    if not _vector(matrix, 9) or max(map(abs, matrix)) > 1.001:
        return False
    rows = [matrix[i:i + 3] for i in (0, 3, 6)]
    for i, row in enumerate(rows):
        for j, other in enumerate(rows):
            product = sum(a * b for a, b in zip(row, other))
            if abs(product - (i == j)) >= 0.0005:
                return False
    a, b, c, d, e, f, g, h, i = matrix
    det = a * (e * i - f * h) + b * (f * g - d * i) + c * (d * h - e * g)
    return abs(det - 1) < 0.001


def validate_model(model):
    """Raise ValueError for unsupported geometry or extra project-specific data."""
    keys = {"id", "name", "pivot", "parts"}
    _check(isinstance(model, dict) and model.keys() == keys,
           "Expected one model containing only id, name, pivot and parts")
    _check(_name(model["id"]) and _name(model["name"]), "Missing model ID or name")
    _check(_vector(model["pivot"]), "Expected a three-coordinate pivot")
    _check(isinstance(model["parts"], list) and model["parts"], "Empty or invalid parts")
    required = {"name", "shape", "size", "position", "color", "surface"}
    allowed = required | {"rotation", "role", "collide", "transparency"}
    for i, part in enumerate(model["parts"]):
        at = f"parts[{i}]"
        _check(isinstance(part, dict) and required <= part.keys() <= allowed,
               f"{at} has missing or unknown fields")
        _check(_name(part["name"]) and _name(part.get("role", "body")), f"{at} invalid name or role")
        _check(part["shape"] in ("block", "wedge"), f"{at} invalid shape")
        _check(part["surface"] in ("Universal", "Studs"), f"{at} invalid surface")
        _check(_vector(part["size"]) and min(part["size"]) > 0, f"{at} invalid size")
        _check(_vector(part["position"]), f"{at} invalid position")
        _check(isinstance(part["color"], str) and re.fullmatch("[0-9A-Fa-f]{6}", part["color"]),
               f"{at} invalid color")
        _check(isinstance(part.get("collide", False), bool), f"{at} invalid collision flag")
        alpha = part.get("transparency", 0)
        _check(_number(alpha) and 0 <= alpha <= 1, f"{at} invalid transparency")
        if "rotation" in part:
            _check(_rotation(part["rotation"]), f"{at} invalid rotation")


def _extract(data, model_id):
    _check(isinstance(data, dict) and isinstance(data.get("models"), list),
           "Expected a transfer manifest with a models array")
    matches = [m for m in data["models"] if isinstance(m, dict) and m.get("id") == model_id]
    _check(len(matches) == 1, f"Expected exactly one model with ID {model_id!r}")
    model = {k: v for k, v in matches[0].items() if k != "digest"}
    validate_model(model)
    return model


def unique_keys(items):
    obj = dict(items)
    _check(len(items) == len(obj), "Duplicate JSON key")
    return obj


def _prepare(model, args):
    validate_model(model)
    _check(_name(args.batch) and all(map(_name, args.destination)), "Invalid batch or destination")
    _check(1 <= args.revision < 2**53, "Revision must be between 1 and 2^53 - 1")
    data = {"batch_id": args.batch, "destination": args.destination,
            "revision": args.revision, "models": [model]}
    if args.place_id is not None:
        _check(0 <= args.place_id < 2**53, "Place ID must be between 0 and 2^53 - 1")
        data["place_id"] = args.place_id
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    extract = commands.add_parser("extract", help="select one model by exact ID")
    extract.add_argument("source", metavar="MANIFEST", type=Path)
    extract.add_argument("model_id", metavar="MODEL_ID")
    extract.add_argument("out", metavar="OUT", type=Path)
    prepare = commands.add_parser("prepare", help="set the receiving project's import context")
    prepare.add_argument("source", metavar="MODEL", type=Path)
    prepare.add_argument("out", metavar="OUT", type=Path)
    prepare.add_argument("--batch", required=True)
    prepare.add_argument("--revision", required=True, type=int)
    prepare.add_argument("--destination", required=True, nargs="+")
    prepare.add_argument("--place-id", type=int)
    args = cli.parse_args()
    try:
        data = json.loads(args.source.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        result = _extract(data, args.model_id) if args.action == "extract" else _prepare(data, args)
        payload = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        encoded = (payload + "\n").encode("utf-8")
        with args.out.open("xb") as out:
            out.write(encoded)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
