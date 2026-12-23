import hashlib
import hmac
import json
import time
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import MagicMock

import ici.app as app_module
import pytest
from ici.config import Settings
from ici.models import AckSource
from ici.parsers import parse_mt910
from ici.scoped_evidence import authorize, build_event, signed_context
from ici.security import SecurityError
from ici.store import EvidenceConflictError, SqlServerStore
from starlette.requests import Request

from .conftest import MT910_SAMPLE

BANK = "NEDSZAJJ"
TENANT = "ac02978b-9b2b-4a50-b307-4ea289ddad14"
CAPTURE_KEY = "c" * 32
READ_KEY = "r" * 32


@pytest.fixture
def scoped_settings():
    return Settings(
        tenant_id=TENANT,
        scoped_bank_bic=BANK,
        scoped_capture_key=CAPTURE_KEY,
        scoped_reader_key=READ_KEY,
    )


def sign(key, context):
    return "sha256=" + hmac.new(key.encode(), context, hashlib.sha256).hexdigest()


def test_signature_is_bound_to_bank_purpose_and_message(scoped_settings):
    context = signed_context(TENANT, "capture", BANK, "MT910", b"raw")
    signature = sign(CAPTURE_KEY, context)
    authorize(scoped_settings, "capture", BANK, context, signature)
    for purpose, bank, changed in [
        ("read", BANK, context),
        ("capture", "SBZAZAJJ", context),
        (
            "capture",
            BANK,
            signed_context(
                "b67b2463-293a-4111-a032-3900a41dba34", "capture", BANK, "MT910", b"raw"
            ),
        ),
        ("capture", BANK, signed_context(TENANT, "capture", BANK, "MT900", b"raw")),
        ("capture", BANK, signed_context(TENANT, "capture", BANK, "MT910", b"altered")),
    ]:
        with pytest.raises(SecurityError):
            authorize(scoped_settings, purpose, bank, changed, signature)


def test_event_is_scope_bound_and_does_not_promote_capture():
    confirmation = parse_mt910(MT910_SAMPLE)
    first = build_event("test-tenant", BANK, confirmation, "fingerprint")
    retry = build_event(
        "test-tenant", BANK, replace(confirmation, captured_at="later"), "fingerprint"
    )
    assert first["eventId"] == retry["eventId"]
    assert (
        first["eventId"]
        != build_event("test-tenant", "SBZAZAJJ", confirmation, "fingerprint")[
            "eventId"
        ]
    )
    assert first["eventType"] == "INWARD_CONFIRMATION_CAPTURED"
    assert first["messageType"] == AckSource.MT910.value
    assert not {"amount", "rawPayload", "postingConfirmed", "settled"} & first.keys()


@pytest.mark.asyncio
async def test_feed_rejects_other_bank_old_signature_and_unsigned_cursor_change(
    scoped_settings,
):
    for issued, bank, after in [
        (str(int(time.time()) - 180), BANK, 0),
        (str(int(time.time())), "SBZAZAJJ", 0),
        (str(int(time.time())), BANK, 1),
    ]:
        signature = sign(
            READ_KEY, signed_context(TENANT, "read", BANK, f"0/100/{issued}")
        )
        request = Request(
            {
                "type": "http",
                "headers": [
                    (b"x-kore-institution-signature", signature.encode()),
                    (b"x-kore-issued-at", issued.encode()),
                ],
            }
        )
        response = await app_module.read_institutional_evidence(
            bank, request, after, 100, scoped_settings
        )
        assert response.status_code == 401


def test_store_appends_once_and_rejects_changed_replay(scoped_settings):
    tenant = "ac02978b-9b2b-4a50-b307-4ea289ddad14"
    store = SqlServerStore(
        replace(scoped_settings, tenant_id=tenant, sql_connection_string="test")
    )
    connection = MagicMock()
    cursor = MagicMock()
    store._connect = lambda: nullcontext(connection)
    store._cursor = lambda _: nullcontext(cursor)
    conf = replace(parse_mt910(MT910_SAMPLE), raw_payload=MT910_SAMPLE)
    cursor.fetchone.side_effect = [("ARMED",), (0,), None]
    assert store.capture_scoped_confirmation(conf, BANK)
    query, params = cursor.execute.call_args.args
    assert query.startswith("INSERT INTO settlement.inward_confirmation_events")
    assert params[:2] == (tenant, BANK)
    assert json.loads(params[5])["eventId"] == params[4]
    assert params[6] == MT910_SAMPLE

    cursor.reset_mock()
    cursor.fetchone.side_effect = [("ARMED",), (0,), (params[3],)]
    assert not store.capture_scoped_confirmation(conf, BANK)
    assert not any("INSERT" in call.args[0] for call in cursor.execute.call_args_list)

    cursor.fetchone.side_effect = [("ARMED",), (0,), (params[3],)]
    with pytest.raises(EvidenceConflictError):
        store.capture_scoped_confirmation(replace(conf, amount="100.00"), BANK)


def test_read_query_filters_tenant_and_bank_and_omits_raw_source(scoped_settings):
    tenant = "ac02978b-9b2b-4a50-b307-4ea289ddad14"
    store = SqlServerStore(
        replace(scoped_settings, tenant_id=tenant, sql_connection_string="test")
    )
    cursor = MagicMock()
    store._connect = lambda: nullcontext(None)
    store._cursor = lambda _: nullcontext(cursor)
    cursor.fetchall.return_value = [(11, '{"eventId":"event-id"}')]
    assert store.read_confirmation_events(BANK, 10, 5) == [
        {"sequence": 11, "eventId": "event-id"}
    ]
    query, params = cursor.execute.call_args.args
    assert "WHERE tenant_id=? AND reporting_bank_bic=? AND sequence_id>?" in query
    assert "raw_payload" not in query
    assert params == (5, tenant, BANK, 10)
