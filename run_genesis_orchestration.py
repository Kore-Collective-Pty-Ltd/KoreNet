#!/usr/bin/env python3
"""Genesis ecosystem runner — delegates to Omega Ultra sovereign orchestrator."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.orchestration.omega_ultra_ecosystem_orchestrator import (  # noqa: E402
    OmegaUltraEcosystemOrchestrator,
    OrchestratorConfig,
)


def main() -> int:
    config = OrchestratorConfig(
        parallel=50,
        repeat=5,
        sovereign_stack=True,
        evidence_dir=REPO_ROOT / "artifacts" / "omega_ultra_orchestration",
    )
    report = OmegaUltraEcosystemOrchestrator(config).run()
    print(f"execution_id={report['execution_id']} success={report['success']}")
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
