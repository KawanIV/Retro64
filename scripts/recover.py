#!/usr/bin/env python3
"""One-command historical 0.5 restoration and controlled comparison (no ROM in reports)."""
import argparse
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
from recovery_report import analyze
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rom",type=Path)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--skip-build",action="store_true",help="Use already compiled and hash-verified variants")
    p.add_argument("--out",type=Path)
    p.add_argument("--video-driver",choices=["gl","glcore"],default="gl")
    p.add_argument("--audio-driver")
    p.add_argument("--timeout",type=int,default=600)
    a=p.parse_args()
    rom=a.rom.expanduser().resolve()
    if not rom.is_file() or rom.suffix.lower() not in (".z64",".n64",".v64"):
        p.error("Use a local authorized N64 ROM.")
    if not 1<=a.jobs<=128 or a.timeout<=0: p.error("Invalid jobs or timeout")
    if not shutil.which("retroarch"): p.error("RetroArch not installed")
    out=(a.out or ROOT/"results"/("recovery-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))).resolve()
    out.mkdir(parents=True,exist_ok=False)
    def run(args):
        subprocess.run([sys.executable,*args],cwd=ROOT,check=True)
    def bench(name,cases,extra):
        run(["scripts/benchmark.py",str(rom),"--out",str(out/name),"--cases",*cases,
             "--frames","18000","--warmup","1800","--neutral-input","--order-seed","5060",
             "--video-driver",a.video_driver,"--timeout",str(a.timeout),
             *(["--audio-driver",a.audio_driver] if a.audio_driver else []),*extra])
    cases=["next-internal-reference","retro64-optimized","retro64-060","retro64-072"]
    try:
        if not a.skip_build:
            run(["scripts/build.py","--target","recovery","--jobs",str(a.jobs),*(["--offline"] if a.offline else [])])
        bench("validation",cases,["--validate-state","--state-interval","300","--repeat","2"])
        bench("aa",["retro64-optimized","retro64-050-aa"],["--aa-control","--repeat","20"])
        bench("ab",cases,["--validation-results",str(out/"validation"),"--repeat","20"])
        report=analyze(out/"aa",out/"ab",out/"validation")
        (out/"recovery-report.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report,indent=2))
    finally:
        # Generated result folders contain traces/metadata, not copied content or saves.
        archive=shutil.make_archive(str(out),"zip",root_dir=out.parent,base_dir=out.name)
        print("Logs:",archive,flush=True)
if __name__=="__main__":
    try:main()
    except (OSError,ValueError,subprocess.CalledProcessError) as e:sys.exit(str(e))
