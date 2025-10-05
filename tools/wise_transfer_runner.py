#!/usr/bin/env python3
"""
tools/wise_transfer_runner.py

Safe Wise transfer helper. Builds quote, transfer and funding payloads and prints
the curl/requests commands. By default runs in dry-run mode. To execute live
HTTP calls use --live --confirm-live and provide a token via env WISE_API_TOKEN
or the --token argument. Do NOT commit real tokens into source control.

Usage (dry-run, safe):
  python tools/wise_transfer_runner.py --amount 60000 --currency GBP \
    --beneficiary-account 50859063 --beneficiary-sortcode 231470 \
    --beneficiary-bic TRWIGB2LXXX --from vale

Usage (live):
  export WISE_API_TOKEN=...
  export WISE_PROFILE_ID=kingsqueenstvltd
  python tools/wise_transfer_runner.py --amount 60000 --currency GBP \
    --beneficiary-account 50859063 --beneficiary-sortcode 231470 \
    --beneficiary-bic TRWIGB2LXXX --from vale --live --confirm-live

Note: This script will not run live network transfers unless you explicitly
pass both --live and --confirm-live. Keep your API tokens secret.
"""

import argparse
import os
import json
import uuid
import sys
from decimal import Decimal

BASE_URL = "https://api.wise.com"


def build_quote_payload(source_currency: str, target_currency: str, amount: Decimal, profile: str):
    return {
        "sourceCurrency": source_currency,
        "targetCurrency": target_currency,
        "sourceAmount": float(amount),
        "profile": profile
    }


def build_transfer_payload(target_account: str, quote_id: str, reference: str):
    return {
        "targetAccount": target_account,
        "quoteUuid": quote_id,
        "customerTransactionId": str(uuid.uuid4()),
        "details": {
            "reference": reference,
            "transferPurpose": "verification.transfers.purpose.pay.bills",
            "sourceOfFunds": "verification.source.of.funds.other"
        }
    }


def build_funding_payload():
    return {"type": "BALANCE"}


def print_curl_examples(token: str, profile: str, quote_payload: dict, transfer_payload: dict, funding_payload: dict):
    # Do not print raw tokens into logs/terminal. Use <REDACTED> in examples to avoid leakage.
    headers = "-H 'Content-Type: application/json' -H 'User-Agent: korenet/1.0'"
    if token:
        headers = headers + " -H 'Authorization: Bearer <REDACTED>'"

    print("\n--- CURL EXAMPLES (copy & run locally) ---\n")
    print("# 1) Request a quote")
    print(f"curl -sS {headers} -X POST {BASE_URL}/v2/quotes -d '{json.dumps(quote_payload)}'\n")

    print("# 2) Create transfer (use returned quote id)")
    print(f"curl -sS {headers} -X POST {BASE_URL}/v1/transfers -d '{json.dumps(transfer_payload)}'\n")

    print("# 3) Fund transfer (use profile id and transfer id)")
    print(f"curl -sS {headers} -X POST {BASE_URL}/v3/profiles/{profile}/transfers/<TRANSFER_ID>/payments -d '{json.dumps(funding_payload)}'\n")


def perform_live_calls(token: str, profile: str, quote_payload: dict, transfer_payload: dict, funding_payload: dict):
    import requests

    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'User-Agent': 'korenet/1.0'
    }
    # Helper: create recipient (targetAccount) from raw beneficiary data. This uses
    # the /v1/accounts endpoint and returns the created account id on success.
    def create_recipient_from_details(account_number: str, sort_code: str = None, bic: str = None, account_holder_name: str = None, currency: str = 'GBP'):
        payload = {
            'profile': profile,
            'accountHolderName': account_holder_name or 'KoreNet beneficiary',
            'currency': currency,
            # type: choose 'sort_code' for UK local accounts when providing sort code/account
            'type': 'sort_code',
            'details': {
                'accountNumber': account_number
            }
        }
        if sort_code:
            payload['details']['sortCode'] = sort_code
        if bic:
            payload['details']['bic'] = bic

        r = requests.post(f"{BASE_URL}/v1/accounts", json=payload, headers=headers, timeout=30)
        return r

    # Attempt to create a recipient first if transfer_payload.targetAccount looks like a raw account number
    raw_target = transfer_payload.get('targetAccount')
    created_account_id = None
    try:
        # If the target looks numeric (account number), try creating a recipient
        if raw_target and raw_target.isdigit():
            print('Creating recipient in Wise from provided bank details...')
            r_acct = create_recipient_from_details(account_number=raw_target, sort_code=transfer_payload.get('_sort_code'), bic=transfer_payload.get('_bic'), account_holder_name=transfer_payload.get('_account_holder_name'))
            print(f"Recipient create status: {r_acct.status_code}")
            if r_acct.status_code in (200, 201):
                acct_json = r_acct.json()
                # Wise may return an 'id' or 'accountId' depending on API version
                created_account_id = acct_json.get('id') or acct_json.get('accountId')
                print(f"Created recipient id: {created_account_id}")
            else:
                print('Recipient creation response:')
                try:
                    print(r_acct.text)
                except Exception:
                    print('<non-text response>')

    except Exception as ex:
        print('Recipient creation failed with exception:', ex)

    # Step 1: Quote
    q = requests.post(f"{BASE_URL}/v2/quotes", json=quote_payload, headers=headers, timeout=30)
    print(f"Quote status: {q.status_code}")
    if q.status_code != 200:
        print("Quote failed:\n", q.text)
        return False
    qd = q.json()
    quote_id = qd.get('id')
    print(f"Quote id: {quote_id}")

    # Step 2: Create transfer
    transfer_payload['quoteUuid'] = quote_id
    # If we created a recipient id, replace the provided raw account with the account id
    if created_account_id:
        transfer_payload['targetAccount'] = created_account_id

    t = requests.post(f"{BASE_URL}/v1/transfers", json=transfer_payload, headers=headers, timeout=30)
    print(f"Transfer create status: {t.status_code}")
    if t.status_code not in (200, 201):
        print("Transfer create failed:\n", t.text)
        return False
    td = t.json()
    transfer_id = td.get('id')
    print(f"Transfer id: {transfer_id}")

    # Step 3: Fund transfer
    f = requests.post(f"{BASE_URL}/v3/profiles/{profile}/transfers/{transfer_id}/payments", json=funding_payload, headers=headers, timeout=30)
    print(f"Funding status: {f.status_code}")
    if f.status_code not in (200, 201):
        print("Funding failed:\n", f.text)
        return False

    print("Transfer funded successfully.")
    print(json.dumps({'quote': qd, 'transfer': td, 'funding': f.json()}, indent=2))
    return True


def main():
    p = argparse.ArgumentParser(description='Wise transfer runner (dry-run by default).')
    p.add_argument('--amount', required=True, type=Decimal, help='Amount in source currency (e.g., 60000)')
    p.add_argument('--currency', required=True, help='Source currency code (e.g., GBP, USD)')
    p.add_argument('--target-currency', default=None, help='Target currency (if different)')
    p.add_argument('--beneficiary-account', required=True, help='Beneficiary account number')
    p.add_argument('--beneficiary-sortcode', required=False, help='UK sort code (if applicable)')
    p.add_argument('--beneficiary-bic', required=False, help='Beneficiary BIC/SWIFT')
    p.add_argument('--from', dest='from_label', required=False, help='Source label (e.g., vale)')
    p.add_argument('--profile', required=False, help='Wise profile id (or set WISE_PROFILE_ID env)')
    p.add_argument('--token', required=False, help='Wise API token (or set WISE_API_TOKEN env)')
    p.add_argument('--live', action='store_true', help='Execute live HTTP calls (dangerous)')
    p.add_argument('--confirm-live', action='store_true', help='Confirm live execution (must be given with --live)')
    args = p.parse_args()

    source_currency = args.currency.upper()
    target_currency = (args.target_currency or source_currency).upper()
    amount = args.amount

    profile = args.profile or os.getenv('WISE_PROFILE_ID')
    token = args.token or os.getenv('WISE_API_TOKEN')

    if args.live and not args.confirm_live:
        print('ERROR: --live requires --confirm-live to be set. Aborting.')
        sys.exit(1)

    if args.live and not token:
        print('ERROR: Live mode requires WISE_API_TOKEN via --token or WISE_API_TOKEN env var.')
        sys.exit(1)

    if not profile:
        print('WARNING: No profile specified. Some endpoints may require a profile id. Set --profile or WISE_PROFILE_ID env var.')

    # Assumption: user provided currency code 'GVP' -> interpret as GBP if GVP given
    if source_currency == 'GVP':
        print("Note: Interpreting currency code 'GVP' as 'GBP'. If this is incorrect, abort and re-run with correct currency.")
        source_currency = 'GBP'
        target_currency = 'GBP'

    # Build quote payload
    quote_payload = build_quote_payload(source_currency, target_currency, amount, profile)

    # For UK local bank accounts, Wise typically requires recipient account to be a targetAccount id in Wise, not raw account number.
    # Here we will print guidance and the transfer payload using the provided beneficiary data as-is. Operators normally
    # create a recipient via Wise API first to obtain a targetAccount id.

    # Build a transfer payload template (quoteUuid must be set after quote)
    reference = f"KoreNet transfer from {args.from_label or 'unknown'}"
    transfer_payload = build_transfer_payload(target_account=args.beneficiary_account, quote_id='<QUOTE_ID>', reference=reference)
    funding_payload = build_funding_payload()

    print('\n--- WISE TRANSFER PREVIEW ---')
    print(f"Amount: {amount} {source_currency}")
    print(f"Beneficiary account: {args.beneficiary_account}")
    if args.beneficiary_sortcode:
        print(f"Beneficiary sort code: {args.beneficiary_sortcode}")
    if args.beneficiary_bic:
        print(f"Beneficiary BIC: {args.beneficiary_bic}")
    print(f"Profile id: {profile}")
    print(f"Dry-run: {not args.live}")

    print('\nQuote payload:')
    print(json.dumps(quote_payload, indent=2))
    print('\nTransfer payload (template):')
    print(json.dumps(transfer_payload, indent=2))
    print('\nFunding payload:')
    print(json.dumps(funding_payload, indent=2))

    # Print curl examples
    print_curl_examples(token, profile, quote_payload, transfer_payload, funding_payload)

    if args.live:
        print('\n--- Executing live calls ---')
        ok = perform_live_calls(token, profile, quote_payload, transfer_payload, funding_payload)
        if not ok:
            print('\nLive execution reported failure. Check logs above.')
            sys.exit(2)
        print('\nLive execution completed successfully (see above output).')


if __name__ == '__main__':
    main()
