#!/usr/bin/env python3
"""Apply Retro64 0.1.4 source optimizations only to the exact upstream snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "optimization" / "edits.json"


def apply_to(tree, commit):
    manifest = json.loads(MANIFEST.read_text())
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
    a = p.parse_args()
    apply_to(a.tree, a.commit)
