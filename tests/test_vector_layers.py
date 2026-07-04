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
    assert mesh.get(b).reason == "unverified"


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
