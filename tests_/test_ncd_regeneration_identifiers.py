"""Document regeneration must not silently change stored identifiers."""

import ast
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask, jsonify, request, send_file

APP = Path(__file__).resolve().parents[1] / "services/ncd-portal/app.py"


@pytest.mark.parametrize(
    "existing_only, present, expected_status, expected_calls",
    [
        ("true", True, 200, ["find"]),
        ("true", False, 404, ["find"]),
        ("false", True, 200, ["cleanup", "find"]),
        (None, False, 404, ["cleanup", "find", "regenerate"]),
        ("TRUE", False, 400, []),
        ("1", False, 400, []),
        ("", False, 400, []),
    ],
)
def test_existing_only_download_never_cleans_or_regenerates(
    tmp_path, existing_only, present, expected_status, expected_calls
):
    app = Flask(__name__)
    document = tmp_path / "test-document.pdf"
    original = b"TEST-ONLY ORIGINAL DOCUMENT BYTES"
    document.write_bytes(original)
    calls = []

    def find(filename):
        calls.append("find")
        assert filename == document.name
        return str(document) if present else None

    def cleanup():
        calls.append("cleanup")
        assert existing_only in (None, "false")

    def regenerate(filename):
        calls.append("regenerate")
        assert existing_only in (None, "false")
        return None

    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "api_download"
    )
    namespace = {
        "app": app,
        "os": os,
        "request": request,
        "jsonify": jsonify,
        "send_file": send_file,
        "_find_pack_file": find,
        "_cleanup_old_ncd_packs": cleanup,
        "_regenerate_pack_for_download": regenerate,
    }
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), str(APP), "exec"),
        namespace,
    )
    query = {} if existing_only is None else {"existing_only": existing_only}
    with app.test_client().get(
        f"/api/download/{document.name}", query_string=query
    ) as response:
        assert response.status_code == expected_status
        if expected_status == 200:
            assert response.data == original
            if existing_only == "true":
                assert response.headers["Cache-Control"] == "no-store"
                assert response.headers["X-NCD-Document-Source"] == "existing-file"
        elif existing_only == "true":
            assert response.get_json()["regenerationPerformed"] is False
    assert calls == expected_calls
    assert document.read_bytes() == original


def identifier_slice():
    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    generator = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "generate_ncd_pack"
    )
    start = next(
        index
        for index, node in enumerate(generator.body)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "_country"
            for target in node.targets
        )
    )
    end = next(
        index
        for index, node in enumerate(generator.body)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "output_dir"
            for target in node.targets
        )
    )
    return compile(
        ast.Module(body=generator.body[start:end], type_ignores=[]), str(APP), "exec"
    )


@pytest.mark.parametrize("locked", [True, False])
@pytest.mark.parametrize(
    "isin,cusip,cins",
    [
        ("US8610685161", "CHASUS681", ""),
        ("LEGACY-ISIN", "LEGACY-CUSIP", ""),
        ("US5949181045", "594918104", ""),
        ("GB0002634946", "LEGACY-CUSIP", ""),
        (" US5949181045 ", " 594918104 ", ""),
    ],
)
def test_regeneration_preserves_stored_identifiers_without_resolution(
    locked, isin, cusip, cins
):
    def forbidden(*args, **kwargs):
        pytest.fail("Regeneration attempted identifier generation or resolution")

    observed = []
    params = {
        "existing_ncd_id": "TEST-REPRINT",
        "identifier_flow": "regenerate",
        "isin": isin,
        "cusip": cusip,
        "cins": cins,
        "isin_immutable": locked,
        "cusip_immutable": locked,
    }
    namespace = {"params": params, "bank_jurisdiction": isin.strip()[:2], "swift_code": "TESTUS00",
                 "instrument_kore_id": "TEST-KORE-ID", "cins": cins,
                 "_PORTAL_BASE_URL": "https://example.invalid",
                 "_coerce_bool": lambda value, default: default if value is None else bool(value),
                 "_identifier_registry": forbidden, "generate_isin": forbidden,
                 "generate_cusip": forbidden, "generate_cins_default": forbidden,
                 "_resolve_locked_identifier": forbidden,
                 "populate_anna_fields": lambda identifiers, **kwargs: observed.append(identifiers.copy()) or {}}
    exec(identifier_slice(), namespace)
    assert (namespace["isin"], namespace["cusip"], namespace["cins"]) == (
        isin,
        cusip,
        cins,
    )
    assert observed == [{"isin": isin, "cusip": cusip, "cins": cins}]


def test_regeneration_entrypoints_select_preserving_flow():
    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    for name in ("api_regenerate_instrument", "_regenerate_pack_for_download"):
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == name
        )
        assignments = [
            node for node in ast.walk(function) if isinstance(node, ast.Assign)
        ]
        assert any(
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == "params"
            and isinstance(target.slice, ast.Constant)
            and target.slice.value == "identifier_flow"
            and isinstance(node.value, ast.Constant)
            and node.value.value == "regenerate"
            for node in assignments
            for target in node.targets
        ), name


@pytest.mark.parametrize("flow", ["issue", "resolved-fallback", "locked"])
@pytest.mark.parametrize("isin", ["GB0002634946", "US0378331005", "CA0679011084"])
def test_creation_cins_generation_uses_final_isin_country(flow, isin):
    calls = []
    params = {"isin": isin, "cusip": "037833100"}
    if flow == "locked":
        params["existing_ncd_id"] = "TEST-EXISTING"

    def cins_generator(swift_code, *, country_code):
        calls.append((swift_code, country_code))
        return "TEST-CINS"

    def resolve(_params, _flow, **kwargs):
        cins = kwargs["generate_cins_for_isin"](isin) if flow == "issue" else ""
        return {"isin": isin, "cusip": "037833100", "cins": cins}

    def unexpected_generator(*args, **kwargs):
        pytest.fail("Existing ISIN or CUSIP must not be regenerated")

    namespace = {
        "params": params,
        "bank_jurisdiction": "ZA",
        "swift_code": "FIRNZAJJ",
        "instrument_kore_id": "TEST-KORE-ID",
        "cins": "",
        "_PORTAL_BASE_URL": "https://example.invalid",
        "_coerce_bool": lambda value, default: (
            default if value is None else bool(value)
        ),
        "_identifier_registry": lambda: SimpleNamespace(resolve_identifiers=resolve),
        "generate_isin": unexpected_generator,
        "generate_cusip": unexpected_generator,
        "generate_cins_default": cins_generator,
        "_resolve_locked_identifier": lambda values, key, *args: values[key],
        "validate_isin_format": lambda value: value == isin,
        "_cins_applicable": lambda country, identifier: identifier[:2]
        not in {"US", "CA"},
        "populate_anna_fields": lambda *args, **kwargs: {},
    }
    exec(identifier_slice(), namespace)

    assert namespace["isin"] == isin
    assert namespace["cusip"] == "037833100"
    if isin.startswith("GB"):
        assert calls == [("FIRNZAJJ", "GB")]
        assert namespace["cins"] == "TEST-CINS"
    else:
        assert calls == []
        assert namespace["cins"] == ""
