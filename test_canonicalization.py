#!/usr/bin/env python3
"""
Test to verify exact canonicalization behavior by creating a minimal C# program
that uses LickHmac.Canonicalize and comparing with Python's output.
"""
import json

# The exact MT199Request payload we're sending
mt199_request = {
    "MessageId": "MT199-20251124-17640086",
    "RelatedReference": "KORE-MT199-20251124182403-345DE52D",
    "Narrative": [
        "TO: INVESTEC BANK LIMITED",
        "SWIFT: IVESZAJJXXX",
    ],
    "SenderBic": "CITIUS33XXX",
    "ReceiverBic": "IVESZAJJXXX",
    "AuthorizedOfficers": {
        "BW Maiden": "Governor",
        "General Benjii": "Co-Signer",
    },
    "DigitalStamp": "",
}

# Serialize to PascalCase JSON (what we send)
original_payload = json.dumps(mt199_request, separators=(',', ':'), ensure_ascii=False)
print("=== ORIGINAL PAYLOAD (PascalCase) ===")
print(original_payload[:200])
print()

# Python's manual camelCase conversion
def pascal_to_camel(key: str) -> str:
    if not key:
        return key
    return key[0].lower() + key[1:]

def convert_keys(obj):
    if isinstance(obj, dict):
        return {pascal_to_camel(k): convert_keys(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys(item) for item in obj]
    else:
        return obj

camel_obj = convert_keys(mt199_request)
python_canonical = json.dumps(camel_obj, separators=(',', ':'), ensure_ascii=False, sort_keys=False)
print("=== PYTHON CANONICAL (camelCase) ===")
print(python_canonical[:200])
print()

# Save original payload to file for C# test
with open('mt199_test_payload.json', 'w') as f:
    f.write(original_payload)

print("Saved original payload to mt199_test_payload.json")
print("Now we need to run it through C# LickHmac.Canonicalize to see the difference")
