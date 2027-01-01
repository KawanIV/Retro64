#!/usr/bin/env python3
"""Diagnostic ablation of the original OpenGL state-cache patch, not a release."""
import argparse
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]

def sample(stop, path):
    """Best-effort telemetry; absence of sensors is represented by empty data."""
    freq = sorted(Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"))
    thermal = sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp"))
    def read_int(p):
        try: return int(p.read_text().strip())
        except (OSError, ValueError): return None
    with path.open("w") as f:
        while not stop.is_set():
            try: cpu = Path("/proc/stat").read_text().splitlines()[0]
            except OSError: cpu = None
            f.write(json.dumps({"monotonic_ns":time.monotonic_ns(),"cpu_stat":cpu,
                       "frequency_khz":{p.parts[-3]:read_int(p) for p in freq},
                       "thermal_millidegrees":{p.parent.name:read_int(p) for p in thermal}})+"\n")
            f.flush()
            stop.wait(2)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rom",type=Path)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--video-driver",choices=("gl","glcore"),default="gl")
    p.add_argument("--out",type=Path)
    p.add_argument("--skip-build",action="store_true")
    a=p.parse_args()
    rom=a.rom.expanduser().resolve()
    if not rom.is_file() or rom.suffix.lower() not in (".z64",".n64",".v64"):
        p.error("Use the authorized local ROM.")
    if not 1<=a.jobs<=128: p.error("Invalid jobs")
    if not shutil.which("retroarch"): p.error("RetroArch not found")
    out=(a.out or ROOT/"results"/("gl-state-ablation-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))).resolve()
    out.mkdir(parents=True,exist_ok=False)
    def run(args, log_name):
        with (out/log_name).open("w") as log:
            cmd=[sys.executable,*args]
            log.write("Command: "+repr(cmd)+"\n");log.flush()
            with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",bufsize=1) as proc:
                for line in proc.stdout:
                    sys.stdout.write(line);sys.stdout.flush()
                    log.write(line);log.flush()
                status=proc.wait()
            if status: raise subprocess.CalledProcessError(status,cmd)
    stage="build"
    outcome="incomplete"
    try:
        if not a.skip_build:
            run(["scripts/build.py","--target","without-gl-state-instrumented","--jobs",str(a.jobs),"--offline"],"build.log")
        stage="profile_and_ram"
        stop=threading.Event()
        thread=threading.Thread(target=sample,args=(stop,out/"telemetry.jsonl"),daemon=True)
        thread.start()
        try:
            run(["scripts/benchmark.py",str(rom),"--out",str(out/"profile"),
                 "--cases","retro64-optimized-instrumented","retro64-without-gl-state-instrumented",
                 "--validate-state","--validation-baseline","retro64-optimized-instrumented",
                 "--state-interval","300","--neutral-input","--frames","18000","--warmup","1800",
                 "--repeat","4","--order-seed","5060","--video-driver",a.video_driver],"profile.log")
        finally:
            stop.set();thread.join()
        outcome="diagnostic_complete"
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        outcome="failed"
        print(str(exc),file=sys.stderr)
        (out/"failure.txt").write_text(str(exc)+"\n")
    finally:
        (out/"status.json").write_text(json.dumps({"status":outcome,"last_stage":stage,
               "scope":"Instrumented paired stage diagnostics with RAM hashes, not a throughput qualification. Full 0.5 is unchanged."},indent=2)+"\n")
        archive=shutil.make_archive(str(out),"zip",root_dir=out.parent,base_dir=out.name)
        print("Logs:",archive,flush=True)
    return 0 if outcome=="diagnostic_complete" else 1

if __name__=="__main__":
    sys.exit(main())
