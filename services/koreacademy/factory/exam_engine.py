"""Examination engine: randomized forms, weighting, grading, attempt policy.

Stateless with respect to persistence: the engine holds an in-memory attempt
ledger and audit log suitable for a single replica; callers may supply their
own ``attempt_store`` implementing ``list(key) -> List[dict]`` and
``append(key, record)`` to persist across replicas.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence

from .schools import CERT_BY_CODE, LEVEL_BY_NUM

ENGINE_VERSION = "1.0.0"
DEFAULT_DIFFICULTY_WEIGHTS = {1: 0.2, 2: 0.3, 3: 0.3, 4: 0.15, 5: 0.05}


class AttemptPolicyError(Exception):
    pass


class _MemoryAttemptStore:
    def __init__(self) -> None:
        self._data: Dict[str, List[Dict]] = {}

    def list(self, key: str) -> List[Dict]:
        return list(self._data.get(key, []))

    def append(self, key: str, record: Dict) -> None:
        self._data.setdefault(key, []).append(record)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _strip_answers(q: Dict) -> Dict:
    public = {
        k: v for k, v in q.items() if k not in ("answer", "explanation", "exposure")
    }
    return public


class ExamEngine:
    def __init__(self, question_bank: Dict, attempt_store=None) -> None:
        self.questions: Dict[str, Dict] = {
            q["question_id"]: q for q in question_bank.get("questions", [])
        }
        self.bank_version = (question_bank.get("meta") or {}).get("version", "unknown")
        self._forms: Dict[str, Dict] = {}
        self._exposure: Dict[str, int] = {}
        self._attempts = attempt_store or _MemoryAttemptStore()
        self.audit_log: List[Dict] = []

    # ------------------------------------------------------------------ pools
    def pool(
        self, *, course_code: Optional[str] = None, certification: Optional[str] = None
    ) -> List[Dict]:
        out = []
        for q in self.questions.values():
            tags = q["tags"]
            if course_code and course_code not in tags.get("courses", []):
                continue
            if certification and certification not in tags.get("certifications", []):
                continue
            out.append(q)
        return out

    # ------------------------------------------------------------------ forms
    def build_form(
        self,
        *,
        target: str,
        kind: str = "final",
        n_questions: int = 40,
        seed: Optional[int] = None,
        difficulty_weights: Optional[Dict[int, float]] = None,
        domain_weights: Optional[Dict[str, float]] = None,
        time_limit_minutes: int = 90,
        pass_mark: Optional[int] = None,
        accommodation_time_multiplier: float = 1.0,
        candidate: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict:
        """Assemble a randomized exam form.

        ``target`` is a course code (``KA-…``) or certification code.  Domain
        weighting applies across schools; difficulty weighting across levels
        1-5.  Lower-exposure questions are preferred inside each stratum.
        """
        is_cert = target in CERT_BY_CODE
        pool = (
            self.pool(certification=target)
            if is_cert
            else self.pool(course_code=target)
        )
        if not pool:
            raise ValueError(f"no questions available for target {target}")
        if pass_mark is None:
            level = (
                CERT_BY_CODE[target]["level"]
                if is_cert
                else int(pool[0]["tags"].get("level", 2))
            )
            pass_mark = LEVEL_BY_NUM.get(level, LEVEL_BY_NUM[2])["pass_mark"]

        if candidate:
            self._enforce_attempt_policy(candidate, target, kind)

        seeded = seed is not None
        seed = seed if seeded else random.SystemRandom().randrange(1 << 31)
        rng = random.Random(seed)
        exposure_counts = getattr(self._attempts, "exposure_counts", None)
        if callable(exposure_counts):
            self._exposure = exposure_counts()
        # Exposure balancing only for unseeded forms; an explicit seed must
        # reproduce the exact same form for audit / exam versioning.
        exposure = (
            (lambda q: self._exposure.get(q["question_id"], 0))
            if not seeded
            else (lambda q: 0)
        )
        dweights = {
            int(k): float(v)
            for k, v in (difficulty_weights or DEFAULT_DIFFICULTY_WEIGHTS).items()
        }

        # Stratify by (domain, difficulty).
        strata: Dict[tuple, List[Dict]] = {}
        for q in pool:
            strata.setdefault(
                (q["tags"].get("school"), int(q["difficulty"])), []
            ).append(q)
        domains = sorted({k[0] for k in strata})
        if domain_weights:
            dom_w = {d: float(domain_weights.get(d, 0.0)) for d in domains}
        else:
            dom_w = {d: 1.0 / len(domains) for d in domains}
        total_dw = sum(dom_w.values()) or 1.0
        total_diff = sum(dweights.values()) or 1.0

        n = min(n_questions, len(pool))
        quota: Dict[tuple, int] = {}
        for d in domains:
            for diff, w in dweights.items():
                quota[(d, diff)] = int(
                    round(n * (dom_w[d] / total_dw) * (w / total_diff))
                )

        chosen: List[Dict] = []
        used = set()
        for key, k in quota.items():
            cands = [q for q in strata.get(key, []) if q["question_id"] not in used]
            cands.sort(key=lambda q: q["question_id"])
            cands.sort(key=lambda q: (exposure(q), rng.random()))
            for q in cands[:k]:
                chosen.append(q)
                used.add(q["question_id"])
        # Fill any shortfall with lowest-exposure remaining questions.
        if len(chosen) < n:
            rest = [q for q in pool if q["question_id"] not in used]
            rest.sort(key=lambda q: q["question_id"])
            rest.sort(key=lambda q: (exposure(q), rng.random()))
            for q in rest[: n - len(chosen)]:
                chosen.append(q)
                used.add(q["question_id"])
        rng.shuffle(chosen)
        for q in chosen:
            self._exposure[q["question_id"]] = (
                self._exposure.get(q["question_id"], 0) + 1
            )

        issued = _now()
        limit = int(round(time_limit_minutes * max(1.0, accommodation_time_multiplier)))
        form_id = (
            "FORM-"
            + hashlib.sha256(
                json.dumps(
                    {
                        "target": target,
                        "kind": kind,
                        "seed": seed,
                        "bank": self.bank_version,
                        "candidate": candidate,
                        "questions": [q["question_id"] for q in chosen],
                        "minutes": limit,
                        "pass_mark": pass_mark,
                    },
                    sort_keys=True,
                ).encode("utf-8")
            )
            .hexdigest()[:16]
            .upper()
        )
        form = {
            "form_id": form_id,
            "target": target,
            "kind": kind,
            "seed": seed,
            "engine_version": ENGINE_VERSION,
            "bank_version": self.bank_version,
            "issued_at": issued.isoformat(),
            "expires_at": (issued + timedelta(minutes=limit + 5)).isoformat(),
            "time_limit_minutes": limit,
            "pass_mark": pass_mark,
            "candidate": candidate,
            "question_ids": [q["question_id"] for q in chosen],
            "questions": [_strip_answers(q) for q in chosen],
            "weights": {"difficulty": dweights, "domain": dom_w},
        }
        save_form = getattr(self._attempts, "save_form", None)
        if callable(save_form):
            form = save_form(form)
        record_exposure = getattr(self._attempts, "record_exposure", None)
        if callable(record_exposure):
            record_exposure(form["question_ids"])
        self._forms[form_id] = form
        self._audit(
            "form.issued",
            form_id=form_id,
            target=target,
            kind=kind,
            candidate=candidate,
            questions=len(chosen),
            correlation_id=correlation_id,
        )
        return form

    def mock_exam(self, target: str, form_number: int = 1, **kw) -> Dict:
        """Deterministic mock exam forms 1..N for a target (seeded by number)."""
        seed = int(
            hashlib.sha256(f"mock|{target}|{form_number}".encode("utf-8")).hexdigest()[
                :8
            ],
            16,
        )
        kw.setdefault("n_questions", 30)
        kw.setdefault("time_limit_minutes", 60)
        return self.build_form(
            target=target, kind=f"mock-{form_number}", seed=seed, **kw
        )

    # ---------------------------------------------------------------- grading
    def get_form(self, form_id: str) -> Optional[Dict]:
        get_form = getattr(self._attempts, "get_form", None)
        form = get_form(form_id) if callable(get_form) else None
        return form if form is not None else self._forms.get(form_id)

    def grade(
        self,
        form_id: str,
        answers: Dict[str, object],
        *,
        correlation_id: Optional[str] = None,
        candidate: Optional[str] = None,
    ) -> Dict:
        form = self.get_form(form_id)
        if form is None:
            raise KeyError(f"unknown form {form_id}")
        if candidate is not None and form.get("candidate") != candidate:
            raise PermissionError("exam form belongs to a different candidate")
        get_grade = getattr(self._attempts, "get_grade", None)
        if callable(get_grade):
            existing = get_grade(form_id)
            if existing is not None:
                return existing
        now = _now()
        expired = now > datetime.fromisoformat(form["expires_at"])
        results = []
        earned = 0.0
        for qid in form["question_ids"]:
            q = self.questions[qid]
            score = self._score_question(q, answers.get(qid))
            earned += score
            results.append(
                {
                    "question_id": qid,
                    "score": round(score, 3),
                    "correct_answer": q["answer"],
                    "explanation": q["explanation"],
                }
            )
        total = len(form["question_ids"])
        pct = round((earned / total) * 100) if total else 0
        passed = (pct >= form["pass_mark"]) and not expired
        competencies: Dict[str, List[float]] = {}
        for r, qid in zip(results, form["question_ids"]):
            for comp in self.questions[qid]["tags"].get("competencies", []) or [
                "unmapped"
            ]:
                competencies.setdefault(comp, []).append(r["score"])
        comp_report = {c: round(sum(v) / len(v) * 100) for c, v in competencies.items()}
        weak = sorted([c for c, s in comp_report.items() if s < form["pass_mark"]])
        record = {
            "form_id": form_id,
            "target": form["target"],
            "kind": form["kind"],
            "candidate": form.get("candidate"),
            "score": pct,
            "pass_mark": form["pass_mark"],
            "passed": passed,
            "expired": expired,
            "graded_at": now.isoformat(),
            "results": results,
            "competency_report": comp_report,
            "remediation": [
                f"Review material tagged `{c}` before re-attempting." for c in weak
            ],
            "engine_version": ENGINE_VERSION,
            "bank_version": form["bank_version"],
        }
        save_grade = getattr(self._attempts, "save_grade", None)
        if callable(save_grade):
            key = (
                self._attempt_key(form["candidate"], form["target"], form["kind"])
                if form.get("candidate")
                else None
            )
            record = save_grade(form_id, key, record)
        elif form.get("candidate"):
            self._attempts.append(
                self._attempt_key(form["candidate"], form["target"], form["kind"]),
                {
                    "graded_at": record["graded_at"],
                    "score": pct,
                    "passed": passed,
                    "form_id": form_id,
                },
            )
        self._audit(
            "form.graded",
            form_id=form_id,
            target=form["target"],
            candidate=form.get("candidate"),
            score=record["score"],
            passed=record["passed"],
            correlation_id=correlation_id,
        )
        return record

    @staticmethod
    def _score_question(q: Dict, given) -> float:
        kind = q["type"]
        ans = q["answer"]
        if given is None:
            return 0.0
        if kind in ("mcq", "true_false"):
            try:
                return 1.0 if int(given) == int(ans) else 0.0
            except (TypeError, ValueError):
                return 0.0
        if kind == "multi":
            try:
                g = {int(x) for x in given}
            except (TypeError, ValueError):
                return 0.0
            a = set(ans)
            if not a:
                return 0.0
            # Partial credit: correct picks minus wrong picks, floored at 0.
            return max(0.0, (len(g & a) - len(g - a)) / len(a))
        if kind == "sequence":
            try:
                g = [int(x) for x in given]
            except (TypeError, ValueError):
                return 0.0
            if len(g) != len(ans):
                return 0.0
            return sum(1 for x, y in zip(g, ans) if x == y) / len(ans)
        if kind == "matching":
            try:
                g = {
                    str(k): str(v)
                    for k, v in (given.items() if isinstance(given, dict) else given)
                }
            except Exception:
                return 0.0
            a = {str(k): str(v) for k, v in ans}
            return sum(1 for k, v in a.items() if g.get(k) == v) / len(a) if a else 0.0
        return 0.0

    # -------------------------------------------------------- attempt policy
    @staticmethod
    def _attempt_key(candidate: str, target: str, kind: str) -> str:
        return f"{candidate}|{target}|{kind}"

    def _enforce_attempt_policy(
        self,
        candidate: str,
        target: str,
        kind: str,
        *,
        max_attempts: int = 3,
        cooldown_hours: int = 24,
    ) -> None:
        if kind.startswith("mock"):
            return
        history = self._attempts.list(self._attempt_key(candidate, target, kind))
        if any(h.get("passed") for h in history):
            return
        if len(history) >= max_attempts:
            raise AttemptPolicyError(
                f"attempt limit ({max_attempts}) reached for {target}"
            )
        if history:
            last = datetime.fromisoformat(history[-1]["graded_at"])
            if _now() - last < timedelta(hours=cooldown_hours):
                raise AttemptPolicyError(
                    f"cooldown active until {(last + timedelta(hours=cooldown_hours)).isoformat()}"
                )

    # ------------------------------------------------------------------ audit
    def _audit(self, event: str, **fields) -> None:
        entry = {
            "event": event,
            "at": _now().isoformat(),
            **{k: v for k, v in fields.items() if v is not None},
        }
        self.audit_log.append(entry)

    def exposure_report(self, top: int = 20) -> List[Dict]:
        exposure_counts = getattr(self._attempts, "exposure_counts", None)
        if callable(exposure_counts):
            self._exposure = exposure_counts()
        items = sorted(self._exposure.items(), key=lambda kv: -kv[1])[:top]
        return [{"question_id": k, "exposure": v} for k, v in items]

    def stats(self) -> Dict:
        stats = {
            "engine_version": ENGINE_VERSION,
            "bank_version": self.bank_version,
            "questions": len(self.questions),
            "forms_issued": len(self._forms),
            "audit_entries": len(self.audit_log),
        }
        exam_stats = getattr(self._attempts, "exam_stats", None)
        if callable(exam_stats):
            stats.update(exam_stats())
        return stats
