import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from benchmark import percentile, summarize_trace
from build import check_core

class FoundationTests(unittest.TestCase):
    def test_percentile(self):
        self.assertAlmostEqual(percentile([5, 1, 3], .95), 4.8)

    def test_incomplete_trace(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"trace.csv"
            p.write_text("run,start_ns,duration_ns,start_delta_ns,nominal_fps,video_nonnull,video_null,audio_requested,audio_accepted\n")
            with self.assertRaises(ValueError):
                summarize_trace(p, 0, 10)

    def test_proxy_forwarding_and_trace(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            core = d/"mock_libretro.so"
            proxy = d/"profiler_libretro.so"
            subprocess.run(["gcc","-shared","-fPIC","-Wall","-Wextra","-Werror",
                            str(ROOT/"tests/fake_core.c"),"-o",str(core)],check=True)
            subprocess.run(["make","-C",str(ROOT/"profiler"),f"OUT={proxy}"],check=True)
            check_core(core)
            check_core(proxy)
            trace = d/"trace.csv"
            env = dict(os.environ,RETRO64_TARGET_CORE=str(core),RETRO64_PROFILE_OUT=str(trace))
            subprocess.run([sys.executable,str(ROOT/"tests/fake_frontend.py"),
                            "-L",str(proxy),"--max-frames","12"],env=env,check=True)
            s = summarize_trace(trace,2,12)
            self.assertEqual(s["measured_runs"],10)
            self.assertEqual(s["nominal_core_hz"],60)
            self.assertEqual(s["video_nonnull_callbacks"],5)
            self.assertEqual(s["video_null_callbacks"],5)
            self.assertEqual(s["audio_frames_requested"],50)
            self.assertEqual(s["audio_frames_accepted"],40)
            self.assertEqual(s["audio_batch_shortfall_frames"],10)
            self.assertGreater(s["retro_run_hz"],0)
            self.assertGreaterEqual(s["run_ms_p99"],s["run_ms_p50"])

    def test_benchmark_cli_synthetic(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dist = d/"dist"
            dist.mkdir()
            core = dist/"mupen64plus_next_libretro.so"
            proxy = dist/"retro64_profiler_libretro.so"
            subprocess.run(["gcc","-shared","-fPIC",str(ROOT/"tests/fake_core.c"),"-o",str(core)],check=True)
            subprocess.run(["make","-C",str(ROOT/"profiler"),f"OUT={proxy}"],check=True)
            rom = d/"synthetic-fixture.z64"
            rom.write_bytes(b"NOT AN N64 ROM - SYNTHETIC FIXTURE")
            rom_before = rom.read_bytes()
            output = d/"out"
            command = [sys.executable,str(ROOT/"scripts/benchmark.py"),str(rom),
                       "--cases","next","--frames","8","--warmup","2",
                       "--retroarch",str(ROOT/"tests/fake_frontend.py"),"--dist",str(dist),
                       "--timeout","10"]
            for mode, repeat, expected_exit in [("normal",1,0),("menu",2,0),("overrun",1,1)]:
                target = output / mode
                target.parent.mkdir(exist_ok=True)
                proc = subprocess.run(command + ["--repeat",str(repeat),"--out",str(target)],
                                      env=dict(os.environ,RETRO64_TEST_FRONTEND_MODE=mode),timeout=20)
                self.assertEqual(proc.returncode,expected_exit)
                rows=json.loads((target/"results.json").read_text())
                self.assertEqual(len(rows),repeat)
                for row in rows:
                    self.assertTrue(row["completion_confirmed"])
                    if mode == "overrun":
                        self.assertEqual(row["status"],"failed")
                        self.assertIn("Expected 8 retro_run calls",row["error"])
                    else:
                        self.assertEqual(row["status"],"measured_pending_visual_validation")
                        self.assertEqual(row["measured_runs"],6)
                        self.assertEqual(row["shutdown"],"runner_stop" if mode == "menu" else "frontend_exit")
                        self.assertEqual(row["exit_code"],-15 if mode == "menu" else 0)
            self.assertEqual(rom.read_bytes(),rom_before)
            self.assertFalse(any(output.rglob("*.z64")))

if __name__ == "__main__":
    unittest.main()
