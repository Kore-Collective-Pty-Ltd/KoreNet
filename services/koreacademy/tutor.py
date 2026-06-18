"""KoreAcademy online AI-assisted tutor engine.

A sovereign, fail-open study tutor for the KoreAcademy certification portal.
The tutor grounds its answers in the supplied course curriculum (the lesson
text from ``courses.py``) and KoreNet doctrine, and it explicitly refuses to
invent financial or operational values.

Two modes, selected automatically per call:

* ``llm``     - Azure OpenAI is configured via environment and reachable. The
                deployment is called over plain HTTPS with the ``requests``
                library (no dependency on the ``openai`` package).
* ``offline`` - No configuration, the optional ``requests`` library is missing,
                or the remote call failed/timed out. A deterministic keyword
                retrieval over the course's lesson titles/bodies produces a
                helpful, grounded study answer plus citations.

Operating constraints (AGENTS.md):

* The module imports with ZERO required environment variables and WITHOUT any
  optional third-party package installed - every optional import is guarded
  and lazy.
* Every log line carries a ``correlationId``; structured JSON logging is used
  when ``korenet_observability`` is importable, otherwise stdlib logging.
* Secrets (API keys) are NEVER logged, echoed, or returned.
* This is a read/education surface, so the tutor degrades gracefully (fail
  open) on any remote outage rather than erroring the learner's request.

Public API:
    Tutor                 - the tutor engine class
    Tutor.ask(...)        - answer a question (dict result)
    get_tutor()           - process-wide ``Tutor`` singleton
    tutor_status()        - configuration / provider / mode snapshot
"""

from __future__ import annotations

import os
import re
import threading
import uuid
from typing import Any, Dict, List, Optional, Sequence

SERVICE_NAME = "koreacademy-tutor"

# Default Azure OpenAI data-plane API version used when none is configured.
_DEFAULT_API_VERSION = "2024-02-15-preview"

# Conservative network timeout (seconds). Fail open quickly on any outage.
_HTTP_TIMEOUT = 12

# How many lessons the offline retriever cites / summarises at most.
_MAX_CITATIONS = 3

# Maximum characters of a lesson body the offline answer will quote.
_MAX_BODY_CHARS = 360


# --------------------------------------------------------------------------- #
# Logging (structured JSON when available, stdlib otherwise)                   #
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - exercised implicitly by import
    from korenet_observability import KoreSovereignLogger  # type: ignore

    _LOG = KoreSovereignLogger(SERVICE_NAME)

    def _log_info(message: str, **ctx: Any) -> None:
        _LOG.info(message, operation="tutor", **ctx)

    def _log_warning(message: str, **ctx: Any) -> None:
        _LOG.warning(message, operation="tutor", **ctx)

except Exception:  # pragma: no cover - fallback path
    import json as _json
    import logging as _logging

    _STD = _logging.getLogger(SERVICE_NAME)

    def _log_info(message: str, **ctx: Any) -> None:
        _STD.info(_json.dumps({"severity": "INFO", "message": message, **ctx}))

    def _log_warning(message: str, **ctx: Any) -> None:
        _STD.warning(_json.dumps({"severity": "WARNING", "message": message, **ctx}))


def _correlation_id(supplied: Optional[str]) -> str:
    """Resolve a correlationId: caller-supplied, then flask.g, then a fresh id."""
    if supplied:
        return supplied
    try:  # flask may not be installed / no request context
        from flask import g  # type: ignore

        cid = g.get("correlation_id")  # type: ignore[attr-defined]
        if cid:
            return str(cid)
    except Exception:
        pass
    return uuid.uuid4().hex


# --------------------------------------------------------------------------- #
# Configuration                                                               #
# --------------------------------------------------------------------------- #
def _resolve_config() -> Optional[Dict[str, str]]:
    """Return Azure OpenAI config if fully present, else ``None``.

    Accepts either the standard Azure OpenAI variable names or the KoreNet
    tutor-specific aliases. The API key is read but never logged or returned.
    """
    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT") or os.environ.get(
        "KORE_TUTOR_ENDPOINT"
    )
    key = os.environ.get("AZURE_OPENAI_API_KEY") or os.environ.get("KORE_TUTOR_KEY")
    deployment = os.environ.get("AZURE_OPENAI_DEPLOYMENT") or os.environ.get(
        "KORE_TUTOR_DEPLOYMENT"
    )
    api_version = (
        os.environ.get("AZURE_OPENAI_API_VERSION")
        or os.environ.get("KORE_TUTOR_API_VERSION")
        or _DEFAULT_API_VERSION
    )
    if endpoint and key and deployment:
        return {
            "endpoint": endpoint.rstrip("/"),
            "key": key,
            "deployment": deployment,
            "api_version": api_version,
        }
    return None


def _provider_label(cfg: Optional[Dict[str, str]]) -> str:
    return "azure-openai" if cfg else "offline-retrieval"


# --------------------------------------------------------------------------- #
# Grounding helpers                                                           #
# --------------------------------------------------------------------------- #
_DOCTRINE = (
    "KoreNet doctrine: this is a sovereign, fail-closed payments and settlement "
    "platform. Every consequential action carries a correlationId and is "
    "event-sourced and auditable. Secrets and PII are never stored, logged or "
    "transmitted. State-changing runbooks require an exact confirmation phrase "
    "and pass a PNR preflight (refused unless Armed and the kill-switch is "
    "clear). Read tools never change state."
)

_REFUSAL_GUARDRAIL = (
    "You must never invent or guess specific financial figures, balances, "
    "settlement amounts, rates, account numbers, credentials or other "
    "operational values. If a value is not present in the supplied lessons, say "
    "it is not in the course material and point the learner to the authoritative "
    "read-only tools or their operator."
)

_STOPWORDS = frozenset("""
    a an and the of to in on for with is are be by as at from or it its this that
    these those into over under how what why when where which who whom do does did
    can could should would will shall may might must i you we they he she them us
    me my your our their his her about than then so if not no yes
    """.split())


def _tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 1]


def _keywords(text: str) -> List[str]:
    return [t for t in _tokenize(text) if t not in _STOPWORDS]


def _lessons_of(course: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not course:
        return []
    lessons = course.get("lessons") or []
    out: List[Dict[str, Any]] = []
    for lesson in lessons:
        if isinstance(lesson, dict):
            out.append(
                {
                    "title": str(lesson.get("title", "")),
                    "body": str(lesson.get("body", "")),
                }
            )
    return out


def _rank_lessons(
    question: str,
    lessons: Sequence[Dict[str, Any]],
    lesson_title: Optional[str],
) -> List[Dict[str, Any]]:
    """Score lessons by keyword overlap with the question (title weighted)."""
    q_terms = set(_keywords(question))
    ranked: List[Dict[str, Any]] = []
    for lesson in lessons:
        title = lesson["title"]
        body = lesson["body"]
        title_terms = set(_keywords(title))
        body_terms = set(_keywords(body))
        score = 3 * len(q_terms & title_terms) + len(q_terms & body_terms)
        if lesson_title and lesson_title.strip().lower() == title.strip().lower():
            score += 5
        ranked.append({"title": title, "body": body, "score": score})
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked


def _grounding_block(course: Optional[Dict[str, Any]]) -> str:
    """Compact, model-facing rendering of the course curriculum for grounding."""
    if not course:
        return (
            "No specific course was supplied; answer generally from KoreNet doctrine."
        )
    lines = [
        f"Course: {course.get('title', 'Unknown')} "
        f"({course.get('track_name', 'KoreNet')}, level {course.get('level', 'n/a')}).",
        "Lessons (use ONLY this material for course-specific facts):",
    ]
    for idx, lesson in enumerate(_lessons_of(course), start=1):
        lines.append(f"{idx}. {lesson['title']}: {lesson['body']}")
    return "\n".join(lines)


def _build_system_prompt(course: Optional[Dict[str, Any]]) -> str:
    return (
        "You are the KoreAcademy Tutor, a sovereign study assistant for the "
        "KoreNet certification platform. Help the learner understand the course "
        "material clearly and concisely, and prepare them for the graded exam.\n\n"
        f"{_DOCTRINE}\n\n"
        f"{_REFUSAL_GUARDRAIL}\n\n"
        "Ground every course-specific statement in the lesson material below. "
        "When you use a lesson, name its title so the learner can review it. If "
        "the question is outside the supplied material, say so plainly and give "
        "general study guidance.\n\n"
        f"{_grounding_block(course)}"
    )


def _normalise_history(
    history: Optional[Sequence[Any]],
) -> List[Dict[str, str]]:
    """Coerce assorted history shapes into chat messages, dropping anything odd."""
    messages: List[Dict[str, str]] = []
    if not history:
        return messages
    for item in history:
        if not isinstance(item, dict):
            continue
        if "role" in item and "content" in item:
            role = str(item["role"]).lower()
            if role not in ("user", "assistant", "system"):
                role = "user"
            content = str(item["content"]).strip()
            if content:
                messages.append({"role": role, "content": content})
            continue
        # Tolerate {"question": ..., "answer": ...} turn shape.
        q = str(item.get("question", "")).strip()
        a = str(item.get("answer", "")).strip()
        if q:
            messages.append({"role": "user", "content": q})
        if a:
            messages.append({"role": "assistant", "content": a})
    # Keep history bounded so prompts stay small and predictable.
    return messages[-8:]


# --------------------------------------------------------------------------- #
# Tutor engine                                                                #
# --------------------------------------------------------------------------- #
class Tutor:
    """Stateless online tutor engine (safe to share across threads)."""

    def __init__(self) -> None:
        self._cfg = _resolve_config()

    # -- public API -------------------------------------------------------- #
    def ask(
        self,
        question: str,
        *,
        course: Optional[Dict[str, Any]] = None,
        lesson_title: Optional[str] = None,
        history: Optional[Sequence[Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Answer ``question`` grounded in ``course`` lesson material.

        Returns a dict with keys ``answer``, ``citations``, ``model``, ``mode``
        and ``correlation_id``. Never raises for normal operational failures -
        any remote problem degrades to the deterministic offline answer.
        """
        cid = _correlation_id(correlation_id)
        question = (question or "").strip()
        if not question:
            return {
                "answer": (
                    "Ask me anything about this course - a concept, a lesson, or "
                    "what to focus on for the exam."
                ),
                "citations": [],
                "model": "none",
                "mode": "offline",
                "correlation_id": cid,
            }

        if self._cfg:
            llm = self._ask_llm(question, course, lesson_title, history, cid)
            if llm is not None:
                return llm
            _log_warning(
                "tutor LLM unavailable, degrading to offline answer",
                correlationId=cid,
                mode="offline",
            )

        return self._ask_offline(question, course, lesson_title, cid)

    # -- LLM path ---------------------------------------------------------- #
    def _ask_llm(
        self,
        question: str,
        course: Optional[Dict[str, Any]],
        lesson_title: Optional[str],
        history: Optional[Sequence[Any]],
        cid: str,
    ) -> Optional[Dict[str, Any]]:
        cfg = self._cfg
        if not cfg:
            return None
        try:
            import requests  # lazy: optional at import time
        except Exception:
            return None

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": _build_system_prompt(course)}
        ]
        messages.extend(_normalise_history(history))
        user_content = question
        if lesson_title:
            user_content = f"(Lesson focus: {lesson_title})\n{question}"
        messages.append({"role": "user", "content": user_content})

        url = (
            f"{cfg['endpoint']}/openai/deployments/{cfg['deployment']}"
            f"/chat/completions?api-version={cfg['api_version']}"
        )
        payload = {
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 700,
        }
        try:
            resp = requests.post(
                url,
                json=payload,
                headers={
                    "api-key": cfg["key"],
                    "Content-Type": "application/json",
                },
                timeout=_HTTP_TIMEOUT,
            )
        except Exception as exc:  # network / timeout - fail open
            _log_warning(
                "tutor Azure OpenAI request failed",
                correlationId=cid,
                error_type=type(exc).__name__,
            )
            return None

        if resp.status_code != 200:
            # Do not log response body - it can echo request content; status only.
            _log_warning(
                "tutor Azure OpenAI non-200 response",
                correlationId=cid,
                status_code=resp.status_code,
            )
            return None

        try:
            data = resp.json()
            answer = data["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            _log_warning(
                "tutor Azure OpenAI malformed response",
                correlationId=cid,
                error_type=type(exc).__name__,
            )
            return None

        if not answer:
            return None

        model = str(data.get("model") or cfg["deployment"])
        citations = self._citations(question, course, lesson_title)
        _log_info(
            "tutor answered via Azure OpenAI",
            correlationId=cid,
            mode="llm",
            model=model,
            course_id=(course or {}).get("id"),
        )
        return {
            "answer": answer,
            "citations": citations,
            "model": model,
            "mode": "llm",
            "correlation_id": cid,
        }

    # -- offline path ------------------------------------------------------ #
    def _ask_offline(
        self,
        question: str,
        course: Optional[Dict[str, Any]],
        lesson_title: Optional[str],
        cid: str,
    ) -> Dict[str, Any]:
        lessons = _lessons_of(course)
        title = (course or {}).get("title", "this course")

        if not lessons:
            answer = (
                "I do not have the lesson material for this course loaded, so I "
                "cannot quote it directly. Open a course from the catalogue and "
                "ask again, and I will ground my answer in its lessons. I will "
                "never invent financial or operational values that are not in "
                "the course material."
            )
            _log_info(
                "tutor answered offline (no lessons)",
                correlationId=cid,
                mode="offline",
            )
            return {
                "answer": answer,
                "citations": [],
                "model": "koreacademy-offline-retriever",
                "mode": "offline",
                "correlation_id": cid,
            }

        ranked = _rank_lessons(question, lessons, lesson_title)
        relevant = [r for r in ranked if r["score"] > 0][:_MAX_CITATIONS]
        if not relevant:
            # No keyword overlap - give a study-guidance overview of the course.
            relevant = ranked[:_MAX_CITATIONS]
            opener = (
                f'I could not match your question to a specific lesson in "{title}", '
                "so here is an overview of the most relevant material to study:"
            )
        else:
            opener = (
                f'Based on the "{title}" curriculum, here is what the lessons '
                "cover that bears on your question:"
            )

        parts: List[str] = [opener, ""]
        for item in relevant:
            body = item["body"].strip()
            if len(body) > _MAX_BODY_CHARS:
                body = body[:_MAX_BODY_CHARS].rstrip() + "..."
            parts.append(f"- {item['title']}: {body}")

        parts.append("")
        parts.append(
            "Study tip: re-read the lessons named above, then take the practice "
            "exam. I answer only from the course material and KoreNet doctrine, "
            "and I will not invent specific financial or operational values - if "
            "a figure is not in the lessons, treat it as out of scope here."
        )

        answer = "\n".join(parts)
        citations = [item["title"] for item in relevant if item["title"]]
        _log_info(
            "tutor answered offline",
            correlationId=cid,
            mode="offline",
            course_id=(course or {}).get("id"),
            citation_count=len(citations),
        )
        return {
            "answer": answer,
            "citations": citations,
            "model": "koreacademy-offline-retriever",
            "mode": "offline",
            "correlation_id": cid,
        }

    # -- shared ------------------------------------------------------------ #
    @staticmethod
    def _citations(
        question: str,
        course: Optional[Dict[str, Any]],
        lesson_title: Optional[str],
    ) -> List[str]:
        lessons = _lessons_of(course)
        if not lessons:
            return []
        ranked = _rank_lessons(question, lessons, lesson_title)
        cited = [r["title"] for r in ranked if r["score"] > 0][:_MAX_CITATIONS]
        return cited


# --------------------------------------------------------------------------- #
# Singleton + status                                                          #
# --------------------------------------------------------------------------- #
_SINGLETON_LOCK = threading.Lock()
_SINGLETON: Optional[Tutor] = None


def get_tutor() -> Tutor:
    """Return the process-wide :class:`Tutor` singleton."""
    global _SINGLETON
    if _SINGLETON is None:
        with _SINGLETON_LOCK:
            if _SINGLETON is None:
                _SINGLETON = Tutor()
    return _SINGLETON


def tutor_status() -> Dict[str, Any]:
    """Report tutor configuration without revealing any secret value."""
    cfg = _resolve_config()
    configured = cfg is not None
    return {
        "configured": configured,
        "provider": _provider_label(cfg),
        "mode": "llm" if configured else "offline",
    }
