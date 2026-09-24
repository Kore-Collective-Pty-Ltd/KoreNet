"""Tests for TXID-UETR Mapper"""

import re

import pytest
from txid_uetr_mapper import TXIDUETRMapper


class TestTXIDUETRMapper:
    """Test suite for TXIDUETRMapper class"""

    def test_mapper_initialization(self):
        """Test that mapper initializes correctly"""
        mapper = TXIDUETRMapper()
        assert mapper.mapping_store == {}
        assert mapper.audit_log == []

    def test_generate_uetr_format(self):
        """Test that generated UETR has correct format"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        # Check UETR format: 8-4-4-4-12 hexadecimal pattern
        uetr_pattern = r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$"
        assert re.match(
            uetr_pattern, uetr
        ), f"UETR {uetr} doesn't match expected format"

    def test_generate_uetr_creates_mapping(self):
        """Test that generating UETR creates mapping entries"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        # Check mapping store has both TXID and UETR keys
        assert test_txid in mapper.mapping_store
        assert uetr in mapper.mapping_store

        # Check mapping values
        txid_mapping = mapper.mapping_store[test_txid]
        assert txid_mapping["txid"] == test_txid
        assert txid_mapping["uetr"] == uetr
        assert txid_mapping["status"] == "mapped"
        assert "created_at" in txid_mapping

    def test_generate_uetr_creates_audit_log(self):
        """Test that generating UETR creates audit log entry"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        assert len(mapper.audit_log) == 1
        assert mapper.audit_log[0]["txid"] == test_txid
        assert mapper.audit_log[0]["uetr"] == uetr

    def test_embed_in_iso20022_structure(self):
        """Test that ISO20022 message has correct structure"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        test_uetr = "12345678-1234-1234-1234-123456789abc"

        iso_message = mapper.embed_in_iso20022(test_txid, test_uetr)

        # Check top-level structure
        assert "FIToFICstmrCdtTrf" in iso_message

        # Check GrpHdr
        grp_hdr = iso_message["FIToFICstmrCdtTrf"]["GrpHdr"]
        assert "MsgId" in grp_hdr
        assert "CreDtTm" in grp_hdr
        assert grp_hdr["NbOfTxs"] == "1"

        # Check CdtTrfTxInf
        tx_info = iso_message["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]
        assert "PmtId" in tx_info
        assert "PmtTpInf" in tx_info
        assert "Amt" in tx_info
        assert "Dbtr" in tx_info
        assert "Cdtr" in tx_info

    def test_embed_in_iso20022_txid_uetr_placement(self):
        """Test that TXID and UETR are embedded correctly"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        test_uetr = "12345678-1234-1234-1234-123456789abc"

        iso_message = mapper.embed_in_iso20022(test_txid, test_uetr)

        pmt_id = iso_message["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"]
        assert pmt_id["EndToEndId"] == f"BTX_{test_txid}"
        assert pmt_id["TxId"] == f"UETR_{test_uetr}"

    def test_validate_mapping_success(self):
        """Test successful mapping validation"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        assert mapper.validate_mapping(test_txid, uetr) is True

    def test_validate_mapping_invalid_txid(self):
        """Test validation fails with invalid TXID"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        invalid_txid = "invalid_txid"
        assert mapper.validate_mapping(invalid_txid, uetr) is False

    def test_validate_mapping_invalid_uetr(self):
        """Test validation fails with invalid UETR"""
        mapper = TXIDUETRMapper()
        test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        uetr = mapper.generate_uetr(test_txid)

        invalid_uetr = "invalid-uetr"
        assert mapper.validate_mapping(test_txid, invalid_uetr) is False

    def test_validate_mapping_mismatched_pair(self):
        """Test validation fails with mismatched TXID-UETR pair"""
        mapper = TXIDUETRMapper()
        test_txid1 = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
        test_txid2 = "b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef12345678"

        uetr1 = mapper.generate_uetr(test_txid1)
        uetr2 = mapper.generate_uetr(test_txid2)

        # Test mismatched pairs
        assert mapper.validate_mapping(test_txid1, uetr2) is False
        assert mapper.validate_mapping(test_txid2, uetr1) is False

    def test_multiple_mappings(self):
        """Test creating multiple mappings"""
        mapper = TXIDUETRMapper()

        txids = [
            "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            "b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef12345678",
            "c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456789a",
        ]

        uetrs = [mapper.generate_uetr(txid) for txid in txids]

        # Verify all mappings exist
        for i, txid in enumerate(txids):
            assert mapper.validate_mapping(txid, uetrs[i]) is True

        # Verify audit log has all entries
        assert len(mapper.audit_log) == 3
