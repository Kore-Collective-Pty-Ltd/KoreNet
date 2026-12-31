"""Offline regression tests for the FastAPI multi-namespace rollback guard."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "Scripts" / "deploy" / "fastapi-rollout-guard.sh"
FAKE = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

p = Path(os.environ["FAKE_KUBE_STATE"])
state = json.loads(p.read_text())
ns = sys.argv[2]
args = sys.argv[3:]
obj = state[ns]
if args[:2] == ["rollout", "status"]:
    sys.exit(0 if obj.get("healthy", True) else 1)
if args[0] == "get":
    print(obj["rev"] if "annotations" in args[-1] else obj["image"], end="")
    sys.exit(0)
if args[:2] == ["rollout", "undo"]:
    target = args[-1].split("=")[-1]
    state["calls"].append([ns, target])
    if obj.get("undo_failure"):
        p.write_text(json.dumps(state))
        sys.exit(1)
    obj.update(rev=str(int(obj["rev"]) + 1), image=obj["history"][target], healthy=True)
    p.write_text(json.dumps(state))
    sys.exit(0)
sys.exit(2)
"""


class RolloutGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.state = self.path / "state.json"
        self.baseline = self.path / "baseline.tsv"
        kubectl = self.path / "kubectl"
        kubectl.write_text(FAKE)
        kubectl.chmod(0o700)
        self.env = os.environ.copy()
        self.env.update(
            PATH=str(self.path) + os.pathsep + self.env["PATH"],
            FAKE_KUBE_STATE=str(self.state),
            IMAGE_REF="registry/fastapi:new",
        )
        self.write(
            {
                "default": {
                    "rev": "7",
                    "image": "registry/fastapi:old-a",
                    "history": {"7": "registry/fastapi:old-a"},
                },
                "korenet": {
                    "rev": "9",
                    "image": "registry/fastapi:old-b",
                    "history": {"9": "registry/fastapi:old-b"},
                },
                "calls": [],
            }
        )

    def write(self, state):
        self.state.write_text(json.dumps(state))

    def read(self):
        return json.loads(self.state.read_text())

    def invoke(self, mode):
        return subprocess.run(
            ["bash", str(GUARD), mode, str(self.baseline)],
            env=self.env,
            capture_output=True,
            text=True,
        )

    def capture(self):
        result = self.invoke("capture")
        self.assertEqual(result.returncode, 0, result.stderr)

    def advance(self):
        state = self.read()
        for ns, rev in (("default", "8"), ("korenet", "10")):
            state[ns].update(
                rev=rev, image="registry/fastapi:new", healthy=ns == "default"
            )
        self.write(state)

    def test_failed_second_namespace_rolls_back_both_exact_revisions(self):
        self.capture()
        self.advance()
        result = self.invoke("rollback")
        self.assertEqual(result.returncode, 0, result.stderr)
        state = self.read()
        self.assertEqual(state["calls"], [["default", "7"], ["korenet", "9"]])
        self.assertEqual(state["default"]["image"], "registry/fastapi:old-a")
        self.assertEqual(state["korenet"]["image"], "registry/fastapi:old-b")

    def test_unchanged_revision_is_not_undone(self):
        self.capture()
        self.assertEqual(self.invoke("rollback").returncode, 0)
        self.assertEqual(self.read()["calls"], [])

    def test_unrelated_image_is_not_overwritten(self):
        self.capture()
        self.advance()
        state = self.read()
        state["default"]["image"] = "registry/fastapi:another-operator"
        self.write(state)
        self.assertNotEqual(self.invoke("rollback").returncode, 0)
        self.assertEqual(self.read()["calls"], [["korenet", "9"]])

    def test_failed_rollback_still_reconciles_other_namespace(self):
        self.capture()
        self.advance()
        state = self.read()
        state["default"]["undo_failure"] = True
        self.write(state)
        self.assertNotEqual(self.invoke("rollback").returncode, 0)
        self.assertEqual(self.read()["calls"], [["default", "7"], ["korenet", "9"]])

    def test_invalid_baseline_never_rolls_back(self):
        self.baseline.write_text("default\t7\tregistry/fastapi:old-a\n")
        self.assertNotEqual(self.invoke("rollback").returncode, 0)
        self.assertEqual(self.read()["calls"], [])

    def test_unhealthy_baseline_prevents_apply(self):
        state = self.read()
        state["korenet"]["healthy"] = False
        self.write(state)
        self.assertNotEqual(self.invoke("capture").returncode, 0)
        self.assertFalse(self.baseline.exists())


if __name__ == "__main__":
    unittest.main()
