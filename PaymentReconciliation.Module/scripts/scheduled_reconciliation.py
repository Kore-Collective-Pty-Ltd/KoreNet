#!/usr/bin/env python3
"""
Scheduled reconciliation job for polling-based reconciliation
Can be run via cron or Kubernetes CronJob
"""

import logging
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from services.reconciliation_service import reconcile_all_providers

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

logger = logging.getLogger(__name__)


def main():
    """Run scheduled reconciliation for all providers"""
    logger.info(f"Starting scheduled reconciliation at {datetime.now()}")

    try:
        results = reconcile_all_providers()

        total_matched = sum(r.get("matched", 0) for r in results)
        total_processed = sum(r.get("total_unmatched", 0) for r in results)

        logger.info(
            f"Scheduled reconciliation completed: "
            f"{total_matched}/{total_processed} settlements matched"
        )

        for result in results:
            if result.get("success"):
                logger.info(
                    f"  [{result['provider']}] "
                    f"{result.get('matched', 0)}/{result.get('total_unmatched', 0)} matched"
                )
            else:
                logger.error(f"  [{result['provider']}] Failed: {result.get('error')}")

        return 0
    except Exception as e:
        logger.exception("Scheduled reconciliation failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
