from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

w3 = Web3(Web3.HTTPProvider("http://localhost:18545"))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

print(f"Connected: {w3.is_connected()}")
print(f"Block: {w3.eth.block_number}")
print()

# All known addresses
addresses = {
    "Signer (PoA block sealer)": "0x64C2462272D5A7ABe445446a31b6c08e6FEEbB31",
    "Deployer (Hardhat default)": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
    "Recipient (just funded)":    "0x189E68461CDE198755291c35933A2191AC7915d0",
    # Check genesis alloc addresses from besu genesis config
}

# Also pull genesis config from pod to find all pre-funded accounts
import subprocess
result = subprocess.run(
    ["kubectl", "get", "configmap", "korechain-besu-genesis", "-n", "korenetprod",
     "-o", "jsonpath={.data.genesis\\.json}"],
    capture_output=True, text=True
)

import json
if result.returncode == 0 and result.stdout.strip():
    try:
        genesis = json.loads(result.stdout)
        alloc = genesis.get("alloc", {})
        print(f"Genesis alloc accounts: {len(alloc)}")
        for addr, data in alloc.items():
            checksum = w3.to_checksum_address("0x" + addr if not addr.startswith("0x") else addr)
            addresses[f"Genesis alloc [{checksum[:10]}...]"] = checksum
    except Exception as e:
        print(f"Genesis parse error: {e}")
else:
    print(f"Could not fetch genesis config: {result.stderr[:200]}")

print()
print(f"{'Address':<55} {'Label':<40} {'Balance (ETH)'}")
print("-" * 120)

total = 0
for label, addr in addresses.items():
    try:
        bal = w3.from_wei(w3.eth.get_balance(addr), "ether")
        if float(bal) > 0:
            print(f"{addr:<55} {label:<40} {bal}")
            total += float(bal)
    except Exception as e:
        print(f"{addr:<55} {label:<40} ERROR: {e}")

print("-" * 120)
print(f"{'TOTAL ETH LOCATED':<96} {total}")
