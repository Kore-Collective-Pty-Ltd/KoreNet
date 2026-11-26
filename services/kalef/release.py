"""KALEF.ReleaseController + RollbackController + PerformanceMonitor.

Controlled deployment of certified improvements and model promotions:
staged rollout with recorded measurements and one-call rollback. A release
only exists against a CERTIFIED improvement or a PROMOTED experiment —
the controller never deploys unverified candidates.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import store as storemod
from events import EventPublisher, new_correlation_id


class ReleaseError(Exception):
    pass


RELEASE_STATES = (
    "STAGING", "CANARY", "DEPLOYED", "MEASURING", "ROLLED_BACK", "FAILED",
)


class ReleaseController:
    def __init__(self, store: storemod.MemoryStore, publisher: EventPublisher) -> None:
        self._s = store
        self._p = publisher

    def start_release(
        self,
        subject_kind: str,          # improvement | experiment
        subject_id: str,
        actor: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if subject_kind == "improvement":
            subj = self._s.get("improvement", subject_id)
            if subj.get("stage") != "CERTIFIED":
                raise ReleaseError(
                    "only CERTIFIED improvements may be released "
                    f"(stage={subj.get('stage')})"
                )
        elif subject_kind == "experiment":
            subj = self._s.get("experiment", subject_id)
            if subj.get("status") != "PROMOTED":
                raise ReleaseError(
                    "only PROMOTED experiments may be released "
                    f"(status={subj.get('status')})"
                )
        else:
            raise ReleaseError("subject_kind must be improvement|experiment")
        corr = correlation_id or new_correlation_id()
        doc, _ = self._s.put(
            "release",
            {
                "subjectKind": subject_kind,
                "subjectId": subject_id,
                "state": "STAGING",
                "measurements": [],
                "rollbackRef": None,
            },
            actor, correlation_id=corr,
        )
        self._p.emit(
            "kalef.release.started", corr,
            {"releaseId": doc["id"], "subjectKind": subject_kind,
             "subjectId": subject_id},
            severity="MEDIUM",
        )
        return doc

    def advance(self, release_id: str, to_state: str, actor: str,
                correlation_id: Optional[str] = None) -> Dict[str, Any]:
        flow = {
            "STAGING": ["CANARY", "FAILED"],
            "CANARY": ["DEPLOYED", "ROLLED_BACK", "FAILED"],
            "DEPLOYED": ["MEASURING", "ROLLED_BACK"],
            "MEASURING": ["DEPLOYED", "ROLLED_BACK"],
        }
        doc = self._s.get("release", release_id)
        if to_state not in flow.get(doc["state"], []):
            raise ReleaseError(
                f"illegal release transition {doc['state']} → {to_state}"
            )
        out = self._s.update("release", release_id, {"state": to_state},
                             actor, action=f"state:{to_state}",
                             correlation_id=correlation_id)
        self._p.emit(
            "kalef.release.state", correlation_id or new_correlation_id(),
            {"releaseId": release_id, "state": to_state},
            severity="HIGH" if to_state == "ROLLED_BACK" else "LOW",
        )
        return out

    def rollback(self, release_id: str, actor: str, reason: str,
                 correlation_id: Optional[str] = None) -> Dict[str, Any]:
        doc = self._s.get("release", release_id)
        if doc["state"] in ("ROLLED_BACK", "FAILED"):
            raise ReleaseError(f"release already terminal ({doc['state']})")
        out = self._s.update(
            "release", release_id,
            {"state": "ROLLED_BACK", "rollbackRef": reason},
            actor, action="rolled_back", correlation_id=correlation_id,
        )
        # Cascade the rollback onto the subject where applicable.
        if doc["subjectKind"] == "improvement":
            imp = self._s.get("improvement", doc["subjectId"])
            if imp["stage"] not in ("ROLLED_BACK",):
                self._s.update(
                    "improvement", imp["id"],
                    {"stage": "ROLLED_BACK", "rollbackReason": reason},
                    actor, action="rolled_back",
                    correlation_id=correlation_id,
                )
        self._p.emit(
            "kalef.release.rolled_back", correlation_id or new_correlation_id(),
            {"releaseId": release_id, "reason": reason},
            severity="HIGH",
        )
        return out

    def record_measurement(self, release_id: str, metrics: Dict[str, Any],
                           actor: str) -> Dict[str, Any]:
        doc = self._s.get("release", release_id)
        ms = list(doc.get("measurements") or [])
        ms.append({"atUtc": storemod._now(), "metrics": metrics})
        return self._s.update("release", release_id, {"measurements": ms},
                              actor, action="measurement_recorded")

    def list(self, state: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.find("release", state=state)
