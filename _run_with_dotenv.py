import os, sys, subprocess
from pathlib import Path
sys.path.insert(0, "Scripts")
from korenet_lick_client import load_dotenv
load_dotenv(Path("."))
# force .env values for payroll keys (override stale shell env)
env_path = Path(".env")
if env_path.is_file():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k in (
            "PAYROLL_CORRIDOR_BANK_ACK",
            "PAYROLL_CORRIDOR_BANK_ACK_BY",
            "PAYROLL_CORRIDOR_BANK_ACK_CHANNEL",
            "SENTINEL_BEARER",
            "KIP_SKIP_LIVE_HANDSHAKE",
        ):
            os.environ[k] = v
args = sys.argv[1:]
r = subprocess.run([sys.executable] + args, env=os.environ)
sys.exit(r.returncode)
