"""Proctored examination and oral (viva) assessment workflows.

Pure domain logic over a pluggable store (duck-typed, like the exam engine's
``attempt_store``).  Both workflows are fail-closed:

* A proctored final whose session is flagged, voided, or missing when the
  target requires proctoring never releases a credential — the grade is held
  ``under_review`` until an authorised reviewer disposes of it.
* A viva is finalised only when every panel assessor has scored every rubric
  criterion; level >= 5 targets require a two-assessor panel, and a wide
  divergence between assessors routes to moderation instead of a verdict.

No learner PII is placed in event payloads; candidates are referenced by the
same e-mail key the portal already uses for credentials, and public views are
derived through :mod:`factory.credentials`.
"""

from __future__ import annotations

import hashlib
import threading
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

from .schools import CERT_BY_CODE, LEVEL_BY_NUM

PROCTOR_MODES = ("self-attested", "live", "recorded")
PROCTOR_REQUIRED_FROM_LEVEL = 3
INTEGRITY_THRESHOLD = 70
EVENT_PENALTIES: Dict[str, int] = {
    "focus_lost": 5,
    "tab_switch": 5,
    "fullscreen_exit": 10,
    "copy_paste": 10,
    "network_change": 5,
    "no_face": 15,
    "multiple_faces": 25,
    "unauthorized_device": 30,
    "identity_recheck_failed": 50,
    "proctor_note": 0,
}
IDENTITY_METHODS = ("koreid", "m365", "manual-proctor")
VIVA_PANEL_FROM_LEVEL = 5
VIVA_DIVERGENCE_POINTS = 20
DEFAULT_ORAL_RUBRIC: List[Dict] = [
    {"criterion": "Architecture reasoning and trade-offs", "weight": 30},
    {
        "criterion": "Operational controls (confirmation gate, Key Vault-only secrets, correlationId)",
        "weight": 30,
    },
    {"criterion": "Evidence and traceability to estate components", "weight": 20},
    {"criterion": "Clarity of defence under questioning", "weight": 20},
]


class AssessmentError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16].upper()


def target_level(target: str, courses_by_code: Dict[str, Dict]) -> Optional[int]:
    if target in CERT_BY_CODE:
        return int(CERT_BY_CODE[target]["level"])
    course = courses_by_code.get(target)
    return int(course["level"]) if course else None


def proctoring_required(target: str, courses_by_code: Dict[str, Dict]) -> bool:
    lvl = target_level(target, courses_by_code)
    return lvl is not None and lvl >= PROCTOR_REQUIRED_FROM_LEVEL


def viva_required(target: str, courses_by_code: Dict[str, Dict]) -> bool:
    if target in CERT_BY_CODE:
        return (
            bool(CERT_BY_CODE[target]["practical"])
            and CERT_BY_CODE[target]["level"] >= 4
        )
    course = courses_by_code.get(target)
    if not course:
        return False
    practical = (course.get("assessment", {}).get("practical_exam") or {}).get(
        "required", False
    )
    return bool(practical) and int(course["level"]) >= 4


# --------------------------------------------------------------------------- #
# In-memory store (single replica / tests)                                      #
# --------------------------------------------------------------------------- #
class MemoryAssessmentStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proctor: Dict[str, Dict] = {}
        self._by_form: Dict[str, str] = {}
        self._viva: Dict[str, Dict] = {}
        self._passports: Dict[str, Dict] = {}

    def save_proctor_session(self, session: Dict) -> Dict:
        with self._lock:
            self._proctor[session["session_id"]] = session
            self._by_form[session["form_id"]] = session["session_id"]
            return dict(session)

    def get_proctor_session(self, session_id: str) -> Optional[Dict]:
        with self._lock:
            s = self._proctor.get(session_id)
            return dict(s) if s else None

    def get_proctor_session_for_form(self, form_id: str) -> Optional[Dict]:
        with self._lock:
            sid = self._by_form.get(form_id)
            return dict(self._proctor[sid]) if sid else None

    def list_proctor_sessions(self, candidate: str) -> List[Dict]:
        with self._lock:
            return [
                dict(s) for s in self._proctor.values() if s["candidate"] == candidate
            ]

    def save_viva(self, viva: Dict) -> Dict:
        with self._lock:
            self._viva[viva["viva_id"]] = viva
            return dict(viva)

    def get_viva(self, viva_id: str) -> Optional[Dict]:
        with self._lock:
            v = self._viva.get(viva_id)
            return dict(v) if v else None

    def list_vivas(self, candidate: str) -> List[Dict]:
        with self._lock:
            return [dict(v) for v in self._viva.values() if v["candidate"] == candidate]

    def save_passport_snapshot(self, snapshot: Dict) -> Dict:
        with self._lock:
            self._passports[snapshot["passport_id"]] = snapshot
            return dict(snapshot)

    def get_passport_snapshot(self, passport_id: str) -> Optional[Dict]:
        with self._lock:
            p = self._passports.get(passport_id)
            return dict(p) if p else None


# --------------------------------------------------------------------------- #
# Proctoring                                                                    #
# --------------------------------------------------------------------------- #
class ProctorService:
    def __init__(self, store=None) -> None:
        self.store = store or MemoryAssessmentStore()

    def open_session(
        self,
        *,
        form: Dict,
        candidate: str,
        mode: str,
        identity: Dict,
        environment: Dict,
        correlation_id: Optional[str] = None,
    ) -> Dict:
        if mode not in PROCTOR_MODES:
            raise AssessmentError(f"unknown proctor mode {mode}")
        if form.get("candidate") and form["candidate"] != candidate:
            raise AssessmentError("form belongs to a different candidate")
        existing = self.store.get_proctor_session_for_form(form["form_id"])
        if existing:
            return existing
        method = identity.get("method")
        if method not in IDENTITY_METHODS:
            raise AssessmentError("identity method not accepted")
        if not identity.get("verified"):
            raise AssessmentError("identity not verified; session refused")
        required_env = ("single_display", "fullscreen")
        missing = [k for k in required_env if not environment.get(k)]
        if mode != "self-attested" and not environment.get("camera"):
            missing.append("camera")
        if missing:
            raise AssessmentError(
                f"environment attestation incomplete: {', '.join(missing)}"
            )
        opened = _now()
        session = {
            "session_id": "PROC-" + _digest(form["form_id"], candidate, _iso(opened)),
            "form_id": form["form_id"],
            "target": form["target"],
            "candidate": candidate,
            "mode": mode,
            "status": "open",
            "opened_at": _iso(opened),
            "closed_at": None,
            "identity": {
                "method": method,
                "verified": True,
                "reference": identity.get("reference"),
            },
            "environment": {
                k: bool(environment.get(k))
                for k in ("single_display", "fullscreen", "camera", "microphone")
            },
            "events": [],
            "integrity_score": 100,
            "verdict": None,
            "review": None,
            "correlation_id": correlation_id,
        }
        return self.store.save_proctor_session(session)

    def record_event(
        self,
        session_id: str,
        *,
        event_type: str,
        detail: Optional[str] = None,
        at: Optional[str] = None,
    ) -> Dict:
        session = self.store.get_proctor_session(session_id)
        if not session:
            raise KeyError(session_id)
        if session["status"] != "open":
            raise AssessmentError("session is not open")
        if event_type not in EVENT_PENALTIES:
            raise AssessmentError(f"unknown proctor event {event_type}")
        session["events"].append(
            {
                "type": event_type,
                "at": at or _iso(_now()),
                "detail": (detail or "")[:200],
            }
        )
        penalty = sum(EVENT_PENALTIES[e["type"]] for e in session["events"])
        session["integrity_score"] = max(0, 100 - penalty)
        return self.store.save_proctor_session(session)

    def close_session(self, session_id: str, *, reason: str = "submitted") -> Dict:
        session = self.store.get_proctor_session(session_id)
        if not session:
            raise KeyError(session_id)
        if session["status"] != "open":
            return session
        session["status"] = "closed"
        session["closed_at"] = _iso(_now())
        session["close_reason"] = reason
        session["verdict"] = (
            "clear" if session["integrity_score"] >= INTEGRITY_THRESHOLD else "flagged"
        )
        return self.store.save_proctor_session(session)

    def review(
        self, session_id: str, *, reviewer: str, decision: str, note: str
    ) -> Dict:
        session = self.store.get_proctor_session(session_id)
        if not session:
            raise KeyError(session_id)
        if decision not in ("clear", "uphold", "void"):
            raise AssessmentError("decision must be clear | uphold | void")
        if reviewer == session["candidate"]:
            raise AssessmentError("a candidate cannot review their own session")
        if session["status"] == "open":
            self.close_session(session_id, reason="reviewer-closed")
            session = self.store.get_proctor_session(session_id)
        if not note.strip():
            raise AssessmentError("review note required")
        session["review"] = {
            "reviewer": reviewer,
            "decision": decision,
            "note": note.strip()[:500],
            "at": _iso(_now()),
        }
        session["verdict"] = {"clear": "clear", "uphold": "flagged", "void": "void"}[
            decision
        ]
        session["status"] = "reviewed"
        return self.store.save_proctor_session(session)

    def disposition(self, form: Dict, courses_by_code: Dict[str, Dict]) -> Dict:
        """Decide whether a graded form may release a credential."""
        session = self.store.get_proctor_session_for_form(form["form_id"])
        required = form.get("kind") == "final" and proctoring_required(
            form["target"], courses_by_code
        )
        if session is None:
            if required:
                return {
                    "disposition": "unproctored",
                    "credential_eligible": False,
                    "session_id": None,
                    "reason": "proctored session required for this level",
                }
            return {
                "disposition": "not-required",
                "credential_eligible": True,
                "session_id": None,
            }
        if session["status"] == "open":
            return {
                "disposition": "session-open",
                "credential_eligible": False,
                "session_id": session["session_id"],
                "reason": "close the proctor session before grading",
            }
        verdict = session["verdict"]
        if verdict == "clear":
            return {
                "disposition": "clear",
                "credential_eligible": True,
                "session_id": session["session_id"],
                "integrity_score": session["integrity_score"],
            }
        if verdict == "void":
            return {
                "disposition": "void",
                "credential_eligible": False,
                "session_id": session["session_id"],
                "reason": "session voided by reviewer",
            }
        return {
            "disposition": "under_review",
            "credential_eligible": False,
            "session_id": session["session_id"],
            "integrity_score": session["integrity_score"],
            "reason": "integrity below threshold; reviewer decision pending",
        }


# --------------------------------------------------------------------------- #
# Oral / viva assessment                                                        #
# --------------------------------------------------------------------------- #
class VivaService:
    def __init__(self, store=None) -> None:
        self.store = store or MemoryAssessmentStore()

    @staticmethod
    def _validate_rubric(rubric: Iterable[Dict]) -> List[Dict]:
        rubric = [dict(r) for r in rubric]
        if not rubric:
            raise AssessmentError("rubric is empty")
        names = [r.get("criterion") for r in rubric]
        if len(set(names)) != len(names) or not all(names):
            raise AssessmentError("rubric criteria must be unique and named")
        total = sum(int(r.get("weight", 0)) for r in rubric)
        if total != 100:
            raise AssessmentError(f"rubric weights must total 100 (got {total})")
        return rubric

    def schedule(
        self,
        *,
        candidate: str,
        target: str,
        level: int,
        assessors: List[str],
        scheduled_at: str,
        rubric: Optional[List[Dict]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict:
        if level not in LEVEL_BY_NUM:
            raise AssessmentError("unknown level")
        panel = sorted({a for a in assessors if a and a != candidate})
        needed = 2 if level >= VIVA_PANEL_FROM_LEVEL else 1
        if len(panel) < needed:
            raise AssessmentError(
                f"level {level} viva requires {needed} independent assessor(s)"
            )
        try:
            datetime.fromisoformat(scheduled_at)
        except ValueError:
            raise AssessmentError("scheduled_at must be ISO-8601")
        rubric = self._validate_rubric(rubric or DEFAULT_ORAL_RUBRIC)
        viva = {
            "viva_id": "VIVA-"
            + _digest(candidate, target, scheduled_at, ",".join(panel)),
            "candidate": candidate,
            "target": target,
            "level": level,
            "pass_mark": LEVEL_BY_NUM[level]["pass_mark"],
            "panel": panel,
            "scheduled_at": scheduled_at,
            "rubric": rubric,
            "assessments": {},
            "status": "scheduled",
            "outcome": None,
            "created_at": _iso(_now()),
            "correlation_id": correlation_id,
        }
        return self.store.save_viva(viva)

    def record_assessment(
        self, viva_id: str, *, assessor: str, scores: Dict[str, int], notes: str = ""
    ) -> Dict:
        viva = self.store.get_viva(viva_id)
        if not viva:
            raise KeyError(viva_id)
        if viva["status"] in ("passed", "failed", "withdrawn"):
            raise AssessmentError("viva already finalised")
        if assessor not in viva["panel"]:
            raise AssessmentError("assessor is not on the panel")
        if assessor in viva["assessments"]:
            raise AssessmentError("assessor has already recorded scores")
        criteria = [r["criterion"] for r in viva["rubric"]]
        missing = [c for c in criteria if c not in scores]
        if missing:
            raise AssessmentError(f"scores missing for: {', '.join(missing)}")
        clean = {}
        for c in criteria:
            v = scores[c]
            if type(v) is not int or not 0 <= v <= 100:
                raise AssessmentError(f"score for '{c}' must be an integer 0-100")
            clean[c] = v
        weights = {r["criterion"]: int(r["weight"]) for r in viva["rubric"]}
        total = round(sum(clean[c] * weights[c] for c in criteria) / 100)
        viva["assessments"][assessor] = {
            "scores": clean,
            "total": total,
            "notes": notes.strip()[:1000],
            "at": _iso(_now()),
        }
        viva["status"] = "in-progress"
        return self.store.save_viva(viva)

    def finalise(self, viva_id: str) -> Dict:
        viva = self.store.get_viva(viva_id)
        if not viva:
            raise KeyError(viva_id)
        pending = [a for a in viva["panel"] if a not in viva["assessments"]]
        if pending:
            raise AssessmentError(f"awaiting assessors: {', '.join(pending)}")
        totals = [a["total"] for a in viva["assessments"].values()]
        score = round(sum(totals) / len(totals))
        spread = max(totals) - min(totals)
        if spread > VIVA_DIVERGENCE_POINTS:
            viva["status"] = "moderation-required"
            viva["outcome"] = {
                "score": score,
                "spread": spread,
                "passed": None,
                "reason": f"assessor totals differ by {spread} points",
            }
        else:
            passed = score >= viva["pass_mark"]
            viva["status"] = "passed" if passed else "failed"
            viva["outcome"] = {"score": score, "spread": spread, "passed": passed}
        viva["finalised_at"] = _iso(_now())
        return self.store.save_viva(viva)

    def moderate(self, viva_id: str, *, moderator: str, score: int, note: str) -> Dict:
        viva = self.store.get_viva(viva_id)
        if not viva:
            raise KeyError(viva_id)
        if viva["status"] != "moderation-required":
            raise AssessmentError("viva is not awaiting moderation")
        if moderator in viva["panel"] or moderator == viva["candidate"]:
            raise AssessmentError(
                "moderator must be independent of the panel and candidate"
            )
        if type(score) is not int or not 0 <= score <= 100 or not note.strip():
            raise AssessmentError("moderated score (0-100) and note are required")
        passed = score >= viva["pass_mark"]
        viva["outcome"] = {
            **viva["outcome"],
            "score": score,
            "passed": passed,
            "moderated_by": moderator,
            "moderation_note": note.strip()[:500],
        }
        viva["status"] = "passed" if passed else "failed"
        viva["finalised_at"] = _iso(_now())
        return self.store.save_viva(viva)

    def passed_for(self, candidate: str, target: str) -> bool:
        return any(
            v["target"] == target and v["status"] == "passed"
            for v in self.store.list_vivas(candidate)
        )
