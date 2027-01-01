import json,sys,unittest,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import build,benchmark
class GLIsolationTests(unittest.TestCase):
    def test_stack(self):
        full="optimized-instrumented"; omitted="without-gl-state-instrumented"
        self.assertEqual(build.NEW_GROUPS[full],build.NEW_GROUPS[omitted])
        self.assertEqual(build.VARIANTS[full][2:],(True,False,False,True))
        self.assertEqual(build.VARIANTS[omitted][2:],(False,False,False,True))
        lock=json.loads(build.LOCK.read_text())
        self.assertEqual(build.variant_args(full,lock["next"]["commit"]),build.variant_args(omitted,lock["next"]["commit"]))
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); m={}
            commit=json.loads(build.LOCK.read_text())["next"]["commit"]
            for v in ("optimized-instrumented","without-gl-state-instrumented"):
                key,name,opt,geo,shader,ins=build.VARIANTS[v]
                binary=d/name;binary.write_bytes(v.encode())
                m[key]={"variant":v,"commit":commit,"make_args":build.variant_args(v,commit),
                    "compiler":"fixture","sha256":build.sha256(binary),
                    "optimization_patch_sha256":build.sha256(build.OPTIMIZATION_MANIFEST) if opt else None,
                    "instrumentation_patch_sha256":build.sha256(build.INSTRUMENTATION_MANIFEST),
                    "geometry_patch_sha256":None,"shader_patch_sha256":None,
                    **{k+"_patch_sha256":build.sha256(p) if k in build.NEW_GROUPS[v] else None for k,p in build.NEW_MANIFESTS.items()}}
            path=d/"build-manifest.json";path.write_text(json.dumps(m))
            labels=["retro64-optimized-instrumented","retro64-without-gl-state-instrumented"]
            self.assertTrue(benchmark.verify_optimized_build(d,labels))
            m["without-gl-state-instrumented"]["optimization_patch_sha256"]=build.sha256(build.OPTIMIZATION_MANIFEST)
            path.write_text(json.dumps(m))
            with self.assertRaises(ValueError):benchmark.verify_optimized_build(d,labels)
if __name__=="__main__":unittest.main()
