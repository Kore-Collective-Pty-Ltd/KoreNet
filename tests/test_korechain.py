"""Tests for KoreChain (services/shared/korechain.py)."""

from __future__ import annotations

import os
import sys
from dataclasses import replace
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import korechain as kc  # noqa: E402
import koreid  # noqa: E402
from korechain import GENESIS_PARENT, Block, KoreChain, KoreChainError  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n="1"):
    return koreid.mint("TXN", "PAY", {"n": n}, when=FIXED)


def _chain():
    return KoreChain(clock=lambda: FIXED)


def test_genesis_block():
    c = _chain()
    g = c.blocks()[0]
    assert g.index == 0
    assert g.parent_hash == GENESIS_PARENT == "GENESIS-07"
    assert koreid.is_valid(g.kore_id)
    assert c.validate() is True


def test_append_links_to_head():
    c = _chain()
    b1 = c.append(_kid("a"), {"amount": "100"})
    assert b1.index == 1
    assert b1.parent_hash == c.blocks()[0].block_hash  # hash chaining
    b2 = c.append(_kid("b"), {"amount": "200"})
    assert b2.parent_hash == b1.block_hash
    assert c.validate() is True
    assert len(c) == 3


def test_append_rejects_invalid_koreid():
    c = _chain()
    with pytest.raises(KoreChainError):
        c.append("not-a-koreid", {"x": 1})


def test_verify_entry():
    c = _chain()
    c.append(_kid("a"), {"amount": "100"})
    assert c.verify_entry(1, {"amount": "100"}) is True
    assert c.verify_entry(1, {"amount": "999"}) is False


def test_tamper_payload_detected():
    c = _chain()
    c.append(_kid("a"), {"amount": "100"})
    c.append(_kid("b"), {"amount": "200"})
    blocks = c.blocks()
    # tamper the payload_hash of block 1 -> block_hash no longer matches
    blocks[1] = replace(blocks[1], payload_hash="deadbeef")
    assert KoreChain.validate_chain(blocks) is False


def test_tamper_break_link_detected():
    c = _chain()
    c.append(_kid("a"), {"amount": "100"})
    c.append(_kid("b"), {"amount": "200"})
    blocks = c.blocks()
    # break the parent link on block 2
    blocks[2] = replace(blocks[2], parent_hash="0" * 64)
    assert KoreChain.validate_chain(blocks) is False


def test_reorder_detected():
    c = _chain()
    c.append(_kid("a"), {"amount": "100"})
    c.append(_kid("b"), {"amount": "200"})
    blocks = c.blocks()
    blocks[1], blocks[2] = blocks[2], blocks[1]  # swap order
    assert KoreChain.validate_chain(blocks) is False


def test_custom_genesis_koreid():
    gk = koreid.mint("BLK", "CHAIN", {"root": True}, parent=GENESIS_PARENT, when=FIXED)
    c = KoreChain(clock=lambda: FIXED, genesis_kore_id=gk)
    assert c.blocks()[0].kore_id == gk
    assert c.validate() is True


def test_persist_and_reload(tmp_path):
    p = str(tmp_path / "chain.jsonl")
    c1 = KoreChain(clock=lambda: FIXED, path=p)
    c1.append(_kid("a"), {"amount": "100"})
    c1.append(_kid("b"), {"amount": "200"})
    assert len(c1) == 3
    # A fresh chain pointed at the same file reloads the persisted blocks.
    c2 = KoreChain(clock=lambda: FIXED, path=p)
    assert len(c2) == 3
    assert c2.validate() is True
    assert c2.head().block_hash == c1.head().block_hash


def test_persist_tamper_detected_on_reload(tmp_path):
    import json

    p = str(tmp_path / "chain.jsonl")
    c = KoreChain(clock=lambda: FIXED, path=p)
    c.append(_kid("a"), {"amount": "100"})
    lines = open(p, encoding="utf-8").read().splitlines()
    d = json.loads(lines[1])
    d["payload_hash"] = "deadbeef"
    lines[1] = json.dumps(d)
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    with pytest.raises(KoreChainError):  # fail-closed on tampered persisted chain
        KoreChain(clock=lambda: FIXED, path=p)


def test_inmemory_still_default():
    c = KoreChain(clock=lambda: FIXED)  # no path -> pure in-memory, unchanged
    c.append(_kid("a"), {"amount": "100"})
    assert len(c) == 2 and c.validate() is True
