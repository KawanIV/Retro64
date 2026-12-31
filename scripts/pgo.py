#!/usr/bin/env python3
"""Opt-in native GCC profile-guided build; never overwrites the default core."""
import argparse, hashlib, json, pathlib, platform, shutil, subprocess, sys
import build, optimize
ROOT=build.ROOT
WORK=ROOT/"upstream"/"retro64-pgo-work"
TREE=WORK/"source"
PROFILES=WORK/"profiles"
STATE=WORK/"training.json"
def fingerprint():
    manifests=[optimize.MANIFEST,*optimize.NEW_MANIFESTS.values()]
    return {"commit":json.loads(build.LOCK.read_text())["next"]["commit"],
            "patches":{p.name:build.sha256(p) for p in manifests},
            "gcc":subprocess.check_output(["gcc","--version"],text=True).splitlines()[0],
            "g++":subprocess.check_output(["g++","--version"],text=True).splitlines()[0],
            "tree":str(TREE), "profile_dir":str(PROFILES)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase",choices=["generate","use"])
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--offline",action="store_true")
    a=p.parse_args()
    if platform.system()!="Linux" or platform.machine()!="x86_64" or not 1<=a.jobs<=128:
        p.error("Linux x86-64, jobs 1..128 required")
    # Profile paths are embedded in the generated binary. Do not allow Docker,
    # relocated trees or spaces in the native Makefile path.
    if " " in str(WORK) or pathlib.Path("/.dockerenv").exists():
        p.error("Use native Ubuntu (not Docker), in a project path without spaces.")
    build.UPSTREAM.mkdir(exist_ok=True);build.DIST.mkdir(exist_ok=True)
    lock=json.loads(build.LOCK.read_text())
    src=build.source_for("next",lock,a.offline)
    if lock["next"]["submodules"]:raise RuntimeError("Unexpected required submodules")
    spec=build.SOURCES["next"]
    ident=fingerprint()
    if a.phase=="generate":
        if WORK.exists():
            p.error("Training workspace already exists. Rename it manually before starting new training.")
        WORK.mkdir();TREE.mkdir();PROFILES.mkdir()
        archive=WORK/"source.tar"
        build.run(["git","archive","--format=tar","-o",str(archive),ident["commit"]],cwd=src)
        build.run(["tar","-xf",str(archive),"-C",str(TREE)])
        archive.unlink()
        optimize.apply_many(TREE,ident["commit"],[optimize.MANIFEST,*optimize.NEW_MANIFESTS.values()])
        make=TREE/"Makefile"
        s=make.read_text()
        assert s.count("CPUOPTS += -fcommon")==1
        make.write_text(s.replace("CPUOPTS += -fcommon","CPUOPTS += -fcommon $(R64_PROFILE_FLAGS)"))
        flag=f"-fprofile-generate={PROFILES} -fprofile-update=atomic"
        label="pgo-train"
    else:
        if not STATE.is_file() or json.loads(STATE.read_text())!=ident:
            p.error("Training source/compiler/path mismatch. Generate a fresh training build.")
        if not any(PROFILES.rglob("*.gcda")):p.error("No GCC profile files; run training core and close RetroArch normally.")
        flag=f"-fprofile-use={PROFILES} -fprofile-correction -Wno-error=missing-profile"
        label="pgo-use"
    opts=["platform=unix",*spec["flags"],"GIT_VERSION="+ident["commit"][:7],
          "CC=gcc","CXX=g++","R64_PROFILE_FLAGS="+flag]
    binary=build.compile_core(TREE,spec,opts,a.jobs,label)
    dst=build.DIST/("retro64_pgo_train_libretro.so" if a.phase=="generate" else "retro64_pgo_libretro.so")
    shutil.copy2(binary,dst)
    if a.phase=="generate":build.write_json(STATE,ident)
    else:
        files=sorted(PROFILES.rglob("*.gcda"))
        build.write_json(build.DIST/"pgo-manifest.json",{**ident,"binary":dst.name,"sha256":build.sha256(dst),
                    "profile_file_count":len(files),"profile_files_sha256":{str(f.relative_to(PROFILES)):build.sha256(f) for f in files},
                    "make_args":opts,"note":"Experimental; untrained translation units may emit missing-profile warnings."})
    print("Built",dst)
if __name__=="__main__":
    try:main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as e:sys.exit(str(e))
