#!/usr/bin/env python3
"""
Unit tests for retro-ops-runall command.

Tests cover:
- Selector logic (transaction filtering)
- Idempotency behavior
- Hash determinism
- Configuration parsing
- Receipt writing
- Integration test stubs with mocked connectors

Version: 7.7.7
"""

# Standard library imports first
import os
import sys
import json
import tempfile
import unittest
import importlib.util
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

# Path setup - add repo root to path for ops_commands import
_repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

# Dynamic import using importlib to ensure path is set up first
_module_path = os.path.join(_repo_root, "ops_commands", "retro_ops_runall.py")
_spec = importlib.util.spec_from_file_location("ops_commands.retro_ops_runall", _module_path)
_retro_ops_module = importlib.util.module_from_spec(_spec)
sys.modules["ops_commands.retro_ops_runall"] = _retro_ops_module
_spec.loader.exec_module(_retro_ops_module)

# Import from the dynamically loaded module
RetroOpsConfig = _retro_ops_module.RetroOpsConfig
TransactionRecord = _retro_ops_module.TransactionRecord
ReconciliationResult = _retro_ops_module.ReconciliationResult
RunSummary = _retro_ops_module.RunSummary
IdempotencyManager = _retro_ops_module.IdempotencyManager
LICKAuthenticator = _retro_ops_module.LICKAuthenticator
TransactionScanner = _retro_ops_module.TransactionScanner
ReconciliationEngine = _retro_ops_module.ReconciliationEngine
ReceiptWriter = _retro_ops_module.ReceiptWriter
PDFRenderer = _retro_ops_module.PDFRenderer
EmailBuilder = _retro_ops_module.EmailBuilder
ZIPBundler = _retro_ops_module.ZIPBundler
RetroOpsOrchestrator = _retro_ops_module.RetroOpsOrchestrator
run_all_retro_ops = _retro_ops_module.run_all_retro_ops
parse_args = _retro_ops_module.parse_args
TransactionStatus = _retro_ops_module.TransactionStatus
VisibilityStatus = _retro_ops_module.VisibilityStatus
SettlementStatus = _retro_ops_module.SettlementStatus
PASARailValidator = _retro_ops_module.PASARailValidator
PostTransferCompletionEngine = _retro_ops_module.PostTransferCompletionEngine
VaultOperationsEngine = _retro_ops_module.VaultOperationsEngine


class TestRetroOpsConfig(unittest.TestCase):
    """Tests for RetroOpsConfig dataclass."""

    def test_default_config(self):
        """Test default configuration values."""
        config = RetroOpsConfig()

        self.assertEqual(config.tenant, "korenet")
        self.assertEqual(config.environment, "prod")
        self.assertEqual(config.scope_start, "GENESIS")
        self.assertEqual(config.scope_end, "NOW")
        self.assertEqual(config.statuses_in_scope, ["RELEASED", "POSTED", "CREDIT_CONFIRMED"])
        self.assertFalse(config.only_not_visible)
        self.assertFalse(config.only_not_settled)
        self.assertEqual(config.channels_to_rebroadcast, ["core_ledger", "treasury_mirror", "bank_facing_index"])
        self.assertEqual(config.concurrency, 8)
        self.assertFalse(config.fail_fast)
        self.assertFalse(config.dry_run)
        self.assertFalse(config.send_email)
        self.assertEqual(config.email_recipients, [])
        self.assertEqual(config.pdf_branding, "kore")
        self.assertEqual(config.signatory_name, "Bryan Wayne Maiden")
        self.assertEqual(config.signatory_title, "Authorized Ops Controller")

    def test_custom_config(self):
        """Test custom configuration values."""
        config = RetroOpsConfig(
            tenant="custom_tenant",
            environment="staging",
            scope_start="2024-01-01",
            scope_end="2024-12-31",
            statuses_in_scope=["RELEASED"],
            only_not_visible=True,
            dry_run=True,
            max_items=100,
            concurrency=4,
        )

        self.assertEqual(config.tenant, "custom_tenant")
        self.assertEqual(config.environment, "staging")
        self.assertEqual(config.scope_start, "2024-01-01")
        self.assertEqual(config.scope_end, "2024-12-31")
        self.assertEqual(config.statuses_in_scope, ["RELEASED"])
        self.assertTrue(config.only_not_visible)
        self.assertTrue(config.dry_run)
        self.assertEqual(config.max_items, 100)
        self.assertEqual(config.concurrency, 4)


class TestIdempotencyManager(unittest.TestCase):
    """Tests for IdempotencyManager."""

    def setUp(self):
        self.manager = IdempotencyManager()
        self.sample_tx = TransactionRecord(
            tx_id="TX-001",
            uetr="UETR-12345678",
            trn="TRN20241221120000",
            amount=10000.00,
            currency="USD",
            status="RELEASED",
            visibility_status="PENDING",
            settlement_status="PENDING",
            original_release_ts="2024-12-21T12:00:00Z",
            sender_bic="INVEZAJJ",
            receiver_bic="KORENETVXXX",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="1234567890",
            kore_id="KORE-TEST-001",
        )

    def test_generate_key_deterministic(self):
        """Test that idempotency key generation is deterministic."""
        key1 = self.manager.generate_key(self.sample_tx)
        key2 = self.manager.generate_key(self.sample_tx)

        self.assertEqual(key1, key2)
        self.assertEqual(len(key1), 32)

    def test_generate_key_different_for_different_tx(self):
        """Test that different transactions produce different keys."""
        tx2 = TransactionRecord(
            tx_id="TX-002",
            uetr="UETR-87654321",
            trn="TRN20241221120001",
            amount=20000.00,
            currency="EUR",
            status="RELEASED",
            visibility_status="PENDING",
            settlement_status="PENDING",
            original_release_ts="2024-12-21T12:01:00Z",
            sender_bic="INVEZAJJ",
            receiver_bic="KORENETVXXX",
            beneficiary_name="Another Beneficiary",
            beneficiary_account="0987654321",
            kore_id="KORE-TEST-002",
        )

        key1 = self.manager.generate_key(self.sample_tx)
        key2 = self.manager.generate_key(tx2)

        self.assertNotEqual(key1, key2)

    def test_acquire_and_release_lock(self):
        """Test lock acquisition and release."""
        key = self.manager.generate_key(self.sample_tx)

        acquired = self.manager.acquire_lock(key)
        self.assertTrue(acquired)

        acquired_again = self.manager.acquire_lock(key)
        self.assertFalse(acquired_again)

        self.manager.release_lock(key, mark_processed=True)

        self.assertTrue(self.manager.is_processed(key))

    def test_is_processed(self):
        """Test processed status tracking."""
        key = self.manager.generate_key(self.sample_tx)

        self.assertFalse(self.manager.is_processed(key))

        self.manager.acquire_lock(key)
        self.manager.release_lock(key, mark_processed=True)

        self.assertTrue(self.manager.is_processed(key))

    def test_idempotent_skip_on_reprocess(self):
        """Test that reprocessing same transaction is skipped."""
        key = self.manager.generate_key(self.sample_tx)

        self.manager.acquire_lock(key)
        self.manager.release_lock(key, mark_processed=True)

        acquired = self.manager.acquire_lock(key)
        self.assertIsNone(acquired)


class TestTransactionScanner(unittest.TestCase):
    """Tests for TransactionScanner."""

    def setUp(self):
        self.config = RetroOpsConfig(dry_run=True)
        self.auth = LICKAuthenticator()
        self.scanner = TransactionScanner(self.config, self.auth)

    def test_scan_transactions_dry_run(self):
        """Test transaction scanning in dry-run mode."""
        transactions = self.scanner.scan_transactions()

        self.assertIsInstance(transactions, list)
        self.assertGreater(len(transactions), 0)

        for tx in transactions:
            self.assertIsInstance(tx, TransactionRecord)
            self.assertTrue(tx.tx_id.startswith("TX-DRY-"))

    def test_apply_filters_only_not_visible(self):
        """Test filtering for only-not-visible transactions."""
        self.config.only_not_visible = True

        transactions = [
            TransactionRecord(
                tx_id="TX-001", uetr="U1", trn="T1", amount=100, currency="USD",
                status="RELEASED", visibility_status="CONFIRMED", settlement_status="PENDING",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K1"
            ),
            TransactionRecord(
                tx_id="TX-002", uetr="U2", trn="T2", amount=200, currency="USD",
                status="RELEASED", visibility_status="PENDING", settlement_status="PENDING",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K2"
            ),
        ]

        filtered = self.scanner._apply_filters(transactions)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].tx_id, "TX-002")

    def test_apply_filters_only_not_settled(self):
        """Test filtering for only-not-settled transactions."""
        self.config.only_not_settled = True
        self.config.only_not_visible = False

        transactions = [
            TransactionRecord(
                tx_id="TX-001", uetr="U1", trn="T1", amount=100, currency="USD",
                status="RELEASED", visibility_status="CONFIRMED", settlement_status="COMPLETE",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K1"
            ),
            TransactionRecord(
                tx_id="TX-002", uetr="U2", trn="T2", amount=200, currency="USD",
                status="RELEASED", visibility_status="CONFIRMED", settlement_status="PENDING",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K2"
            ),
        ]

        filtered = self.scanner._apply_filters(transactions)

        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].tx_id, "TX-002")

    def test_apply_filters_default_qualifying_condition(self):
        """Test default qualifying condition (not visible OR not settled)."""
        self.config.only_not_visible = False
        self.config.only_not_settled = False

        transactions = [
            TransactionRecord(
                tx_id="TX-001", uetr="U1", trn="T1", amount=100, currency="USD",
                status="RELEASED", visibility_status="CONFIRMED", settlement_status="COMPLETE",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K1"
            ),
            TransactionRecord(
                tx_id="TX-002", uetr="U2", trn="T2", amount=200, currency="USD",
                status="RELEASED", visibility_status="PENDING", settlement_status="COMPLETE",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K2"
            ),
            TransactionRecord(
                tx_id="TX-003", uetr="U3", trn="T3", amount=300, currency="USD",
                status="RELEASED", visibility_status="CONFIRMED", settlement_status="PENDING",
                original_release_ts="2024-01-01", sender_bic="A", receiver_bic="B",
                beneficiary_name="N", beneficiary_account="123", kore_id="K3"
            ),
        ]

        filtered = self.scanner._apply_filters(transactions)

        self.assertEqual(len(filtered), 2)
        tx_ids = [tx.tx_id for tx in filtered]
        self.assertIn("TX-002", tx_ids)
        self.assertIn("TX-003", tx_ids)
        self.assertNotIn("TX-001", tx_ids)

    def test_parse_transaction(self):
        """Test transaction parsing from API response."""
        api_response = {
            "id": "TX-123",
            "uetr": "UETR-ABC",
            "trn": "TRN123",
            "amount": 5000.50,
            "currency": "EUR",
            "status": "POSTED",
            "visibility_status": "PENDING",
            "settlement_status": "PENDING",
            "releaseTimestamp": "2024-12-21T10:00:00Z",
            "senderBic": "SENDER",
            "receiverBic": "RECEIVER",
            "beneficiaryName": "John Doe",
            "beneficiaryAccount": "9876543210",
            "koreId": "KORE-XYZ",
        }

        tx = self.scanner._parse_transaction(api_response)

        self.assertEqual(tx.tx_id, "TX-123")
        self.assertEqual(tx.uetr, "UETR-ABC")
        self.assertEqual(tx.amount, 5000.50)
        self.assertEqual(tx.currency, "EUR")
        self.assertEqual(tx.beneficiary_name, "John Doe")


class TestReconciliationEngine(unittest.TestCase):
    """Tests for ReconciliationEngine."""

    def setUp(self):
        self.config = RetroOpsConfig(dry_run=True)
        self.auth = LICKAuthenticator()
        self.idempotency = IdempotencyManager()
        self.pasa = PASARailValidator(self.auth)
        self.post_transfer = PostTransferCompletionEngine(self.auth, self.pasa)
        self.vault_ops = VaultOperationsEngine(self.auth, self.config.concurrency)
        self.engine = ReconciliationEngine(
            self.config, self.auth, self.idempotency,
            self.post_transfer, self.vault_ops, self.pasa,
        )
        self.sample_tx = TransactionRecord(
            tx_id="TX-001",
            uetr="UETR-12345678",
            trn="TRN20241221120000",
            amount=10000.00,
            currency="USD",
            status="RELEASED",
            visibility_status="PENDING",
            settlement_status="PENDING",
            original_release_ts="2024-12-21T12:00:00Z",
            sender_bic="INVEZAJJ",
            receiver_bic="KORENETVXXX",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="1234567890",
            kore_id="KORE-TEST-001",
        )

    def test_reconcile_transaction_dry_run(self):
        """Test transaction reconciliation in dry-run mode."""
        result = self.engine.reconcile_transaction(self.sample_tx)

        self.assertIsInstance(result, ReconciliationResult)
        self.assertEqual(result.tx_id, "TX-001")
        self.assertEqual(result.uetr, "UETR-12345678")
        self.assertTrue(result.success)
        self.assertIn("DRY_RUN", result.ops_instruction)

    def test_execution_hash_determinism(self):
        """Test that execution hash is deterministic for same inputs."""
        ledger_hash = "abc123"
        vis = {"core_ledger": True}

        hash1 = self.engine._compute_execution_hash(self.sample_tx, ledger_hash, vis)
        hash2 = self.engine._compute_execution_hash(self.sample_tx, ledger_hash, vis)

        self.assertEqual(hash1, hash2)
        self.assertEqual(len(hash1), 32)

    def test_execution_hash_different_for_different_ts(self):
        """Test that execution hash differs for different inputs."""
        vis = {"core_ledger": True}
        hash1 = self.engine._compute_execution_hash(self.sample_tx, "hash_a", vis)
        hash2 = self.engine._compute_execution_hash(self.sample_tx, "hash_b", vis)

        self.assertNotEqual(hash1, hash2)

    def test_idempotent_skip(self):
        """Test that already-processed transactions are skipped."""
        result1 = self.engine.reconcile_transaction(self.sample_tx)
        self.assertTrue(result1.success)

        result2 = self.engine.reconcile_transaction(self.sample_tx)
        self.assertTrue(result2.success)
        self.assertEqual(result2.ops_instruction, "SKIP_ALREADY_PROCESSED")


class TestReceiptWriter(unittest.TestCase):
    """Tests for ReceiptWriter."""

    def test_write_receipts(self):
        """Test writing receipts to JSONL and CSV."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with ReceiptWriter(tmpdir, ["jsonl", "csv"]) as writer:
                result = ReconciliationResult(
                    tx_id="TX-001",
                    uetr="UETR-123",
                    success=True,
                    ops_instruction="OPS_RECONCILE",
                    ledger_reconciliation_hash="abc123",
                    visibility_confirmations={"core_ledger": True},
                    retro_ops_execution_hash="def456",
                    retro_ops_execution_timestamp="2024-12-21T12:00:00Z",
                )
                writer.write_receipt(result)

            paths = writer.get_paths()

            self.assertTrue(os.path.exists(paths["receipts_jsonl"]))
            self.assertTrue(os.path.exists(paths["receipts_csv"]))

            with open(paths["receipts_jsonl"], "r") as f:
                line = f.readline()
                data = json.loads(line)
                self.assertEqual(data["tx_id"], "TX-001")

            with open(paths["receipts_csv"], "r") as f:
                lines = f.readlines()
                self.assertEqual(len(lines), 2)
                self.assertIn("TX-001", lines[1])


class TestPDFRenderer(unittest.TestCase):
    """Tests for PDFRenderer."""

    def test_render_creates_pdf(self):
        """Test PDF rendering constructs correctly and renders if ReportLab is available."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = RetroOpsConfig(dry_run=True)
            renderer = PDFRenderer(config, tmpdir)

            self.assertTrue(os.path.isdir(renderer.pdf_dir))
            self.assertEqual(renderer.config.pdf_branding, "kore")

            # If ReportLab is available, test actual rendering
            try:
                from reportlab.lib.pagesizes import A4  # noqa: F401
                reportlab_available = True
            except ImportError:
                reportlab_available = False

            if reportlab_available:
                summary = {
                    "run_id": "TEST-RUN-001",
                    "total_transactions": 2,
                    "successful": 2,
                    "failed": 0,
                    "exceptions": 0,
                    "master_execution_hash": "abc123def456",
                    "start_time": "2024-12-21T12:00:00Z",
                    "end_time": "2024-12-21T12:05:00Z",
                }
                results = [
                    ReconciliationResult(
                        tx_id=f"TX-{i:03d}",
                        uetr=f"UETR-{i:03d}",
                        success=True,
                        ops_instruction="DRY_RUN_RECONCILE",
                        ledger_reconciliation_hash=f"hash{i}",
                        visibility_confirmations={"core_ledger": True},
                        retro_ops_execution_hash=f"exec{i}",
                        retro_ops_execution_timestamp="2024-12-21T12:00:00Z",
                    )
                    for i in range(2)
                ]
                transactions = [
                    TransactionRecord(
                        tx_id=f"TX-{i:03d}", uetr=f"UETR-{i:03d}", trn=f"TRN{i:03d}",
                        amount=10000.0, currency="USD", status="RELEASED",
                        visibility_status="PENDING", settlement_status="PENDING",
                        original_release_ts="2024-12-21T12:00:00Z",
                        sender_bic="INVEZAJJ", receiver_bic="KORENETVXXX",
                        beneficiary_name=f"Beneficiary {i}", beneficiary_account=f"123456{i}",
                        kore_id=f"KORE-{i:03d}",
                    )
                    for i in range(2)
                ]
                pdf_path = renderer.render(results, transactions, summary)
                self.assertTrue(os.path.exists(pdf_path))
                self.assertTrue(pdf_path.endswith(".pdf"))


class TestEmailBuilder(unittest.TestCase):
    """Tests for EmailBuilder."""

    def test_build_draft(self):
        """Test email draft building."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = RetroOpsConfig(
                signatory_name="Test Signatory",
                signatory_title="Test Title",
            )
            builder = EmailBuilder(config, tmpdir)

            summary_dict = {
                "run_id": "TEST-RUN-001",
                "total_transactions": 5,
                "successful": 4,
                "failed": 1,
                "master_execution_hash": "abc123def456",
            }

            result = builder.build_draft(summary_dict)

            self.assertIsInstance(result, dict)
            self.assertIn("subject", result)
            self.assertIn("body", result)
            self.assertIn("Treasury Ops Reconciliation Completed", result["subject"])
            self.assertIn("Test Signatory", result["body"])
            self.assertIn("TEST-RUN-001", result["body"])


class TestZIPBundler(unittest.TestCase):
    """Tests for ZIPBundler."""

    def test_bundle_artifacts(self):
        """Test ZIP bundling."""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "test.txt")
            with open(test_file, "w") as f:
                f.write("test content")

            bundler = ZIPBundler(tmpdir)
            zip_path = bundler.bundle()

            self.assertTrue(os.path.exists(zip_path))
            self.assertTrue(zip_path.endswith(".zip"))

            import zipfile
            with zipfile.ZipFile(zip_path, "r") as zf:
                names = zf.namelist()
                self.assertGreater(len(names), 0)


class TestRetroOpsOrchestrator(unittest.TestCase):
    """Integration tests for RetroOpsOrchestrator."""

    def test_execute_dry_run(self):
        """Test full orchestration in dry-run mode."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = RetroOpsConfig(
                dry_run=True,
                output_dir=tmpdir,
                max_items=3,
                concurrency=1,
            )

            orchestrator = RetroOpsOrchestrator(config)
            summary = orchestrator.execute()

            self.assertIsInstance(summary, RunSummary)
            self.assertGreater(summary.total_transactions, 0)
            self.assertEqual(summary.successful, summary.total_transactions)
            self.assertEqual(summary.failed, 0)
            self.assertEqual(summary.exceptions, 0)
            self.assertTrue(summary.master_execution_hash)
            self.assertIn("zip", summary.artifact_paths)


class TestHashDeterminism(unittest.TestCase):
    """Tests for hash determinism across the system."""

    def test_master_hash_determinism(self):
        """Test that master hash produced by the orchestrator is deterministic."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = RetroOpsConfig(
                dry_run=True,
                output_dir=tmpdir,
                max_items=2,
                concurrency=1,
                tag="hash_test",
            )

            summary1 = RetroOpsOrchestrator(config).execute()
            summary2 = RetroOpsOrchestrator(config).execute()

            # Both runs process the same dry-run transactions, so their
            # master execution hashes must be identical and non-empty.
            self.assertTrue(summary1.master_execution_hash)
            self.assertTrue(summary2.master_execution_hash)
            self.assertEqual(summary1.master_execution_hash, summary2.master_execution_hash)
            self.assertEqual(len(summary1.master_execution_hash), 64)


class TestLICKAuthenticator(unittest.TestCase):
    """Tests for LICKAuthenticator."""

    def test_get_headers_without_secret(self):
        """Test header generation without LICK secret."""
        auth = LICKAuthenticator()
        headers = auth.get_headers()

        self.assertIn("Content-Type", headers)
        self.assertIn("X-Sentinel-Trace", headers)
        self.assertIn("X-Module-Version", headers)

    @patch.dict(os.environ, {"LICK_SECRET": "dGVzdHNlY3JldA=="})
    def test_get_headers_with_secret(self):
        """Test header generation with LICK secret."""
        auth = LICKAuthenticator()
        auth.secret = b"testsecret"
        headers = auth.get_headers("test body")

        self.assertIn("x-lick-ts", headers)
        self.assertIn("x-lick-sig", headers)


if __name__ == "__main__":
    unittest.main()
