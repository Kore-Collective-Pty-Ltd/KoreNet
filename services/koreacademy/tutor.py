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
    Tutor.ask_stream(...) - yield the answer as incremental text chunks
    get_tutor()           - process-wide ``Tutor`` singleton
    tutor_status()        - configuration / provider / mode snapshot
    tutor_analytics()     - in-process ask counters (total / llm / offline)
    reset_tutor_analytics() - zero the in-process counters (tests / rotation)
    sse_answer(...)       - generator of Server-Sent-Events frames for a route
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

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
    """Score lessons against the question for grounding/citation selection.

    Scoring blends three signals so the strongest lesson surfaces first:

    * title overlap - a question term appearing in the lesson title is the
      strongest signal (weighted heavily);
    * body term frequency - how often question terms recur in the body, capped
      per term so one long lesson cannot dominate by sheer repetition;
    * body coverage - how many distinct question terms the body touches.

    A lesson explicitly named by ``lesson_title`` gets a deterministic boost so
    the learner's current focus is always cited. Ordering is stable: ties keep
    the original curriculum order.
    """
    q_terms = set(_keywords(question))
    focus = (lesson_title or "").strip().lower()
    ranked: List[Dict[str, Any]] = []
    for order, lesson in enumerate(lessons):
        title = lesson["title"]
        body = lesson["body"]
        title_set = set(_keywords(title))
        body_terms = _keywords(body)
        body_set = set(body_terms)

        title_overlap = len(q_terms & title_set)
        body_coverage = len(q_terms & body_set)
        body_freq = 0
        for term in q_terms:
            count = body_terms.count(term)
            if count:
                body_freq += count if count < 3 else 3

        score = 5 * title_overlap + 2 * body_coverage + body_freq
        if focus and focus == title.strip().lower():
            score += 6
        ranked.append({"title": title, "body": body, "score": score, "_order": order})
    # Sort by score desc, then original order asc for a deterministic result.
    ranked.sort(key=lambda item: (-item["score"], item["_order"]))
    for item in ranked:
        item.pop("_order", None)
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


def _chunk_text(text: str, parts: int) -> Iterator[str]:
    """Slice ``text`` into roughly ``parts`` contiguous chunks at word edges.

    Concatenating the yielded chunks reproduces ``text`` exactly (lossless),
    which lets the offline path stream progressively without altering content.
    """
    text = text or ""
    if not text:
        return
    if parts < 1:
        parts = 1
    length = len(text)
    target = max(1, (length + parts - 1) // parts)
    i = 0
    while i < length:
        end = min(length, i + target)
        if end < length:
            # Extend to the next whitespace so we never split a word.
            while end < length and not text[end].isspace():
                end += 1
            while end < length and text[end].isspace():
                end += 1
        yield text[i:end]
        i = end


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
            result: Dict[str, Any] = {
                "answer": (
                    "Ask me anything about this course - a concept, a lesson, or "
                    "what to focus on for the exam."
                ),
                "citations": [],
                "model": "none",
                "mode": "offline",
                "correlation_id": cid,
            }
        else:
            result = None  # type: ignore[assignment]
            if self._cfg:
                llm = self._ask_llm(question, course, lesson_title, history, cid)
                if llm is not None:
                    result = llm
                else:
                    _log_warning(
                        "tutor LLM unavailable, degrading to offline answer",
                        correlationId=cid,
                        mode="offline",
                    )
            if result is None:
                result = self._ask_offline(question, course, lesson_title, cid)

        _record_analytics(result.get("mode", "offline"))
        return result

    # -- streaming public API ---------------------------------------------- #
    def ask_stream(
        self,
        question: str,
        *,
        course: Optional[Dict[str, Any]] = None,
        history: Optional[Sequence[Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Iterator[str]:
        """Yield the tutor's answer to ``question`` as incremental text chunks.

        Backward-compatible companion to :meth:`ask`: same grounding, same
        offline/LLM fail-open behaviour, but the answer is streamed.

        * ``llm`` mode - the Azure OpenAI streaming Chat Completions API is
          consumed (``stream=true``, SSE ``data:`` lines parsed incrementally).
        * ``offline`` mode - the deterministic offline answer is sliced into a
          handful of chunks so the UI still renders progressively.

        Never raises for operational failures: a setup failure degrades to the
        offline answer, and a mid-stream failure yields a short graceful note
        and stops. Analytics are recorded exactly once per call.
        """
        cid = _correlation_id(correlation_id)
        for kind, payload in self._stream_events(question, course, history, cid):
            if kind == "delta" and payload:
                yield str(payload)

    # -- streaming core ---------------------------------------------------- #
    def _stream_events(
        self,
        question: str,
        course: Optional[Dict[str, Any]],
        history: Optional[Sequence[Any]],
        cid: str,
    ) -> Iterator[Tuple[str, Any]]:
        """Internal event stream shared by ``ask_stream`` and ``sse_answer``.

        Yields ``("delta", text)`` tuples for incremental content and exactly
        one terminal ``("final", {"mode": ..., "citations": [...]})`` tuple.
        Records analytics once. Fail-open throughout.
        """
        question = (question or "").strip()
        if not question:
            _record_analytics("offline")
            yield (
                "delta",
                "Ask me anything about this course - a concept, a lesson, or "
                "what to focus on for the exam.",
            )
            yield ("final", {"mode": "offline", "citations": []})
            return

        if self._cfg:
            produced = False
            for chunk in self._iter_llm_stream(question, course, history, cid):
                if chunk:
                    produced = True
                    yield ("delta", chunk)
            if produced:
                _record_analytics("llm")
                _log_info(
                    "tutor streamed via Azure OpenAI",
                    correlationId=cid,
                    mode="llm",
                    course_id=(course or {}).get("id"),
                )
                yield (
                    "final",
                    {
                        "mode": "llm",
                        "citations": self._citations(question, course, None),
                    },
                )
                return
            _log_warning(
                "tutor stream LLM unavailable, degrading to offline answer",
                correlationId=cid,
                mode="offline",
            )

        _record_analytics("offline")
        offline = self._ask_offline(question, course, None, cid)
        for chunk in _chunk_text(offline.get("answer", ""), 5):
            yield ("delta", chunk)
        yield (
            "final",
            {"mode": "offline", "citations": offline.get("citations", [])},
        )

    def _iter_llm_stream(
        self,
        question: str,
        course: Optional[Dict[str, Any]],
        history: Optional[Sequence[Any]],
        cid: str,
    ) -> Iterator[str]:
        """Yield content deltas from the Azure OpenAI streaming API.

        Never raises. If setup fails (no requests, network error, non-200) it
        yields nothing so the caller can fall back to offline. A mid-stream
        failure yields a short graceful note and stops.
        """
        cfg = self._cfg
        if not cfg:
            return
        try:
            import requests  # lazy: optional at import time
        except Exception:
            return

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": _build_system_prompt(course)}
        ]
        messages.extend(_normalise_history(history))
        messages.append({"role": "user", "content": question})

        url = (
            f"{cfg['endpoint']}/openai/deployments/{cfg['deployment']}"
            f"/chat/completions?api-version={cfg['api_version']}"
        )
        payload = {
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 700,
            "stream": True,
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
                stream=True,
            )
        except Exception as exc:  # network / timeout - fail open
            _log_warning(
                "tutor Azure OpenAI stream request failed",
                correlationId=cid,
                error_type=type(exc).__name__,
            )
            return

        if resp.status_code != 200:
            _log_warning(
                "tutor Azure OpenAI stream non-200 response",
                correlationId=cid,
                status_code=resp.status_code,
            )
            try:
                resp.close()
            except Exception:
                pass
            return

        try:
            for raw in resp.iter_lines(decode_unicode=True):
                if not raw:
                    continue
                line = raw.strip()
                if not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if not data or data == "[DONE]":
                    if data == "[DONE]":
                        break
                    continue
                try:
                    obj = json.loads(data)
                except Exception:
                    continue
                choices = obj.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                piece = delta.get("content")
                if piece:
                    yield str(piece)
        except Exception as exc:  # mid-stream outage - degrade gracefully
            _log_warning(
                "tutor Azure OpenAI stream interrupted",
                correlationId=cid,
                error_type=type(exc).__name__,
            )
            yield (
                "\n\n[The tutor connection was interrupted. Review the cited "
                "lessons or ask again.]"
            )
        finally:
            try:
                resp.close()
            except Exception:
                pass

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
# In-process analytics (thread-safe, reset-safe, decoupled from metrics.py)   #
# --------------------------------------------------------------------------- #
# A lightweight, self-contained counter local to the tutor engine. This is
# deliberately NOT wired to metrics.py - app.py already records its own metric
# via metrics.record_tutor_call(mode); this counter is an independent in-tutor
# tally so the engine can report its own usage without external coupling.
_ANALYTICS_LOCK = threading.Lock()
_ANALYTICS: Dict[str, Any] = {
    "total": 0,
    "llm": 0,
    "offline": 0,
    "last_mode": None,
}


def _record_analytics(mode: Optional[str]) -> None:
    """Increment the in-process ask counters. Thread-safe; never raises."""
    bucket = "llm" if mode == "llm" else "offline"
    with _ANALYTICS_LOCK:
        _ANALYTICS["total"] += 1
        _ANALYTICS[bucket] += 1
        _ANALYTICS["last_mode"] = bucket


def tutor_analytics() -> Dict[str, Any]:
    """Return a snapshot of in-process tutor ask counters.

    Keys: ``total`` (all asks across ``ask`` + ``ask_stream``), ``llm`` and
    ``offline`` (per-mode tallies), and ``last_mode`` (mode of the most recent
    answered ask, or ``None`` before any ask).
    """
    with _ANALYTICS_LOCK:
        return dict(_ANALYTICS)


def reset_tutor_analytics() -> None:
    """Zero the in-process counters (useful for tests / periodic rotation)."""
    with _ANALYTICS_LOCK:
        _ANALYTICS["total"] = 0
        _ANALYTICS["llm"] = 0
        _ANALYTICS["offline"] = 0
        _ANALYTICS["last_mode"] = None


# --------------------------------------------------------------------------- #
# Server-Sent-Events helper (mount as a route by the orchestrator)            #
# --------------------------------------------------------------------------- #
def _resolve_course(course: Any) -> Optional[Dict[str, Any]]:
    """Coerce ``course`` to a course dict.

    Accepts a ready course dict (returned as-is) or a course-id string (looked
    up lazily via the catalogue module). Anything else, or a failed lookup,
    yields ``None`` so the caller answers generally. Never raises.
    """
    if isinstance(course, dict):
        return course
    if isinstance(course, str) and course.strip():
        try:
            import courses as _catalogue  # lazy, optional

            resolved = _catalogue.course(course.strip())
            if isinstance(resolved, dict):
                return resolved
        except Exception:
            return None
    return None


def sse_answer(
    question: str,
    course: Any = None,
    history: Optional[Sequence[Any]] = None,
    correlation_id: Optional[str] = None,
) -> Iterator[str]:
    """Yield Server-Sent-Events frames for a streaming tutor answer.

    Designed to be mounted directly as the body of an SSE route (the
    orchestrator wires the Flask route). ``course`` may be a course dict or a
    course-id string. Each content frame is ``data: {"delta": "..."}\\n\\n`` and
    the stream ends with a single ``data: {"done": true, "citations": [...],
    "mode": "..."}\\n\\n`` frame. Fully fail-open: any error degrades to a
    graceful final frame; this generator never raises.
    """
    cid = _correlation_id(correlation_id)
    resolved = _resolve_course(course)
    tutor = get_tutor()
    try:
        for kind, payload in tutor._stream_events(question, resolved, history, cid):
            if kind == "delta":
                if payload:
                    yield "data: " + json.dumps({"delta": str(payload)}) + "\n\n"
            else:
                yield "data: " + json.dumps(
                    {
                        "done": True,
                        "citations": list(payload.get("citations") or []),
                        "mode": payload.get("mode", "offline"),
                    }
                ) + "\n\n"
    except Exception as exc:  # belt-and-braces: stream stays fail-open
        _log_warning(
            "tutor SSE stream failed",
            correlationId=cid,
            error_type=type(exc).__name__,
        )
        yield "data: " + json.dumps(
            {"delta": "The tutor is unavailable right now."}
        ) + "\n\n"
        yield "data: " + json.dumps(
            {"done": True, "citations": [], "mode": "offline"}
        ) + "\n\n"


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
