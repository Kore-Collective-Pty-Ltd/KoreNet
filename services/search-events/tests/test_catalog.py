"""Focused tests for Pipeline Project discovery catalog behavior."""

from __future__ import annotations

import json

import pytest

from searchevents.catalog import CatalogEntry, DiscoveryCatalog


def _catalog() -> DiscoveryCatalog:
    return DiscoveryCatalog(
        [
            CatalogEntry(
                domain="kcm1.korenet.cloud",
                display_name="KCM1",
                source_record_id="PIPELINE-PROJECT-DOMAIN-KCM1",
                aliases=("kcm1",),
            ),
            CatalogEntry(
                domain="treasury.korenet.cloud",
                display_name="Treasury",
                source_record_id="PIPELINE-PROJECT-DOMAIN-TREASURY",
                aliases=("treasury",),
            ),
        ],
        indexed_at_utc="2026-08-10T18:30:00+00:00",
    )


def test_search_returns_real_catalog_record():
    result = _catalog().search("kcm1.korenet.cloud")
    assert [entry.source_record_id for entry in result] == [
        "PIPELINE-PROJECT-DOMAIN-KCM1"
    ]


def test_export_contains_required_per_domain_evidence():
    records = _catalog().export("11111111-1111-1111-1111-111111111111")
    assert records[0] == {
        "domain": "kcm1.korenet.cloud",
        "indexed": True,
        "catalogEntryPresent": True,
        "searchVisible": True,
        "lastIndexedTimestamp": "2026-08-10T18:30:00+00:00",
        "sourceRecordId": "PIPELINE-PROJECT-DOMAIN-KCM1",
        "correlationId": "11111111-1111-1111-1111-111111111111",
        "searchResultValidatorStatus": "PASS",
        "errorOutput": None,
    }


def test_from_file_rejects_duplicate_domains(tmp_path):
    path = tmp_path / "catalog.json"
    record = {
        "domain": "kcm1.korenet.cloud",
        "displayName": "KCM1",
        "sourceRecordId": "PIPELINE-PROJECT-DOMAIN-KCM1",
        "aliases": ["kcm1"],
    }
    path.write_text(json.dumps({"records": [record, record]}), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate domains"):
        DiscoveryCatalog.from_file(str(path))
