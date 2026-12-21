"""Tests for services/shared/portal_migration_orchestrator.py"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_REPO = Path(__file__).resolve().parents[1]
_SHARED = _REPO / "services" / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from portal_migration_orchestrator import (  # noqa: E402
    MigrationStep,
    PortalMigrationOrchestrator,
    leader_pod_dns,
    statefulset_ordinal,
)


class TestStatefulSetOrdinal(unittest.TestCase):
    def test_parses_ordinal(self):
        self.assertEqual(statefulset_ordinal("ncd-portal-0"), 0)
        self.assertEqual(statefulset_ordinal("ncd-portal-1"), 1)
        self.assertEqual(statefulset_ordinal("local"), 0)

    def test_leader_dns(self):
        url = leader_pod_dns("ncd-portal", "default", 0, 8080)
        self.assertIn("ncd-portal-0.ncd-portal-headless.default.svc.cluster.local", url)


class TestPortalMigrationOrchestrator(unittest.TestCase):
    def test_ordered_idempotent_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = os.path.join(tmp, "ncd_registry.json")
            calls: list[str] = []

            def step_a():
                calls.append("a")
                return {"step": "a"}

            def step_b():
                calls.append("b")
                with open(registry, "w", encoding="utf-8") as fh:
                    json.dump([{"ncd_id": "X1", "isin": "US123"}], fh)
                return {"step": "b"}

            orch = PortalMigrationOrchestrator(
                service="test-ncd",
                data_dir=tmp,
                steps=[
                    MigrationStep("a", 20, "second", step_a),
                    MigrationStep("b", 10, "first", step_b),
                ],
                hostname="ncd-portal-0",
                registry_filename="ncd_registry.json",
                backup_min_instruments=1,
            )
            r1 = orch.run_startup()
            self.assertTrue(r1["ok"])
            self.assertEqual(calls, ["b", "a"])

            calls.clear()
            r2 = orch.run_startup()
            self.assertTrue(r2["ok"])
            self.assertEqual(calls, [])

    def test_follower_skips_leader_only_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ran = {"seed": False}

            def seed():
                ran["seed"] = True
                return {"seeded": True}

            orch = PortalMigrationOrchestrator(
                service="test-ncd",
                data_dir=tmp,
                steps=[
                    MigrationStep(
                        "seed",
                        10,
                        "leader seed",
                        seed,
                        requires_leader=True,
                    ),
                ],
                hostname="ncd-portal-1",
                leader_ordinal=0,
            )
            self.assertFalse(orch.is_leader)
            report = orch.run_startup()
            self.assertFalse(ran["seed"])
            self.assertEqual(
                report["steps"][0]["status"],
                "skipped",
            )

    @patch("portal_migration_orchestrator.urllib.request.urlopen")
    def test_leader_snapshot_sync(self, mock_urlopen):
        with tempfile.TemporaryDirectory() as tmp:
            registry = os.path.join(tmp, "ncd_registry.json")
            with open(registry, "w", encoding="utf-8") as fh:
                json.dump([], fh)

            class FakeResp:
                def read(self):
                    return json.dumps(
                        {
                            "instruments": [
                                {"ncd_id": "A", "isin": "GB0000000001"},
                                {"ncd_id": "B", "isin": "GB0000000002"},
                            ]
                        }
                    ).encode("utf-8")

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            mock_urlopen.return_value = FakeResp()

            orch = PortalMigrationOrchestrator(
                service="test-ncd",
                data_dir=tmp,
                steps=[
                    MigrationStep(
                        "sync",
                        10,
                        "sync",
                        lambda: orch.apply_leader_snapshot(
                            orch.fetch_leader_registry_snapshot() or []
                        ),
                    )
                ],
                hostname="ncd-portal-1",
                headless_service="ncd-portal",
                registry_filename="ncd_registry.json",
            )
            report = orch.run_startup()
            self.assertTrue(report["ok"])
            with open(registry, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(len(data), 2)


if __name__ == "__main__":
    unittest.main()
