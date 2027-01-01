#!/usr/bin/env python3
"""Compare deterministic state checkpoints and optional matching PNG captures.
This does not certify a ROM, and RAM equality alone is not visual equality.
"""
import argparse
import csv
import json
import re
from pathlib import Path


def states(path, frames, interval):
    expected = sorted(set(range(interval, frames+1, interval)) | {frames})
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    seen = {}
    for r in rows:
        run = int(r["run"])
        n = int(r["bytes"])
        h = r["fnv1a64"]
        if run in seen or n <= 0 or not re.fullmatch("[0-9a-f]{16}", h):
            raise ValueError(f"Invalid or unavailable checkpoint {run} in {path}")
        seen[run] = (n, h)
    if sorted(seen) != expected:
        raise ValueError(f"Incomplete checkpoint sequence in {path}")
    return seen


def compare_states(root, baseline):
    meta = json.loads((root/"metadata.json").read_text())
    if not meta.get("state_validation"):
        raise ValueError("Run benchmark with --validate-state first")
    rows = json.loads((root/"results.json").read_text())
    if not rows:
        raise ValueError("No benchmark results")
    reference = {}
    seen=set()
    identities={}
    for r in rows:
        k=(r["case"],r["repeat"])
        if k in seen:
            raise ValueError("Duplicate case/repetition")
        seen.add(k)
        identity=(r.get("core_sha256"),r.get("profile_sha256"))
        if identities.setdefault(r["case"],identity)!=identity:
            raise ValueError("Core/profile changed between repetitions")
        if not r["status"].startswith("measured_") or not r.get("completion_confirmed"):
            raise ValueError("Incomplete benchmark case")
        if r["case"] == baseline:
            reference[r["repeat"]] = r
    if not reference:
        raise ValueError("Baseline not present")
    def read(r):
        path = root/f'{r["repeat"]:02d}-{r["case"]}'/"state.csv"
        return states(path, r["requested_frames"], meta["state_interval"])
    # Repeated baseline must itself be deterministic.
    ref = {i:read(r) for i,r in reference.items()}
    if any(v != next(iter(ref.values())) for v in ref.values()):
        return {"state_status":"baseline_nondeterministic", "comparisons":[]}
    result=[]
    for case in identities:
        if {r["repeat"] for r in rows if r["case"]==case}!=set(reference):
            raise ValueError("Missing candidate/reference repetition")
    for r in rows:
        if r["case"]==baseline:
            continue
        if r["repeat"] not in ref:
            raise ValueError("Missing reference repetition")
        if r["profile_sha256"] != reference[r["repeat"]]["profile_sha256"]:
            raise ValueError("Profiles differ")
        observed=read(r)
        mismatch=[k for k,v in ref[r["repeat"]].items() if observed.get(k)!=v]
        extra=sorted(set(observed)-set(ref[r["repeat"]]))
        result.append({"case":r["case"],"repeat":r["repeat"],"checkpoints":len(observed),
                       "different_checkpoints":mismatch,"unexpected_checkpoints":extra})
    if not result:
        raise ValueError("No candidate cases")
    qualification={baseline:"reference_matching"}
    for r in result:
        case=r["case"]
        if r["different_checkpoints"] or r["unexpected_checkpoints"]:
            qualification[case]="invalid_state_divergence"
        elif case not in qualification:
            qualification[case]="matching_checkpoints"
    return {"state_status":"different" if "invalid_state_divergence" in qualification.values() else "matching",
            "comparisons":result,"case_qualification":qualification}


def qualify_performance(validation_root, perf_meta, perf_cases, baseline):
    """Pure check of exact ROM, core, profile and proxy identities."""
    meta=json.loads((validation_root/"metadata.json").read_text())
    if meta.get("ssa_audit"):
        raise ValueError("Audit-enabled state run is diagnostic; validate the exact non-audit mode before speed tests")
    if not all(meta.get(k) and meta.get(k)==perf_meta.get(k) for k in ("rom_sha256","proxy_sha256")):
        raise ValueError("Validation ROM/proxy differs from benchmark")
    if bool(meta.get("neutral_input")) != bool(perf_meta.get("neutral_input")):
        raise ValueError("Validation input policy differs from benchmark")
    report=compare_states(validation_root,baseline)
    qualified=report.get("case_qualification",{})
    rows=json.loads((validation_root/"results.json").read_text())
    for label,core_hash,profile_hash in perf_cases:
        if qualified.get(label) not in ("reference_matching","matching_checkpoints"):
            raise ValueError(f"{label}: no matching state qualification; do not benchmark")
        if not any(r["case"]==label and r.get("core_sha256")==core_hash and r["profile_sha256"]==profile_hash for r in rows):
            raise ValueError(f"{label}: exact core/profile not state-qualified")
    return qualified


def compare_images(reference, candidate):
    from PIL import Image, ImageChops
    def pngs(folder):
        return {p.name:p for p in folder.glob("*.png")}
    a,b=pngs(reference),pngs(candidate)
    if not a or set(a)!=set(b):
        raise ValueError("Screenshot directories must contain the same nonempty set of named PNGs")
    rows=[]
    for name in sorted(a):
        with Image.open(a[name]) as im1,Image.open(b[name]) as im2:
            # No resizing, no cropping, no tolerance masquerading as equality.
            x,y=im1.convert("RGB"),im2.convert("RGB")
            if x.size!=y.size:
                rows.append({"file":name,"status":"size_mismatch","reference_size":x.size,"candidate_size":y.size})
                continue
            diff=ImageChops.difference(x,y)
            changed=sum(1 for pixel in diff.getdata() if pixel!=(0,0,0))
            rows.append({"file":name,"status":"different" if changed else "matching",
                         "different_pixels":changed,"total_pixels":x.width*x.height})
    return {"visual_status":"different" if any(r["status"]!="matching" for r in rows) else "matching_captured_frames",
            "images":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    p.add_argument("--baseline",default="next-internal-reference")
    p.add_argument("--reference-png",type=Path)
    p.add_argument("--candidate-png",type=Path)
    a=p.parse_args()
    if bool(a.reference_png)!=bool(a.candidate_png):
        p.error("Supply both screenshot directories")
    try:
        report=compare_states(a.results,a.baseline)
        report.update(compare_images(a.reference_png,a.candidate_png) if a.reference_png else {"visual_status":"not_tested"})
    except (OSError,ValueError,KeyError,ImportError) as e:
        p.error(str(e))
    meta=json.loads((a.results/"metadata.json").read_text())
    if meta.get("ssa_audit"):
        audit_rows=[r for r in json.loads((a.results/"results.json").read_text()) if r.get("ssa_audit_requested")]
        failed=[dict(case=r["case"],repeat=r["repeat"],checked=r.get("ssa_audit_checked"),mismatch=r.get("ssa_audit_mismatch"),unsupported=r.get("ssa_audit_unsupported"),skipped=r.get("ssa_audit_skipped")) for r in audit_rows if not r.get("ssa_audit_checked") or r.get("ssa_audit_mismatch")!=0 or r.get("ssa_audit_unsupported")!=0 or r.get("ssa_audit_skipped")!=0]
        report["ssa_audit_status"]="matching_regions" if audit_rows and not failed else "different_or_incomplete"
        report["ssa_audit_failures"]=failed
    report["scope"]="Same ROM, profile, fixed call checkpoints; not full compatibility or proof of pixel identity for uncaptured frames."
    dest=a.results/"validation.json"
    dest.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return 0 if report["state_status"]=="matching" and report["visual_status"]!="different" and report.get("ssa_audit_status","matching_regions")=="matching_regions" else 1


if __name__=="__main__":
    raise SystemExit(main())
