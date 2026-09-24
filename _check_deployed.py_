"""Check which contracts are actually deployed (have bytecode) on KoreChain."""
import subprocess, json

RPC = "http://localhost:18545"

# Collect all known addresses from deployment files
addrs = {}

# Check the timestamped deployment files
import glob, os
files = glob.glob(r"C:\Code\KoreNet\KoreNet\KoreNet.Blockchain\deployments\korechain_*.json")
for f in files:
    with open(f) as fh:
        try:
            d = json.load(fh)
        except:
            continue
    fname = os.path.basename(f)
    for name, info in d.items():
        if isinstance(info, dict) and "address" in info:
            addrs[name] = info["address"]
        elif isinstance(info, str) and info.startswith("0x"):
            addrs[name] = info

print(f"Found {len(addrs)} contract addresses across deployment files\n")

def get_code(addr):
    body = json.dumps({"jsonrpc":"2.0","method":"eth_getCode","params":[addr,"latest"],"id":1})
    r = subprocess.run(
        ["powershell", "-Command",
         f'Invoke-RestMethod -Uri "{RPC}" -Method POST -ContentType "application/json" -Body \'{body}\''],
        capture_output=True, text=True, timeout=10
    )
    # parse
    try:
        out = r.stdout.strip()
        # powershell outputs "result : 0x..."
        for line in out.splitlines():
            if "result" in line.lower():
                val = line.split(":")[-1].strip()
                return val
    except:
        pass
    return "?"

print(f"{'Contract':<40} {'Address':<45} {'Has Code'}")
print("-" * 100)
for name, addr in sorted(addrs.items()):
    code = get_code(addr)
    has_code = "YES" if code and code not in ("0x", "?", "") else "NO"
    print(f"{name:<40} {addr:<45} {has_code}")
