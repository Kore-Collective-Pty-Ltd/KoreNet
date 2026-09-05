import json
import os
import re
import sys


def extract_ids(text: str):
    txid = None
    koreid = None
    uetr = None
    trn = None

    m = re.search(r"^\s*Transaction ID\s*[\r\n]+([A-Z0-9\-]+)", text, re.MULTILINE)
    if m:
        txid = m.group(1).strip()

    m = re.search(r"^\s*KoreID\s*[\r\n]+([A-Z0-9\-]+)", text, re.MULTILINE)
    if m:
        koreid = m.group(1).strip()

    m = re.search(r"\bUETR[:\s]*([A-Za-z0-9\-]{8,})", text)
    if m:
        uetr = m.group(1).strip()

    m = re.search(r"\bTRN[:\s]*([A-Za-z0-9\-]{6,})", text)
    if m:
        trn = m.group(1).strip()

    return {"transactionId": txid, "koreId": koreid, "uetr": uetr, "trn": trn}


def main():
    if len(sys.argv) < 3:
        print("usage: python Tools/parse_swift_trace.py <trace.txt> <out.json>")
        sys.exit(2)
    inp = sys.argv[1]
    outp = sys.argv[2]
    with open(inp, "r", errors="ignore") as f:
        text = f.read()
    ids = extract_ids(text)
    ids["source_file"] = os.path.abspath(inp)
    with open(outp, "w") as f:
        json.dump(ids, f, indent=2)
    print(outp)


if __name__ == "__main__":
    main()
