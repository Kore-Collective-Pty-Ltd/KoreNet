"""UK modulus validation tests — omega-777 spec.

Fixture rule-set constructed in-test (the real Vocalink snapshot is a
licensed signed artifact loaded at runtime, never embedded). Covers
MOD10/MOD11/DBLAL, exception behaviour, standardisation, and the
UNCHECKED paths required by the spec.
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uk_modulus as m  # noqa: E402


def _ruleset(rules=None, subs=None):
    return m.RuleSet(
        version="test-v1",
        generated_at="2026-11-22T00:00:00Z",
        source_hash="sha256:test",
        signature_ref="test/sig",
        weights=rules or [],
        sort_code_substitutions=subs or {},
    )


def _rule(start, end, algo, weights, exc=None):
    return m.WeightRule(start, end, algo, tuple(weights), exc)


W_MOD11 = [0, 0, 0, 0, 0, 0, 8, 7, 6, 5, 4, 3, 2, 1]
W_MOD10 = [0, 0, 0, 0, 0, 0, 7, 5, 8, 3, 4, 6, 2, 1]
W_DBLAL = [0, 0, 0, 0, 0, 0, 2, 1, 2, 1, 2, 1, 2, 1]


def test_sort_code_canonicalisation():
    assert m.canonicalise_sort_code("20-00-00") == "200000"
    assert m.canonicalise_sort_code("200000") == "200000"
    assert m.canonicalise_sort_code(" 20 00 00 ") == "200000"
    assert m.canonicalise_sort_code("20000") is None
    assert m.canonicalise_sort_code("abcdef") is None
    assert m.display_sort_code("200000") == "20-00-00"


def test_account_standardisation_lengths():
    assert m.standardise_account("200000", "123456")["account"] == "00123456"
    assert m.standardise_account("200000", "1234567")["account"] == "01234567"
    assert m.standardise_account("200000", "12345678")["account"] == "12345678"


def test_account_9_digit_santander_only():
    # documented Santander range: last sort-code digit replaced by first
    # account digit, remaining 8 digits used
    r = m.standardise_account("090000", "912345678")
    assert r["account"] == "12345678" and r["sortCode"] == "090009"
    # non-documented sort code -> UNCHECKED, never guessed
    r = m.standardise_account("200000", "912345678")
    assert r["error"] == m.RESULT_UNCHECKED


def test_account_10_digit_natwest_coop_only():
    r = m.standardise_account("010000", "0012345678")
    assert r["account"] == "12345678"  # NatWest: last 8
    r = m.standardise_account("080000", "1234567890")
    assert r["account"] == "12345678"  # Co-op: first 8
    r = m.standardise_account("200000", "1234567890")
    assert r["error"] == m.RESULT_UNCHECKED  # institution-specific


def test_mod11_pass_and_fail():
    # weights a..h = 8 7 6 5 4 3 2 1
    rs = _ruleset([_rule("200000", "209999", m.ALGO_MOD11, W_MOD11)])
    # account 00000000 -> total 0 -> pass
    r = m.modulus_check("20-00-00", "00000000", ruleset=rs)
    assert r["result"] == m.RESULT_PASS and r["sortCode"] == "200000"
    # account 00000001 -> total 1 -> fail
    r = m.modulus_check("200000", "00000001", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL
    # a=1 (w8) + f=1 (w3) -> total 11 -> pass
    r = m.modulus_check("200000", "10000100", ruleset=rs)
    assert r["result"] == m.RESULT_PASS


def test_mod10_check():
    rs = _ruleset([_rule("300000", "309999", m.ALGO_MOD10, W_MOD10)])
    r = m.modulus_check("300000", "00000000", ruleset=rs)
    assert r["result"] == m.RESULT_PASS


def test_dblal_check():
    rs = _ruleset([_rule("400000", "409999", m.ALGO_DBLAL, W_DBLAL)])
    r = m.modulus_check("400000", "00000000", ruleset=rs)
    assert r["result"] == m.RESULT_PASS


def test_unchecked_no_ruleset():
    r = m.modulus_check("200000", "12345678", ruleset=_ruleset())
    assert r["result"] == m.RESULT_UNCHECKED
    assert "no signed modulus rule-set" in r["reason"]


def test_unchecked_sort_code_not_covered():
    rs = _ruleset([_rule("200000", "209999", m.ALGO_MOD11, W_MOD11)])
    r = m.modulus_check("500000", "12345678", ruleset=rs)
    assert r["result"] == m.RESULT_UNCHECKED
    assert "no modulus weight range" in r["reason"]


def test_invalid_inputs():
    rs = _ruleset([_rule("000000", "999999", m.ALGO_MOD11, W_MOD11)])
    assert m.modulus_check("bad", "12345678", ruleset=rs)["result"] == "INVALID"
    assert m.modulus_check("200000", "", ruleset=rs)["result"] == "INVALID"
    assert m.modulus_check("200000", "12345", ruleset=rs)["result"] == "INVALID"


def test_exception_1_dblal_adds_27():
    # weights all zero except h=1: dblal on h=0 -> value 0 -> digit sum 0
    w = [0] * 13 + [1]
    rs = _ruleset([_rule("200000", "200000", m.ALGO_DBLAL, w, exc=1)])
    # total = 0 + 27 = 27 -> 27 % 10 = 7 -> fail without ex1 it would pass
    r = m.modulus_check("200000", "00000000", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL
    assert r["checks"][0]["remainder"] == 7


def test_exception_3_skip():
    rs = _ruleset([_rule("200000", "200000", m.ALGO_MOD11, W_MOD11, exc=3)])
    # c (3rd account digit) = 6 -> check skipped -> pass
    r = m.modulus_check("200000", "00600000", ruleset=rs)
    assert r["result"] == m.RESULT_PASS and r["checks"][0].get("skipped")


def test_exception_4_remainder_is_gh():
    rs = _ruleset([_rule("200000", "200000", m.ALGO_MOD11, W_MOD11, exc=4)])
    # ex4: remainder must equal the two-digit value g,h
    # account 00000007: total = h*1 = 7, remainder 7 == gh 07 -> pass
    r = m.modulus_check("200000", "00000007", ruleset=rs)
    assert r["result"] == m.RESULT_PASS
    # account 00000607: total = f*3 + h*1 = 18+7 = 25, remainder 3 != gh 7
    r = m.modulus_check("200000", "00000607", ruleset=rs)
    assert r["checks"][0]["remainder"] == 3
    assert r["result"] == m.RESULT_FAIL


def test_exception_14_retry():
    # first check fails; h in {0,1,9} -> prepend 0 and retry
    rs = _ruleset([_rule("200000", "200000", m.ALGO_MOD11, W_MOD11, exc=14)])
    # account 00000010 (h=0): first run total = g(1)*2 = 2 -> fail; retry with
    # '00000001' -> a..h shifted: '0'+'0000001' = 00000001 -> total = h?
    # retry account digits: 0,0,0,0,0,0,0,1 -> total = 1*1 = 1 -> still fail
    r = m.modulus_check("200000", "00000010", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL
    assert r["standardisation"] == "exception-14-retry"
    # h not in {0,1,9} -> immediate fail, no retry
    r = m.modulus_check("200000", "00000012", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL
    assert r.get("reason", "").startswith("exception-14")
    assert len(r["checks"]) == 1


def test_second_check_redeems():
    # exception 12: first fail -> second check can pass
    rs = _ruleset(
        [
            _rule("200000", "200000", m.ALGO_MOD11, W_MOD11, exc=12),
            _rule("200000", "200000", m.ALGO_MOD10, W_MOD10),
        ]
    )
    # first check: a*8 = 8 % 11 != 0 -> fail; second check a*7=7 %10 !=0 fail
    r = m.modulus_check("200000", "10000000", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL and len(r["checks"]) == 2
    # first fails (a=5,h=5 -> mod11 total 45), second redeems
    # (mod10 total 40 % 10 == 0)
    r = m.modulus_check("200000", "50000005", ruleset=rs)
    assert r["result"] == m.RESULT_PASS and len(r["checks"]) == 2


def test_no_exception_first_fail_no_retry():
    rs = _ruleset(
        [
            _rule("200000", "200000", m.ALGO_MOD11, W_MOD11),
            _rule("200000", "200000", m.ALGO_MOD10, W_MOD10),
        ]
    )
    r = m.modulus_check("200000", "10000000", ruleset=rs)
    assert r["result"] == m.RESULT_FAIL and len(r["checks"]) == 1


def test_ruleset_load_and_retain(tmp_path=None):
    doc = {
        "ruleSetVersion": "v-test",
        "generatedAt": "2026-11-22T00:00:00Z",
        "sourceHash": "sha256:abc",
        "signatureRef": "kv/sig",
        "weights": [
            {
                "start": "200000",
                "end": "209999",
                "algorithm": "MOD11",
                "weights": W_MOD11,
            }
        ],
        "sortCodeSubstitutions": {"200000": "200001"},
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(doc, fh)
        path = fh.name
    try:
        rs = m.load_ruleset(path)
        assert rs.version == "v-test"
        assert rs.snapshot_hash.startswith("sha256:")
        assert rs.meta()["ruleCount"] == 1
        # bad path retains last good snapshot
        rs2 = m.load_ruleset(path + ".missing")
        assert rs2.version == "v-test"
    finally:
        os.unlink(path)


def test_ruleset_requires_version_and_hash():
    for bad in (
        {"sourceHash": "x", "weights": []},
        {"ruleSetVersion": "v", "weights": []},
    ):
        try:
            m._parse_ruleset_doc(bad)
            assert False, "expected ValueError"
        except ValueError:
            pass
