"""
AI/ML Pipeline Orchestrator — sovereign feedback (dream) cycle over VectorMesh.

This closes the ``ml_feedback`` gap in
``korenet_infrastructure.orchestration.globalpipelines_orchestrator``: it
implements the real training/feedback loop the orchestrator looks for via
``AiMlPipelineOrchestrator.run_feedback_cycle()``.

The cycle is a genuine recursive-memory-evolution pass over the sovereign
corpus (``BenjiiVectorMesh``), composing the primitives that corpus already
provides — it invents no model and fabricates no training run:

  1. **decay**    — evict stale, weakly-reinforced memories from recall
                    (their STORE_ALL audit records are always retained).
  2. **reinforce**— strengthen the memories that proved useful, i.e. those
                    recalled since the previous cycle.
  3. **distill**  — collapse duplicate knowledge, folding reinforcement into
                    the strongest member so repetition strengthens rather
                    than bloats.
  4. **train**    — emit the surviving recallable corpus as the training
                    batch and report its size as ``trained``.

Only KoreID-admissible entries are ever recallable (``BenjiiVectorMesh``
enforces STORE_ALL / TRAIN_ONLY_KOREID_VALID upstream), so this loop trains
strictly on verified data by construction.

Configuration:
  * ``BENJII_VECTORMESH_PATH`` — durable snapshot path (read by
    ``BenjiiVectorMesh``). Unset => ephemeral dev mode.
  * ``AI_ML_DECAY_MAX_IDLE_SECONDS`` — decay idle threshold (default 86400).
  * ``AI_ML_DECAY_MIN_REINFORCEMENT`` — decay reinforcement floor (default 2).
  * ``AI_ML_TRAINING_BATCH_LIMIT`` — max entries returned in a batch
    (default 512; 0 => unbounded).

This module performs **no financial execution**. It mutates only the memory
corpus, is import-time side-effect free (the mesh is built lazily), and every
failure is routed to ``korenet-infrastructure-errors`` and re-raised
(NO_SILENT_FAILURES) so a caller can never mistake a failure for a training
run.
"""

from __future__ import annotations

import json
import logging
import math
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.AiMlPipelineOrchestrator")

SOURCE = "ai-ml-pipeline-orchestrator"
INFRA_TOPIC = "korenet-infrastructure-errors"

_MAX_IDLE_ENV = "AI_ML_DECAY_MAX_IDLE_SECONDS"
_MIN_REINF_ENV = "AI_ML_DECAY_MIN_REINFORCEMENT"
_BATCH_LIMIT_ENV = "AI_ML_TRAINING_BATCH_LIMIT"
_MIN_CONFIDENCE_ENV = "AI_ML_INFERENCE_MIN_CONFIDENCE"

_DEFAULT_MAX_IDLE_SECONDS = 86_400
_DEFAULT_MIN_REINFORCEMENT = 2
_DEFAULT_BATCH_LIMIT = 512
_DEFAULT_MIN_CONFIDENCE = 0.35


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _env_int(name: str, default: int) -> int:
    """Read a non-negative int from the environment, falling back safely."""
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("invalid int for %s=%r; using %d", name, raw, default)
        return default
    return value if value >= 0 else default


def _env_float(name: str, default: float) -> float:
    """Read a float from the environment, falling back safely."""
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("invalid float for %s=%r; using %s", name, raw, default)
        return default


class AiMlPipelineOrchestrator:
    """Sovereign AI/ML feedback loop over the shared VectorMesh corpus.

    Constructed with no arguments by the GlobalPipelines orchestrator, so the
    constructor stays cheap and side-effect free: the mesh is created lazily on
    first use, never at import or construction time.
    """

    def __init__(
        self,
        mesh: Optional[Any] = None,
        *,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        max_idle_seconds: Optional[int] = None,
        min_reinforcement: Optional[int] = None,
        batch_limit: Optional[int] = None,
        min_confidence: Optional[float] = None,
    ) -> None:
        self._mesh = mesh
        self._event_sink = event_sink
        self._max_idle_seconds = (
            max_idle_seconds
            if max_idle_seconds is not None
            else _env_int(_MAX_IDLE_ENV, _DEFAULT_MAX_IDLE_SECONDS)
        )
        self._min_reinforcement = (
            min_reinforcement
            if min_reinforcement is not None
            else _env_int(_MIN_REINF_ENV, _DEFAULT_MIN_REINFORCEMENT)
        )
        self._batch_limit = (
            batch_limit
            if batch_limit is not None
            else _env_int(_BATCH_LIMIT_ENV, _DEFAULT_BATCH_LIMIT)
        )
        # memoryId -> reinforcement observed at the end of the previous cycle,
        # used to detect which memories were recalled in between.
        self._last_seen: Dict[str, int] = {}
        self._cycles: List[Dict[str, Any]] = []
        self._min_confidence = (
            min_confidence
            if min_confidence is not None
            else _env_float(_MIN_CONFIDENCE_ENV, _DEFAULT_MIN_CONFIDENCE)
        )
        self._inferences: List[Dict[str, Any]] = []

    # -- wiring ----------------------------------------------------------- #
    @property
    def mesh(self) -> Any:
        """Lazily bind the sovereign corpus (import-time side-effect free)."""
        if self._mesh is None:
            from korenet_infrastructure.services.benjii_vectormesh import (
                BenjiiVectorMesh,
            )

            self._mesh = BenjiiVectorMesh(event_sink=self._event_sink)
        return self._mesh

    @property
    def cycles(self) -> List[Dict[str, Any]]:
        """Completed cycle records (newest last)."""
        return list(self._cycles)

    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        audit_topic: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": audit_topic,
            "data": data or {},
        }
        if severity in ("HIGH", "CRITICAL"):
            logger.warning(json.dumps(event))
        else:
            logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover - sink must never break a cycle
                logger.exception("ai-ml pipeline event sink failed")

    # -- feedback cycle --------------------------------------------------- #
    def _recalled_since_last_cycle(self, corpus: List[Dict[str, Any]]) -> List[str]:
        """Memory ids whose reinforcement rose since the previous cycle.

        A rise means the memory was recalled (``recall`` bumps reinforcement),
        i.e. it proved useful and has earned further strengthening.
        """
        recalled: List[str] = []
        for entry in corpus:
            memory_id = entry.get("memoryId")
            if not memory_id:
                continue
            current = int(entry.get("reinforcement", 1))
            if memory_id in self._last_seen and current > self._last_seen[memory_id]:
                recalled.append(memory_id)
        return recalled

    def _snapshot_corpus(self) -> List[Dict[str, Any]]:
        """Current recallable corpus (never the quarantined audit log)."""
        return list(self.mesh.snapshot().get("corpus", []))

    # -- inference cycle -------------------------------------------------- #
    @staticmethod
    def _centroid(vectors: List[List[float]]) -> List[float]:
        """L2-normalised mean of the corpus vectors."""
        if not vectors:
            return []
        dim = len(vectors[0])
        total = [0.0] * dim
        for vec in vectors:
            for i, value in enumerate(vec[:dim]):
                total[i] += value
        norm = math.sqrt(sum(v * v for v in total))
        if norm == 0.0:
            return total
        return [v / norm for v in total]

    async def run_inference_cycle(
        self, *, min_confidence: Optional[float] = None
    ) -> Dict[str, Any]:
        """Score every recallable memory by its coherence with the corpus.

        Deterministic and unsupervised: each memory is scored by the cosine
        similarity of its embedding to the corpus centroid, so the same corpus
        always yields the same scores. Entries below ``min_confidence`` are
        counted as low-confidence for review -- they are never deleted or
        rewritten here.

        The threshold is corpus-dependent and the default is only a starting
        point: calibrate it against the reported ``meanScore``, which is why
        that value is returned. On a topically-coherent corpus, on-topic
        entries cluster well above it and outliers fall well below.

        Returns a stats dict including ``scored``, which the sovereign stack
        ``aiml`` cycle reports as ``items_processed``.

        Fail-closed: any error is emitted to ``korenet-infrastructure-errors``
        and re-raised, so a failure is never reported as a scoring run.
        """
        threshold = (
            min_confidence if min_confidence is not None else self._min_confidence
        )
        correlation_id = str(uuid.uuid4())
        started_at = _now_iso()
        try:
            # Imported here so this module stays import-side-effect free.
            from korenet_infrastructure.services.benjii_vectormesh import _cosine

            corpus = self._snapshot_corpus()
            vectors = [
                list(m["embedding"])
                for m in corpus
                if isinstance(m.get("embedding"), list) and m["embedding"]
            ]
            centroid = self._centroid(vectors)

            scores: List[Dict[str, Any]] = []
            for entry in corpus:
                vector = entry.get("embedding")
                if not isinstance(vector, list) or not vector or not centroid:
                    # Unscoreable is reported, never silently treated as 0.0.
                    scores.append(
                        {
                            "memoryId": entry.get("memoryId"),
                            "kind": entry.get("kind"),
                            "score": None,
                            "scoreable": False,
                        }
                    )
                    continue
                scores.append(
                    {
                        "memoryId": entry.get("memoryId"),
                        "kind": entry.get("kind"),
                        "score": _cosine(list(vector), centroid),
                        "scoreable": True,
                        "reinforcement": int(entry.get("reinforcement", 1)),
                    }
                )

            scoreable = [s for s in scores if s["scoreable"]]
            low_confidence = [s for s in scoreable if s["score"] < threshold]
            mean_score = (
                sum(s["score"] for s in scoreable) / len(scoreable)
                if scoreable
                else None
            )

            stats: Dict[str, Any] = {
                "scored": len(scoreable),
                "unscoreable": len(scores) - len(scoreable),
                "lowConfidence": len(low_confidence),
                "lowConfidenceIds": [s["memoryId"] for s in low_confidence],
                "meanScore": mean_score,
                "minConfidence": threshold,
                "corpusSize": len(corpus),
                "correlationId": correlation_id,
                "startedAt": started_at,
                "completedAt": _now_iso(),
            }
            self._inferences.append(stats)
            self._emit(
                "korenet.aiml.inference_cycle.completed.v1",
                correlation_id=correlation_id,
                data={k: v for k, v in stats.items() if k != "lowConfidenceIds"},
            )
            return stats
        except Exception as exc:
            self._emit(
                "korenet.aiml.inference_cycle.failed.v1",
                correlation_id=correlation_id,
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"error": str(exc), "startedAt": started_at},
            )
            raise

    def build_training_batch(self) -> List[Dict[str, Any]]:
        """Training batch = strongest recallable memories, reinforcement-first.

        Only entries already admitted to the recallable corpus are returned, so
        quarantined (non-KoreID) data can never enter training.
        """
        corpus = self._snapshot_corpus()
        corpus.sort(key=lambda m: int(m.get("reinforcement", 1)), reverse=True)
        if self._batch_limit:
            corpus = corpus[: self._batch_limit]
        return [
            {
                "memoryId": m.get("memoryId"),
                "kind": m.get("kind"),
                "text": m.get("text"),
                "vector": m.get("embedding"),
                "reinforcement": int(m.get("reinforcement", 1)),
                "instanceId": m.get("instanceId"),
            }
            for m in corpus
        ]

    async def run_feedback_cycle(self, *, dry_run: bool = False) -> Dict[str, Any]:
        """Run one full decay -> reinforce -> distill -> train cycle.

        Returns a stats dict including ``trained`` (the training batch size),
        which is what the GlobalPipelines ``ml_feedback`` cycle reports as
        ``items_processed``.

        ``dry_run=True`` measures the corpus without mutating it, so the cycle
        can be rehearsed in shadow mode.

        Fail-closed: any error is emitted to ``korenet-infrastructure-errors``
        and re-raised — a failure is never reported as a successful training
        run.
        """
        correlation_id = str(uuid.uuid4())
        started_at = _now_iso()
        try:
            before = self._snapshot_corpus()
            recalled = self._recalled_since_last_cycle(before)

            if dry_run:
                evicted = collapsed = reinforced = 0
            else:
                # 1. decay stale, weakly-reinforced memories out of recall
                decay = self.mesh.decay_stale(
                    max_idle_seconds=self._max_idle_seconds,
                    min_reinforcement=self._min_reinforcement,
                )
                evicted = int(decay.get("evicted", 0))

                # 2. reinforce what proved useful and survived decay
                surviving = {m.get("memoryId") for m in self._snapshot_corpus()}
                reinforced = 0
                for memory_id in recalled:
                    if memory_id not in surviving:
                        continue
                    try:
                        self.mesh.reinforce(memory_id)
                        reinforced += 1
                    except KeyError:
                        # raced with decay/distillation - not an error
                        continue

                # 3. distil duplicate knowledge
                distil = self.mesh.distill_duplicates()
                collapsed = int(distil.get("collapsed", 0))

            # 4. build the training batch from the surviving corpus
            batch = self.build_training_batch()
            after = self._snapshot_corpus()

            # remember reinforcement levels so the next cycle can detect recalls
            if not dry_run:
                self._last_seen = {
                    m["memoryId"]: int(m.get("reinforcement", 1))
                    for m in after
                    if m.get("memoryId")
                }

            stats: Dict[str, Any] = {
                "trained": len(batch),
                "evicted": evicted,
                "collapsed": collapsed,
                "reinforced": reinforced,
                "recallableBefore": len(before),
                "recallableAfter": len(after),
                "dryRun": dry_run,
                "correlationId": correlation_id,
                "startedAt": started_at,
                "completedAt": _now_iso(),
            }
            self._cycles.append(stats)
            self._emit(
                "korenet.aiml.feedback_cycle.completed.v1",
                correlation_id=correlation_id,
                data=stats,
            )
            return stats
        except Exception as exc:
            # NO_SILENT_FAILURES: route to the mapped topic, then re-raise so
            # the caller records a real failure instead of a phantom success.
            self._emit(
                "korenet.aiml.feedback_cycle.failed.v1",
                correlation_id=correlation_id,
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"error": str(exc), "startedAt": started_at},
            )
            raise

    # -- observability ---------------------------------------------------- #
    def status(self) -> Dict[str, Any]:
        """Read-only pipeline status (safe to call at any time)."""
        last = self._cycles[-1] if self._cycles else None
        return {
            "source": SOURCE,
            "cyclesCompleted": len(self._cycles),
            "lastCycle": last,
            "config": {
                "maxIdleSeconds": self._max_idle_seconds,
                "minReinforcement": self._min_reinforcement,
                "batchLimit": self._batch_limit,
            },
            "meshBound": self._mesh is not None,
            "checkedAt": _now_iso(),
        }
