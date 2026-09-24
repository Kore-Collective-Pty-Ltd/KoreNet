"""CLI entrypoint: ``python -m korenet_infrastructure.ml_feedback``.

Runs one feedback-loop cycle and prints a structured JSON summary. Intended to
be driven by a Kubernetes CronJob.
"""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict

from .loop import FeedbackLoop


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter('{"level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}')
    )
    root = logging.getLogger("korenet.ml_feedback")
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)


def main() -> int:
    _configure_logging()
    loop = FeedbackLoop()
    report = loop.run_cycle()
    summary = {
        "correlationId": report.correlation_id,
        "ingested": report.ingested,
        "curated": report.curated,
        "datasetPath": report.dataset_path,
        "evaluationId": report.evaluation_id,
        "promote": report.decision.promote if report.decision else None,
        "reasons": list(report.decision.reasons) if report.decision else [],
        "skippedReason": report.skipped_reason,
    }
    print(json.dumps(summary, separators=(",", ":")))
    # Exit non-zero only on hard failure; a "hold" verdict is a valid outcome.
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
