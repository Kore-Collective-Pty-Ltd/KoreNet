"""
KoreAcademy Domain Metrics
==========================
Pure-python, dependency-free, thread-safe business metrics for the KoreAcademy
portal (``services/koreacademy``).

This module is intentionally self-contained:

  - No dependency on ``prometheus_client`` (pure stdlib only).
  - Importable with zero environment configuration.
  - Thread-safe via a module-level :class:`threading.Lock`.
  - Does NOT start any server. The orchestrator merges :func:`render_prometheus`
    output and exposes it at ``/metrics/academy`` alongside the generic
    ``/metrics`` endpoint from ``korenet_observability``.

All metrics use the ``koreacademy_`` namespace prefix and are emitted in valid
Prometheus text exposition format with ``# HELP`` / ``# TYPE`` lines.

No secrets or PII are recorded -- only aggregate counters keyed by
low-cardinality labels (course track, tutor mode, anchor result).

Public API (module-level, thread-safe):
    record_enrollment(track=None) -> None
    record_exam(passed, score)    -> None
    record_credential(track)      -> None
    record_tutor_call(mode)       -> None
    record_anchor(success)        -> None
    render_prometheus()           -> str
    snapshot()                    -> dict
    reset()                       -> None
"""

from __future__ import annotations

import threading
from typing import Dict, Optional

# --- Namespace --------------------------------------------------------------
_NAMESPACE = "koreacademy_"

# --- Thread-safety ----------------------------------------------------------
_LOCK = threading.Lock()

# --- State ------------------------------------------------------------------
# Scalar counters
_enrollments_total = 0
_exam_attempts_total = 0
_exams_passed_total = 0
# Score accumulation (for an average gauge; not exported as a counter label).
_exam_score_sum = 0

# Labeled counters: label-value -> count
_credentials_issued: Dict[str, int] = {}
_tutor_calls: Dict[str, int] = {}
_anchors: Dict[str, int] = {}

_UNKNOWN = "unknown"


# --- Label escaping ---------------------------------------------------------
def _escape_label_value(value: str) -> str:
    """Escape a Prometheus label value per the exposition format spec.

    Backslash, double-quote and newline are escaped; everything else is left
    intact.
    """
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _norm(value: Optional[str]) -> str:
    """Normalize a label value, defaulting empty/None to ``unknown``."""
    if value is None:
        return _UNKNOWN
    text = str(value).strip()
    return text if text else _UNKNOWN


# --- Recording API ----------------------------------------------------------
def record_enrollment(track: Optional[str] = None) -> None:
    """Record a single course enrollment.

    ``track`` is accepted for call-site symmetry with other recorders but the
    aggregate enrollment counter is unlabeled (kept low-cardinality).
    """
    global _enrollments_total
    with _LOCK:
        _enrollments_total += 1


def record_exam(passed: bool, score: int) -> None:
    """Record a single exam attempt and whether it passed."""
    global _exam_attempts_total, _exams_passed_total, _exam_score_sum
    with _LOCK:
        _exam_attempts_total += 1
        try:
            _exam_score_sum += int(score)
        except (TypeError, ValueError):
            pass
        if passed:
            _exams_passed_total += 1


def record_credential(track: str) -> None:
    """Record issuance of a credential for the given course track."""
    key = _norm(track)
    with _LOCK:
        _credentials_issued[key] = _credentials_issued.get(key, 0) + 1


def record_tutor_call(mode: str) -> None:
    """Record an AI-tutor invocation. ``mode`` is typically ``llm`` or ``offline``."""
    key = _norm(mode)
    with _LOCK:
        _tutor_calls[key] = _tutor_calls.get(key, 0) + 1


def record_anchor(success: bool) -> None:
    """Record a credential anchoring attempt and its outcome."""
    key = "success" if success else "failure"
    with _LOCK:
        _anchors[key] = _anchors.get(key, 0) + 1


# --- Rendering helpers ------------------------------------------------------
def _scalar_lines(name: str, help_text: str, metric_type: str, value) -> list:
    return [
        f"# HELP {_NAMESPACE}{name} {help_text}",
        f"# TYPE {_NAMESPACE}{name} {metric_type}",
        f"{_NAMESPACE}{name} {value}",
    ]


def _labeled_lines(
    name: str,
    help_text: str,
    metric_type: str,
    label: str,
    data: Dict[str, int],
) -> list:
    lines = [
        f"# HELP {_NAMESPACE}{name} {help_text}",
        f"# TYPE {_NAMESPACE}{name} {metric_type}",
    ]
    if not data:
        return lines
    for key in sorted(data):
        escaped = _escape_label_value(key)
        lines.append(f'{_NAMESPACE}{name}{{{label}="{escaped}"}} {data[key]}')
    return lines


def render_prometheus() -> str:
    """Render all KoreAcademy metrics as Prometheus exposition text."""
    with _LOCK:
        enrollments = _enrollments_total
        attempts = _exam_attempts_total
        passed = _exams_passed_total
        score_sum = _exam_score_sum
        credentials = dict(_credentials_issued)
        tutor = dict(_tutor_calls)
        anchors = dict(_anchors)

    pass_ratio = (passed / attempts) if attempts else 0.0
    avg_score = (score_sum / attempts) if attempts else 0.0

    lines: list = []
    lines += _scalar_lines(
        "enrollments_total",
        "Total course enrollments recorded.",
        "counter",
        enrollments,
    )
    lines += _scalar_lines(
        "exam_attempts_total",
        "Total exam attempts recorded.",
        "counter",
        attempts,
    )
    lines += _scalar_lines(
        "exams_passed_total",
        "Total exam attempts that passed.",
        "counter",
        passed,
    )
    lines += _labeled_lines(
        "credentials_issued_total",
        "Total credentials issued, by course track.",
        "counter",
        "track",
        credentials,
    )
    lines += _labeled_lines(
        "tutor_calls_total",
        "Total AI tutor invocations, by mode.",
        "counter",
        "mode",
        tutor,
    )
    lines += _labeled_lines(
        "anchors_total",
        "Total credential anchoring attempts, by result.",
        "counter",
        "result",
        anchors,
    )
    lines += _scalar_lines(
        "exam_pass_ratio",
        "Ratio of passed exams to attempts (0..1).",
        "gauge",
        f"{pass_ratio:.6f}",
    )
    lines += _scalar_lines(
        "exam_score_average",
        "Average exam score across all recorded attempts.",
        "gauge",
        f"{avg_score:.6f}",
    )
    return "\n".join(lines) + "\n"


def snapshot() -> Dict[str, object]:
    """Return a JSON-able dict of all current counters and derived values."""
    with _LOCK:
        attempts = _exam_attempts_total
        passed = _exams_passed_total
        score_sum = _exam_score_sum
        snap: Dict[str, object] = {
            "enrollments_total": _enrollments_total,
            "exam_attempts_total": attempts,
            "exams_passed_total": passed,
            "credentials_issued_total": dict(_credentials_issued),
            "tutor_calls_total": dict(_tutor_calls),
            "anchors_total": dict(_anchors),
        }
    snap["exam_pass_ratio"] = (passed / attempts) if attempts else 0.0
    snap["exam_score_average"] = (score_sum / attempts) if attempts else 0.0
    return snap


def reset() -> None:
    """Reset all metric state. Intended for tests only."""
    global _enrollments_total, _exam_attempts_total, _exams_passed_total
    global _exam_score_sum
    with _LOCK:
        _enrollments_total = 0
        _exam_attempts_total = 0
        _exams_passed_total = 0
        _exam_score_sum = 0
        _credentials_issued.clear()
        _tutor_calls.clear()
        _anchors.clear()


__all__ = [
    "record_enrollment",
    "record_exam",
    "record_credential",
    "record_tutor_call",
    "record_anchor",
    "render_prometheus",
    "snapshot",
    "reset",
]
