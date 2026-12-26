"""Tests for VectorZulu (translation) and VectorMesh (memory) doctrine layers."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import vectormesh as vm  # noqa: E402
import vectorzulu as vz  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(payload=None, t="TXN", d="PAY", parent=koreid.GENESIS_ROOT):
    return koreid.mint(
        t, d, payload or {"n": os.urandom(4).hex()}, parent=parent, when=FIXED
    )


# ---------------------------------------------------------------- VectorZulu

SCHEMA = vz.SchemaMap(
    name="pay->external",
    rules=[
        vz.FieldRule(source="amount", target="value"),
        vz.FieldRule(
            source="ccy", target="currency", transform=lambda s: str(s).upper()
        ),
        vz.FieldRule(source="memo", target="note", required=False),
    ],
)


def test_translate_preserves_koreid_and_translates_schema():
    z = vz.VectorZulu(require_signature=True)
    payload = {"amount": "100.00", "ccy": "zar"}
    kid = koreid.mint("TXN", "PAY", payload, when=FIXED)
    rec = {"kore_id": kid, "signature": "sig-abc", "amount": "100.00", "ccy": "zar"}
    res = z.translate(rec, SCHEMA)
    assert res.output["value"] == "100.00"
    assert res.output["currency"] == "ZAR"  # transform applied
    assert res.output["kore_id"] == kid  # PRESERVE_HASH
    assert res.output["signature"] == "sig-abc"  # PRESERVE_SIGNATURE
    assert res.signed is True
    assert "note" not in res.output  # optional field absent


def test_translate_blocks_invalid_koreid():
    z = vz.VectorZulu()
    with pytest.raises(vz.VectorZuluError):
        z.translate(
            {"kore_id": "bogus", "signature": "s", "amount": "1", "ccy": "z"}, SCHEMA
        )


def test_translate_blocks_missing_required_field():
    z = vz.VectorZulu()
    rec = {"kore_id": _kid(), "signature": "s", "amount": "1"}  # ccy missing
    with pytest.raises(vz.VectorZuluError):
        z.translate(rec, SCHEMA)


def test_translate_requires_signature_when_configured():
    z = vz.VectorZulu(require_signature=True)
    rec = {"kore_id": _kid(), "amount": "1", "ccy": "z"}  # no signature
    with pytest.raises(vz.VectorZuluError):
        z.translate(rec, SCHEMA)


def test_translate_empty_signature_blocked():
    z = vz.VectorZulu(require_signature=True)
    rec = {"kore_id": _kid(), "signature": "", "amount": "1", "ccy": "z"}
    with pytest.raises(vz.VectorZuluError):
        z.translate(rec, SCHEMA)


def test_translate_optional_signature_off():
    z = vz.VectorZulu(require_signature=False)
    rec = {"kore_id": _kid(), "amount": "1", "ccy": "z"}
    res = z.translate(rec, SCHEMA)
    assert res.signed is False
    assert res.output["value"] == "1"


def test_translate_maintains_lineage():
    z = vz.VectorZulu(require_signature=False)
    parent = _kid(t="ACC", d="LEDGER")
    child = koreid.mint(
        "TXN", "PAY", {"amount": "1", "ccy": "z"}, parent=parent, when=FIXED
    )
    rec = {"kore_id": child, "parent_kore_id": parent, "amount": "1", "ccy": "z"}
    res = z.translate(rec, SCHEMA)
    assert res.lineage_parent == parent
    assert res.output["parent_kore_id"] == parent


def test_translate_bad_lineage_blocked():
    z = vz.VectorZulu(require_signature=False)
    rec = {
        "kore_id": _kid(),
        "parent_kore_id": "not-a-koreid",
        "amount": "1",
        "ccy": "z",
    }
    with pytest.raises(vz.VectorZuluError):
        z.translate(rec, SCHEMA)


# ---------------------------------------------------------------- VectorMesh


def test_mesh_store_all_but_partition():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    good = _kid()
    mesh.store(good, {"x": 1})
    mesh.store("invalid-id", {"x": 2})  # stored, but quarantined
    assert len(mesh.all_records()) == 2  # STORE_ALL
    assert [r.kore_id for r in mesh.training_set()] == [good]  # TRAIN_ONLY_KOREID_VALID
    q = mesh.quarantined()
    assert len(q) == 1 and q[0].reason == "invalid-koreid"


def test_mesh_verifier_gates_training():
    # verifier trusts only payloads with trusted=True
    def verifier(kid, payload):
        return bool(isinstance(payload, dict) and payload.get("trusted"))

    mesh = vm.VectorMesh(verifier=verifier, clock=lambda: FIXED)
    a = _kid()
    b = _kid()
    mesh.store(a, {"trusted": True})
    mesh.store(b, {"trusted": False})  # valid KoreID but fails verifier -> unverified
    train = [r.kore_id for r in mesh.training_set()]
    assert a in train and b not in train  # BLOCK_UNVERIFIED_DATA
    # get() returns verified only; find b in quarantined()
    q = [r for r in mesh.quarantined() if r.kore_id == b]
    assert len(q) == 1 and q[0].reason == "unverified"


def test_mesh_verifier_error_is_fail_closed():
    def verifier(kid, payload):
        raise RuntimeError("verifier down")

    mesh = vm.VectorMesh(verifier=verifier, clock=lambda: FIXED)
    kid = _kid()
    rec = mesh.store(kid, {"x": 1})
    assert rec.verified is False  # never trusts on verifier failure
    assert rec.reason.startswith("verify-error")


def test_mesh_retrieve_defaults_to_verified():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    good = _kid()
    mesh.store(good, {"k": "v"})
    mesh.store("bad", {"k": "v"})
    assert len(mesh.retrieve()) == 1  # verified_only default
    assert len(mesh.retrieve(verified_only=False)) == 2
    assert (
        len(mesh.retrieve(lambda r: r.payload.get("k") == "v", verified_only=False))
        == 2
    )


def test_mesh_real_koreid_hash_verification():
    # Wire the real koreid.verify as the mesh verifier for a payload commitment.
    payload = {"amount": "500", "ccy": "ZAR"}
    kid = koreid.mint("TXN", "PAY", payload, when=FIXED)

    def verifier(k, p):
        return koreid.verify(k, "TXN", "PAY", p, parent=koreid.GENESIS_ROOT)

    mesh = vm.VectorMesh(verifier=verifier, clock=lambda: FIXED)
    ok = mesh.store(kid, payload)
    tampered = mesh.store(kid, {"amount": "5000", "ccy": "ZAR"})
    assert ok.verified is True
    assert tampered.verified is False  # hash commitment broken -> blocked from training


# ---------------------------------------------------------- VectorMesh search
def test_mesh_search_text_relevance():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(
        _kid(),
        {
            "kind": "conversation",
            "text": "settlement failed for the gold treasury pool",
        },
    )
    mesh.store(
        _kid(), {"kind": "conversation", "text": "weather is sunny in cape town today"}
    )
    hits = mesh.search(query_text="gold treasury settlement", k=2)
    assert len(hits) == 2
    # the on-topic record must rank first, with a positive score
    assert "gold" in hits[0][0].payload["text"] and hits[0][1] > hits[1][1]


def test_mesh_search_kind_filter():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"kind": "conversation", "text": "hello world"})
    mesh.store(_kid(), {"kind": "transaction", "text": "hello world"})
    hits = mesh.search(query_text="hello", kind="transaction")
    assert len(hits) == 1 and hits[0][0].payload["kind"] == "transaction"


def test_mesh_search_vector_cosine():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a = _kid()
    b = _kid()
    mesh.store(a, {"kind": "document"}, vector=[1.0, 0.0, 0.0])
    mesh.store(b, {"kind": "document"}, vector=[0.0, 1.0, 0.0])
    hits = mesh.search(query_vector=[0.9, 0.1, 0.0], k=2)
    assert hits[0][0].kore_id == a and hits[0][1] > hits[1][1]


def test_mesh_search_excludes_unverified():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"kind": "conversation", "text": "trusted gold"})
    mesh.store("bad-koreid", {"kind": "conversation", "text": "untrusted gold"})
    hits = mesh.search(query_text="gold")
    assert len(hits) == 1  # quarantined record not searched (BLOCK_UNVERIFIED_DATA)


# ------------------------------------------------ VectorMesh full feature tests


def test_mesh_record_has_payload_hash():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    rec = mesh.store(kid, {"amount": "100", "ccy": "ZAR"})
    assert rec.payload_hash != ""
    assert len(rec.payload_hash) == 64  # SHA-256 hex


def test_mesh_record_has_record_id():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a = _kid()
    b = _kid()
    ra = mesh.store(a, {"x": 1})
    rb = mesh.store(b, {"x": 2})
    assert ra.record_id != rb.record_id  # unique per record


def test_mesh_evict_removes_from_training_and_retrieval():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    mesh.store(kid, {"secret": "data"})
    assert len(mesh.training_set()) == 1
    tombstone = mesh.evict(kid, reason="gdpr-request")
    assert len(mesh.training_set()) == 0
    assert len(mesh.all_records()) == 0
    assert mesh.get(kid) is None
    assert tombstone.kore_id == kid
    assert tombstone.reason == "gdpr-request"
    assert tombstone.payload_hash != ""


def test_mesh_evict_creates_tombstone():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    payload = {"amount": "999"}
    rec = mesh.store(kid, payload)
    mesh.evict(kid)
    ts = mesh.tombstones()
    assert len(ts) == 1
    assert ts[0].kore_id == kid
    assert ts[0].payload_hash == rec.payload_hash  # proof without payload


def test_mesh_evict_unknown_raises():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    with pytest.raises(KeyError):
        mesh.evict("NOT-EXIST-ID")


def test_mesh_evict_unverified_record():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store("bad-id", {"x": 1})
    assert len(mesh.quarantined()) == 1
    mesh.evict("bad-id")
    assert len(mesh.quarantined()) == 0
    assert len(mesh.tombstones()) == 1


def test_mesh_update_payload():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    mesh.store(kid, {"v": 1})
    updated = mesh.update(kid, {"v": 2})
    assert updated.payload == {"v": 2}
    assert updated.verified is True
    # all_records retains history
    assert len(mesh.all_records()) == 2
    # training_set points to latest
    assert mesh.get(kid).payload == {"v": 2}


def test_mesh_update_unknown_raises():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    with pytest.raises(KeyError):
        mesh.update("NONEXISTENT-KID", {"v": 1})


def test_mesh_promote_quarantined():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    # store with a strict verifier that rejects it
    mesh._verifier = lambda k, p: False
    mesh.store(kid, {"x": 1})
    assert len(mesh.quarantined()) == 1
    assert len(mesh.training_set()) == 0
    mesh._verifier = None  # clear verifier
    promoted = mesh.promote(kid, reviewer="admin@korenet.cloud")
    assert promoted.verified is True
    assert "promoted" in promoted.reason
    assert len(mesh.training_set()) == 1
    assert "promoted-by:admin@korenet.cloud" in promoted.attestation_tag


def test_mesh_promote_supersedes_quarantine_count():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    mesh._verifier = lambda k, p: False
    mesh.store(kid, {"x": 1})
    mesh._verifier = None
    mesh.promote(kid, reviewer="admin@korenet.cloud")
    # The promoted record resolves the KoreID: the blocked original stays in
    # all_records() for audit but no longer counts as quarantined.
    assert len(mesh.quarantined()) == 0
    assert len(mesh.all_records()) == 2
    assert len(mesh.training_set()) == 1
    s = mesh.stats()
    assert s["quarantined"] == 0
    assert s["namespaces"]["default"]["quarantined"] == 0


def test_mesh_promote_nonexistent_raises():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    with pytest.raises(KeyError):
        mesh.promote("NO-QUARANTINE-RECORD")


def test_mesh_batch_store():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    items = [
        {"kore_id": _kid(), "payload": {"i": i}}
        for i in range(5)
    ]
    items[2]["kore_id"] = "invalid-id"  # force one quarantine
    records = mesh.batch_store(items)
    assert len(records) == 5
    assert len(mesh.training_set()) == 4
    assert len(mesh.quarantined()) == 1


def test_mesh_snapshot_restore():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a, b = _kid(), _kid()
    mesh.store(a, {"x": 1}, vector=[1.0, 0.0])
    mesh.store(b, {"x": 2}, vector=[0.0, 1.0])
    mesh.store("bad", {"x": 3})
    snap = mesh.snapshot()
    assert snap["version"] == "2"
    assert len(snap["records"]) == 3

    mesh2 = vm.VectorMesh(clock=lambda: FIXED)
    mesh2.restore(snap)
    assert len(mesh2.all_records()) == 3
    assert len(mesh2.training_set()) == 2
    assert mesh2.get(a) is not None
    assert mesh2.get(a).vector == [1.0, 0.0]


def test_mesh_snapshot_includes_tombstone():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    mesh.store(kid, {"d": "sensitive"})
    mesh.evict(kid)
    snap = mesh.snapshot()
    assert len(snap["tombstones"]) == 1
    assert snap["tombstones"][0]["kore_id"] == kid

    mesh2 = vm.VectorMesh(clock=lambda: FIXED)
    mesh2.restore(snap)
    assert mesh2.get(kid) is None
    assert len(mesh2.tombstones()) == 1


def test_mesh_namespace_isolation():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a, b = _kid(), _kid()
    mesh.store(a, {"ns": "A"}, namespace="tenant-A")
    mesh.store(b, {"ns": "B"}, namespace="tenant-B")
    ns_a = mesh.namespace("tenant-A")
    ns_b = mesh.namespace("tenant-B")
    assert len(ns_a.all_records()) == 1
    assert len(ns_b.all_records()) == 1
    assert ns_a.get(a) is not None
    assert ns_a.get(b) is None  # cross-namespace invisible


def test_mesh_namespace_search_isolated():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"kind": "txn", "text": "gold settlement"}, namespace="bank-A")
    mesh.store(_kid(), {"kind": "txn", "text": "gold settlement"}, namespace="bank-B")
    hits_a = mesh.namespace("bank-A").search(query_text="gold", k=5)
    assert len(hits_a) == 1
    assert hits_a[0][0].namespace == "bank-A"


def test_mesh_search_euclidean_metric():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a, b = _kid(), _kid()
    mesh.store(a, {}, vector=[1.0, 0.0, 0.0])
    mesh.store(b, {}, vector=[0.0, 0.0, 1.0])
    hits = mesh.search(query_vector=[0.9, 0.0, 0.1], metric="euclidean", k=2)
    assert hits[0][0].kore_id == a  # closer in euclidean space


def test_mesh_search_bm25_metric():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"text": "treasury gold pool settlement ZAR payment"})
    mesh.store(_kid(), {"text": "weather today sunny"})
    hits = mesh.search(query_text="treasury settlement gold", metric="bm25", k=2)
    assert "treasury" in hits[0][0].payload["text"]
    assert hits[0][1] > hits[1][1]


def test_mesh_search_hybrid_metric():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    a = _kid()
    mesh.store(a, {"text": "quantum sovereign treasury"}, vector=[1.0, 0.0])
    mesh.store(_kid(), {"text": "irrelevant content here"}, vector=[0.0, 1.0])
    hits = mesh.search(query_text="treasury sovereign", query_vector=[1.0, 0.0], metric="hybrid", k=2)
    assert hits[0][0].kore_id == a


def test_mesh_search_k_zero_returns_empty():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"text": "hello"})
    hits = mesh.search(query_text="hello", k=0)
    assert hits == []


def test_mesh_search_empty_mesh():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    hits = mesh.search(query_text="anything", k=5)
    assert hits == []


def test_mesh_search_dimension_mismatch_skips():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {}, vector=[1.0, 0.0, 0.0])
    # query vector has different dimension — should score 0.0 not crash
    hits = mesh.search(query_vector=[1.0, 0.0], metric="cosine", k=1)
    assert hits[0][1] == 0.0


def test_mesh_to_dict_round_trip():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    kid = _kid()
    rec = mesh.store(kid, {"amount": "100"}, vector=[0.5, 0.5])
    d = rec.to_dict()
    rec2 = vm.MeshRecord.from_dict(d)
    assert rec2.kore_id == kid
    assert rec2.vector == [0.5, 0.5]
    assert rec2.payload_hash == rec.payload_hash
    assert rec2.record_id == rec.record_id


def test_mesh_sovereign_attestation():
    mesh = vm.VectorMesh(clock=lambda: FIXED, attestation_key="sovereign-test-key")
    kid = _kid()
    rec = mesh.store(kid, {"amount": "1000"})
    assert rec.attestation_tag is not None
    assert len(rec.attestation_tag) == 64  # HMAC-SHA256 hex
    # unverified records do not get attestation
    bad = mesh.store("bad-id", {"x": 1})
    assert bad.attestation_tag is None


def test_mesh_chain_anchor():
    # Plug in a stub chain anchor
    anchored = []

    def anchor(kore_id, payload):
        anchored.append((kore_id, payload))
        return f"block-{len(anchored)}"

    mesh = vm.VectorMesh(clock=lambda: FIXED, chain_anchor=anchor)
    kid = _kid()
    rec = mesh.store(kid, {"x": 1})
    assert rec.chain_block_hash == "block-1"
    assert len(anchored) == 1
    # unverified records don't get anchored
    bad = mesh.store("bad-id", {"x": 2})
    assert bad.chain_block_hash is None
    assert len(anchored) == 1


def test_mesh_stats_namespace_breakdown():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {}, namespace="ns-1")
    mesh.store(_kid(), {}, namespace="ns-1")
    mesh.store(_kid(), {}, namespace="ns-2")
    mesh.store("bad", {}, namespace="ns-1")
    s = mesh.stats()
    assert s["total"] == 4
    assert s["verified"] == 3
    assert s["quarantined"] == 1
    assert s["namespaces"]["ns-1"]["total"] == 3
    assert s["namespaces"]["ns-1"]["quarantined"] == 1
    assert s["namespaces"]["ns-2"]["total"] == 1



def test_mesh_search_excludes_unverified():
    mesh = vm.VectorMesh(clock=lambda: FIXED)
    mesh.store(_kid(), {"kind": "conversation", "text": "trusted gold"})
    mesh.store("bad-koreid", {"kind": "conversation", "text": "untrusted gold"})
    hits = mesh.search(query_text="gold")
    assert len(hits) == 1  # quarantined record not searched (BLOCK_UNVERIFIED_DATA)
