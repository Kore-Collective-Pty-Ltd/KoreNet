#!/usr/bin/env python3
"""Build canonical params + RS256-signed approval envelope for a rollout runbook.

Usage: build_envelope.py <runbookId> <correlationId> <paramsJsonFile>
Signs the canonical (sorted-keys, compact) envelope-minus-signature via
Azure Key Vault HSM (key never leaves the vault). Writes:
  <paramsJsonFile>.sha256.txt
  <paramsJsonFile>.envelope.json
"""
import json, subprocess, sys, hashlib, base64, secrets, datetime

KEY_ID = ("https://koreconfigsa.vault.azure.net/keys/"
          "rb-approval-bryan-maiden/8acb7ff3657f4f9b801b7c58111e6cf6")

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))

def main():
    runbook_id, corr_id, params_file = sys.argv[1], sys.argv[2], sys.argv[3]
    params = json.load(open(params_file))
    params.pop("_comment", None)
    psha = hashlib.sha256(canon(params).encode()).hexdigest()
    now = datetime.datetime.now(datetime.timezone.utc)
    env = {
        "version": 1,
        "algorithm": "RS256",
        "authorityId": "bryan-maiden",
        "authorityRole": "sovereign-signer",
        "sourceChannel": "sovereign-quorum-approvals",
        "runbookId": runbook_id,
        "correlationId": corr_id,
        "parametersSha256": psha,
        "nonce": secrets.token_hex(32),
        "issuedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expiresAt": (now + datetime.timedelta(seconds=240)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    payload = canon(env).encode()
    digest = base64.b64encode(hashlib.sha256(payload).digest()).decode()
    sig = subprocess.run(
        f'az keyvault key sign --id "{KEY_ID}" --algorithm RS256 '
        f'--digest "{digest}" --query signature -o tsv',
        capture_output=True, text=True, check=True, shell=True).stdout.strip()
    env["signature"] = sig
    open(params_file + ".sha256.txt", "w").write(psha)
    json.dump(env, open(params_file + ".envelope.json", "w"), indent=1)
    print(json.dumps({"runbookId": runbook_id, "parametersSha256": psha,
                      "correlationId": corr_id, "expiresAt": env["expiresAt"]}))

if __name__ == "__main__":
    main()
