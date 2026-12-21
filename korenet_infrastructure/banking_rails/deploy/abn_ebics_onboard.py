#!/usr/bin/env python3
"""ABN AMRO EBICS onboarding helper — key ceremony for the bank-ledger-puller
and FastAPI EBICS channel (``ABNAMRO_EBICS_*`` env contract).

Run ONCE per subscriber, from any machine with outbound HTTPS to the bank's
EBICS endpoint. It performs the parts that need the operator present:

1. Generate the three RSA key pairs (signature A006, authentication X002,
   encryption E002) and store them as an encrypted ``ebicsclient`` keyring.
2. ``INI`` + ``HIA`` — upload the subscriber public keys to the bank.
3. ``HPB`` — fetch and pin the bank's public keys; prints the SHA-256 hashes
   to deliver to ABN AMRO for out-of-band verification.
4. Writes the ``make_ini_letter`` HTML/PDF artefact the operator must sign
   and return to the bank (the channel stays inactive until the bank
   countersigns).

After the bank activates the subscriber, set these env vars / Key Vault
secrets (objectAlias == env name) and mount them via the
``bank-ledger-puller-credentials`` SecretProviderClass:

    ABNAMRO_EBICS_ENABLED=true
    ABNAMRO_EBICS_URL=<bank EBICS endpoint>
    ABNAMRO_EBICS_HOST_ID=<HostID>
    ABNAMRO_EBICS_PARTNER_ID=<PartnerID>
    ABNAMRO_EBICS_USER_ID=<UserID>
    ABNAMRO_EBICS_KEYRING_PATH=/mnt/bank-secrets/abn-ebics-keyring.json
    ABNAMRO_EBICS_KEYRING_PASSPHRASE=<passphrase>
    ABNAMRO_EBICS_BANK_AUTH_KEY_HASH=<hex from step 3>
    ABNAMRO_EBICS_BANK_ENC_KEY_HASH=<hex from step 3>

Usage:
    python abn_ebics_onboard.py --keyring abn-ebics-keyring.json \
        --passphrase-stdin --url https://<bank-ebics-url> \
        --host-id <HOSTID> --partner-id <PID> --user-id <UID> \
        --out-letter abn-ini-letter.html

The keyring passphrase is read from stdin (never a CLI arg). Private keys
never leave this machine except inside the encrypted keyring file.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keyring", required=True, help="output keyring JSON path")
    ap.add_argument("--passphrase-stdin", action="store_true",
                    help="read keyring passphrase from stdin")
    ap.add_argument("--passphrase-env", default="ABNAMRO_EBICS_KEYRING_PASSPHRASE",
                    help="env var holding the passphrase (alternative)")
    ap.add_argument("--url", required=True)
    ap.add_argument("--host-id", required=True)
    ap.add_argument("--partner-id", required=True)
    ap.add_argument("--user-id", required=True)
    ap.add_argument("--out-letter", default="abn-ini-letter.html")
    ap.add_argument("--skip-upload", action="store_true",
                    help="only generate keyring + letter (no bank contact)")
    args = ap.parse_args()

    try:
        import ebicsclient as eb
    except ImportError:
        print("ebicsclient not installed: pip install 'ebicsclient>=2.0,<3'",
              file=sys.stderr)
        return 2

    import os
    if args.passphrase_stdin:
        passphrase = getpass.getpass("keyring passphrase: ")
    else:
        passphrase = os.environ.get(args.passphrase_env, "")
    if not passphrase:
        print("passphrase required", file=sys.stderr)
        return 2

    keyring_path = Path(args.keyring)
    if keyring_path.exists():
        print(f"keyring already exists at {keyring_path} — refusing to overwrite",
              file=sys.stderr)
        return 2

    keyring = eb.generate_keyring()
    eb.save_keyring(keyring, str(keyring_path), passphrase=passphrase)
    print(f"keyring written: {keyring_path}")

    bank = eb.Bank(host_id=args.host_id, url=args.url)
    user = eb.User(partner_id=args.partner_id, user_id=args.user_id)
    client = eb.Client(bank, user, keyring)

    letter = client.make_ini_letter()
    Path(args.out_letter).write_text(letter.content, encoding="utf-8")
    print(f"INI letter written: {args.out_letter} — sign and return to ABN AMRO")

    if args.skip_upload:
        print("--skip-upload: done. Re-run without it after the bank confirms.")
        return 0

    client.ini()
    client.hia()
    print("INI+HIA uploaded — waiting for bank activation before HPB")

    # HPB only succeeds once the bank activated the subscriber; if it fails
    # the operator retries later — keys are already on file.
    try:
        bank_keys = client.hpb()
    except Exception as exc:  # noqa: BLE001
        print(f"HPB not ready yet ({exc}) — retry after bank activation")
        return 0

    hashes = eb.bank_key_hashes(bank_keys)
    print("Bank public-key hashes (verify against ABN AMRO letter, then pin):")
    print(f"  ABNAMRO_EBICS_BANK_AUTH_KEY_HASH={hashes.authentication.hex()}")
    print(f"  ABNAMRO_EBICS_BANK_ENC_KEY_HASH={hashes.encryption.hex()}")

    orders = client.available_order_types()
    print("Available BTFs:")
    for b in orders:
        print(f"  {b.service_name}|{b.scope}|{b.message_name}|{b.message_version}"
              f"|{b.container or '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
