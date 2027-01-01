#!/usr/bin/env python3
"""Apply Retro64 revision-locked source optimizations only to the exact upstream snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "optimization" / "edits.json"


GEOMETRY_MANIFEST = MANIFEST.with_name("geometry.json")
SHADER_MANIFEST = MANIFEST.with_name("shader.json")


BASE_GROUPS = ("audio", "jit", "graphics")
ADVANCED_GROUPS = ("dynarec", "microcode", "rspvec", "display")
DEEP_GROUPS = ("alloc040", "fastmem040", "rspaudio040", "tmem040", "ucode040")
NEXT_GROUPS = ("native050", "dynmem050", "const050", "cache050", "rsp050", "readback050")
FINAL_GROUPS = ("spill060", "fusion060", "dispatch060", "tier060", "pipeline060", "hot060", "region060", "ssa060", "ssa070", "ssa071", "ssa072", "ssa080")
NEW_MANIFESTS = {k: MANIFEST.with_name(k + ("020.json" if k in BASE_GROUPS else "030.json"))
                 for k in BASE_GROUPS + ADVANCED_GROUPS}
NEW_MANIFESTS.update({k: MANIFEST.with_name(k + ".json") for k in DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS})


NEW_MANIFESTS["fbconv051"] = MANIFEST.with_name("fbconv051.json")


def apply_many(tree, commit, manifest_paths):
    originals, prepared = {}, {}
    for manifest_path in manifest_paths:
        manifest = json.loads(manifest_path.read_text())
        if commit != manifest["commit"]:
            raise RuntimeError("Optimization patch revision mismatch: expected " + manifest["commit"])
        for rel, spec in manifest["files"].items():
            path = tree / rel
            if path not in originals:
                originals[path] = path.read_bytes()
                prepared[path] = originals[path].decode("utf-8")
            if hashlib.sha256(originals[path]).hexdigest() != spec["sha256"]:
                raise RuntimeError(f"Optimization source preimage mismatch: {rel}")
            text = prepared[path]
            for edit in spec["changes"]:
                if text.count(edit["old"]) != 1:
                    raise RuntimeError(f"Optimization patch anchor not unique: {rel}")
                text = text.replace(edit["old"], edit["new"], 1)
            prepared[path] = text
    for path, text in prepared.items():
        path.write_bytes(text.encode("utf-8"))
    print(f"Retro64: applied patches to {len(prepared)} upstream files", flush=True)


def apply_to(tree, commit, manifest_path=MANIFEST):
    apply_many(tree, commit, [manifest_path])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tree", type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--patch", choices=["014", "geometry", "shader"], default="014")
    a = p.parse_args()
    apply_to(a.tree, a.commit, {"014": MANIFEST, "geometry": GEOMETRY_MANIFEST, "shader": SHADER_MANIFEST}[a.patch])
