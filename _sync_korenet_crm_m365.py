"""Sync: KoreNet -> CRM -> M365 (Teams Graph)."""
import sys
import json
import logging

sys.path.insert(0, ".")
logging.basicConfig(level=logging.WARNING)

# ── Step 1: KoreNet → CRM ──────────────────────────────────────────────────
from korenet_infrastructure.services.crm_module import CRMManager

crm = CRMManager()
d = crm.get_dashboard()
total = d.get("total_contacts", 0)
active = d.get("active_contacts", 0)
kyc = d.get("kyc_verified", 0)
print("=== KoreNet → CRM ===")
print(f"Contacts: {total}  Active: {active}  KYC_verified: {kyc}")
print(json.dumps(d, indent=2, default=str))

# ── Step 2: CRM → M365 (Teams Graph) ──────────────────────────────────────
from korenet_infrastructure.sovereign.teams_graph_integration import TeamsGraphIntegration

tgi = TeamsGraphIntegration()
init_result = tgi.initialize()
print("\n=== CRM → M365 ===")
print(f"Channels: {len(tgi.channels)}  Topics: {len(tgi.topics)}  Subscriptions: {len(tgi.subscriptions)}")

# Push CRM summary card to Agent Fleet Status channel
msg = (
    f"[KoreNet→CRM→M365 Sync] "
    f"Contacts={total} Active={active} KYC_verified={kyc} "
    f"Status=OK"
)
card_data = {
    "type": "sync",
    "source": "korenet",
    "target": "crm->m365",
    "status": "OK",
    "contacts": total,
    "active": active,
    "kyc_verified": kyc,
}
result = tgi.send_to_teams(
    channel_name="Agent Fleet Status",
    message=msg,
    card_data=card_data,
)
print(f"Teams push result: {result.get('status')}  channel={result.get('channel_name','?')}")

# Also push to Sovereign Dashboard
result2 = tgi.send_to_teams(
    channel_name="Sovereign Dashboard",
    message=msg,
    card_data=card_data,
)
print(f"Sovereign Dashboard push: {result2.get('status')}")

print("\nSync complete.")
