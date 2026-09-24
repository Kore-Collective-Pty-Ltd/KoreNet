"""Tests for JSON to ISO20022 Mapper"""

import json
import os

import pytest
from json_iso_mapper import JSONToISO20022Mapper


class TestJSONToISO20022Mapper:
    """Test suite for JSONToISO20022Mapper class"""

    @pytest.fixture
    def mapper(self):
        """Create mapper instance for tests"""
        current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        mapping_file = os.path.join(current_dir, "bridge_map.json")
        return JSONToISO20022Mapper(mapping_file)

    @pytest.fixture
    def valid_input(self):
        """Valid test input data"""
        return {
            "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            "uetr": "12345678-1234-1234-1234-123456789abc",
            "sender": "Blockchain_Wallet_ABC123",
            "receiver": "SWIFT_Bank_XYZ789",
            "amount": "1.5",
            "currency": "BTC",
            "bridge_type": "CROSS_BORDER",
        }

    def test_mapper_initialization(self, mapper):
        """Test that mapper initializes correctly"""
        assert mapper.mapping_config is not None
        assert "mapping_schema" in mapper.mapping_config
        assert "validation_rules" in mapper.mapping_config
        assert mapper.transformation_log == []

    def test_transform_json_to_iso_success(self, mapper, valid_input):
        """Test successful transformation from JSON to ISO20022"""
        result = mapper.transform_json_to_iso(valid_input)

        assert "FIToFICstmrCdtTrf" in result
        assert len(mapper.transformation_log) == 1

    def test_transform_applies_txid_mapping(self, mapper, valid_input):
        """Test that TXID is correctly mapped"""
        result = mapper.transform_json_to_iso(valid_input)

        end_to_end_id = result["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"][
            "EndToEndId"
        ]
        assert end_to_end_id == f"BTX_{valid_input['txid']}"

    def test_transform_applies_uetr_mapping(self, mapper, valid_input):
        """Test that UETR is correctly mapped"""
        result = mapper.transform_json_to_iso(valid_input)

        tx_id = result["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"]["TxId"]
        assert tx_id == f"UETR_{valid_input['uetr']}"

    def test_transform_applies_bridge_type_transform(self, mapper, valid_input):
        """Test that bridge_type transformation is applied"""
        result = mapper.transform_json_to_iso(valid_input)

        prtry = result["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtTpInf"]["LclInstrm"][
            "Prtry"
        ]
        assert prtry == f"BLOCKCHAIN_BRIDGE_{valid_input['bridge_type']}"

    def test_transform_applies_simple_mappings(self, mapper, valid_input):
        """Test that simple (non-transformed) fields are mapped correctly"""
        result = mapper.transform_json_to_iso(valid_input)

        tx_info = result["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]
        assert tx_info["Dbtr"]["Nm"] == valid_input["sender"]
        assert tx_info["Cdtr"]["Nm"] == valid_input["receiver"]
        assert tx_info["Amt"]["InstdAmt"]["__text"] == valid_input["amount"]
        assert tx_info["Amt"]["InstdAmt"]["_Ccy"] == valid_input["currency"]

    def test_validate_invalid_txid_format(self, mapper):
        """Test validation fails with invalid TXID format"""
        invalid_input = {
            "txid": "invalid_txid",  # Not 64 hex chars
            "uetr": "12345678-1234-1234-1234-123456789abc",
            "amount": "1.5",
        }

        with pytest.raises(AssertionError, match="Invalid TXID format"):
            mapper.transform_json_to_iso(invalid_input)

    def test_validate_invalid_uetr_format(self, mapper):
        """Test validation fails with invalid UETR format"""
        invalid_input = {
            "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            "uetr": "invalid-uetr",  # Not valid UETR format
            "amount": "1.5",
        }

        with pytest.raises(AssertionError, match="Invalid UETR format"):
            mapper.transform_json_to_iso(invalid_input)

    def test_validate_negative_amount(self, mapper):
        """Test validation fails with negative amount"""
        invalid_input = {
            "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            "uetr": "12345678-1234-1234-1234-123456789abc",
            "amount": "-1.5",  # Negative amount
        }

        with pytest.raises(AssertionError, match="Amount must be positive"):
            mapper.transform_json_to_iso(invalid_input)

    def test_validate_zero_amount(self, mapper):
        """Test validation fails with zero amount"""
        invalid_input = {
            "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            "uetr": "12345678-1234-1234-1234-123456789abc",
            "amount": "0",  # Zero amount
        }

        with pytest.raises(AssertionError, match="Amount must be positive"):
            mapper.transform_json_to_iso(invalid_input)

    def test_create_base_iso_structure(self, mapper):
        """Test that base ISO structure is created correctly"""
        base = mapper._create_base_iso_structure()

        assert "FIToFICstmrCdtTrf" in base

        grp_hdr = base["FIToFICstmrCdtTrf"]["GrpHdr"]
        assert "MsgId" in grp_hdr
        assert "CreDtTm" in grp_hdr
        assert grp_hdr["NbOfTxs"] == "1"

        tx_info = base["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]
        assert "PmtId" in tx_info
        assert "PmtTpInf" in tx_info
        assert "Amt" in tx_info

    def test_apply_transform_with_template(self, mapper):
        """Test applying transformation template"""
        result = mapper._apply_transform("TEST_VALUE", "PREFIX_{value}_SUFFIX")
        assert result == "PREFIX_TEST_VALUE_SUFFIX"

    def test_apply_transform_without_template(self, mapper):
        """Test applying transformation without template"""
        result = mapper._apply_transform("TEST_VALUE", None)
        assert result == "TEST_VALUE"

    def test_set_nested_value_simple(self, mapper):
        """Test setting nested value with simple path"""
        obj = {}
        mapper._set_nested_value(obj, "field1.field2.field3", "test_value")

        assert obj["field1"]["field2"]["field3"] == "test_value"

    def test_set_nested_value_existing_path(self, mapper):
        """Test setting nested value in existing path"""
        obj = {"field1": {"field2": {}}}
        mapper._set_nested_value(obj, "field1.field2.field3", "test_value")

        assert obj["field1"]["field2"]["field3"] == "test_value"

    def test_transformation_logging(self, mapper, valid_input):
        """Test that transformations are logged"""
        result = mapper.transform_json_to_iso(valid_input)

        assert len(mapper.transformation_log) == 1
        log_entry = mapper.transformation_log[0]

        assert "timestamp" in log_entry
        assert "input" in log_entry
        assert "output" in log_entry
        assert "mapping_version" in log_entry
        assert log_entry["input"] == valid_input
        assert log_entry["output"] == result

    def test_multiple_transformations_logging(self, mapper, valid_input):
        """Test that multiple transformations are logged separately"""
        result1 = mapper.transform_json_to_iso(valid_input)

        # Create second input
        input2 = valid_input.copy()
        input2["txid"] = (
            "b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef12345678"
        )
        result2 = mapper.transform_json_to_iso(input2)

        assert len(mapper.transformation_log) == 2
        assert mapper.transformation_log[0]["input"] == valid_input
        assert mapper.transformation_log[1]["input"] == input2
