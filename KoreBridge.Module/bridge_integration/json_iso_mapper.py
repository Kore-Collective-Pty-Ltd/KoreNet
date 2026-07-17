import json
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional


class JSONToISO20022Mapper:
    def __init__(self, mapping_file: str = "bridge_map.json"):
        with open(mapping_file, "r") as f:
            self.mapping_config = json.load(f)
        self.transformation_log = []

    def transform_json_to_iso(self, json_input: Dict) -> Dict:
        """Transform JSON input to ISO20022 format"""
        # Validate input against schema
        self._validate_input(json_input)

        # Create base ISO20022 structure
        iso_output = self._create_base_iso_structure()

        # Apply transformations
        for field, config in self.mapping_config["mapping_schema"][
            "transformations"
        ].items():
            if field in json_input:
                value = json_input[field]
                transformed_value = self._apply_transform(
                    value, config.get("transform")
                )
                self._set_nested_value(
                    iso_output, config["iso_path"], transformed_value
                )

        # Log transformation
        self._log_transformation(json_input, iso_output)

        return iso_output

    def _validate_input(self, json_input: Dict):
        """Validate JSON input against mapping rules"""
        rules = self.mapping_config["validation_rules"]

        if "txid" in json_input:
            assert re.match(
                rules["txid_format"], json_input["txid"]
            ), "Invalid TXID format"

        if "uetr" in json_input:
            assert re.match(
                rules["uetr_format"], json_input["uetr"]
            ), "Invalid UETR format"

        if "amount" in json_input and rules["amount_positive"]:
            assert float(json_input["amount"]) > 0, "Amount must be positive"

    def _apply_transform(self, value: str, transform_template: Optional[str]) -> str:
        """Apply transformation template to value"""
        if transform_template:
            return transform_template.format(value=value)
        return value

    def _set_nested_value(self, obj: Dict, path: str, value: str):
        """Set value in nested dictionary using dot notation path"""
        keys = path.split(".")
        current = obj
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value

    def _create_base_iso_structure(self) -> Dict:
        """Create base ISO20022 structure"""
        return {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": str(uuid.uuid4()),
                    "CreDtTm": datetime.now(timezone.utc).isoformat(),
                    "NbOfTxs": "1",
                },
                "CdtTrfTxInf": {
                    "PmtId": {},
                    "PmtTpInf": {},
                    "Amt": {},
                    "Dbtr": {},
                    "DbtrAcct": {},
                    "Cdtr": {},
                    "CdtrAcct": {},
                },
            }
        }

    def _log_transformation(self, input_data: Dict, output_data: Dict):
        """Log transformation for audit purposes"""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "input": input_data,
            "output": output_data,
            "mapping_version": self.mapping_config["mapping_schema"]["version"],
        }
        self.transformation_log.append(log_entry)


# Test the mapping
def test_json_iso_mapping():
    import os

    # Get the directory of the current file
    current_dir = os.path.dirname(os.path.abspath(__file__))
    mapping_file = os.path.join(current_dir, "bridge_map.json")

    mapper = JSONToISO20022Mapper(mapping_file)

    test_json = {
        "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
        "uetr": "12345678-1234-1234-1234-123456789abc",
        "sender": "Blockchain_Wallet_ABC123",
        "receiver": "SWIFT_Bank_XYZ789",
        "amount": "1.5",
        "currency": "BTC",
        "bridge_type": "CROSS_BORDER",
    }

    iso_result = mapper.transform_json_to_iso(test_json)

    print("✅ JSON → ISO20022 Mapping Test:")
    print("Input JSON:", json.dumps(test_json, indent=2))
    print("Output ISO20022:", json.dumps(iso_result, indent=2))

    # Verify specific mappings
    end_to_end_id = iso_result["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"][
        "EndToEndId"
    ]
    assert end_to_end_id == f"BTX_{test_json['txid']}", "TXID mapping failed"
    print("✅ All mappings validated successfully")


if __name__ == "__main__":
    test_json_iso_mapping()
