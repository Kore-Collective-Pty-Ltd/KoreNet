"""Ten isolated input-contract scenarios; no detector scans or baseline access."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

DRIFT_DIR = Path(__file__).resolve().parents[1] / "Scripts" / "drift"
sys.path.insert(0, str(DRIFT_DIR))

import common


def assert_incomplete(report: common.DriftReport, rel: str) -> None:
    assert not report.scan_complete
    assert report.keys == {f"UNPARSEABLE|{rel}|#0"}
    assert len(report.findings) == 1
    assert report.unparseable[0].detail


def test_strict_json_accepts_all_standard_root_types(tmp_path: Path) -> None:
    documents = (
        '{}', '[]', '"text"', '0', '-12.5e+2', 'true', 'false', 'null',
        '{"values":[null,true,false,0],"text":"NaN Infinity -Infinity"}',
    )
    for document in documents:
        path = tmp_path / "valid.JSON"
        path.write_bytes(document.encode("utf-8"))
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name) == document
        assert report.scan_complete, document
        assert report.findings == []


def test_strict_json_rejects_nonfinite_constants(tmp_path: Path) -> None:
    accepted = []
    for rel in ("ordinary.json", "bic_directory_raw.json"):
        for constant in ("NaN", "Infinity", "-Infinity"):
            document = '{"nested":[{"value":' + constant + '}]}'
            path = tmp_path / rel
            path.write_bytes(document.encode("utf-8"))
            report = common.DriftReport("input-probe", str(tmp_path))
            assert common.read_text(path, report, rel) == document
            if report.scan_complete:
                accepted.append((rel, constant))
            else:
                assert_incomplete(report, rel)
    assert not accepted, f"Nonstandard JSON constants accepted: {accepted}"


def test_strict_json_rejects_invalid_syntax_and_extra_documents(
    tmp_path: Path,
) -> None:
    for document in ('', ' \r\n', '{"value":1,}', '{"value":01}',
                     '{"value":undefined}', '{}\n{}', '{/*comment*/}',
                     '"raw\tcontrol"'):
        path = tmp_path / "invalid.json"
        path.write_bytes(document.encode("utf-8"))
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name) == document
        assert_incomplete(report, path.name)
        assert report.unparseable[0].detail == "invalid JSON syntax"


def test_bom_decoding_preserves_explicit_byte_order(tmp_path: Path) -> None:
    document = '{"text":"\u00e9\U0001f642"}'
    encodings = (
        (b"\xef\xbb\xbf", "utf-8"),
        (b"\xff\xfe", "utf-16-le"),
        (b"\xfe\xff", "utf-16-be"),
        (b"\xff\xfe\x00\x00", "utf-32-le"),
        (b"\x00\x00\xfe\xff", "utf-32-be"),
    )
    for bom, encoding in encodings:
        path = tmp_path / "encoded.json"
        raw = bom + document.encode(encoding)
        path.write_bytes(raw)
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name, max_bytes=len(raw)) == document
        assert report.scan_complete, encoding
        assert report.findings == []


def test_bom_failures_and_unsupported_python_encodings(tmp_path: Path) -> None:
    malformed = (
        b"\xff\xfe\x41", b"\xfe\xff\x00",
        b"\xff\xfe\x00\x00\x41", b"\x00\x00\xfe\xff\x00",
        b"{}\x00",
    )
    for raw in malformed:
        path = tmp_path / "malformed.json"
        path.write_bytes(raw)
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name) is None
        assert_incomplete(report, path.name)
    for bom, encoding in (
        (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"),
        (b"\xff\xfe\x00\x00", "utf-32-le"),
        (b"\x00\x00\xfe\xff", "utf-32-be"),
    ):
        path = tmp_path / "source.py"
        path.write_bytes(bom + "pass\n".encode(encoding))
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name) is None
        assert_incomplete(report, path.name)
        assert "unsupported Python source encoding" in report.unparseable[0].detail


def test_ndjson_accepts_object_records_and_blank_lines(tmp_path: Path) -> None:
    document = '\r\n{}\r\n \t\r\n{"nested":{"items":[1,null]}}\r\n'
    path = tmp_path / "bic_directory_raw.json"
    path.write_bytes(b"\xef\xbb\xbf" + document.encode("utf-8"))
    report = common.DriftReport("input-probe", str(tmp_path))
    assert common.read_text(path, report, path.name) == document
    assert report.scan_complete
    assert report.findings == []


def test_ndjson_rejects_nonobjects_empty_and_broken_records(tmp_path: Path) -> None:
    documents = ['\n \t\r\n', '{\n"value":1\n}']
    documents.extend('{}\n' + record + '\n' for record in (
        '[]', 'null', 'true', 'false', '1', '"text"', '{broken', '{} {}',
    ))
    for document in documents:
        path = tmp_path / "bic_directory_raw.json"
        path.write_bytes(document.encode("utf-8"))
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name) == document
        assert_incomplete(report, path.name)
        assert report.unparseable[0].detail == "invalid JSON syntax"


def test_ndjson_allowlist_is_relative_path_scoped(tmp_path: Path) -> None:
    document = '{}\n{"value":1}\n'
    for rel, valid in (
        ("bic_directory_raw.json", True),
        ("nested/bic_directory_raw.json", False),
        ("ordinary.json", False),
        ("BIC_DIRECTORY_RAW.JSON", False),
    ):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(document.encode("utf-8"))
        report = common.DriftReport("input-probe", str(tmp_path))
        supplied_rel = common.relpath(path, tmp_path)
        assert supplied_rel == rel
        assert common.read_text(path, report, supplied_rel) == document
        if valid:
            assert report.scan_complete
            assert report.findings == []
        else:
            assert_incomplete(report, rel)


def test_size_budget_boundaries_and_growth(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "source.txt"
    for raw, budget, expected in (
        (b"", 0, ""), (b"x", 0, None),
        (b"abc", 3, "abc"), (b"abc", 4, "abc"), (b"abc", 2, None),
        (b"", -1, None), (b"", -2, None),
        (b"\xc3\xa9", 2, "\u00e9"), (b"\xc3\xa9", 1, None),
    ):
        path.write_bytes(raw)
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name, max_bytes=budget) == expected
        if expected is None:
            assert_incomplete(report, path.name)
            assert "oversize" in report.unparseable[0].detail
        else:
            assert report.scan_complete
            assert report.findings == []
    path.write_bytes(b"abc")
    stale_stat = path.stat()
    path.write_bytes(b"abcd")
    original_stat = Path.stat

    def stat_before_growth(candidate: Path, *args, **kwargs):
        if candidate == path:
            return stale_stat
        return original_stat(candidate, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", stat_before_growth)
        report = common.DriftReport("input-probe", str(tmp_path))
        assert common.read_text(path, report, path.name, max_bytes=3) is None
        assert_incomplete(report, path.name)


def test_size_budget_extremes_and_unreadable_paths(tmp_path: Path) -> None:
    for rel in ("missing.txt", "directory.txt"):
        path = tmp_path / rel
        if rel == "directory.txt":
            path.mkdir()
        report = common.DriftReport("input-probe", str(tmp_path))
        for _attempt in range(2):
            assert common.read_text(path, report, rel, max_bytes=0) is None
            assert_incomplete(report, rel)
    path = tmp_path / "tiny.txt"
    path.write_bytes(b"x")
    for budget in (sys.maxsize, sys.maxsize + 1):
        report = common.DriftReport("input-probe", str(tmp_path))
        result = common.read_text(path, report, path.name, max_bytes=budget)
        if result is None:
            assert_incomplete(report, path.name)
        else:
            assert result == "x"
            assert report.scan_complete
            assert report.findings == []