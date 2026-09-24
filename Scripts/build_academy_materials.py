"""Orchestrate the KoreNet academy / certification material build.

This script chains the certification build tooling that lives under
``docs/whitepapers/build/`` and ``services/koreacademy/`` into a single,
idempotent, CI-friendly entrypoint:

    stage 1  generate_remaining_materials.py   write any missing markdown packs
    stage 2  build_catalogue.py                freeze the curriculum JSON catalogue
    stage 3  build_courses.py + prospectus.py  render branded A4 PDFs (optional)

The PDF stage depends on Playwright (+ a Chromium download) and ``pypdf``.
Those are frequently *not* installed in CI or on a fresh checkout, so this
orchestrator probes for them first. When they are missing (or when Chromium
itself is unavailable) the PDF stages are skipped (not failed) with a recorded
reason, and the script still prints a structured JSON summary and exits 0.

Use ``--require-pdf`` to make a skipped or failed PDF stage a hard error.

Examples::

    python Scripts/build_academy_materials.py --skip-pdf
    python Scripts/build_academy_materials.py
    python Scripts/build_academy_materials.py --only-prospectus
    python Scripts/build_academy_materials.py --only-courses --require-pdf
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------- locations
SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent

BUILD_COURSES_DIR = REPO_ROOT / "docs" / "whitepapers" / "build" / "courses"
GENERATE_REMAINING = BUILD_COURSES_DIR / "generate_remaining_materials.py"
BUILD_COURSES = BUILD_COURSES_DIR / "build_courses.py"
PROSPECTUS = REPO_ROOT / "docs" / "whitepapers" / "build" / "prospectus.py"

BUILD_CATALOGUE = REPO_ROOT / "services" / "koreacademy" / "build_catalogue.py"
CATALOGUE_JSON = (
    REPO_ROOT / "services" / "koreacademy" / "data" / "curriculum_catalogue.json"
)

PROSPECTUS_PDF = (
    REPO_ROOT / "docs" / "whitepapers" / "prospectus" / "korenation-prospectus.pdf"
)
COURSES_PDF_DIR = REPO_ROOT / "docs" / "whitepapers" / "courses_pdf"

_TRUNCATE = 4000


def _run(script: Path, args: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run a build script as a subprocess and capture its result."""

    cmd = [sys.executable, str(script)] + list(args or [])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:  # pragma: no cover - defensive
        return {
            "rc": None,
            "stdout": "",
            "stderr": f"failed to launch: {exc}",
            "cmd": cmd,
        }
    return {
        "rc": proc.returncode,
        "stdout": (proc.stdout or "")[-_TRUNCATE:],
        "stderr": (proc.stderr or "")[-_TRUNCATE:],
        "cmd": cmd,
    }


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):  # pragma: no cover - defensive
        return False


def _chromium_available() -> Dict[str, Any]:
    """Detect whether Playwright's Chromium build is actually present.

    Resolving the executable path does not launch a browser, so this is a cheap
    fail-closed probe: any error (driver missing, browser not downloaded) is
    reported as unavailable rather than raised.
    """

    if not _module_available("playwright"):
        return {"available": False, "reason": "playwright not importable"}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            exe = pw.chromium.executable_path
        if exe and os.path.exists(exe):
            return {"available": True, "executable_path": exe}
        return {
            "available": False,
            "reason": "chromium browser not installed (run: playwright install chromium)",
        }
    except Exception as exc:  # noqa: BLE001 - probe must never hard-fail
        return {"available": False, "reason": f"chromium probe failed: {exc}"}


# --------------------------------------------------------------------- stages
def stage_generate() -> Dict[str, Any]:
    stage: Dict[str, Any] = {"name": "generate_remaining_materials"}
    if not GENERATE_REMAINING.exists():
        stage["status"] = "skipped"
        stage["reason"] = f"missing script: {GENERATE_REMAINING.name}"
        return stage

    result = _run(GENERATE_REMAINING)
    stage["rc"] = result["rc"]
    files_written: Optional[int] = None
    match = re.search(r"wrote\s+(\d+)\s+artefact files", result["stdout"])
    if match:
        files_written = int(match.group(1))
    stage["files_written"] = files_written
    if result["rc"] == 0:
        stage["status"] = "ok"
    else:
        stage["status"] = "failed"
        stage["stderr"] = result["stderr"]
    return stage


def stage_catalogue() -> Dict[str, Any]:
    stage: Dict[str, Any] = {"name": "build_catalogue"}
    if not BUILD_CATALOGUE.exists():
        stage["status"] = "skipped"
        stage["reason"] = "services/koreacademy/build_catalogue.py not present"
        return stage

    result = _run(BUILD_CATALOGUE)
    stage["rc"] = result["rc"]
    stage["catalogue_path"] = str(CATALOGUE_JSON.relative_to(REPO_ROOT))
    stage["catalogue_exists"] = CATALOGUE_JSON.exists()
    total_units: Optional[int] = None
    if CATALOGUE_JSON.exists():
        try:
            data = json.loads(CATALOGUE_JSON.read_text(encoding="utf-8"))
            total_units = data.get("meta", {}).get("total_units")
        except (OSError, ValueError):
            total_units = None
    stage["total_units"] = total_units
    if result["rc"] == 0:
        stage["status"] = "ok"
    else:
        stage["status"] = "failed"
        stage["stderr"] = result["stderr"]
    return stage


def _pdf_skip_stage(name: str, reason: str) -> Dict[str, Any]:
    return {"name": name, "status": "skipped", "reason": reason}


def stage_courses() -> Dict[str, Any]:
    stage: Dict[str, Any] = {"name": "build_courses"}
    if not BUILD_COURSES.exists():
        stage["status"] = "skipped"
        stage["reason"] = f"missing script: {BUILD_COURSES.name}"
        return stage
    result = _run(BUILD_COURSES)
    stage["rc"] = result["rc"]
    stage["output_dir"] = str(COURSES_PDF_DIR.relative_to(REPO_ROOT))
    stage["output_dir_exists"] = COURSES_PDF_DIR.exists()
    if result["rc"] == 0:
        stage["status"] = "ok"
    else:
        stage["status"] = "failed"
        stage["stderr"] = result["stderr"]
    return stage


def stage_prospectus() -> Dict[str, Any]:
    stage: Dict[str, Any] = {"name": "prospectus"}
    if not PROSPECTUS.exists():
        stage["status"] = "skipped"
        stage["reason"] = f"missing script: {PROSPECTUS.name}"
        return stage
    result = _run(PROSPECTUS)
    stage["rc"] = result["rc"]
    stage["pdf_path"] = str(PROSPECTUS_PDF.relative_to(REPO_ROOT))
    stage["pdf_exists"] = PROSPECTUS_PDF.exists()
    if result["rc"] == 0:
        stage["status"] = "ok"
    else:
        stage["status"] = "failed"
        stage["stderr"] = result["stderr"]
    return stage


def run_pdf_stages(args: argparse.Namespace) -> List[Dict[str, Any]]:
    """Probe PDF dependencies, then run the requested PDF stage(s)."""

    want_courses = not args.only_prospectus
    want_prospectus = not args.only_courses

    probe = {
        "playwright": _module_available("playwright"),
        "pypdf": _module_available("pypdf"),
    }
    missing = [name for name, ok in probe.items() if not ok]

    chromium: Dict[str, Any] = {"available": False, "reason": "not probed"}
    if not missing:
        chromium = _chromium_available()

    if missing or not chromium["available"]:
        if missing:
            reason = "missing python deps: " + ", ".join(missing)
        else:
            reason = chromium.get("reason", "chromium unavailable")
        stages: List[Dict[str, Any]] = []
        if want_courses:
            stages.append(_pdf_skip_stage("build_courses", reason))
        if want_prospectus:
            stages.append(_pdf_skip_stage("prospectus", reason))
        return stages

    stages = []
    if want_courses:
        stages.append(stage_courses())
    if want_prospectus:
        stages.append(stage_prospectus())
    return stages


# --------------------------------------------------------------------- cli / main
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Orchestrate the KoreNet academy material build."
    )
    parser.add_argument(
        "--skip-pdf",
        action="store_true",
        help="Skip the Playwright/pypdf PDF render stages entirely.",
    )
    parser.add_argument(
        "--require-pdf",
        action="store_true",
        help="Treat a skipped or failed PDF stage as a hard error (exit 1).",
    )
    parser.add_argument(
        "--only-courses",
        action="store_true",
        help="In the PDF stage, render the course packs only (no prospectus).",
    )
    parser.add_argument(
        "--only-prospectus",
        action="store_true",
        help="In the PDF stage, render the prospectus only (no course packs).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.only_courses and args.only_prospectus:
        print(
            json.dumps(
                {
                    "stages": [],
                    "ok": False,
                    "error": "--only-courses and --only-prospectus are mutually exclusive",
                },
                indent=2,
            )
        )
        return 2

    stages: List[Dict[str, Any]] = []
    stages.append(stage_generate())
    stages.append(stage_catalogue())

    if args.skip_pdf:
        if not args.only_prospectus:
            stages.append(_pdf_skip_stage("build_courses", "--skip-pdf"))
        if not args.only_courses:
            stages.append(_pdf_skip_stage("prospectus", "--skip-pdf"))
    else:
        stages.extend(run_pdf_stages(args))

    any_failed = any(s.get("status") == "failed" for s in stages)
    pdf_names = {"build_courses", "prospectus"}
    pdf_not_ok = any(
        s.get("name") in pdf_names and s.get("status") != "ok" for s in stages
    )

    ok = not any_failed
    if args.require_pdf and pdf_not_ok:
        ok = False

    summary = {"stages": stages, "ok": ok}
    print(json.dumps(summary, indent=2))

    if not ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
