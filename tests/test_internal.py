"""Tests of C/C++ scope timing, warm-up, JSON contract and revision guards."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from benchmark import summarize_internal
from instrument import apply_to, MANIFEST

class InternalTests(unittest.TestCase):
    def test_revision_guard(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,"revision mismatch"):
                apply_to(Path(d),"wrong")
            self.assertFalse((Path(d)/"retro64_instrumentation").exists())

    def test_scope_metrics(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            obj=d/"metrics.o"
            exe=d/"metrics_test"
            src=d/"main.cpp"
            src.write_text(r'''
#include "retro64_metrics.h"
static int nested() {
    R64_SCOPE(R64_TEXTURE_UPDATE);
    R64_MEASURE(R64_TEXTURE_CRC, r64_event_add(R64_TEXTURE_CURRENT_HIT));
    return 42;
}
int main() {
    r64_profile_init();
    for (int i=0;i<5;i++) {
        r64_frame_begin();
        r64_jit_observe(0x80001000,1);
        for(int j=0;j<32;j++)r64_jit_observe(0x80001000,0);
        R64_MEASURE(R64_EMU_SLICE, {
            if(nested()!=42) return 2;
            R64_MEASURE(R64_RSP_GFX, r64_event_add(R64_TEXTURE_MISS));
        });
        r64_frame_end();
    }
    r64_profile_finish();
    return 0;
}
''')
            subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror","-c",
                            str(ROOT/"instrumentation/retro64_metrics.c"),"-o",str(obj)],check=True)
            subprocess.run(["g++","-std=c++11","-Wall","-Wextra","-Werror","-I",
                            str(ROOT/"instrumentation"),str(src),str(obj),"-o",str(exe)],check=True)
            output=d/"internal.json"
            subprocess.run([str(exe)],env=dict(os.environ,RETRO64_INTERNAL_PROFILE_OUT=str(output),
                                               RETRO64_INTERNAL_WARMUP="2"),check=True)
            data=json.loads(output.read_text())
            self.assertEqual(data["measured_runs"],3)
            self.assertEqual(data["jit_observation"]["lookup_sample_stride"],32)
            self.assertEqual(data["jit_observation"]["addresses"],[{"pc":0x80001000,"compilations":3,"sampled_lookups":3}])
            result=summarize_internal(output,2,5)
            self.assertEqual(result["internal_emu_slice_calls"],3)
            self.assertEqual(result["internal_texture_update_calls"],3)
            self.assertEqual(result["internal_texture_crc_calls"],3)
            self.assertEqual(result["internal_rsp_graphics_calls"],3)
            self.assertEqual(result["internal_texture_lookup_hit_percent"],50)
            with self.assertRaises(ValueError):
                summarize_internal(output,1,5)

    def test_patch_manifest_revision(self):
        d=json.loads(MANIFEST.read_text())
        lock=json.loads((ROOT/"sources.lock.json").read_text())
        self.assertEqual(d["commit"],lock["next"]["commit"])
        self.assertEqual(len(d["files"]),12)

if __name__=="__main__": unittest.main()
