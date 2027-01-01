#!/usr/bin/env python3
"""Compare N64 cores via RetroArch and the Retro64 Libretro timing proxy."""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import random
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from hardware import collect
from validate import compare_states, qualify_performance
from build import VARIANTS, NEW_GROUPS, variant_args
from optimize import NEW_MANIFESTS, BASE_GROUPS, ADVANCED_GROUPS, DEEP_GROUPS, NEXT_GROUPS, FINAL_GROUPS

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
AUDIT_CASES={"retro64-080-experimental","retro64-ssa-eager","retro64-ssa072","retro64-ssa080","retro64-072","retro64-072-eager","retro64-adaptive"}
CASES = {
    "next": ("mupen64plus_next_libretro.so", "next.opt"),
    "retro64": ("retro64_libretro.so", "next.opt"),
    "next-internal-reference": ("mupen64plus_next_libretro.so", "next-internal.opt"),
    "retro64-014": ("retro64_014_libretro.so", "next-internal.opt"),
    "retro64-geometry": ("retro64_geometry_libretro.so", "next-internal.opt"),
    "retro64-shader": ("retro64_shader_libretro.so", "next-internal.opt"),
    "retro64-014-instrumented": ("retro64_014_instrumented_libretro.so", "next-internal.opt"),
    "retro64-optimized": ("retro64_libretro.so", "next-internal.opt"),
    "retro64-optimized-instrumented": ("retro64_optimized_instrumented_libretro.so", "next-internal.opt"),
    "retro64-fbconv": ("retro64_fbconv_libretro.so", "next-internal.opt"),
    "retro64-without-gl-state-instrumented": ("retro64_without_gl_state_instrumented_libretro.so", "next-internal.opt"),
    "retro64-instrumented": ("retro64_instrumented_libretro.so", "next-internal.opt"),
    "parallel-glide64": ("parallel_n64_libretro.so", "parallel-glide64.opt"),
    "parallel-rice": ("parallel_n64_libretro.so", "parallel-rice.opt"),
    "retro64-015": ("retro64_015_libretro.so", "next-internal.opt"),
    "retro64-lto": ("retro64_lto_libretro.so", "next-internal.opt"),
    "retro64-pgo": ("retro64_pgo_libretro.so", "next-internal.opt"),
    "retro64-safe": ("retro64_safe_libretro.so", "next-internal.opt"),
    "retro64-072": ("retro64_072_libretro.so", "next-internal.opt"),
    "retro64-072-eager": ("retro64_072_eager_libretro.so", "next-internal.opt"),
    "retro64-071": ("retro64_071_libretro.so", "next-internal.opt"),
    "retro64-060-eager": ("retro64_060_eager_libretro.so", "next-internal.opt"),
    "retro64-ssa-eager": ("retro64_ssa_eager_libretro.so", "next-internal.opt"),
    "retro64-tier060-rsp": ("retro64_tier060_libretro.so", "next-rsp.opt"),
    "retro64-adaptive": ("retro64_adaptive_libretro.so", "next-internal.opt"),
    "retro64-050-aa": ("retro64_libretro.so", "next-internal.opt"),
    "retro64-060": ("retro64_060_libretro.so", "next-internal.opt"),
    "retro64-080-experimental": ("retro64_080_experimental_libretro.so", "next-internal.opt"),
    **{"retro64-without-" + k: ("retro64_without_" + k + "_libretro.so", "next-internal.opt") for k in NEXT_GROUPS},
    "retro64-050": ("retro64_050_libretro.so", "next-internal.opt"),
    "next-rsp-reference": ("retro64_rsp_reference_libretro.so", "next-rsp.opt"),
    "retro64-rsp": ("retro64_rsp_libretro.so", "next-rsp.opt"),
    "retro64-040": ("retro64_040_libretro.so", "next-internal.opt"),
    "retro64-030": ("retro64_030_libretro.so", "next-internal.opt"),
    **{"retro64-" + k: ("retro64_" + k + "_libretro.so", "next-internal.opt") for k in DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS},
    "retro64-020": ("retro64_020_libretro.so", "next-internal.opt"),
    **{"retro64-" + k + "020": ("retro64_" + k + "020_libretro.so", "next-internal.opt") for k in BASE_GROUPS},
    **{"retro64-" + k + "030": ("retro64_" + k + "030_libretro.so", "next-internal.opt") for k in ADVANCED_GROUPS},
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_optimized_build(dist, labels, aa_control=False):
    """Reject stale binaries, incomplete patch combinations and mixed toolchains."""
    names = {"retro64": "optimized", "retro64-optimized": "optimized",
             "retro64-014": "reference-014", "retro64-015": "reference-015",
             "retro64-geometry": "geometry", "retro64-shader": "shader",
             "retro64-014-instrumented": "reference-014-instrumented",
             "retro64-optimized-instrumented": "optimized-instrumented",
             "retro64-fbconv": "candidate-fbconv",
             "retro64-without-gl-state-instrumented": "without-gl-state-instrumented",
             "retro64-lto": "optimized-lto"}
    names.update({"retro64-072":"reference-072","retro64-072-eager":"reference-072-eager","retro64-071":"reference-071","retro64-060-eager":"reference-060-eager","retro64-safe":"safe-cpu","retro64-ssa-eager":"ssa-eager","retro64-tier060-rsp":"tier060","retro64-adaptive":"adaptive-cpu","retro64-050":"reference-050","next-rsp-reference":"reference-rsp","retro64-rsp":"optimized-rsp"})
    names.update({"retro64-050-aa":"optimized","retro64-060":"reference-060","retro64-080-experimental":"experimental-080"})
    names.update({"retro64-without-" + k: "without-" + k for k in NEXT_GROUPS})
    names["retro64-040"]="reference-040"
    names["retro64-030"]="reference-030"
    names.update({"retro64-" + k: k for k in DEEP_GROUPS + NEXT_GROUPS + FINAL_GROUPS})
    names["retro64-020"]="reference-020"
    names.update({"retro64-" + k + "020": k + "020" for k in BASE_GROUPS})
    names.update({"retro64-" + k + "030": k + "030" for k in ADVANCED_GROUPS})
    variants = {label: (VARIANTS[v][0], v, *VARIANTS[v][3:]) for label,v in names.items()}
    selected = [label for label in labels if label in variants]
    pgo = None
    if "retro64-pgo" in labels:
        pgo=json.loads((dist/"pgo-manifest.json").read_text())
        paths=[ROOT/"optimization"/"edits.json",*[NEW_MANIFESTS[k] for k in NEW_GROUPS["optimized"]]]
        if (pgo.get("sha256")!=digest(dist/CASES["retro64-pgo"][0]) or
            pgo.get("patches")!={p.name:digest(p) for p in paths} or
            pgo.get("commit")!=json.loads((ROOT/"sources.lock.json").read_text())["next"]["commit"]):
            raise ValueError("Stale or mismatched PGO build.")
    if not selected and pgo is None:
        return None
    manifest = json.loads((dist / "build-manifest.json").read_text())
    lock = json.loads((ROOT / "sources.lock.json").read_text())
    commit = lock["next"]["commit"]
    patch_hash = digest(ROOT / "optimization" / "edits.json")
    geo_hash = digest(ROOT / "optimization" / "geometry.json")
    shader_hash = digest(ROOT / "optimization" / "shader.json")
    ins_hash = digest(ROOT / "instrumentation" / "edits.json")
    compilers = {pgo["gcc"]} if pgo else set()
    binaries = {"retro64-pgo":pgo["sha256"]} if pgo else {}
    for label in selected:
        key, variant, geo, shader, ins = variants[label]
        item = manifest.get(key, {})
        if (item.get("variant") != variant or item.get("commit") != commit or
                item.get("optimization_patch_sha256") != (patch_hash if VARIANTS[variant][2] else None) or
                any(item.get(k + "_patch_sha256") != (digest(v) if k in NEW_GROUPS.get(variant, ()) else None) for k,v in NEW_MANIFESTS.items()) or
                item.get("make_args") != variant_args(variant, commit) or
                item.get("geometry_patch_sha256") != (geo_hash if geo else None) or
                item.get("shader_patch_sha256") != (shader_hash if shader else None) or
                item.get("instrumentation_patch_sha256") != (ins_hash if ins else None) or
                item.get("sha256") != digest(dist / CASES[label][0])):
            raise ValueError(f"{label}: stale or unverified Retro64 build; rebuild the variant.")
        if item.get("compiler"):
            compilers.add(item["compiler"])
        binaries[label] = item.get("sha256")
    for label, key in [("next", "next"), ("next-internal-reference", "next"),
                       ("retro64-instrumented", "instrumented")]:
        if label in labels:
            item = manifest.get(key, {})
            if (item.get("commit") != commit or
                    item.get("sha256") != digest(dist / CASES[label][0])):
                raise ValueError(f"{label}: baseline commit/hash mismatch; rebuild reference.")
            if item.get("compiler"):
                compilers.add(item["compiler"])
            if key == "instrumented" and item.get("instrumentation_patch_sha256", item.get("patch_sha256")) != ins_hash:
                raise ValueError("Instrumented reference patch mismatch.")
            binaries[label] = item.get("sha256")
    if len(compilers) > 1:
        raise ValueError("Reference and candidate use different recorded compilers; rebuild comparison.")
    if aa_control:
        if set(labels) != {"retro64-optimized","retro64-050-aa"} or len(set(binaries.values())) != 1:
            raise ValueError("A/A requires exactly the two 0.5 labels with identical binary hashes.")
    elif len(set(binaries.values())) != len(binaries):
        raise ValueError("Comparison contains identical core hashes; use distinct variants.")
    if pgo: manifest["pgo"] = pgo
    return manifest


def percentile(values, p):
    """Linear interpolation between order statistics."""
    values = sorted(values)
    idx = (len(values) - 1) * p
    lo, hi = math.floor(idx), math.ceil(idx)
    return values[lo] + (values[hi] - values[lo]) * (idx - lo)


def summarize_trace(path, warmup, expected):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != expected:
        raise ValueError(f"Expected {expected} retro_run calls, got {len(rows)}. "
                         "Incomplete or frontend frame count differs; investigate trace.")
    if [int(r["run"]) for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Non-contiguous run sequence.")
    rows = rows[warmup:]
    if len(rows) < 2:
        raise ValueError("At least two post-warmup runs required.")
    start = [int(r["start_ns"]) for r in rows]
    intervals = [(b - a) / 1e6 for a, b in zip(start, start[1:])]
    durations = [int(r["duration_ns"]) / 1e6 for r in rows]
    if min(intervals) <= 0 or min(durations) < 0:
        raise ValueError("Invalid timing data.")
    seconds = (start[-1] - start[0]) / 1e9
    rate = (len(rows) - 1) / seconds
    fps_values = {float(r["nominal_fps"]) for r in rows}
    nominal = next(iter(fps_values)) if len(fps_values) == 1 else 0
    audio_req = sum(int(r["audio_requested"]) for r in rows)
    audio_acc = sum(int(r["audio_accepted"]) for r in rows)
    return {
        "measured_runs": len(rows), "measurement_seconds": seconds,
        "retro_run_hz": rate,
        "nominal_core_hz": nominal if math.isfinite(nominal) and nominal > 0 else None,
        "estimated_speed_percent": rate / nominal * 100 if math.isfinite(nominal) and nominal > 0 else None,
        "run_ms_mean": statistics.mean(durations),
        "run_ms_p50": percentile(durations, .5),
        "run_ms_p95": percentile(durations, .95),
        "run_ms_p99": percentile(durations, .99),
        "interval_ms_mean": statistics.mean(intervals),
        "interval_ms_p95": percentile(intervals, .95),
        "interval_ms_p99": percentile(intervals, .99),
        "video_nonnull_callbacks": sum(int(r["video_nonnull"]) for r in rows),
        "video_null_callbacks": sum(int(r["video_null"]) for r in rows),
        "audio_frames_requested": audio_req, "audio_frames_accepted": audio_acc,
        "audio_batch_shortfall_frames": audio_req - audio_acc,
    }


def summarize_internal(path, warmup, frames):
    data = json.loads(path.read_text())
    if (data.get("schema") != 1 or data.get("warmup") != warmup or
            data.get("total_runs") != frames or data.get("measured_runs") != frames-warmup):
        raise ValueError("Internal profile has invalid frame counts or schema.")
    stages, events = data["stages"], data["events"]
    expected = {"emu_slice", "jit_compile", "rsp_graphics", "rsp_audio", "rsp_other",
                "gl_display_list", "gl_rdp_list", "gl_vi", "texture_update",
                "texture_crc", "color_readback"}
    if set(stages) != expected or set(events) != {"texture_current_hit", "texture_lru_hit", "texture_miss"}:
        raise ValueError("Internal profile missing required stages/events.")
    if stages["emu_slice"]["calls"] != frames-warmup:
        raise ValueError("Internal emulation slice count differs from expected.")
    result = {}
    for stage, values in stages.items():
        calls, ns, max_ns = (values[k] for k in ("calls", "total_ns", "max_ns"))
        if any(type(v) is not int or v < 0 for v in (calls, ns, max_ns)) or max_ns > ns:
            raise ValueError(f"Invalid internal stage: {stage}")
        result[f"internal_{stage}_calls"] = calls
        result[f"internal_{stage}_total_ms"] = ns/1e6
        result[f"internal_{stage}_ms_per_run"] = ns/1e6/(frames-warmup)
    if any(type(v) is not int or v < 0 for v in events.values()):
        raise ValueError("Invalid internal events.")
    result.update({f"internal_{k}":v for k,v in events.items()})
    hits = events["texture_current_hit"] + events["texture_lru_hit"]
    lookups = hits + events["texture_miss"]
    result["internal_texture_lookup_hit_percent"] = hits/lookups*100 if lookups else None
    return result



def write_config(path, options):
    # RetroArch string configuration. These generated paths contain no quotes.
    with path.open("w") as f:
        for k, v in options.items():
            value = str(v)
            if any(c in value for c in ('"', "\n", "\r")):
                raise ValueError(f"Unsafe config string for {k}")
            f.write(f'{k} = "{value}"\n')


def process_peak_kib(pid):
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return None


def terminate(p):
    try:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
    except ProcessLookupError:
        p.wait()


def completion_confirmed(path, expected):
    try:
        return path.read_text().strip() == str(expected)
    except OSError:
        return False


def run_case(a, label, repetition, output, core, profile, proxy, retroarch):
    folder = output / f"{repetition:02d}-{label}"
    folder.mkdir()
    trace = folder / "trace.csv"
    done = folder / "profile-complete.txt"
    shutil.copy2(profile, folder / "requested-core-options.opt")
    result = {"case": label, "repeat": repetition, "mode": a.mode,
              "core_sha256": digest(core), "profile_sha256": digest(profile), "status": "failed"}
    with tempfile.TemporaryDirectory(prefix="retro64-bench-") as tmp:
        private = Path(tmp)
        # The ROM and generated saves stay outside results, and never alter original saves.
        rom = private / ("content" + a.rom.suffix.lower())
        shutil.copyfile(a.rom, rom)
        # The requested profile is retained in results; effective settings require log/manual review.
        options = private / "core.opt"
        shutil.copy2(profile, options)
        for name in ("saves", "states", "system", "config", "cache", "data"):
            (private / name).mkdir()
        realtime = a.mode == "realtime"
        cfg = {
            "video_driver": a.video_driver,
            "video_fullscreen": "false", "video_windowed_fullscreen": "false",
            "video_scale": "1.0", "video_vsync": "true" if realtime else "false",
            "audio_sync": "true" if realtime else "false",
            "audio_rate_control": "true" if realtime else "false",
            "video_threaded": "false", "video_shader_enable": "false",
            "rewind_enable": "false", "run_ahead_enabled": "false",
            "cheevos_enable": "false", "netplay_enable": "false",
            "pause_nonactive": "false", "savestate_auto_load": "false",
            "savestate_auto_save": "false", "config_save_on_exit": "false",
            "auto_overrides_enable": "false", "auto_remaps_enable": "false",
            "game_specific_options": "false", "core_options_path": str(options),
            "savefile_directory": str(private / "saves"),
            "savestate_directory": str(private / "states"),
            "system_directory": str(private / "system"),
            "cache_directory": str(private / "cache"),
            "rgui_config_directory": str(private / "config"),
            "input_menu_toggle_gamepad_combo": "0",
        }
        if a.audio_driver:
            cfg["audio_driver"] = a.audio_driver
        write_config(private / "retroarch.cfg", cfg)
        shutil.copy2(private / "retroarch.cfg", folder / "requested-retroarch.cfg")
        env = os.environ.copy()
        env.update(RETRO64_TARGET_CORE=str(core), RETRO64_PROFILE_OUT=str(trace),
                   RETRO64_PROFILE_MAX_RUNS=str(a.frames),
                   RETRO64_PROFILE_DONE=str(done),
                   XDG_CONFIG_HOME=str(private / "config"), XDG_CACHE_HOME=str(private / "cache"),
                   XDG_DATA_HOME=str(private / "data"))
        env.pop("RETRO64_NEUTRAL_INPUT", None)
        if a.neutral_input:
            env["RETRO64_NEUTRAL_INPUT"]="1"
        env.pop("RETRO64_INTERNAL_PROFILE_OUT", None)
        env.pop("RETRO64_INTERNAL_WARMUP", None)
        env.pop("RETRO64_VALIDATE_STATE_OUT", None)
        env.pop("RETRO64_VALIDATE_STATE_INTERVAL", None)
        env.pop("RETRO64_SSA_AUDIT", None)
        env.pop("RETRO64_SSA_TRACE", None)
        env.pop("RETRO64_SSA_GLOBAL", None)  # benchmark the actual manifest policy
        if a.ssa_audit and label in AUDIT_CASES:
            env["RETRO64_SSA_AUDIT"]="1"
            result["ssa_audit_requested"]=True
        if a.validate_state:
            env["RETRO64_VALIDATE_STATE_OUT"] = str(folder / "state.csv")
            env["RETRO64_VALIDATE_STATE_INTERVAL"] = str(a.state_interval)
            result["state_validation"] = True
        if label in {"retro64-instrumented", "retro64-014-instrumented", "retro64-optimized-instrumented", "retro64-without-gl-state-instrumented"}:
            env["RETRO64_INTERNAL_PROFILE_OUT"] = str(folder / "internal.json")
            env["RETRO64_INTERNAL_WARMUP"] = str(a.warmup)
        cmd = [retroarch, "--verbose", "--config", str(private / "retroarch.cfg"),
               "--max-frames", str(a.frames * 4), "-L", str(proxy), str(rom)]
        result["requested_frames"] = a.frames
        result["warmup_frames"] = a.warmup
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        wall = time.monotonic()
        peak = None
        completion_seen = None
        stopped_by_runner = False
        with (folder / "retroarch.log").open("w") as log:
            p = subprocess.Popen(cmd, env=env, cwd=private, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
            try:
                while p.poll() is None:
                    sample = process_peak_kib(p.pid)
                    if sample is not None:
                        peak = max(peak or 0, sample)
                    now = time.monotonic()
                    if completion_seen is None and completion_confirmed(done, a.frames):
                        completion_seen = now
                    # Some frontends unload content but stay at their menu.
                    # Allow normal teardown, then stop only this child session.
                    if completion_seen is not None and now - completion_seen >= 1.0:
                        if p.poll() is None:
                            stopped_by_runner = True
                            terminate(p)
                        break
                    if completion_seen is None and now - wall > a.timeout:
                        terminate(p)
                        result["error"] = "timeout"
                        break
                    time.sleep(.1)
            except BaseException:
                terminate(p)
                raise
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(exit_code=p.returncode, wall_seconds=time.monotonic() - wall,
                      process_peak_rss_sample_kib=peak,
                      process_cpu_seconds=(after.ru_utime + after.ru_stime -
                                           before.ru_utime - before.ru_stime))
        result["process_cpu_percent_one_core"] = (
            result["process_cpu_seconds"] / result["wall_seconds"] * 100)
        completed = completion_confirmed(done, a.frames)
        result["completion_confirmed"] = completed
        result["shutdown"] = ("runner_sigkill" if stopped_by_runner and p.returncode == -signal.SIGKILL
                              else "runner_stop" if stopped_by_runner
                              else "frontend_exit")
        result["shutdown_tail_seconds_sampled"] = (
            time.monotonic() - completion_seen if completion_seen is not None else None)
        if (p.returncode == 0 or (stopped_by_runner and p.returncode == -signal.SIGTERM)) and "error" not in result:
            if not completed:
                result["error"] = "Missing completion marker; rebuild profiler or inspect premature exit."
            else:
                try:
                    result.update(summarize_trace(trace, a.warmup, a.frames))
                    if label in {"retro64-instrumented", "retro64-014-instrumented", "retro64-optimized-instrumented", "retro64-without-gl-state-instrumented"}:
                        result.update(summarize_internal(folder / "internal.json", a.warmup, a.frames))
                    result["status"] = "measured_pending_visual_validation"
                except (OSError, ValueError, KeyError) as e:
                    result["error"] = str(e)
        elif "error" not in result:
            result["error"] = "RetroArch did not exit successfully; see retroarch.log"
    # Optional CPU SSA telemetry from normal teardown. Never invent zero hits
    # if frontend termination prevented the core from logging the counters.
    log_text=(folder/"retroarch.log").read_text(errors="replace")
    matches=re.findall(r"Retro64 SSA: hot_recompiles=(\d+) regions=(\d+) instructions=(\d+) spills=(\d+) hostmask=0x([0-9a-fA-F]+)",log_text)
    if matches:
        h,r,i,s,m=matches[-1]
        result.update(ssa_hot_recompiles=int(h),ssa_regions=int(r),ssa_instructions=int(i),
                      ssa_spills=int(s),ssa_host_mask="0x"+m,ssa_host_registers_used=int(m,16).bit_count())
    if (folder / "retroarch.log").exists():
        log_text=(folder / "retroarch.log").read_text(errors="replace")
        for pattern,fields in [
            (r"Retro64 CFG: units=(\d+) nodes=(\d+) phis=(\d+) loops=(\d+) memphis=(\d+) guards=(\d+)",("cfg_units","cfg_nodes","cfg_phis","cfg_loops","cfg_memory_phis","cfg_guarded_regions")),
            (r"Retro64 FP plan: values=(\d+) spills=(\d+) xmmmask=0x([0-9a-fA-F]+)",("fp_plan_values","fp_plan_spills","fp_plan_xmm_mask")),
            (r"Retro64 Memory SSA: guarded_loads=(\d+)",("ssa_guarded_loads",)),
            (r"Retro64 SSA policy: (?:compatible-071|boundary-072) deferred_short=(\d+)",("ssa_short_deferred",)),
            (r"Retro64 SSA boundary: const_reloads=(\d+) early_values=(\d+)",("ssa_const_reloads","ssa_const_early_values")),
            (r"Retro64 Global SSA: traces=(\d+) blocks=(\d+) values=(\d+) spills=(\d+) mask=0x([0-9a-fA-F]+) phi_edges=(\d+)",("global_traces","global_blocks","global_values","global_spills","global_gpr_mask","global_phi_edges")),
            (r"Retro64 Global emit: direct=(\d+) reuse=(\d+) coalesced=(\d+) loop_guards=(\d+) memory=(\d+) fp=(\d+)",("global_direct_results","global_reused_inputs","global_coalesced","global_loop_guards","global_memory_reuse","global_fp_native")),
            (r"Retro64 AUDIT extra: memory=(\d+) fp=(\d+) traces=(\d+)",("ssa_audit_memory_checked","ssa_audit_fp_checked","ssa_audit_trace_checked")),
            (r"Retro64 AUDIT summary: checked=(\d+) mismatch=(\d+) unsupported=(\d+) skipped=(\d+)",("ssa_audit_checked","ssa_audit_mismatch","ssa_audit_unsupported","ssa_audit_skipped"))]:
            hits=re.findall(pattern,log_text)
            if hits:
                values=hits[-1] if isinstance(hits[-1],tuple) else (hits[-1],)
                result.update({k: ("0x"+v if k.endswith("_mask") else int(v)) for k,v in zip(fields,values)})
    (folder / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rom", type=Path, help="Local authorized ROM (.z64/.n64/.v64)")
    p.add_argument("--cases", nargs="+", choices=list(CASES),
                   default=["next-internal-reference", "retro64-optimized"])
    p.add_argument("--neutral-input", action="store_true", help="Force all core input queries to zero (boot/attract only)")
    p.add_argument("--aa-control", action="store_true", help="Only compare the two identical 0.5.0 labels to estimate noise")
    p.add_argument("--order-seed", type=int, help="Seed for randomized balanced order across repetitions")
    p.add_argument("--validate-state", action="store_true", help="Hash system RAM at fixed calls; separate correctness run, not a speed benchmark")
    p.add_argument("--state-interval", type=int, default=300)
    p.add_argument("--ssa-audit", action="store_true", help="Run independent scalar versus native SSA at every native region (diagnostic only; requires --validate-state)")
    p.add_argument("--validation-results", type=Path, help="Require matching state validation from the exact ROM, proxy, binaries and profiles before performance run")
    p.add_argument("--validation-baseline", default="next-internal-reference")
    p.add_argument("--frames", type=int, default=18000)
    p.add_argument("--warmup", type=int, default=1800)
    p.add_argument("--repeat", type=int, default=5)
    p.add_argument("--mode", choices=["realtime", "throughput"], default="throughput")
    p.add_argument("--timeout", type=float, default=600)
    p.add_argument("--video-driver", choices=["gl", "glcore"], default="gl")
    p.add_argument("--audio-driver")
    p.add_argument("--retroarch", default="retroarch")
    p.add_argument("--dist", type=Path, default=DIST)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if not 1 <= a.state_interval <= 100000000:
        p.error("Invalid state interval")
    if not 2 <= a.frames <= 100000000 or not 0 <= a.warmup <= a.frames - 2 or not 1 <= a.repeat <= 20 or a.timeout <= 0:
        p.error("Invalid frames, warmup, repeat or timeout.")
    if len(set(a.cases)) != len(a.cases):
        p.error("Duplicate cases.")
    if "retro64-050-aa" in a.cases and not a.aa_control:
        p.error("A/A alias requires --aa-control.")
    if a.aa_control and (set(a.cases) != {"retro64-optimized","retro64-050-aa"} or a.validate_state or a.ssa_audit or a.validation_results):
        p.error("A/A is a separate noise measurement; use only retro64-optimized and retro64-050-aa.")
    a.rom = a.rom.resolve()
    if not a.rom.is_file() or a.rom.suffix.lower() not in {".z64", ".n64", ".v64"}:
        p.error("Provide an authorized local N64 ROM (z64/n64/v64).")
    a.dist = a.dist.resolve()
    retroarch = shutil.which(a.retroarch)
    if not retroarch:
        p.error("RetroArch not found.")
    retroarch = str(Path(retroarch).resolve())
    help_result = subprocess.run([retroarch, "--help"], capture_output=True, text=True, timeout=20)
    if "--max-frames" not in help_result.stdout + help_result.stderr:
        p.error("This RetroArch build does not advertise --max-frames.")
    proxy = a.dist / "retro64_profiler_libretro.so"
    case_paths = [(label, a.dist / CASES[label][0], ROOT / "profiles" / CASES[label][1])
                  for label in a.cases]
    for path in [proxy, *(core for _, core, _ in case_paths)]:
        if not path.is_file():
            p.error(f"Missing core: {path}")
    try:
        build_manifest = verify_optimized_build(a.dist, a.cases, a.aa_control)
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    if a.ssa_audit and (not a.validate_state or not set(a.cases)&AUDIT_CASES):
        p.error("--ssa-audit requires --validate-state and an auditable SSA candidate (0.7.2+); do not benchmark audit timing")
    if a.validate_state and a.validation_results:
        p.error("--validate-state and --validation-results are mutually exclusive")
    qualification=None
    if a.validation_results:
        try:
            qualification=qualify_performance(a.validation_results,
                {"rom_sha256":digest(a.rom),"proxy_sha256":digest(proxy),"neutral_input":a.neutral_input},
                [(label,digest(core),digest(profile)) for label,core,profile in case_paths],
                a.validation_baseline)
        except (OSError,ValueError,KeyError) as exc:
            p.error(str(exc))
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    output = (a.out or ROOT / "results" / stamp).resolve()
    output.mkdir(parents=True, exist_ok=False)
    version = subprocess.run([retroarch, "--version"], capture_output=True, text=True, timeout=20)
    metadata = {"rom_sha256": digest(a.rom), "rom_filename": a.rom.name,
                "retroarch_version": version.stdout + version.stderr, "proxy_sha256": digest(proxy),
                "hardware": collect(), "mode": a.mode, "state_validation": a.validate_state, "ssa_audit": a.ssa_audit, "state_interval": a.state_interval if a.validate_state else None,
                "neutral_input": a.neutral_input, "aa_control": a.aa_control, "order_seed": a.order_seed, "requested_repeats": a.repeat, "requested_frames": a.frames, "warmup_frames": a.warmup, "video_driver": a.video_driver, "audio_driver": a.audio_driver, "warning": "Boot/attract sequence with neutral input." if a.neutral_input else "Boot/attract sequence without scripted input; physical input is forwarded."}
    if build_manifest is not None:
        (output / "build-manifest.json").write_text(json.dumps(build_manifest, indent=2) + "\n")
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    results = []
    # Balanced rotations, randomized in blocks (AB/BA for two cases).
    orders=[]
    rng=random.Random(a.order_seed)
    for first in range(0,a.repeat,len(case_paths)):
        offsets=list(range(len(case_paths)))
        if a.order_seed is not None:
            rng.shuffle(offsets)
        orders.extend(case_paths[i:]+case_paths[:i] for i in offsets)
    metadata["execution_order"]=[[label for label,_,_ in row] for row in orders[:a.repeat]]
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    for repeat,order in enumerate(orders[:a.repeat],1):
        for label, core, profile in order:
            print(f"[{repeat}/{a.repeat}] {label}", flush=True)
            r = run_case(a, label, repeat, output, core, profile, proxy, retroarch)
            if qualification:
                r["state_qualification"]=qualification[label]
            results.append(r)
            print(r["status"], r.get("retro_run_hz"), r.get("error", ""), flush=True)
            (output / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    validation_ok=True
    if a.validate_state:
        try:
            report=compare_states(output,a.validation_baseline)
        except (OSError,ValueError,KeyError) as exc:
            report={"state_status":"incomplete","error":str(exc)}
        if a.ssa_audit:
            bad=[]
            for r in results:
                if not r.get("ssa_audit_requested"):continue
                if not r.get("ssa_audit_checked") or r.get("ssa_audit_mismatch")!=0 or r.get("ssa_audit_unsupported")!=0 or r.get("ssa_audit_skipped")!=0:
                    bad.append({"case":r["case"],"repeat":r["repeat"],"checked":r.get("ssa_audit_checked"),"mismatch":r.get("ssa_audit_mismatch"),"unsupported":r.get("ssa_audit_unsupported"),"skipped":r.get("ssa_audit_skipped")})
            report["ssa_audit_status"]="different_or_incomplete" if bad else "matching_regions"
            report["ssa_audit_failures"]=bad
            report["ssa_global_coverage"]=[{
                "case":r["case"],"repeat":r["repeat"],
                "compiled_traces":r.get("global_traces"),
                "executed_trace_checks":r.get("ssa_audit_trace_checked"),
                "compiled_memory_reuse":r.get("global_memory_reuse"),
                "executed_memory_checks":r.get("ssa_audit_memory_checked"),
                "compiled_fp_moves":r.get("global_fp_native"),
                "executed_fp_checks":r.get("ssa_audit_fp_checked"),
            } for r in results if r.get("ssa_audit_requested") and "global_traces" in r]
            report["ssa_global_coverage_note"]="Zero checks means that lowering was not exercised; a matching summary does not certify unexecuted code."
        report["visual_status"]="not_tested"
        report["scope"]="RAM checkpoints only; timing measurements in this run are not performance results."
        (output/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
        validation_ok=report["state_status"]=="matching" and report.get("ssa_audit_status","matching_regions")=="matching_regions"
        quals=report.get("case_qualification",{})
        for r in results:
            r["state_qualification"]=quals.get(r["case"],"unqualified")
            r["performance_eligible"]=False
        (output/"results.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
        print("State validation:",report["state_status"],flush=True)
    columns = list(dict.fromkeys(k for r in results for k in r))
    with (output / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    with (output / "calibration.tsv").open("w", newline="") as f:
        fields = ["case", "repeat", "status", "retro_run_hz", "nominal_core_hz", "audio_batch_shortfall_frames"]
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        if not a.validate_state:
            w.writerows(results)
    print("Results:", output)
    return 0 if validation_ok and all(r["status"].startswith("measured_") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
