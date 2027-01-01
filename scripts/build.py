#!/usr/bin/env python3
"""Fetch locked sources, compile two upstream baselines, and prepare local core."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from instrument import apply_to, MANIFEST as INSTRUMENTATION_MANIFEST
from optimize import (apply_to as apply_optimization, MANIFEST as OPTIMIZATION_MANIFEST,
                      GEOMETRY_MANIFEST, SHADER_MANIFEST, NEW_MANIFESTS, BASE_GROUPS, ADVANCED_GROUPS, DEEP_GROUPS, NEXT_GROUPS, FINAL_GROUPS, apply_many)

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream"
DIST = ROOT / "dist"
LOCK = ROOT / "sources.lock.json"
SOURCES = {
    "next": {
        "url": "https://github.com/libretro/mupen64plus-libretro-nx.git",
        "branch": "develop",
        "binary": "mupen64plus_next_libretro.so",
        "flags": ["WITH_DYNAREC=x86_64", "HAVE_PARALLEL_RDP=0",
                  "HAVE_PARALLEL_RSP=0", "HAVE_THR_AL=1", "LLE=1"],
    },
    "parallel": {
        "url": "https://github.com/libretro/parallel-n64.git",
        "branch": "master",
        "binary": "parallel_n64_libretro.so",
        "flags": ["WITH_DYNAREC=x86_64", "HAVE_PARALLEL=0",
                  "HAVE_PARALLEL_RSP=0", "HAVE_GLIDE64=1",
                  "HAVE_GLN64=1", "HAVE_RICE=1"],
    },
}


def run(args, cwd=ROOT, capture=False):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def git(path, *args):
    return run(["git", *args], cwd=path, capture=True).strip()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sync_submodules(path, name, offline):
    """Initialize only gitlinks required by the selected build.

    Mupen64Plus-Next's disabled ParaLLEl-RSP subtree contains a gitlink
    (lightning/gnulib) without a .gitmodules URL in some upstream revisions.
    The libretro Makefile compiles checked-in generated Lightning sources;
    it does not run the autotools bootstrap that requires gnulib.
    Ignore only this exact gitlink; do not skip other RSP dependencies.
    """
    entries = git(path, "ls-files", "--stage", "-z")
    selected, excluded = [], []
    for item in entries.split("\0"):
        if not item:
            continue
        fields, rel = item.split("\t", 1)
        mode, oid, stage = fields.split()
        if mode != "160000":
            continue
        if stage != "0":
            raise RuntimeError(f"Unmerged submodule entry: {rel}")
        if name == "next" and rel == "mupen64plus-rsp-paraLLEl/lightning/gnulib":
            excluded.append({"path": rel, "commit": oid,
                             "reason": "Not used by checked-in Lightning libretro build"})
        else:
            selected.append(rel)
    for item in excluded:
        print(f"Skipping unused Lightning bootstrap gitlink: {item['path']}", flush=True)
    # With no required gitlinks, an unqualified git submodule command would
    # accidentally process the skipped orphan again.
    if not selected:
        return [], excluded

    args = ["git", "submodule", "update", "--init", "--recursive"]
    if offline:
        args.append("--no-fetch")
        status = git(path, "submodule", "status", "--recursive", "--", *selected)
        if any(line.startswith("-") for line in status.splitlines()):
            raise RuntimeError("Offline mode requires initialized required submodules.")
    run([*args, "--", *selected], cwd=path)
    status = git(path, "submodule", "status", "--recursive", "--", *selected)
    if any(line.startswith(("-", "+", "U")) for line in status.splitlines()):
        raise RuntimeError("Required submodules are missing or not at recorded gitlinks.")
    return status.splitlines(), excluded


def source_for(name, lock, offline):
    spec = SOURCES[name]
    path = UPSTREAM / name
    saved = lock.get(name)
    if saved is not None:
        if (saved.get("url") != spec["url"] or
                not re.fullmatch(r"[0-9a-f]{40}", saved.get("commit", ""))):
            raise RuntimeError(f"Invalid source lock for {name}")
    if not path.exists():
        if offline:
            raise RuntimeError(f"{path} missing; run once with network access.")
        with tempfile.TemporaryDirectory(dir=UPSTREAM) as tmp:
            checkout = Path(tmp) / "repo"
            run(["git", "clone", "--depth", "1", "--branch", spec["branch"],
                 spec["url"], str(checkout)])
            if saved and git(checkout, "rev-parse", "HEAD") != saved["commit"]:
                run(["git", "fetch", "--depth", "1", "origin", saved["commit"]], cwd=checkout)
                run(["git", "checkout", "--detach", saved["commit"]], cwd=checkout)
            checkout.rename(path)
    if git(path, "remote", "get-url", "origin") != spec["url"]:
        raise RuntimeError(f"Unexpected Git origin at {path}")
    if git(path, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError(f"Tracked source changes in {path}; preserve and review manually.")
    current = git(path, "rev-parse", "HEAD")
    if saved and current != saved["commit"]:
        raise RuntimeError(f"{name} differs from lock; expected {saved['commit']}, got {current}.")
    status, excluded = sync_submodules(path, name, offline)
    lock[name] = {"url": spec["url"], "branch": spec["branch"], "commit": current,
                  "submodules": status, "excluded_submodules": excluded}
    write_json(LOCK, lock)
    return path


def check_core(path):
    # ELF64 little-endian x86-64 shared object; then require Libretro ABI symbols.
    with path.open("rb") as f:
        h = f.read(20)
    if (h[:6] != bytes.fromhex("7f454c460201") or
            int.from_bytes(h[16:18], "little") != 3 or
            int.from_bytes(h[18:20], "little") != 62):
        raise RuntimeError(f"Unexpected ELF architecture/type: {path}")
    syms = run(["nm", "-D", "--defined-only", str(path)], capture=True)
    names = {line.split()[-1].split("@")[0] for line in syms.splitlines() if line.split()}
    required = {"retro_api_version", "retro_init", "retro_run", "retro_load_game",
                "retro_set_environment", "retro_get_system_info", "retro_get_system_av_info",
                "retro_deinit", "retro_serialize", "retro_unserialize"}
    if not required.issubset(names):
        raise RuntimeError(f"Missing ABI exports: {required - names}")


def compile_core(path, spec, opts, jobs, log_name):
    run(["make", "clean", *opts], cwd=path)
    log_path = DIST / f"{log_name}_build.log"
    command = ["make", f"-j{jobs}", *opts]
    print("+", " ".join(command), f"(log: {log_path})", flush=True)
    with log_path.open("w") as log:
        p = subprocess.Popen(command, cwd=path, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace")
        for line in p.stdout:
            log.write(line)
            sys.stdout.write(line)
        if p.wait():
            raise RuntimeError(f"Compilation failed: {log_path}")
    binary = path / spec["binary"]
    if not binary.is_file():
        # Some upstream branches use alternate spelling. Require a unique core.
        matches = list(path.glob("*_libretro.so"))
        if len(matches) != 1:
            raise RuntimeError(f"Core output not uniquely identified: {matches}")
        binary = matches[0]
    check_core(binary)
    return binary


def build_core(name, jobs, lock, offline):
    spec = SOURCES[name]
    path = source_for(name, lock, offline)
    opts = ["platform=unix", *spec["flags"]]
    binary = compile_core(path, spec, opts, jobs, name)
    baseline = DIST / spec["binary"]
    shutil.copy2(binary, baseline)
    return {"sha256": sha256(baseline), "commit": lock[name]["commit"],
            "make_args": opts, "binary": baseline.name}


# Variant names and patch sets are deliberately explicit: 0.1.4 is a
# separately reproducible reference, not a copy of a potentially stale file.
VARIANTS = {
    "reference-014": ("reference-014", "retro64_014_libretro.so", True, False, False, False),
    "geometry": ("geometry", "retro64_geometry_libretro.so", True, True, False, False),
    "shader": ("shader", "retro64_shader_libretro.so", True, False, True, False),
    "reference-015": ("reference-015", "retro64_015_libretro.so", True, True, True, False),
    "reference-020": ("reference-020", "retro64_020_libretro.so", True, False, False, False),
    "optimized": ("retro64", "retro64_libretro.so", True, False, False, False),
    "audio020": ("audio020", "retro64_audio020_libretro.so", True, False, False, False),
    "jit020": ("jit020", "retro64_jit020_libretro.so", True, False, False, False),
    "graphics020": ("graphics020", "retro64_graphics020_libretro.so", True, False, False, False),
    **{k + "030": (k + "030", "retro64_" + k + "030_libretro.so", True, False, False, False) for k in ADVANCED_GROUPS},
    "reference-030": ("reference-030", "retro64_030_libretro.so", True, False, False, False),
    **{k: (k, "retro64_" + k + "_libretro.so", True, False, False, False) for k in DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS},
    **{"without-" + k: ("without-" + k, "retro64_without_" + k + "_libretro.so", True, False, False, False) for k in NEXT_GROUPS},
    "reference-060": ("reference-060", "retro64_060_libretro.so", True, False, False, False),
    "experimental-080": ("experimental-080", "retro64_080_experimental_libretro.so", True, False, False, False),
    "reference-050": ("reference-050", "retro64_050_libretro.so", True, False, False, False),
    "reference-rsp": ("reference-rsp", "retro64_rsp_reference_libretro.so", False, False, False, False),
    "safe-cpu": ("safe-cpu", "retro64_safe_libretro.so", True, False, False, False),
    "reference-072": ("reference-072", "retro64_072_libretro.so", True, False, False, False),
    "reference-072-eager": ("reference-072-eager", "retro64_072_eager_libretro.so", True, False, False, False),
    "reference-071": ("reference-071", "retro64_071_libretro.so", True, False, False, False),
    "reference-060-eager": ("reference-060-eager", "retro64_060_eager_libretro.so", True, False, False, False),
    "ssa-eager": ("ssa-eager", "retro64_ssa_eager_libretro.so", True, False, False, False),
    "adaptive-cpu": ("adaptive-cpu", "retro64_adaptive_libretro.so", True, False, False, False),
    "optimized-rsp": ("optimized-rsp", "retro64_rsp_libretro.so", True, False, False, False),
    "reference-040": ("reference-040", "retro64_040_libretro.so", True, False, False, False),
    "optimized-lto": ("optimized-lto", "retro64_lto_libretro.so", True, False, False, False),
    "instrumented": ("instrumented", "retro64_instrumented_libretro.so", False, False, False, True),
    "reference-014-instrumented": ("reference-014-instrumented", "retro64_014_instrumented_libretro.so", True, False, False, True),
    "optimized-instrumented": ("optimized-instrumented", "retro64_optimized_instrumented_libretro.so", True, False, False, True),
    "candidate-fbconv": ("candidate-fbconv", "retro64_fbconv_libretro.so", True, False, False, False),
    "without-gl-state-instrumented": ("without-gl-state-instrumented", "retro64_without_gl_state_instrumented_libretro.so", False, False, False, True),
}


NEW_GROUPS = {v: BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS for v in ("optimized", "optimized-instrumented", "optimized-lto", "optimized-rsp", "adaptive-cpu", "safe-cpu", "ssa-eager")}
NEW_GROUPS.update({k + "020": (k,) for k in BASE_GROUPS})
NEW_GROUPS["reference-020"] = BASE_GROUPS
NEW_GROUPS["reference-030"] = BASE_GROUPS + ADVANCED_GROUPS
NEW_GROUPS.update({k: BASE_GROUPS + ADVANCED_GROUPS + (k,) for k in DEEP_GROUPS})
NEW_GROUPS["reference-040"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS
NEW_GROUPS.update({k: BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + (k,) for k in NEXT_GROUPS})
NEW_GROUPS["reference-071"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + tuple(k for k in FINAL_GROUPS if k not in ("ssa072","ssa080"))
NEW_GROUPS["reference-060-eager"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + tuple(k for k in FINAL_GROUPS if k not in ("ssa070","ssa071","ssa072","ssa080"))
NEW_GROUPS["reference-072"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + tuple(k for k in FINAL_GROUPS if k!="ssa080")
NEW_GROUPS["reference-072-eager"] = NEW_GROUPS["reference-072"]
NEW_GROUPS["reference-060"] = NEW_GROUPS["reference-060-eager"]
NEW_GROUPS["experimental-080"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS

NEW_GROUPS["reference-050"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS
# Recovery branch: the default core is exactly the historical 0.5.0 patch stack.
for variant in ("optimized", "optimized-instrumented", "optimized-lto", "optimized-rsp"):
    NEW_GROUPS[variant] = NEW_GROUPS["reference-050"]
NEW_GROUPS["without-gl-state-instrumented"] = NEW_GROUPS["optimized-instrumented"]
NEW_GROUPS["candidate-fbconv"] = NEW_GROUPS["optimized"] + ("fbconv051",)
for omitted in NEXT_GROUPS:
    NEW_GROUPS["without-" + omitted] = tuple(k for k in NEW_GROUPS["reference-050"] if k != omitted)

NEW_GROUPS.update({k: BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + (k,) for k in FINAL_GROUPS})
NEW_GROUPS["ssa060"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + ("hot060","region060","ssa060")
NEW_GROUPS["ssa070"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + ("hot060","region060","ssa060","ssa070")
NEW_GROUPS["ssa071"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + ("hot060","region060","ssa060","ssa070","ssa071")
NEW_GROUPS["ssa072"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + ("hot060","region060","ssa060","ssa070","ssa071","ssa072")
NEW_GROUPS["ssa080"] = NEW_GROUPS["ssa072"] + ("ssa080",)
NEW_GROUPS["region060"] = BASE_GROUPS + ADVANCED_GROUPS + DEEP_GROUPS + NEXT_GROUPS + ("hot060","region060")
NEW_GROUPS.update({k + "030": BASE_GROUPS + (k,) for k in ADVANCED_GROUPS})


def variant_args(variant, commit):
    """Canonical flags shared by build and benchmark manifest verification."""
    opts = ["platform=unix", *SOURCES["next"]["flags"], "GIT_VERSION=" + commit[:7]]
    if variant in ("experimental-080", "optimized-rsp", "reference-rsp", "tier060", "adaptive-cpu", "safe-cpu", "ssa-eager", "reference-060", "reference-072", "reference-072-eager", "reference-071", "reference-060-eager"):
        opts[opts.index("HAVE_PARALLEL_RSP=0")] = "HAVE_PARALLEL_RSP=1"
    if variant in ("experimental-080","adaptive-cpu","hot060","region060","ssa060","ssa070","ssa071","ssa072","ssa080","reference-060","reference-072","reference-071"):
        opts.append("R64_EXTRA_FLAGS=-DRETRO64_ADAPTIVE_CPU")
    elif variant in ("ssa-eager","reference-072-eager","reference-060-eager"):
        opts.append("R64_EXTRA_FLAGS=-DRETRO64_ADAPTIVE_CPU -DRETRO64_SSA_EAGER")
    if variant == "optimized-lto":
        opts.append("HAVE_LTCG=1")
    return opts


def build_variant(jobs, lock, offline, variant):
    _, output, opt, geo, shader, ins = VARIANTS[variant]
    spec = SOURCES["next"]
    source = source_for("next", lock, offline)
    commit = lock["next"]["commit"]
    patches = ([OPTIMIZATION_MANIFEST] if opt else []) + ([GEOMETRY_MANIFEST] if geo else []) + ([SHADER_MANIFEST] if shader else [])
    patches += [NEW_MANIFESTS[k] for k in NEW_GROUPS.get(variant, ())]
    for manifest in patches + ([INSTRUMENTATION_MANIFEST] if ins else []):
        patch = json.loads(manifest.read_text())
        if commit != patch["commit"]:
            raise RuntimeError("Variant requires the exact baseline revision: " + patch["commit"])
    if lock["next"]["submodules"]:
        raise RuntimeError("Variant export expects no initialized required submodules.")
    with tempfile.TemporaryDirectory(prefix="retro64-" + variant + "-", dir=UPSTREAM) as tmp:
        tmp = Path(tmp)
        tree = tmp / "source"
        tree.mkdir()
        archive = tmp / "source.tar"
        run(["git", "archive", "--format=tar", "-o", str(archive), commit], cwd=source)
        run(["tar", "-xf", str(archive), "-C", str(tree)])
        apply_many(tree, commit, patches + ([INSTRUMENTATION_MANIFEST] if ins else []))
        if ins:
            dest = tree / "retro64_instrumentation"
            dest.mkdir()
            for name in ("retro64_metrics.c", "retro64_metrics.h"):
                shutil.copy2(ROOT / "instrumentation" / name, dest / name)
        opts = variant_args(variant, commit)
        binary = compile_core(tree, spec, opts, jobs, variant)
        dest = DIST / output
        shutil.copy2(binary, dest)
        return {"sha256": sha256(dest), "commit": commit, "make_args": opts,
                "binary": dest.name, "variant": variant,
                "retro64_version": ("0.5.1-candidate" if variant == "candidate-fbconv" else "0.8.0" if "ssa080" in NEW_GROUPS.get(variant, ()) else "0.7.2" if "ssa072" in NEW_GROUPS.get(variant, ()) else "0.7.1" if "ssa071" in NEW_GROUPS.get(variant, ()) else "0.7.0" if "ssa070" in NEW_GROUPS.get(variant, ()) else "0.6.0" if any(k in FINAL_GROUPS for k in NEW_GROUPS.get(variant, ())) else "0.5.0" if any(k in NEXT_GROUPS for k in NEW_GROUPS.get(variant, ())) else "0.4.0" if any(k in DEEP_GROUPS for k in NEW_GROUPS.get(variant, ())) else "0.3.0" if any(k in ADVANCED_GROUPS for k in NEW_GROUPS.get(variant, ())) else "0.2.0") if variant in NEW_GROUPS else ("0.1.5" if geo or shader else ("0.1.4" if opt else "0.1.3")),
                **{k + "_patch_sha256": sha256(v) if k in NEW_GROUPS.get(variant, ()) else None for k,v in NEW_MANIFESTS.items()},
                "optimization_patch_sha256": sha256(OPTIMIZATION_MANIFEST) if opt else None,
                "geometry_patch_sha256": sha256(GEOMETRY_MANIFEST) if geo else None,
                "shader_patch_sha256": sha256(SHADER_MANIFEST) if shader else None,
                "instrumentation_patch_sha256": sha256(INSTRUMENTATION_MANIFEST) if ins else None}



def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--target", choices=["all", "next", "parallel", "profiler", "comparison", "comparison-051", "isolation", "legacy-isolation", "diagnostics", "rsp-comparison", "recovery", "recovery-ablation", *VARIANTS], default="comparison-051")
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    if not 1 <= a.jobs <= 128:
        p.error("--jobs must be 1..128")
    if platform.machine() not in {"x86_64", "AMD64"} or platform.system() != "Linux":
        p.error("Linux x86-64 required; use Docker on Windows.")
    UPSTREAM.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    run(["make", "-C", "profiler"])
    check_core(DIST / "retro64_profiler_libretro.so")
    manifest_path = DIST / "build-manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest["profiler_sha256"] = sha256(DIST / "retro64_profiler_libretro.so")
    manifest["compiler"] = run(["gcc", "--version"], capture=True).splitlines()[0]
    names = ["next", "parallel"] if a.target == "all" else ([a.target] if a.target in SOURCES else (["next"] if a.target in ("comparison", "comparison-051", "recovery") else []))
    for name in names:
        manifest[name] = build_core(name, a.jobs, lock, a.offline)
        manifest[name]["compiler"] = manifest["compiler"]
        write_json(manifest_path, manifest)
    targets = {
        "all": ["optimized", "candidate-fbconv"],
        "comparison-051": ["optimized", "candidate-fbconv"],
        "comparison": ["optimized"],
        "recovery": ["optimized", "reference-060", "reference-072"],
        "recovery-ablation": ["without-" + k for k in NEXT_GROUPS],
        "isolation": ["reference-050", *FINAL_GROUPS, "optimized"],
        "legacy-isolation": ["reference-014", "geometry", "shader", "reference-015"],
        "diagnostics": ["instrumented", "optimized-instrumented"],
        "rsp-comparison": ["reference-rsp", "optimized-rsp"],
    }.get(a.target, [a.target] if a.target in VARIANTS else [])
    for target in targets:
        key = VARIANTS[target][0]
        manifest[key] = build_variant(a.jobs, lock, a.offline, target)
        manifest[key]["compiler"] = manifest["compiler"]
        write_json(manifest_path, manifest)
    write_json(manifest_path, manifest)
    print("Build complete:", DIST)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        sys.exit(f"Retro64 build failed: {e}")
