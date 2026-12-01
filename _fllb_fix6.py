p = r"C:\Code\KoreNetFinal\KoreNet\Scripts\force_lift_liquidity_blanket_quantum_sovereign.py"
raw = open(p, "rb").read().decode("utf-8")

old1 = (
    '# Production KoreNet API (same base used by the governed execute_* scripts).\r\n'
    'API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1").rstrip("/")\r\n'
    'PNR_PREFLIGHT_URL = os.getenv("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")\r\n'
    'TRANSFER_PATH = "/transfer/domestic-eft"\r\n'
    'LEDGER_SYNC_PATH = "/system/sync"'
)
new1 = (
    '# Production KoreNet API (same base used by the governed execute_* scripts).\r\n'
    '# KORENET_API_URL may be the bare host (https://api.korenet.cloud) —\r\n'
    '# normalize to the /api/v1 surface the controllers are mapped under.\r\n'
    'API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")\r\n'
    'if not API_BASE.endswith("/api/v1"):\r\n'
    '    API_BASE = f"{API_BASE}/api/v1"\r\n'
    'PNR_PREFLIGHT_URL = os.getenv("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")\r\n'
    'TRANSFER_PATH = "/transfer/domestic-eft"\r\n'
    '# /api/v1/ledger/sync is on the internal-treasury LICK-bypass list in\r\n'
    '# KoreNet.API Program.cs — /system/sync is not a mapped route.\r\n'
    'LEDGER_SYNC_PATH = "/ledger/sync"'
)
assert raw.count(old1) == 1, f"old1 count={raw.count(old1)}"
raw = raw.replace(old1, new1, 1)

with open(p, "wb") as fh:
    fh.write(raw.encode("utf-8"))
print("fixed")
