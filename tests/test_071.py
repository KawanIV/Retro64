"""Regression tests: no public mode may unconditionally enable short SSA."""
import json, tempfile, unittest
from pathlib import Path
from test_020 import compile_run
from test_040 import entries
from validate import compare_states, qualify_performance

class Tests071(unittest.TestCase):
    def test_same_minimum_both_modes(self):
        e=entries("ssa071","new_dynarec.c")
        helper=e[1]["new"].split("static int r64_region_end")[0]
        for flags in ((),("-DRETRO64_SSA_EAGER",)):
            compile_run("#include <assert.h>\n"+helper+"""
int main(){
  assert(r64_region_minimum(0,0)==8);
  assert(r64_region_minimum(1,0)==6);
  assert(r64_region_minimum(0,1)==6);
  assert(r64_region_minimum(1,1)==6);
}
""",flags=flags)
        self.assertNotIn("RETRO64_SSA_EAGER", e[0]["new"])

    def test_divergence_disqualifies_speed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            meta=dict(state_validation=True,state_interval=300,rom_sha256="rom",proxy_sha256="proxy")
            (p/"metadata.json").write_text(json.dumps(meta))
            rows=[]
            for repeat in (1,2):
                for case in ("next","normal","eager"):
                    folder=p/f"{repeat:02d}-{case}";folder.mkdir()
                    hash2="1111111111111111" if case=="eager" else "0000000000000000"
                    (folder/"state.csv").write_text("run,bytes,fnv1a64\n300,8,0000000000000000\n600,8,"+hash2+"\n")
                    rows.append(dict(case=case,repeat=repeat,requested_frames=600,
                                     core_sha256=case,profile_sha256="profile",
                                     status="measured_pending_visual_validation",completion_confirmed=True))
            (p/"results.json").write_text(json.dumps(rows))
            r=compare_states(p,"next")
            self.assertEqual(r["case_qualification"]["normal"],"matching_checkpoints")
            self.assertEqual(r["case_qualification"]["eager"],"invalid_state_divergence")
            qualify_performance(p,meta,[("normal","normal","profile")],"next")
            with self.assertRaisesRegex(ValueError,"no matching"):
                qualify_performance(p,meta,[("eager","eager","profile")],"next")
            with self.assertRaisesRegex(ValueError,"exact core"):
                qualify_performance(p,meta,[("normal","different","profile")],"next")
