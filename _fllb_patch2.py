import io, sys

P = r"C:\Code\KoreNetFinal\KoreNet\Scripts\force_lift_liquidity_blanket_quantum_sovereign.py"
raw = open(P, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
def norm(s):
    return s.replace("\n", "\r\n") if crlf else s

edits = []

# 1. Real corridor vault ids from config/accounts/_bank_accounts_{absa,fnb}.yaml
edits.append((
    '"vault_id": "VAULT-ABSA-TREASURY-ZAR-01"',
    '"vault_id": "ABSAZAJJ_CORRIDOR"',
))
edits.append((
    '"vault_id": "VAULT-FNB-TREASURY-ZAR-01"',
    '"vault_id": "FIRNZAJJ_CORRIDOR"',
))

# 2. API_ORIGIN for non-/api/v1 routes (TransferController is api/[controller])
edits.append((
    '''if not API_BASE.endswith("/api/v1"):
    API_BASE = f"{API_BASE}/api/v1"
''',
    '''if not API_BASE.endswith("/api/v1"):
    API_BASE = f"{API_BASE}/api/v1"
API_ORIGIN = (
    API_BASE[: -len("/api/v1")] if API_BASE.endswith("/api/v1") else API_BASE
)
''',
))

# 3. Bank-routed dispatch selection
edits.append((
    '''        payment_id = f"fllb-blanket-{blanket['blanket_id']}"
        instruction = self._release_instruction(blanket)
        payload = self._build_release_payload(blanket)
''',
    '''        payment_id = f"fllb-blanket-{blanket['blanket_id']}"
        instruction = self._release_instruction(blanket)
        dispatch_url, payload = self._build_bank_dispatch(blanket)
''',
))
edits.append((
    '''            resp = payment_post(
                f"{API_BASE}{TRANSFER_PATH}",
''',
    '''            resp = payment_post(
                dispatch_url,
''',
))

# 4. New builder method before _release_instruction
method = '''    def _build_bank_dispatch(
        self, blanket: Dict[str, Any]
    ) -> "tuple[str, Dict[str, Any]]":
        """Route each blanket to the real bank rail endpoint.

        FNB -> /api/v1/fnb/eft/payments (FNB payment rail; Program.cs grants a
        Bearer-only LICK bypass for /api/v1/fnb/*). ABSA ->
        /api/Transfer/absa-settlement (vault-to-bank settlement trigger; the
        /api/transfer prefix is on the internal-treasury LICK early-bypass
        list, which requires lick-ts/sick headers present — _auth_headers
        supplies them). Both legs still carry JWT + LICK headers.
        """
        bank = blanket["bank"]
        source = BLANKET_SOURCE_ACCOUNTS[bank]
        if bank == "FNB":
            return (
                f"{API_BASE}/fnb/eft/payments",
                {
                    "instructionId": f"fllb-blanket-{blanket['blanket_id']}",
                    "senderAccount": source["account_number"],
                    "beneficiaryAccount": blanket["beneficiary_account"],
                    "beneficiaryName": blanket["beneficiary"],
                    "amount": blanket["amount"],
                    "currency": blanket["currency"],
                    "reference": (
                        f"BLANKET-RELEASE {blanket['blanket_id']} "
                        f"{blanket['uetr']}"
                    ),
                    "uetr": blanket["uetr"],
                    "koreId": blanket["kore_id"],
                    "correlationId": self.session_id,
                },
            )
        return (
            f"{API_ORIGIN}/api/Transfer/absa-settlement",
            {
                "vaultId": source["vault_id"],
                "amount": blanket["amount"],
                "currency": blanket["currency"],
                "settlementType": (
                    f"LIQUIDITY_BLANKET_RELEASE {blanket['blanket_id']}"
                ),
                "authorizedSigners": [
                    s["name"] for s in AUTHORIZED_SIGNATORIES
                ],
            },
        )

'''
edits.append((
    "    def _release_instruction(self, blanket: Dict[str, Any]) -> Dict[str, Any]:",
    method + "    def _release_instruction(self, blanket: Dict[str, Any]) -> Dict[str, Any]:",
))

for old, new in edits:
    o, n = norm(old), norm(new)
    if o not in raw:
        print("MISS:", old[:70].replace("\n", "\\n"))
        sys.exit(1)
    raw = raw.replace(o, n, 1)

open(P, "wb").write(raw.encode("utf-8"))
print("PATCH OK")
