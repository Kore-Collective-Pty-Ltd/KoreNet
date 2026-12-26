import uuid

import migrate_legacy_registry as migration
import pytest

CORRELATION = "5c0e8f3a-6d2b-4a51-9a4e-2f1d7c3b9e10"


def legacy_row(ncd_id, position, **identifiers):
    document = {
        "ncd_id": ncd_id,
        "instrument_kore_id": f"KORE-{ncd_id}",
        "status": "CERTIFIED",
    }
    document.update(identifiers)
    return ncd_id, document, position


class FakeStore:
    def __init__(self, live):
        self.live = list(live)
        self.calls = []

    def load_registry(self):
        return list(self.live)

    def change(self, collection, identity, document, **kwargs):
        self.calls.append((collection, identity, kwargs))
        if identity == "explodes":
            raise RuntimeError(
                "Protected Asset Boundary Violation: identifier collision"
            )
        self.live.append(document)


def run(
    store, legacy, live_identifiers=None, *, apply=False, confirmation="", outbox=False
):
    return migration.run(
        store=store,
        fetch_legacy=lambda: legacy,
        fetch_live_identifiers=lambda: live_identifiers or {},
        outbox_enabled=lambda: outbox,
        apply=apply,
        confirmation=confirmation,
        actor="owner@example.invalid",
        correlation_id=CORRELATION,
    )


def test_plan_blocks_duplicates_collisions_and_skips_present_records():
    legacy = [
        legacy_row("a", 0, isin="XS1"),
        legacy_row("b", 1, cusip="C1"),
        legacy_row("c", 2, cusip="C1"),
        legacy_row("d", 3, isin="XS9"),
        legacy_row("e", 4),
    ]
    report = run(FakeStore([{"ncd_id": "e"}]), legacy, {("isin", "XS9"): "live-1"})

    assert report["mode"] == "DRY_RUN"
    assert report["migratable"] == 1
    assert report["alreadyPresent"] == 1
    assert report["blocked"] == {
        "b": ["duplicate_legacy_cusip"],
        "c": ["duplicate_legacy_cusip"],
        "d": ["live_isin_collision"],
    }


def test_apply_requires_exact_phrase_and_disabled_outbox():
    legacy = [legacy_row("a", 0)]
    with pytest.raises(PermissionError):
        run(FakeStore([]), legacy, apply=True, confirmation="CONFIRM RUNBOOK EXECUTION")
    with pytest.raises(RuntimeError, match="outbox"):
        run(
            FakeStore([]),
            legacy,
            apply=True,
            confirmation=migration.CONFIRMATION_PHRASE,
            outbox=True,
        )


def test_apply_inserts_only_migratable_with_deterministic_revisions_and_reports_failures():
    store = FakeStore([])
    legacy = [
        legacy_row("a", 7, isin="XS1"),
        legacy_row("explodes", 8),
        legacy_row("b", 9, cusip="D"),
        legacy_row("c", 10, cusip="D"),
    ]
    report = run(store, legacy, apply=True, confirmation=migration.CONFIRMATION_PHRASE)

    assert report["inserted"] == ["a"]
    assert set(report["failed"]) == {"explodes"}
    assert report["liveCountAfter"] == 1
    collection, identity, kwargs = store.calls[0]
    assert (collection, identity) == ("dashboard", "a")
    assert kwargs["operation"] == "INSERT" and kwargs["position"] == 7
    assert kwargs["revision_operation"] == "LEGACY_REGISTRY_MIGRATION"
    assert kwargs["revision_id"] == str(uuid.uuid5(uuid.UUID(CORRELATION), "a"))
