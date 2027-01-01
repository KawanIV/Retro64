import hashlib,json,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import build
from benchmark import verify_optimized_build
from recovery_report import ci,delta,analyze,BASE,AA
class RecoveryTests(unittest.TestCase):
    def test_historical_stack(self):
        m=json.loads((ROOT/"benchmarks/historical-050-manifest.json").read_text())
        self.assertEqual(build.sha256(ROOT/"profiles/next-internal.opt"),"96e7ca804d984babe0ea512264826efa5038af9461158800a52636aabd0ab4bc")
        self.assertEqual(build.variant_args("optimized",m["commit"]),m["make_args"])
        self.assertEqual(build.sha256(build.OPTIMIZATION_MANIFEST),m["optimization_patch_sha256"])
        self.assertEqual(set(build.NEW_GROUPS["optimized"]),{k for k in build.NEW_MANIFESTS if m.get(k+"_patch_sha256")})
        for k in build.NEW_GROUPS["optimized"]:
            self.assertEqual(build.sha256(build.NEW_MANIFESTS[k]),m[k+"_patch_sha256"])
        self.assertEqual(build.NEW_GROUPS["optimized-instrumented"],build.NEW_GROUPS["optimized"])
        self.assertIn("ssa080",build.NEW_GROUPS["experimental-080"])
        self.assertNotIn("ssa080",build.NEW_GROUPS["reference-072"])
        for k in build.NEXT_GROUPS:
            self.assertEqual(set(build.NEW_GROUPS["without-"+k]),set(build.NEW_GROUPS["optimized"])-{k})
    def test_aa_explicit(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);binary=d/"retro64_libretro.so";binary.write_bytes(b"fake")
            m=json.loads((ROOT/"benchmarks/historical-050-manifest.json").read_text())
            m["sha256"]=hashlib.sha256(binary.read_bytes()).hexdigest()
            (d/"build-manifest.json").write_text(json.dumps({"retro64":m}))
            labels=["retro64-optimized","retro64-050-aa"]
            with self.assertRaisesRegex(ValueError,"identical"):
                verify_optimized_build(d,labels)
            self.assertTrue(verify_optimized_build(d,labels,True))
            m["make_args"]+=["R64_EXTRA_FLAGS=-DRETRO64_ADAPTIVE_CPU"]
            (d/"build-manifest.json").write_text(json.dumps({"retro64":m}))
            with self.assertRaisesRegex(ValueError,"stale"):
                verify_optimized_build(d,labels,True)
    def test_pairs(self):
        a={i:{"retro_run_hz":100} for i in range(20)}
        b={i:{"retro_run_hz":105} for i in range(20)}
        values=delta(a,b)
        self.assertAlmostEqual(ci(values)[0],5)
        self.assertAlmostEqual(ci(values)[1],5)
    def test_report_end_to_end_synthetic(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            common=dict(rom_sha256="rom",proxy_sha256="proxy",retroarch_version="fixture",
                        mode="throughput",neutral_input=True,requested_frames=18000,warmup_frames=1800,
                        video_driver="gl",audio_driver=None,hardware={"cpu":"fixture"})
            hashes={BASE:"050",AA:"050","next-internal-reference":"next"}
            def rows(labels,n):
                return [dict(case=label,repeat=i,core_sha256=hashes[label],profile_sha256="profile",
                    status="measured_pending_visual_validation",completion_confirmed=True,
                    requested_frames=18000,warmup_frames=1800,measured_runs=16200,
                    retro_run_hz=105 if label!= "next-internal-reference" else 100,
                    run_ms_p99=2,interval_ms_p99=3,process_cpu_seconds=10,
                    state_qualification="matching_checkpoints") for i in range(1,n+1) for label in labels]
            for name,labels,n,extra in [
                ("aa",[BASE,AA],20,{"aa_control":True}),
                ("ab",["next-internal-reference",BASE],20,{"aa_control":False}),
                ("validation",["next-internal-reference",BASE],2,{"state_validation":True,"state_interval":300})]:
                d=root/name;d.mkdir();rs=rows(labels,n)
                (d/"metadata.json").write_text(json.dumps(dict(common,requested_repeats=n,**extra)))
                (d/"results.json").write_text(json.dumps(rs))
                if name=="validation":
                    for r in rs:
                        sub=d/f'{r["repeat"]:02d}-{r["case"]}';sub.mkdir()
                        (sub/"state.csv").write_text("run,bytes,fnv1a64\n"+"".join(f"{i},4,0000000000000000\n" for i in range(300,18001,300)))
            report=analyze(root/"aa",root/"ab",root/"validation")
            self.assertEqual(report["comparisons"][0]["throughput_evidence"],"050_faster")
            self.assertFalse(report["release_approved"])
            # Changed core identity must invalidate the report even if timings look good.
            file=root/"ab"/"results.json";rs=json.loads(file.read_text())
            rs[1]["core_sha256"]="changed";file.write_text(json.dumps(rs))
            with self.assertRaises(ValueError):analyze(root/"aa",root/"ab",root/"validation")
if __name__=="__main__":unittest.main()
