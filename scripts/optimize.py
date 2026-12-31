#!/usr/bin/env python3
"""Apply Retro64 revision-locked source optimizations only to the exact upstream snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "optimization" / "edits.json"


GEOMETRY_MANIFEST = MANIFEST.with_name("geometry.json")
SHADER_MANIFEST = MANIFEST.with_name("shader.json")


def apply_to(tree, commit, manifest_path=MANIFEST):
    manifest = json.loads(manifest_path.read_text())
    if commit != manifest["commit"]:
        raise RuntimeError("Optimization patch revision mismatch: expected " + manifest["commit"])
    prepared = []
    for rel, spec in manifest["files"].items():
        path = tree / rel
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
            raise RuntimeError(f"Optimization source preimage mismatch: {rel}")
        text = raw.decode("utf-8")
        for edit in spec["changes"]:
            if text.count(edit["old"]) != 1:
                raise RuntimeError(f"Optimization patch anchor not unique: {rel}")
            text = text.replace(edit["old"], edit["new"], 1)
        prepared.append((path, text))
    for path, text in prepared:
        path.write_bytes(text.encode("utf-8"))
    print(f"Retro64: applied optimization patch to {len(prepared)} upstream files", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tree", type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--patch", choices=["014", "geometry", "shader"], default="014")
    a = p.parse_args()
    apply_to(a.tree, a.commit, {"014": MANIFEST, "geometry": GEOMETRY_MANIFEST, "shader": SHADER_MANIFEST}[a.patch])
