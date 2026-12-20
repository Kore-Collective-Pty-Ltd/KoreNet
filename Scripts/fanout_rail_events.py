# Per-bank fan-out replay onto rail-events (korenet-servicebus-premium).
# Runs inside a *-agent-node pod (EDGE_INSTRUCTION_BUS_URL present).
# Each copy carries bankId=<target bank key> — the deployed agent only
# forwards messages whose bankId matches its own KORENET_BANK_KEY.
# Item lists are filtered per bank: a bank receives only its own items.
import hashlib
import json
import os
import sys
import uuid

from azure.servicebus import ServiceBusClient, ServiceBusMessage


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


SLUG_KEY = {
    "abn-amro": "ABN_AMRO",
    "absa": "ABSA",
    "absa-uganda": "ABSA_UGANDA",
    "african-bank": "AFRICAN_BANK",
    "anz": "ANZ",
    "bank-of-america": "BANK_OF_AMERICA",
    "bank-of-china": "BANK_OF_CHINA",
    "bank-of-uganda": "BANK_OF_UGANDA",
    "barclays": "BARCLAYS",
    "bdo": "BDO",
    "bidvest": "BIDVEST",
    "bny-mellon": "BNY_MELLON",
    "capitec": "CAPITEC_BUSINESS",
    "citibank-ny": "CITIBANK_NY",
    "citibank-uganda": "CITIBANK_UGANDA",
    "commonwealth-bank": "COMMONWEALTH_BANK",
    "deutsche-bank": "DEUTSCHE_BANK",
    "dfcu-uganda": "DFCU_UGANDA",
    "discovery": "DISCOVERY_BANK",
    "emirates-nbd": "EMIRATES_NBD",
    "eml-mutual": "EML_MUTUAL_BANK",
    "equity-uganda": "EQUITY_UGANDA",
    "fnb": "FNB",
    "grindrod": "GRINDROD_BANK",
    "hsbc-hong-kong": "HSBC_HK",
    "hsbc-uk": "HSBC_UK",
    "ing": "ING",
    "investec": "INVESTEC",
    "ithala": "ITHALA",
    "jpmorgan": "JPMORGAN",
    "lloyds": "LLOYDS",
    "mercantile": "MERCANTILE_BANK",
    "metrobank": "METROBANK",
    "mizuho": "MIZUHO",
    "mufg": "MUFG",
    "nedbank": "NEDBANK",
    "rabobank": "RABOBANK",
    "rbc": "RBC",
    "rmb": "RMB",
    "sarb": "SARB",
    "sasfin": "SASFIN_BANK",
    "smbc": "SMBC",
    "stanbic-uganda": "STANBIC_UGANDA",
    "standardbank": "STANDARD_BANK",
    "stanlib": "STANLIB",
    "td-bank": "TD_BANK",
    "truist": "TRUIST",
    "tymebank": "TYMEBANK",
    "ubank": "UBANK",
    "ubs": "UBS",
    "wells-fargo": "WELLS_FARGO",
    "westpac": "WESTPAC",
    "zurich-kantonalbank": "ZURICH_KANTONALBANK",
}


# item BeneficiaryBankName -> agent slug (free-text normalisation, conservative:
# ambiguous names stay unmapped rather than misrouted)
def slug_for(bank):
    if not bank:
        return None
    s = bank.strip().lower()
    table = [
        (["capitec", "captec"], "capitec"),
        (["first national bank", "fnb bank", "firstrand", "fnb"], "fnb"),
        (["standard bank", "sbsa"], "standardbank"),
        (["bank of america", "bofm"], "bank-of-america"),
        (["absa"], "absa"),
        (["nedbank"], "nedbank"),
        (["discovery"], "discovery"),
        (["investec"], "investec"),
        (["jpmorgan", "jp morgan"], "jpmorgan"),
        (["rabo"], "rabobank"),
        (["bidvest"], "bidvest"),
        (["abna", "abn amro", "abn-amro"], "abn-amro"),
        (["royc", "royal bank of canada"], "rbc"),
        (["rmb"], "rmb"),
        (["wells fargo"], "wells-fargo"),
        (["brbt"], "truist"),
        (["cbaf", "commonwealth"], "commonwealth-bank"),
        (["bkch", "bank of china"], "bank-of-china"),
        (["african bank"], "african-bank"),
        (["td bank"], "td-bank"),
        (["barclays"], "barclays"),
        (["ingb", "ing bank"], "ing"),
        (["loyd"], "lloyds"),
        (["barc"], "barclays"),
    ]
    for keys, slug in table:
        if any(k in s for k in keys):
            return slug
    return None


def main():
    events = json.load(open(sys.argv[1]))
    cs = os.environ["EDGE_INSTRUCTION_BUS_URL"]
    client = ServiceBusClient.from_connection_string(cs)
    sent, per_bank = 0, {}
    with client:
        sender = client.get_topic_sender("rail-events")
        with sender:
            for e in events:
                items = e["payload"].get("items")
                for slug, key in SLUG_KEY.items():
                    copy = dict(e)
                    copy["bankId"] = key
                    copy["replayId"] = str(uuid.uuid4())
                    if isinstance(items, list):
                        own = [i for i in items if slug_for(i.get("bank")) == slug]
                        copy["payload"] = dict(
                            e["payload"], items=own, itemsForThisBank=len(own)
                        )
                        copy["payloadHash"] = hashlib.sha256(
                            canon(copy["payload"]).encode()
                        ).hexdigest()
                    msg = ServiceBusMessage(
                        json.dumps(copy),
                        message_id=copy["replayId"],
                        subject=e["eventType"],
                        correlation_id=e.get("correlationId"),
                    )
                    msg.application_properties = {
                        "eventType": e["eventType"],
                        "bankId": key,
                        "qgmAnchorId": e["qgmAnchorId"],
                        "originalEventId": e["eventId"],
                        "replayRunId": e["replayRunId"],
                    }
                    sender.send_messages(msg)
                    sent += 1
                    per_bank[slug] = per_bank.get(slug, 0) + 1
    print("SENT", sent, "copies across", len(per_bank), "banks")


main()
