"""Regression for a disabled optional gitlink with no .gitmodules entry."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import sync_submodules


def git(cwd, *args):
    return subprocess.check_output(["git", "-c", "user.name=Fixture",
                                    "-c", "user.email=test@example.invalid", *args],
                                   cwd=cwd, text=True).strip()


class SubmoduleTests(unittest.TestCase):
    def test_optional_orphan_with_required_submodule(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            child = root / "child"
            parent = root / "parent"
            child.mkdir()
            parent.mkdir()
            git(child, "init", "-q")
            (child / "fixture.txt").write_text("required")
            git(child, "add", "fixture.txt")
            git(child, "commit", "-qm", "fixture")
            oid = git(child, "rev-parse", "HEAD")
            git(parent, "init", "-q")
            git(parent, "-c", "protocol.file.allow=always", "submodule", "add",
                str(child), "required")
            orphan = "mupen64plus-rsp-paraLLEl/lightning/gnulib"
            git(parent, "update-index", "--add", "--cacheinfo", f"160000,{oid},{orphan}")
            git(parent, "commit", "-qm", "fixture with orphan")
            git(parent, "submodule", "deinit", "-f", "--", "required")
            old = os.environ.get("GIT_ALLOW_PROTOCOL")
            os.environ["GIT_ALLOW_PROTOCOL"] = "file"
            try:
                status, excluded = sync_submodules(parent, "next", False)
                self.assertEqual([x["path"] for x in excluded], [orphan])
                self.assertTrue((parent / "required" / "fixture.txt").is_file())
                self.assertEqual(len(status), 1)
                self.assertEqual(sync_submodules(parent, "next", True)[1], excluded)
                with self.assertRaises(subprocess.CalledProcessError):
                    sync_submodules(parent, "parallel", False)
            finally:
                if old is None:
                    os.environ.pop("GIT_ALLOW_PROTOCOL", None)
                else:
                    os.environ["GIT_ALLOW_PROTOCOL"] = old

    def test_only_orphan(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            git(parent, "init", "-q")
            git(parent, "commit", "--allow-empty", "-qm", "fixture")
            oid = git(parent, "rev-parse", "HEAD")
            git(parent, "update-index", "--add", "--cacheinfo",
                f"160000,{oid},mupen64plus-rsp-paraLLEl/lightning/gnulib")
            status, excluded = sync_submodules(parent, "next", True)
            self.assertEqual(status, [])
            self.assertEqual(len(excluded), 1)

if __name__ == "__main__":
    unittest.main()
