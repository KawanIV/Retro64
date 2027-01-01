#!/usr/bin/env python3
"""Paired, conservative recovery analysis. Never treats A/A or audit as speed gains."""
import argparse
import json
import math
from pathlib import Path
import random
import statistics
from benchmark import percentile
from validate import qualify_performance

BASE = "retro64-optimized"
AA = "retro64-050-aa"

def read_run(path):
    meta = json.loads((path/"metadata.json").read_text())
    rows = json.loads((path/"results.json").read_text())
    if meta.get("state_validation") or meta.get("ssa_audit") or meta.get("mode") != "throughput":
        raise ValueError("Expected non-instrumented throughput runs")
    cases = {}
    if meta.get("requested_repeats") != 20 or meta.get("requested_frames")!=18000 or meta.get("warmup_frames")!=1800:
        raise ValueError("Recovery report requires 20 x 18000 calls (1800 warmup)")
    for row in rows:
        if (not row.get("completion_confirmed") or not row["status"].startswith("measured_")
                or row.get("requested_frames") != 18000 or row.get("warmup_frames") != 1800
                or row.get("measured_runs") != 16200):
            raise ValueError("Incomplete or differently configured run")
        rate = row["retro_run_hz"]
        if not math.isfinite(rate) or rate <= 0:
            raise ValueError("Invalid call rate")
        case = cases.setdefault(row["case"], {})
        if row["repeat"] in case:
            raise ValueError("Duplicate pair")
        case[row["repeat"]] = row
    for case in cases.values():
        if set(case) != set(range(1, 21)):
            raise ValueError("Missing repetition")
        if len({(r["core_sha256"],r["profile_sha256"]) for r in case.values()}) != 1:
            raise ValueError("Binary/profile changed")
    return meta,cases

def delta(a,b):
    return [(b[i]["retro_run_hz"]/a[i]["retro_run_hz"]-1)*100 for i in sorted(a)]

def ci(values):
    rng=random.Random(5060)
    boot=[statistics.median(rng.choices(values,k=len(values))) for _ in range(10000)]
    return [percentile(boot,.025),percentile(boot,.975)]

def ids(case):
    row=next(iter(case.values()))
    return row["core_sha256"],row["profile_sha256"]

def analyze(aa,ab,validation):
    ma,a=read_run(aa); mb,b=read_run(ab)
    if not ma.get("aa_control") or mb.get("aa_control") or set(a)!={BASE,AA} or BASE not in b:
        raise ValueError("Invalid A/A or A/B labels")
    if not ma.get("neutral_input") or not mb.get("neutral_input"):
        raise ValueError("Neutral input required")
    for key in ("rom_sha256","proxy_sha256","retroarch_version","video_driver","audio_driver"):
        if ma.get(key)!=mb.get(key):
            raise ValueError("A/A and A/B differ: "+key)
    for key in ("machine","cpu","logical_cpus","kernel"):
        if ma["hardware"].get(key)!=mb["hardware"].get(key):
            raise ValueError("A/A and A/B hardware differs: "+key)
    # glxinfo -B can contain changing free video memory; compare renderer/version only.
    def renderer(meta):
        gl=meta["hardware"].get("opengl",{})
        return [line.strip() for line in gl.get("output","").splitlines()
                if any(k in line.lower() for k in ("opengl vendor string","opengl renderer string","opengl version string","opengl core profile version string"))]
    if renderer(ma)!=renderer(mb):
        raise ValueError("A/A and A/B OpenGL renderer/version differ")
    if ids(a[BASE])!=ids(a[AA]) or ids(a[BASE])!=ids(b[BASE]):
        raise ValueError("A/A must use exactly the same 0.5 binary/profile as A/B")
    if any(ids(c)[1]!=ids(b[BASE])[1] for c in b.values()):
        raise ValueError("Profiles differ")
    vm=json.loads((validation/"metadata.json").read_text())
    if vm.get("state_interval")!=300 or vm.get("requested_frames")!=18000 or vm.get("requested_repeats",0)<2:
        raise ValueError("Need two full 18000-call state validations, interval 300")
    for key in ("retroarch_version","video_driver","audio_driver"):
        if vm.get(key)!=mb.get(key):
            raise ValueError("Validation environment differs: "+key)
    qualify_performance(validation,mb,[(label,*ids(c)) for label,c in b.items()],"next-internal-reference")
    if any(r.get("state_qualification") not in ("matching_checkpoints","reference_matching") for c in b.values() for r in c.values()):
        raise ValueError("Missing state qualification in throughput run")
    noise=percentile([abs(x) for x in delta(a[BASE],a[AA])],.95)
    comparisons=[]
    for label,c in b.items():
        if label==BASE: continue
        # Positive means the restored 0.5 beats the comparator.
        d=delta(c,b[BASE]); median=statistics.median(d); low,high=ci(d)
        qualified=median>=2 and median>noise and low>0
        comparisons.append({"comparison":label,"050_advantage_median_percent":median,"ci95_percent":[low,high],
            "050_median_calls_s":statistics.median(r["retro_run_hz"] for r in b[BASE].values()),
            "comparison_median_calls_s":statistics.median(r["retro_run_hz"] for r in c.values()),
            "050_run_p99_ms_median":statistics.median(r["run_ms_p99"] for r in b[BASE].values()),
            "comparison_run_p99_ms_median":statistics.median(r["run_ms_p99"] for r in c.values()),
            "throughput_evidence": "050_faster" if qualified else "comparator_faster" if median<=-2 and -median>noise and high<0 else "inconclusive",
            "050_interval_p99_ms_median":statistics.median(r["interval_ms_p99"] for r in b[BASE].values()),
            "comparison_interval_p99_ms_median":statistics.median(r["interval_ms_p99"] for r in c.values()),
            "050_cpu_seconds_median":statistics.median(r["process_cpu_seconds"] for r in b[BASE].values()),
            "comparison_cpu_seconds_median":statistics.median(r["process_cpu_seconds"] for r in c.values()),
            "pairs":d})
    return {"aa_abs_delta_p95_percent":noise,"comparisons":comparisons,"state":"matching_RAM_checkpoints",
            "visual":"not_tested","release_approved":False,
            "scope":"One ROM, neutral input, one machine; no visual or long gameplay qualification. A/A p95 is an empirical noise threshold, not a confidence interval."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("aa",type=Path);p.add_argument("ab",type=Path);p.add_argument("validation",type=Path)
    p.add_argument("--out",type=Path,required=True); a=p.parse_args()
    report=analyze(a.aa,a.ab,a.validation)
    a.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
