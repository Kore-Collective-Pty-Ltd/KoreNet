#!/usr/bin/env python
"""Omega777 CLI — Start the sovereign monetary system."""

import asyncio
import sys

import structlog

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
)


def main() -> None:
    from .orchestrator import Omega777Orchestrator

    orchestrator = Omega777Orchestrator()

    try:
        asyncio.run(orchestrator.start())
    except KeyboardInterrupt:
        orchestrator.stop()
        sys.exit(0)


if __name__ == "__main__":
    main()
