#!/bin/bash
<<<<<<< origin/main
=======
# RETIRED (fail-closed): ungated payment write - no runbook executor gate. Reversible retirement.
echo "RETIRED (fail-closed): ungated payment write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use." >&2
exit 13
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

apt-get update && apt-get install -y curl postgresql-client python3 python3-pip

pip3 install requests jwt psycopg2-binary

cat > /tmp/execute_transfer.py << 'PYEOF'
import requests
import json
import datetime

try:
    response = requests.post(
        "http://korenet-korenet-api/api/Transfer/fnb-from-vault",
        headers={"Content-Type": "application/json"},
        json={
            "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "accountId": "63143136273",
            "amount": 500000.00,
            "currency": "ZAR",
            "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
            "signers": ["general-benjii", "bryan-maiden"],
            "beneficiaryName": "BW MAIDEN",
            "beneficiaryBank": "FIRST NATIONAL BANK",
            "branchCode": "250655"
        },
        timeout=60
    )
    
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
    
    result = {
        "success": response.status_code in [200, 201],
        "timestamp": datetime.datetime.now().isoformat(),
        "response": response.json() if response.text else {},
        "amount": 500000.00,
        "beneficiary": "BW MAIDEN - FNB 63143136273"
    }
    
    with open('/tmp/transfer_result.json', 'w') as f:
        json.dump(result, f, indent=2)
    
    print("\nTransfer result saved to /tmp/transfer_result.json")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

PYEOF

python3 /tmp/execute_transfer.py

cat /tmp/transfer_result.json
