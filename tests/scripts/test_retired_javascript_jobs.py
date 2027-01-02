"""The archived financial JS entry points must refuse before loading dependencies."""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REFUSAL = (
    'throw new Error("RETIRED (fail-closed): archived remediation; '
    'do not execute.");'
)
FILES = (
    "omega777_gs_nostro_estate.js",
    "omega777_payment_instructions_001.js",
    "omega777_sa_estate_completion.js",
    "repair_7777m_internal_ledger.js",
)


class RetiredJavascriptTests(unittest.TestCase):
    def test_only_executable_statement_is_refusal(self):
        for name in FILES:
            with self.subTest(name=name):
                self.assertTrue((ROOT / "retired" / "pg-scripts" / name).is_file())
                source = (ROOT / "Scripts" / name).read_text(encoding="utf-8")
                statements = [
                    line.strip()
                    for line in source.splitlines()
                    if line.strip() and not line.lstrip().startswith("//")
                ]
                self.assertEqual(statements, [REFUSAL])

    @unittest.skipUnless(shutil.which("node"), "Node runtime unavailable")
    def test_refuses_without_execution(self):
        self.test_only_executable_statement_is_refusal()
        for name in FILES:
            with self.subTest(name=name):
                result = subprocess.run(
                    ["node", str(ROOT / "Scripts" / name)],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("RETIRED (fail-closed):", result.stderr)


if __name__ == "__main__":
    unittest.main()
