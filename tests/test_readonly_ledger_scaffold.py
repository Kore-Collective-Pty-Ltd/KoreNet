"""Keep regenerated ledger MCP contracts aligned with the reviewed server."""

import json
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class LedgerScaffoldTest(unittest.TestCase):
    def test_regeneration_preserves_the_ledger_routes_and_backend(self):
        scaffold = runpy.run_path(
            str(ROOT / "Scripts" / "scaffold_readonly_mcp_servers.py")
        )
        relative = Path("Tools/mcp-ledger-server/src/tools.json")
        expected = json.loads((ROOT / relative).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(
                scaffold["main"].__globals__,
                {
                    "ROOT": folder,
                    "TOOLS_DIR": str(Path(folder) / "Tools"),
                    "SERVICES": {"ledger": scaffold["SERVICES"]["ledger"]},
                },
            ):
                scaffold["main"]()
            actual = json.loads((Path(folder) / relative).read_text(encoding="utf-8"))
            manifest = (Path(folder) / "deploy/k8s/mcp-readonly-fleet.yaml").read_text(
                encoding="utf-8"
            )
        self.assertEqual(expected, actual)
        self.assertEqual(actual["baseEnv"], "KORENET_API_URL")
        self.assertIn(actual["baseEnv"], manifest)
        self.assertIn(actual["baseDefault"], manifest)
        routes = {tool["name"]: tool["path"] for tool in actual["tools"]}
        self.assertEqual(routes["ledger_getFinalityStatus"], "/api/v1/ledger/finality")
        self.assertEqual(
            routes["ledger_getTruthState"],
            "/api/v1/financial-truth/settlement/truth-status",
        )
        self.assertEqual(
            routes["ledger_getReportingSnapshot"], "/api/v1/ledger/reporting/snapshot"
        )
        self.assertFalse(
            any(route.startswith("/api/ledger-dashboard/") for route in routes.values())
        )
