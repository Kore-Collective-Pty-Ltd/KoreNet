"""Prime Continuity Kernel tests — leases, fencing, checkpoints, recovery,
idempotency, dead-letters (in-memory backend).

Every test uses a unique workType so queued leftovers from earlier tests can
never be picked up — the store is shared for the whole session.

    cd services/omegaprime
    pytest -q
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import app as app_module
import models
import pytest
import store as storemod
from fastapi.testclient import TestClient
from kernel import LeaseLost, PrimeKernel
from registry import MissionRegistry
from worker import HANDLERS, WorkContext, Worker, h_echo

client = TestClient(app_module.app)
_store = app_module._store
_kernel = app_module._kernel


def _mid() -> str:
    return f"K-{uuid.uuid4().hex[:8].upper()}"


@pytest.fixture()
def work():
    """(mission_id, work_type) — unique work type per test."""
    client.post(
        "/api/v1/programs",
        json={
            "programId": "TEST",
            "programName": "t",
            "accountableOwner": "o",
            "actor": "t",
        },
    )
    mid, wt = _mid(), f"wt-{uuid.uuid4().hex[:8]}"
    client.post(
        "/api/v1/missions",
        json={
            "missionId": mid,
            "programId": "TEST",
            "missionType": "engineering",
            "missionName": "kernel mission",
            "requestedBy": "t",
            "accountableOwner": "o",
            "assignedAgent": "w",
        },
    )
    client.post(
        "/api/v1/kernel/enqueue",
        json={
            "missionId": mid,
            "workType": wt,
            "payload": {"x": 1},
            "idempotencyKey": f"{mid}-k",
        },
    )
    return mid, wt


def _acquire(worker: str, wt: str, seconds: int = 60):
    return client.post(
        "/api/v1/kernel/acquire",
        json={"workerId": worker, "workTypes": [wt], "leaseSeconds": seconds},
    ).json()["workItem"]


def test_enqueue_is_idempotent(work):
    mid, wt = work
    r = client.post(
        "/api/v1/kernel/enqueue",
        json={
            "missionId": mid,
            "workType": wt,
            "payload": {"x": 2},
            "idempotencyKey": f"{mid}-k",
        },
    )
    assert r.status_code == 201
    assert r.json()["created"] is False
    items = [
        i
        for i in client.get("/api/v1/kernel/items").json()["workItems"]
        if i["missionId"] == mid
    ]
    assert len(items) == 1


def test_acquire_leases_with_fencing(work):
    mid, wt = work
    item = _acquire("w1", wt)
    assert item["status"] == "LEASED"
    assert item["leaseOwner"] == "w1"
    assert item["fencingToken"] == 1
    assert item["attempts"] == 1
    # Nothing left of this work type.
    assert _acquire("w2", wt) is None


def test_stale_fencing_token_rejected(work):
    mid, wt = work
    item = _acquire("w1", wt)
    wid = item["workItemId"]
    r = client.post(
        f"/api/v1/kernel/items/{wid}/complete",
        json={"workerId": "w1", "fencingToken": 99, "result": {}},
    )
    assert r.status_code == 409
    r = client.post(
        f"/api/v1/kernel/items/{wid}/checkpoint",
        json={"workerId": "w1", "fencingToken": 99, "state": {"s": 1}},
    )
    assert r.status_code == 409


def test_checkpoint_append_and_latest(work):
    mid, wt = work
    item = _acquire("w1", wt)
    wid = item["workItemId"]
    for i in (1, 2, 3):
        r = client.post(
            f"/api/v1/kernel/items/{wid}/checkpoint",
            json={
                "workerId": "w1",
                "fencingToken": item["fencingToken"],
                "state": {"step": i},
            },
        )
        assert r.json()["seq"] == i
    cp = client.get(f"/api/v1/kernel/items/{wid}/checkpoint").json()
    state = cp["checkpoint"]["stateJson"]
    assert state == {"step": 3} or state == '{"step": 3}'


def test_complete_settles_lease(work):
    mid, wt = work
    item = _acquire("w1", wt)
    r = client.post(
        f"/api/v1/kernel/items/{item['workItemId']}/complete",
        json={
            "workerId": "w1",
            "fencingToken": item["fencingToken"],
            "result": {"ok": True},
        },
    )
    assert r.status_code == 200
    assert r.json()["workItem"]["status"] == "COMPLETED"


def test_fail_requeues_then_dead_letters(work):
    mid, wt = work
    wid, outcome = None, None
    for _ in range(5):
        item = _acquire("w1", wt)
        if item is None:
            break
        wid = item["workItemId"]
        outcome = client.post(
            f"/api/v1/kernel/items/{wid}/fail",
            json={
                "workerId": "w1",
                "fencingToken": item["fencingToken"],
                "error": "boom",
                "retryable": True,
            },
        ).json()["outcome"]
    assert outcome == "DEAD_LETTERED"
    dls = client.get("/api/v1/kernel/dead-letters").json()["deadLetters"]
    assert any(d["workItemId"] == wid for d in dls)


def test_sweep_recovers_expired_lease(work):
    mid, wt = work
    item = _acquire("w1", wt)
    # Simulate worker death: force lease expiry on the in-memory row.
    row = _store.work_items[item["workItemId"]]
    row["leaseExpiresAt"] = (
        datetime.now(timezone.utc) - timedelta(seconds=1)
    ).isoformat()
    r = client.post("/api/v1/kernel/sweep")
    assert item["workItemId"] in r.json()["recovered"]
    # A new worker picks it up — attempts incremented, fencing bumped.
    item2 = _acquire("w2", wt)
    assert item2["workItemId"] == item["workItemId"]
    assert item2["fencingToken"] == item["fencingToken"] + 1
    assert item2["attempts"] == 2
    # The dead worker's old token can no longer write.
    r = client.post(
        f"/api/v1/kernel/items/{item['workItemId']}/complete",
        json={"workerId": "w1", "fencingToken": item["fencingToken"], "result": {}},
    )
    assert r.status_code == 409


def test_worker_registration_and_heartbeat():
    r = client.post(
        "/api/v1/kernel/workers/register",
        json={"workerId": "wk-1", "workerKind": "engineering"},
    )
    assert r.status_code == 201
    r = client.post("/api/v1/kernel/workers/wk-1/heartbeat")
    assert r.status_code == 200
    workers = client.get("/api/v1/kernel/workers").json()["workers"]
    assert any(w["workerId"] == "wk-1" for w in workers)


@pytest.mark.parametrize("max_attempts", [1, 5])
def test_running_worker_recovers_lease_expiring_after_startup(
    work, monkeypatch, max_attempts
):
    mid, work_type = work
    item = _acquire("crashed-worker", work_type)
    work_item_id = item["workItemId"]
    _store.work_items[work_item_id]["maxAttempts"] = max_attempts
    monkeypatch.setattr(storemod, "get_store", lambda: _store)
    monkeypatch.setitem(HANDLERS, work_type, h_echo)
    worker = Worker("recovery-worker", [work_type], 60, 0)
    acquire = worker.kernel.acquire
    polls = []

    def acquire_and_expire(worker_id, work_types, lease_seconds):
        acquired = acquire(worker_id, work_types, lease_seconds)
        polls.append(acquired)
        if len(polls) == 1:
            _store.work_items[work_item_id]["leaseExpiresAt"] = (
                datetime.now(timezone.utc) - timedelta(seconds=1)
            ).isoformat()
        else:
            worker.request_stop()
        return acquired

    monkeypatch.setattr(worker.kernel, "acquire", acquire_and_expire)
    worker.run()

    recovered = _store.get_work_item(work_item_id)
    if max_attempts == 1:
        assert recovered["status"] == "DEAD_LETTERED"
        assert recovered["attempts"] == 1
        assert recovered["fencingToken"] == item["fencingToken"]
        dead_letters = [
            entry
            for entry in _store.list_dead_letters()
            if entry["workItemId"] == work_item_id
        ]
        assert len(dead_letters) == 1
        assert dead_letters[0]["reason"] == "LEASE_EXPIRED_MAX_ATTEMPTS"
        return
    assert recovered["status"] == "COMPLETED"
    assert recovered["leaseOwner"] == "recovery-worker"
    assert recovered["fencingToken"] == item["fencingToken"] + 1
    assert recovered["attempts"] == 2
    assert recovered["missionId"] == mid


def test_sleep_handler_resumes_from_checkpoint(work):
    """The continuity proof: a 'dead' worker's leased item resumes mid-task."""
    mid, _ = work
    client.post(
        "/api/v1/kernel/enqueue",
        json={
            "missionId": mid,
            "workType": "sleep",
            "payload": {"seconds": 4, "step": 1},
            "idempotencyKey": f"{mid}-sleep",
        },
    )
    item = _acquire("w1", "sleep")
    ctx1 = WorkContext(_kernel, MissionRegistry(_store), _store, "w1", item, 60)
    ctx1.stop_requested = False
    ctx1.checkpoint({"stepsDone": 1, "total": 4})
    # Lease expiry → sweep → second worker re-acquires and resumes at seq 1.
    _store.work_items[item["workItemId"]]["leaseExpiresAt"] = (
        datetime.now(timezone.utc) - timedelta(seconds=1)
    ).isoformat()
    client.post("/api/v1/kernel/sweep")
    item2 = _acquire("w2", "sleep")
    assert item2["workItemId"] == item["workItemId"]
    ctx2 = WorkContext(_kernel, MissionRegistry(_store), _store, "w2", item2, 60)
    ctx2.stop_requested = False
    assert ctx2.resume_state()["stepsDone"] == 1  # resumes mid-task
