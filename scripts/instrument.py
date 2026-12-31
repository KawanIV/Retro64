#!/usr/bin/env python3
"""Apply revision-locked diagnostic hooks to a disposable upstream export."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ASSETS = Path(__file__).resolve().parents[1] / "instrumentation"
MANIFEST = ASSETS / "edits.json"


def apply_to(tree, commit):
    manifest = json.loads(MANIFEST.read_text())
    if commit != manifest["commit"]:
        raise RuntimeError("Diagnostic patch revision mismatch: expected "
                           + manifest["commit"] + ", got " + commit)
    prepared = []
    for rel, spec in manifest["files"].items():
        path = tree / rel
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
            raise RuntimeError(f"Source preimage mismatch: {rel}")
        text = raw.decode("utf-8")
        # Never partially apply to mismatched sources.
        for edit in spec["changes"]:
            if text.count(edit["old"]) != 1:
                raise RuntimeError(f"Patch anchor not unique: {rel}")
            text = text.replace(edit["old"],edit["new"],1)
        prepared.append((path,text))
    dest = tree / "retro64_instrumentation"
    if dest.exists():
        raise RuntimeError("Instrumented tree already exists; use a fresh export.")
    dest.mkdir()
    for name in ("retro64_metrics.c","retro64_metrics.h"):
        shutil.copy2(ASSETS / name,dest / name)
    for path,text in prepared:
        path.write_bytes(text.encode("utf-8"))
    print(f"Retro64: applied diagnostic patch to {len(prepared)} upstream files",flush=True)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("tree",type=Path)
    p.add_argument("--commit",required=True)
    a=p.parse_args()
    apply_to(a.tree,a.commit)
