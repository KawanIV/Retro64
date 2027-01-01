"""Protect historical baseline and the exact RGBA16 candidate measured in 0.5.1."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build
from benchmark import CASES

class RGBA16CandidateTests(unittest.TestCase):
    def test_candidate_is_one_change(self):
        baseline = build.NEW_GROUPS["optimized"]
        self.assertEqual(build.NEW_GROUPS["candidate-fbconv"], baseline + ("fbconv051",))
        self.assertEqual(baseline, build.NEW_GROUPS["reference-050"])
        self.assertNotIn("ssa080", build.NEW_GROUPS["candidate-fbconv"])
        evidence = json.loads((ROOT / "benchmarks/fbconv-051-validation.json").read_text())
        self.assertEqual(build.sha256(build.NEW_MANIFESTS["fbconv051"]), evidence["candidate_patch_sha256"])
        commit = evidence["upstream_commit"]
        self.assertEqual(build.variant_args("candidate-fbconv", commit), build.variant_args("optimized", commit))
        self.assertEqual(CASES["retro64-fbconv"][0], build.VARIANTS["candidate-fbconv"][1])
        self.assertNotEqual(CASES["retro64-fbconv"][0], CASES["retro64-optimized"][0])

if __name__ == "__main__":
    unittest.main()
