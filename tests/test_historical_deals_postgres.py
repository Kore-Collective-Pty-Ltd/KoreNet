from decimal import Decimal
import hashlib
import json
from unittest.mock import MagicMock

import pytest

from import_historical_deals import HistoricalDealImporter


@pytest.mark.parametrize("exists", [False, True])
def test_postgres_queries_preserve_parameters_and_amount(exists):
    importer = HistoricalDealImporter("service=korenet_fabric")
    importer.connection = MagicMock()
    cursor = importer.connection.cursor.return_value
    cursor.fetchone.return_value = (int(exists),)
    record = {
        "transfer_id": "test'; DROP TABLE transfers; --",
        "from_vault_id": "test-source",
        "to_recipient_code": "test-recipient",
        "amount": Decimal("123.45000001"),
        "currency": "USD",
        "transfer_type": "SWIFT",
        "status": "pending",
        "created_at": "2026-09-09T00:00:00Z",
    }

    assert importer.db_type == "postgres"
    assert importer.upsert_treasury_transfer(record)
    lookup, write = cursor.execute.call_args_list
    assert lookup.args[1] == (record["transfer_id"],)
    assert ("UPDATE" if exists else "INSERT INTO") in write.args[0]
    for call in (lookup, write):
        assert '"TreasuryTransfers"' in call.args[0]
        assert "%s" in call.args[0]
        assert "?" not in call.args[0]
        assert record["transfer_id"] not in call.args[0]
    assert record["amount"] in write.args[1]
    importer.connection.commit.assert_called_once()
    importer.connection.rollback.assert_not_called()


@pytest.mark.parametrize("provider", ["sqlserver", "mssql", "mysql", ""])
def test_rejects_other_providers_before_connecting(provider):
    with pytest.raises(ValueError, match="Only PostgreSQL"):
        HistoricalDealImporter("service=korenet_fabric", provider)


def test_database_error_rolls_back():
    importer = HistoricalDealImporter("service=korenet_fabric")
    importer.connection = MagicMock()
    importer.connection.cursor.side_effect = RuntimeError("unavailable")
    importer.validate_treasury_transfer = MagicMock(return_value=True)
    assert not importer.upsert_treasury_transfer({"transfer_id": "test"})
    importer.connection.rollback.assert_called_once()
    importer.connection.commit.assert_not_called()


@pytest.mark.parametrize('amount', [Decimal('0'), Decimal('-12.345678901')])
def test_historical_values_are_not_filtered_by_current_business_rules(amount):
    importer = HistoricalDealImporter('service=korenet_fabric')
    importer.connection = MagicMock()
    importer.connection.cursor.return_value.fetchone.return_value = (0,)
    record = dict(transfer_id='historical', from_vault_id='source',
                  to_recipient_code='recipient', amount=amount, currency='JPY',
                  transfer_type='legacy', status='unverified', created_at='2020-01-01T00:00:00Z')
    assert importer.upsert_treasury_transfer(record)
    values = importer.connection.cursor.return_value.execute.call_args.args[1]
    assert values[3:7] == (amount, 'JPY', 'legacy', 'unverified')


def test_failed_commit_is_not_counted_as_imported():
    importer = HistoricalDealImporter('service=korenet_fabric')
    importer.connection = MagicMock()
    importer.connection.cursor.return_value.fetchone.return_value = (0,)
    importer.connection.commit.side_effect = RuntimeError('commit failed')
    importer.validate_treasury_transfer = MagicMock(return_value=True)
    record = dict(transfer_id='historical', from_vault_id='source',
                  to_recipient_code='recipient', amount=Decimal('1'), currency='USD',
                  transfer_type='legacy', status='unverified', created_at='2020-01-01T00:00:00Z')
    assert not importer.upsert_treasury_transfer(record)
    assert importer.stats['inserted'] == 0


def test_json_preserves_raw_source_precision_extra_fields_and_rejected_rows(tmp_path):
    source = tmp_path / 'history.json'
    raw = b'[{"amount":123.1234567890123456789,"status":"VERIFIED","extra":"original"},{"amount":"invalid"}]'
    source.write_bytes(raw)
    importer = HistoricalDealImporter('service=korenet_fabric', archive_dir=tmp_path / 'archive')
    importer.upsert_treasury_transfer = MagicMock(side_effect=[True, False])
    assert not importer.import_from_json(str(source))
    archived = tmp_path / 'archive' / (hashlib.sha256(raw).hexdigest() + '.source')
    assert archived.read_bytes() == raw
    first = importer.upsert_treasury_transfer.call_args_list[0].args[0]
    assert first['amount'] == Decimal('123.1234567890123456789')
    assert first['status'] == 'VERIFIED'
    assert first['extra'] == 'original'
    report = json.loads(next((tmp_path / 'archive').glob('*.json')).read_text())
    assert report['rows'] == [{'sourceRow': 1, 'outcome': 'imported'}, {'sourceRow': 2, 'outcome': 'not_imported'}]
    assert not report['success']


@pytest.mark.parametrize('raw', [b'{broken', b'[{"amount":1,"amount":2}]', b'null'])
def test_unparseable_source_is_retained_without_database_writes(tmp_path, raw):
    source = tmp_path / 'history.json'
    source.write_bytes(raw)
    importer = HistoricalDealImporter('service=korenet_fabric')
    importer.upsert_treasury_transfer = MagicMock()
    assert not importer.import_from_json(str(source))
    assert next((tmp_path / '.historical-import-archive').glob('*.source')).read_bytes() == raw
    importer.upsert_treasury_transfer.assert_not_called()


def test_archive_failure_stops_before_import(tmp_path):
    source = tmp_path / 'history.json'
    source.write_text('[{}]')
    blocked = tmp_path / 'not-a-directory'
    blocked.write_text('existing')
    importer = HistoricalDealImporter('service=korenet_fabric', archive_dir=blocked)
    importer.upsert_treasury_transfer = MagicMock()
    assert not importer.import_from_json(str(source))
    importer.upsert_treasury_transfer.assert_not_called()


def test_csv_preserves_bytes_and_maps_documented_headers_without_rewriting_values(tmp_path):
    raw = b'TransferId,Amount,Status,CreatedAt,Other\r\nold,0,UNVERIFIED,2020-01-01T12:00:00+02:00,keep\r\n'
    source = tmp_path / 'history.csv'
    source.write_bytes(raw)
    importer = HistoricalDealImporter('service=korenet_fabric')
    importer.upsert_treasury_transfer = MagicMock(return_value=True)
    assert importer.import_from_csv(str(source))
    assert importer.upsert_treasury_transfer.call_args.args[0] == {
        'transfer_id': 'old', 'amount': '0', 'status': 'UNVERIFIED',
        'created_at': '2020-01-01T12:00:00+02:00', 'Other': 'keep'}
    assert next((tmp_path / '.historical-import-archive').glob('*.source')).read_bytes() == raw


def test_dry_run_never_accesses_database(tmp_path):
    source = tmp_path / 'history.json'
    source.write_text(json.dumps([dict(transfer_id='history', from_vault_id='source',
        to_recipient_code='recipient', amount=0, currency='JPY', transfer_type='legacy',
        status='UNVERIFIED', created_at='2020-01-01T00:00:00Z')]))
    importer = HistoricalDealImporter('service=korenet_fabric', dry_run=True)
    importer.connection = MagicMock()
    assert importer.import_from_json(str(source))
    importer.connection.cursor.assert_not_called()
    assert importer.stats['inserted'] == 0
    assert importer.last_import_report['rows'][0]['outcome'] == 'validated_only'


def test_existing_archive_is_verified_not_overwritten(tmp_path):
    source = tmp_path / 'history.json'
    raw = b'[{"status":"recorded"}]'
    source.write_bytes(raw)
    archive_dir = tmp_path / 'archive'
    archive_dir.mkdir()
    archived = archive_dir / (hashlib.sha256(raw).hexdigest() + '.source')
    archived.write_bytes(b'changed')
    importer = HistoricalDealImporter('service=korenet_fabric', archive_dir=archive_dir)
    importer.upsert_treasury_transfer = MagicMock(return_value=True)
    assert not importer.import_from_json(str(source))
    importer.upsert_treasury_transfer.assert_not_called()
    assert archived.read_bytes() == b'changed'
    assert source.read_bytes() == raw


def test_repeated_runs_keep_distinct_outcomes_and_one_exact_source(tmp_path):
    source = tmp_path / 'history.json'
    source.write_bytes(b'[{"status":"recorded"}]')
    importer = HistoricalDealImporter('service=korenet_fabric')
    importer.upsert_treasury_transfer = MagicMock(side_effect=[False, True])
    assert not importer.import_from_json(str(source))
    assert importer.import_from_json(str(source))
    archive_dir = tmp_path / '.historical-import-archive'
    assert len(list(archive_dir.glob('*.source'))) == 1
    reports = [json.loads(path.read_text()) for path in archive_dir.glob('*.json')]
    assert sorted(report['success'] for report in reports) == [False, True]
    assert len({report['correlationId'] for report in reports}) == 2
