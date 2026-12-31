#!/usr/bin/env python3
"""Opt-in native GCC profile-guided build; never overwrites the default core."""
import argparse, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time
import build, optimize
from benchmark import write_config
ROOT=build.ROOT
WORK=ROOT/"upstream"/"retro64-pgo-work"
TREE=WORK/"source"
PROFILES=WORK/"profiles"
STATE=WORK/"training.json"
TRAIN_RUNS=WORK/"training-runs.json"
TRAIN_BINARY=build.DIST/"retro64_pgo_train_libretro.so"
def fingerprint():
    manifests=[optimize.MANIFEST,*optimize.NEW_MANIFESTS.values()]
    return {"commit":json.loads(build.LOCK.read_text())["next"]["commit"],
            "patches":{p.name:build.sha256(p) for p in manifests},
            "gcc":subprocess.check_output(["gcc","--version"],text=True).splitlines()[0],
            "g++":subprocess.check_output(["g++","--version"],text=True).splitlines()[0],
            "tree":str(TREE), "profile_dir":str(PROFILES),
            "flags":["HAVE_PARALLEL_RSP=1","R64_EXTRA_FLAGS=-DRETRO64_ADAPTIVE_CPU"]}
def train(a,ident):
    if not STATE.is_file() or json.loads(STATE.read_text())!=ident or not TRAIN_BINARY.is_file():
        raise RuntimeError("Training binary/source mismatch; generate first.")
    if not a.rom or not 60<=a.frames<=360000 or a.timeout<=0:
        raise ValueError("Supply --rom at least once, --frames 60..360000, positive timeout.")
    retroarch=shutil.which(a.retroarch)
    if not retroarch:raise RuntimeError("RetroArch executable not found.")
    roms=[pathlib.Path(p).expanduser().resolve() for p in a.rom]
    for rom in roms:
        if not rom.is_file() or rom.suffix.lower() not in (".z64",".v64",".n64"):
            raise ValueError(f"Invalid ROM: {rom}")
    records=json.loads(TRAIN_RUNS.read_text()) if TRAIN_RUNS.exists() else []
    for rom in roms:
        before={str(p):p.stat().st_mtime_ns for p in PROFILES.rglob("*.gcda")}
        with tempfile.TemporaryDirectory(prefix="retro64-pgo-") as temp:
            d=pathlib.Path(temp)
            for name in ("saves","states","system","config","cache","data"):(d/name).mkdir()
            content=d/("content"+rom.suffix.lower())
            shutil.copy2(rom,content)
            options=d/"core.opt";shutil.copy2(ROOT/"profiles"/("next-rsp.opt" if a.rsp else "next-internal.opt"),options)
            cfg={"video_driver":a.video_driver,"video_vsync":"false","audio_sync":"false","video_fullscreen":"false",
                 "video_threaded":"false","rewind_enable":"false","run_ahead_enabled":"false","cheevos_enable":"false",
                 "netplay_enable":"false","savestate_auto_load":"false","savestate_auto_save":"false","config_save_on_exit":"false",
                 "auto_overrides_enable":"false","auto_remaps_enable":"false","game_specific_options":"false",
                 "core_options_path":str(options),"savefile_directory":str(d/"saves"),"savestate_directory":str(d/"states"),
                 "system_directory":str(d/"system"),"cache_directory":str(d/"cache")}
            write_config(d/"retroarch.cfg",cfg)
            env=os.environ.copy();env.update(XDG_CONFIG_HOME=str(d/"config"),XDG_CACHE_HOME=str(d/"cache"),XDG_DATA_HOME=str(d/"data"))
            cmd=[retroarch,"--verbose","--config",str(d/"retroarch.cfg"),"--max-frames",str(a.frames),"-L",str(TRAIN_BINARY),str(content)]
            log=WORK/f"train-{len(records)+1:03}.log"
            print("Training",rom.name,"for",a.frames,"frames",flush=True)
            with log.open("w") as f:
                subprocess.run(cmd,cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=a.timeout,check=True)
        after={str(p):p.stat().st_mtime_ns for p in PROFILES.rglob("*.gcda")}
        changed=sum(1 for p,v in after.items() if before.get(p)!=v)
        if not changed:raise RuntimeError("No profile data updated; RetroArch must exit normally.")
        records.append({"rom_sha256":build.sha256(rom),"frames_requested":a.frames,"rsp":"parallel" if a.rsp else "hle","gcda_updated":changed})
        build.write_json(TRAIN_RUNS,records)
    print("Training complete. Run: python3 scripts/pgo.py use --offline",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase",choices=["generate","train","use"])
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--rom",action="append")
    p.add_argument("--frames",type=int,default=18000)
    p.add_argument("--timeout",type=int,default=900)
    p.add_argument("--retroarch",default="retroarch")
    p.add_argument("--video-driver",default="gl")
    p.add_argument("--rsp",action="store_true",help="Train ParaLLEl-RSP instead of HLE")
    a=p.parse_args()
    if platform.system()!="Linux" or platform.machine()!="x86_64" or not 1<=a.jobs<=128:
        p.error("Linux x86-64, jobs 1..128 required")
    # Profile paths are embedded in the generated binary. Do not allow Docker,
    # relocated trees or spaces in the native Makefile path.
    if " " in str(WORK) or pathlib.Path("/.dockerenv").exists():
        p.error("Use native Ubuntu (not Docker), in a project path without spaces.")
    build.UPSTREAM.mkdir(exist_ok=True);build.DIST.mkdir(exist_ok=True)
    lock=json.loads(build.LOCK.read_text())
    if a.phase=="train":
        train(a,fingerprint());return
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
    opts[opts.index("HAVE_PARALLEL_RSP=0")]="HAVE_PARALLEL_RSP=1"
    opts.append("R64_EXTRA_FLAGS=-DRETRO64_ADAPTIVE_CPU")
    binary=build.compile_core(TREE,spec,opts,a.jobs,label)
    dst=build.DIST/("retro64_pgo_train_libretro.so" if a.phase=="generate" else "retro64_pgo_libretro.so")
    shutil.copy2(binary,dst)
    if a.phase=="generate":build.write_json(STATE,ident)
    else:
        files=sorted(PROFILES.rglob("*.gcda"))
        build.write_json(build.DIST/"pgo-manifest.json",{**ident,"binary":dst.name,"sha256":build.sha256(dst),
                    "profile_file_count":len(files),"profile_files_sha256":{str(f.relative_to(PROFILES)):build.sha256(f) for f in files},
                    "make_args":opts,"training_runs":json.loads(TRAIN_RUNS.read_text()) if TRAIN_RUNS.exists() else [],"note":"Experimental; untrained translation units may emit missing-profile warnings."})
    print("Built",dst)
if __name__=="__main__":
    try:main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as e:sys.exit(str(e))
