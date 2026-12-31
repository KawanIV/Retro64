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
from optimize import apply_to as apply_optimization, MANIFEST as OPTIMIZATION_MANIFEST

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
    Never blanket-ignore Git failures; allow only this disabled subtree.
    """
    entries = git(path, "ls-files", "--stage", "-z")
    selected, excluded = [], []
    skip_rsp = name == "next" and "HAVE_PARALLEL_RSP=0" in SOURCES[name]["flags"]
    for item in entries.split("\0"):
        if not item:
            continue
        fields, rel = item.split("\t", 1)
        mode, oid, stage = fields.split()
        if mode != "160000":
            continue
        if stage != "0":
            raise RuntimeError(f"Unmerged submodule entry: {rel}")
        if skip_rsp and (rel == "mupen64plus-rsp-paraLLEl" or
                         rel.startswith("mupen64plus-rsp-paraLLEl/")):
            excluded.append({"path": rel, "commit": oid,
                             "reason": "HAVE_PARALLEL_RSP=0"})
        else:
            selected.append(rel)
    for item in excluded:
        print(f"Skipping disabled ParaLLEl-RSP gitlink: {item['path']}", flush=True)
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


def build_variant(jobs, lock, offline, optimized=False, instrumented=False):
    spec = SOURCES["next"]
    source = source_for("next", lock, offline)
    commit = lock["next"]["commit"]
    patches = ([OPTIMIZATION_MANIFEST] if optimized else []) + ([INSTRUMENTATION_MANIFEST] if instrumented else [])
    for manifest in patches:
        patch = json.loads(manifest.read_text())
        if commit != patch["commit"]:
            raise RuntimeError("Variant requires the exact baseline revision: " + patch["commit"])
    variant = "optimized-instrumented" if optimized and instrumented else ("optimized" if optimized else "instrumented")
    output = {"optimized": "retro64_libretro.so",
              "instrumented": "retro64_instrumented_libretro.so",
              "optimized-instrumented": "retro64_optimized_instrumented_libretro.so"}[variant]
    if lock["next"]["submodules"]:
        raise RuntimeError("Variant export expects no initialized required submodules.")
    with tempfile.TemporaryDirectory(prefix="retro64-" + variant + "-", dir=UPSTREAM) as tmp:
        tmp = Path(tmp)
        tree = tmp / "source"
        tree.mkdir()
        archive = tmp / "source.tar"
        run(["git", "archive", "--format=tar", "-o", str(archive), commit], cwd=source)
        run(["tar", "-xf", str(archive), "-C", str(tree)])
        if optimized:
            apply_optimization(tree, commit)
        if instrumented:
            apply_to(tree, commit)
        opts = ["platform=unix", *spec["flags"], "GIT_VERSION=" + commit[:7]]
        binary = compile_core(tree, spec, opts, jobs, variant)
        dest = DIST / output
        shutil.copy2(binary, dest)
        return {"sha256": sha256(dest), "commit": commit, "make_args": opts,
                "binary": dest.name, "variant": variant,
                "optimization_patch_sha256": sha256(OPTIMIZATION_MANIFEST) if optimized else None,
                "instrumentation_patch_sha256": sha256(INSTRUMENTATION_MANIFEST) if instrumented else None}



def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--target", choices=["all", "next", "parallel", "profiler", "instrumented", "optimized", "optimized-instrumented", "comparison"], default="all")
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
    names = ["next", "parallel"] if a.target == "all" else (["next"] if a.target == "comparison" else ([] if a.target in {"profiler", "instrumented", "optimized", "optimized-instrumented"} else [a.target]))
    for name in names:
        manifest[name] = build_core(name, a.jobs, lock, a.offline)
        manifest[name]["compiler"] = manifest["compiler"]
        write_json(manifest_path, manifest)
    for target, key, opt, ins in [
        ("optimized", "retro64", True, False),
        ("instrumented", "instrumented", False, True),
        ("optimized-instrumented", "optimized-instrumented", True, True),
    ]:
        if a.target in {"all", target} or (a.target == "comparison" and target == "optimized"):
            manifest[key] = build_variant(a.jobs, lock, a.offline, optimized=opt, instrumented=ins)
            manifest[key]["compiler"] = manifest["compiler"]
            write_json(manifest_path, manifest)
    write_json(manifest_path, manifest)
    print("Build complete:", DIST)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        sys.exit(f"Retro64 build failed: {e}")
