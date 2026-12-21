"""Revolut Business API onboarding helper (steps a human can partially automate).

Automatable here:
  --inventory   list which revolut-* secrets resolve (masked, never printed)
  --validate    parse the private key, derive its public-key fingerprint so
                you can confirm it matches the cert uploaded in the console
  --consent     print the consent URL the operator must open + approve
  --code <code> exchange authorization code -> access/refresh tokens
  --store       (with --code) write tokens back to koreconfigsa KV
  --accounts    list accounts (after token) to capture revolut-eur-account-id

Human-only (console, cannot be automated):
  * Uploading the X.509 public cert under APIs -> Business API
  * Approving consent in the Revolut Business app
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys

from revolut_client import (
    RevolutClient,
    RevolutConfig,
    RevolutAPIError,
    build_client_assertion,
    build_consent_url,
    mask,
    resolve_secret,
    _kv_secret,
    _KV_VAULT,
)

SECRET_PROBES = [
    ("Revolut-Client-ID", ("REVOLUT_CLIENT_ID",)),
    ("Revolut-Private-KeyNew", ("REVOLUT_PRIVATE_KEY_PEM", "REVOLUT_PRIVATE_KEY_PATH")),
    ("Revolut-Private-Key", ("REVOLUT_PRIVATE_KEY",)),
    ("Revolut-Public-Key", ("REVOLUT_PUBLIC_CERT",)),
    ("Revolut-Base-URL", ("REVOLUT_BASE_URL",)),
    ("Revolut-Access-Token", ("REVOLUT_ACCESS_TOKEN",)),
    ("Revolut-Refresh-Token", ("REVOLUT_REFRESH_TOKEN",)),
    ("revolut-eur-account-id", ("REVOLUT_EUR_ACCOUNT_ID",)),
    ("revolut-usd-account-id", ("REVOLUT_USD_ACCOUNT_ID",)),
]


def inventory() -> None:
    print(f"vault={_KV_VAULT}")
    for kv_name, env_names in SECRET_PROBES:
        v = resolve_secret(env_names, (kv_name,))
        src = "env" if any(__import__("os").environ.get(e) for e in env_names) else (
            "kv" if v else "-"
        )
        print(f"  {kv_name:28s} {'present ' + mask(v) if v else 'MISSING':22s} src={src}")


def validate_key(cfg: RevolutConfig) -> None:
    if not cfg.private_key_pem:
        print("FAIL: revolut-private-key-pem unresolved")
        sys.exit(1)
    pem = cfg.private_key_pem
    if pem.startswith(("C:\\", "C:/")) or pem.endswith(".pem"):
        try:
            pem = open(cfg.private_key_pem, encoding="utf-8").read()
        except OSError as e:
            print(f"FAIL: key path unreadable: {e}")
            sys.exit(1)
    from cryptography.hazmat.primitives import serialization

    key = serialization.load_pem_private_key(pem.encode(), password=None)
    pub = key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    fp = hashlib.sha256(pub).hexdigest()
    print(f"key parses OK (size={key.key_size})")
    print(f"public-key SHA-256 fingerprint: {fp}")
    print("Compare against the fingerprint of the cert uploaded in Business API settings.")
    cfg.private_key_pem = pem
    if cfg.client_id:
        assertion = build_client_assertion(
            cfg.client_id, "localhost", pem
        )
        print(f"client-assertion signs OK ({len(assertion)} chars)")


def _kv_set(name: str, value: str) -> bool:
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        SecretClient(
            vault_url=f"https://{_KV_VAULT}.vault.azure.net",
            credential=DefaultAzureCredential(),
        ).set_secret(name, value)
        return True
    except Exception as e:
        print(f"KV write failed for {name}: {e}")
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", action="store_true")
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--consent", action="store_true")
    ap.add_argument("--code")
    ap.add_argument("--store", action="store_true")
    ap.add_argument("--accounts", action="store_true")
    args = ap.parse_args()

    cfg = RevolutConfig.from_env()

    if args.inventory or not any(vars(args).values()):
        inventory()
    if args.validate:
        validate_key(cfg)
    if args.consent:
        if not cfg.client_id:
            print("FAIL: client_id unresolved"); return 1
        print("\nOpen this URL, approve in the Revolut Business app, then grab ?code=:")
        print(f"  {build_consent_url(cfg)}\n")
    if args.code:
        tokens = RevolutClient(cfg).exchange_code(args.code)
        print("token exchange OK:",
              {k: mask(v) if isinstance(v, str) else v for k, v in tokens.items()})
        if args.store:
            ok = _kv_set("revolut-access-token", tokens["access_token"])
            ok &= _kv_set("revolut-refresh-token", tokens["refresh_token"])
            print("tokens stored in KV" if ok else "KV store partially failed — save manually")
        else:
            print("(--store not given; tokens NOT persisted)")
    if args.accounts:
        client = RevolutClient(cfg)
        try:
            accts = client.accounts()
        except RevolutAPIError as e:
            print(f"FAIL: {e}"); return 1
        for a in accts:
            print(json.dumps(
                {k: a.get(k) for k in ("id", "name", "currency", "balance", "state")},
                indent=2))
        print("\n-> store the EUR account id as koreconfigsa:revolut-eur-account-id")
    return 0


if __name__ == "__main__":
    sys.exit(main())
