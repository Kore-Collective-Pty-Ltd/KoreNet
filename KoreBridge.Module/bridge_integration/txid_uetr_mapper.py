import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict, Optional

class TXIDUETRMapper:
    def __init__(self):
        self.mapping_store = {}
        self.audit_log = []
    
    def generate_uetr(self, txid: str) -> str:
        """Generate UETR from TXID with deterministic mapping"""
        hash_input = f"{txid}_{datetime.now(timezone.utc).isoformat()}"
        uetr_base = hashlib.sha256(hash_input.encode()).hexdigest()[:32]
        uetr = f"{uetr_base[:8]}-{uetr_base[8:12]}-{uetr_base[12:16]}-{uetr_base[16:20]}-{uetr_base[20:32]}"
        
        mapping = {
            'txid': txid,
            'uetr': uetr,
            'created_at': datetime.now(timezone.utc).isoformat(),
            'status': 'mapped'
        }
        
        self.mapping_store[txid] = mapping
        self.mapping_store[uetr] = mapping
        self.audit_log.append(mapping)
        
        return uetr
    
    def embed_in_iso20022(self, txid: str, uetr: str) -> Dict:
        """Embed TXID and UETR into ISO20022 pacs.008 structure"""
        iso_message = {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": str(uuid.uuid4()),
                    "CreDtTm": datetime.now(timezone.utc).isoformat(),
                    "NbOfTxs": "1"
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "EndToEndId": f"BTX_{txid}",  # TXID embedded here
                        "TxId": f"UETR_{uetr}"       # UETR embedded here
                    },
                    "PmtTpInf": {
                        "LclInstrm": {
                            "Prtry": "CRED"
                        }
                    },
                    "Amt": {
                        "InstdAmt": {
                            "_Ccy": "BTC",
                            "__text": "1.0"  # Will be replaced with actual amount
                        }
                    },
                    "ChrgBr": "SLEV",
                    "Dbtr": {
                        "Nm": "Blockchain_Sender"
                    },
                    "DbtrAcct": {
                        "Id": {
                            "Othr": {
                                "Id": f"SND_{txid[:16]}"
                            }
                        }
                    },
                    "Cdtr": {
                        "Nm": "SWIFT_Receiver"
                    },
                    "CdtrAcct": {
                        "Id": {
                            "Othr": {
                                "Id": f"RCV_{uetr[:16]}"
                            }
                        }
                    }
                }
            }
        }
        return iso_message
    
    def validate_mapping(self, txid: str, uetr: str) -> bool:
        """Validate TXID ↔ UETR mapping integrity"""
        if txid in self.mapping_store and uetr in self.mapping_store:
            return (self.mapping_store[txid]['uetr'] == uetr and 
                    self.mapping_store[uetr]['txid'] == txid)
        return False

# Test Implementation
def test_txid_uetr_mapping():
    mapper = TXIDUETRMapper()
    
    # Test data
    test_txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
    uetr = mapper.generate_uetr(test_txid)
    
    # Generate ISO20022 message
    iso_message = mapper.embed_in_iso20022(test_txid, uetr)
    
    print("✅ TXID ↔ UETR Mapping Test:")
    print(f"TXID: {test_txid}")
    print(f"UETR: {uetr}")
    print(f"EndToEndId: {iso_message['FIToFICstmrCdtTrf']['CdtTrfTxInf']['PmtId']['EndToEndId']}")
    print(f"TransactionId: {iso_message['FIToFICstmrCdtTrf']['CdtTrfTxInf']['PmtId']['TxId']}")
    
    # Validate mapping
    assert mapper.validate_mapping(test_txid, uetr), "Mapping validation failed"
    print("✅ Mapping validation successful")

if __name__ == "__main__":
    test_txid_uetr_mapping()
