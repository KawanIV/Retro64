#!/usr/bin/env python3
"""Summarize actual runtime audit mismatches and legacy constant boundaries."""
import argparse
import json
import re
from pathlib import Path

def parse_log(path):
    groups=[]
    boundaries=[]
    active=None
    summary=None
    extra=None
    extra_mismatches=[]
    for line in path.read_text(errors="replace").splitlines():
        m=re.search(r"Retro64 AUDIT mismatch: pc=([\da-fA-F]+) len=(\d+) regs=(\d+)",line)
        if m:
            active={"pc":int(m[1],16),"instructions":int(m[2]),"different_register_count":int(m[3]),"words":[],"registers":[]}
            groups.append(active)
            continue
        m=re.search(r"Retro64 AUDIT word: pc=([\da-fA-F]+) word=([\da-fA-F]+)",line)
        if m and active is not None:
            active["words"].append({"pc":int(m[1],16),"word":"0x"+m[2]})
        m=re.search(r"Retro64 AUDIT reg: r=(\d+) before=([\da-fA-F]+) expected=([\da-fA-F]+) actual=([\da-fA-F]+) last=(-?\d+)",line)
        if m and active is not None:
            reg=int(m[1]);last=int(m[5])
            active["registers"].append({"register":reg,"before":"0x"+m[2],"expected":"0x"+m[3],"actual":"0x"+m[4],
                 "different":m[3]!=m[4],"last_writer_pc":hex(active["pc"]+4*last) if last>=0 else None})
        m=re.search(r"Retro64 SSA constant boundary: pc=([\da-fA-F]+) guest=(\d+) host=(\d+) current=([\da-fA-F]+) final=([\da-fA-F]+)",line)
        if m:
            boundaries.append(dict(pc="0x"+m[1],guest=int(m[2]),host=int(m[3]),intermediate="0x"+m[4],legacy_final="0x"+m[5]))
        m=re.search(r"Retro64 AUDIT extra: memory=(\d+) fp=(\d+) traces=(\d+)",line)
        if m:extra=dict(zip(("memory_checked","fp_checked","trace_checked"),map(int,m.groups())))
        m=re.search(r"Retro64 AUDIT FP mismatch: pc=([\da-fA-F]+) width=(\d+) expected=([\da-fA-F]+) actual=([\da-fA-F]+)",line)
        if m:extra_mismatches.append(dict(kind="fp",pc="0x"+m[1],width=int(m[2]),expected="0x"+m[3],actual="0x"+m[4]))
        m=re.search(r"Retro64 AUDIT memory mismatch: pc=([\da-fA-F]+) guest=([\da-fA-F]+)",line)
        if m:extra_mismatches.append(dict(kind="memory",pc="0x"+m[1],guest="0x"+m[2]))
        m=re.search(r"Retro64 AUDIT summary: checked=(\d+) mismatch=(\d+) unsupported=(\d+) skipped=(\d+)",line)
        if m:
            summary=dict(zip(("checked","mismatch","unsupported","skipped"),map(int,m.groups())))
            active=None
    for g in groups:
        g["pc"]=hex(g["pc"])
        g["complete_dump"]=len(g["words"])==g["instructions"] and len(g["registers"])==31
        for w in g["words"]:w["pc"]=hex(w["pc"])
    status="incomplete"
    if summary and summary["mismatch"]>0:status="native_region_mismatch"
    elif summary and summary["checked"]>0 and not summary["unsupported"] and not summary["skipped"]:status="native_region_matches"
    return dict(log=str(path),status=status,summary=summary,extra=extra,mismatches=groups,extra_mismatches=extra_mismatches,constant_boundaries=boundaries,
                note="last_writer_pc is the last reference write, not proof of the first erroneous instruction.")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("results",type=Path);a=p.parse_args()
    logs=sorted(a.results.glob("*/retroarch.log"))
    if not logs:p.error("No per-case retroarch.log")
    rows=[]
    requested=None
    if (a.results/"results.json").is_file():
        requested={f'{r["repeat"]:02d}-{r["case"]}' for r in json.loads((a.results/"results.json").read_text()) if r.get("ssa_audit_requested")}
    for log in logs:
        if requested is not None and log.parent.name not in requested:continue
        rows.append(parse_log(log))
    missing=sorted(requested-{Path(r["log"]).parent.name for r in rows}) if requested is not None else []
    report={"cases":rows,"missing_requested_logs":missing}
    (a.results/"ssa-audit-report.json").write_text(json.dumps(report,indent=2)+"\n")
    for r in rows:
        print(r["log"],r["status"],r["summary"],"constant boundaries:",len(r["constant_boundaries"]))
        if r["extra"] is not None:print(" extra coverage:",r["extra"])
        for m in r["extra_mismatches"]:print(" ",m)
        for m in r["mismatches"]:
            print(" region",m["pc"],"different registers:",m["different_register_count"])
    return 0 if rows and not missing and all(r["status"]=="native_region_matches" for r in rows) else 1
if __name__=="__main__":
    raise SystemExit(main())
