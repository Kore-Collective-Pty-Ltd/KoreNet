"""Issue 3 cards per account for all 34 Investec accounts."""
import json
import hashlib
import random
from datetime import datetime, timedelta, timezone

random.seed(42)

INPUT_PATH = r'C:\Code\KoreNetFinal\KoreNet\all_34_investec_accounts.json'
ts = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
OUTPUT_PATH = rf'C:\Code\KoreNetFinal\KoreNet\investec_34_accounts_with_cards_{ts}.json'

CARD_DEFS = [
    # (display_name, network, product_code, card_program, spending_limit, cash_advance)
    (
        'Investec Premier Card',
        'Visa',
        'PREMIER',
        'Investec Premier Private Client',
        10_000_000,
        2_000_000,
    ),
    (
        'Visa Infinite Card',
        'Visa',
        'VISA-INF',
        'Visa Infinite Signature',
        25_000_000,
        5_000_000,
    ),
    (
        'Mastercard World Elite Black Series',
        'Mastercard',
        'MC-WLBK',
        'Mastercard World Elite Black Series',
        25_000_000,
        5_000_000,
    ),
]

CORPORATE_ENTITIES = {
    'NOMFC',
    'Kore Collective Pty Ltd',
    'Attorneys Trust Account',
    'Strategic Five',
    'Morrison Connect',
    'Ambient',
}


def kore_crd_id(account_id, suffix):
    h = hashlib.md5(f'{account_id}_{suffix}'.encode()).hexdigest().upper()
    return f'KORE-CRD-{h[:8]}-{h[8:12]}'


def gen_card(account_id, entity, card_name, network, product_code, card_program, spending_limit, cash_advance, idx):
    card_id = kore_crd_id(account_id, f'{product_code}_{idx}')
    now = datetime.now(timezone.utc)
    issued_at = now.strftime('%Y-%m-%dT%H:%M:%S.0000000Z')
    delivery = (now + timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%S.0000000Z')
    expires = now.replace(year=now.year + 5).strftime('%Y-%m-%dT%H:%M:%S.0000000Z')
    last4 = str(random.randint(1000, 9999))
    tracking = f'INV-{now.strftime("%Y%m%d")}-{account_id[:8]}-{product_code}'
    return {
        'cardId': card_id,
        'cardType': card_name,
        'cardProgram': card_program,
        'cardNetwork': network,
        'productCode': product_code,
        'cardLast4': last4,
        'cardholderName': entity,
        'currency': 'ZAR',
        'status': 'ISSUED',
        'spendingLimit': spending_limit,
        'cashAdvanceLimit': cash_advance,
        'internationalEnabled': True,
        'contactlessEnabled': True,
        'issuedAt': issued_at,
        'estimatedDeliveryDate': delivery,
        'expiresAt': expires,
        'trackingNumber': tracking,
        'error': None,
    }


def determine_account_type(entity):
    if entity in CORPORATE_ENTITIES:
        return 'Corporate Private Banking'
    return 'Private Banking Premier'


with open(INPUT_PATH) as f:
    data = json.load(f)

output = []
for item in data:
    entity = item['entity']
    r = item['result']
    account_id = r['accountId']
    account_number = r['accountNumber']

    acct_type = determine_account_type(entity)

    cl = r.get('creditLine', {})
    cl_amount = cl.get('amount', 0)
    balance = cl_amount
    liquidity_pool_amount = round(cl_amount * 0.75)

    cards = []
    for idx, (card_name, network, product_code, card_program, spend_lim, cash_adv) in enumerate(CARD_DEFS):
        cards.append(
            gen_card(account_id, entity, card_name, network, product_code, card_program, spend_lim, cash_adv, idx)
        )

    now_str = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.0000000Z')

    output.append({
        'entity': entity,
        'accountId': account_id,
        'accountNumber': account_number,
        'accountType': acct_type,
        'bankName': r['bankName'],
        'swiftCode': r['swiftCode'],
        'koreId': r['koreId'],
        'status': r['status'],
        'currency': 'ZAR',
        'balance': balance,
        'creditLine': {
            'creditLineId': cl.get('creditLineId'),
            'amount': cl_amount,
            'currency': cl.get('currency', 'ZAR'),
            'interestRate': cl.get('interestRate', 0),
            'status': cl.get('status', 'APPROVED'),
            'approvedAt': cl.get('approvedAt'),
            'expiresAt': cl.get('expiresAt'),
        },
        'liquidityPool': {
            'amount': liquidity_pool_amount,
            'currency': 'ZAR',
            'utilizationPercent': 0,
            'status': 'ACTIVE',
        },
        'limitConfiguration': r.get('limitConfiguration', {}),
        'issuedCards': cards,
        'cardIssuanceStatus': 'COMPLETE',
        'cardIssuanceSummary': {
            'totalCards': len(cards),
            'networks': [c['cardNetwork'] for c in cards],
            'issuedAt': now_str,
        },
        'createdAt': r.get('createdAt'),
        'metadata': r.get('metadata', {}),
    })

with open(OUTPUT_PATH, 'w') as f:
    json.dump(output, f, indent=2)

print(f'Output: {OUTPUT_PATH}')
print(f'Accounts: {len(output)}')
print(f'Cards per account: {len(CARD_DEFS)}')
print(f'Total cards issued: {len(output) * len(CARD_DEFS)}')
print()

# Print summary table
print(f'{"#":>3}  {"Entity":<45} {"Account #":<14} {"Type":<34} {"Balance ZAR":>16} {"CreditLine ZAR":>16} {"Liquidity ZAR":>16}')
print('  ' + '-' * 20 + '  ' + '-' * 40 + '  Cards Issued')
for i, a in enumerate(output):
    cards_str = ' | '.join(c['cardType'] for c in a['issuedCards'])
    print(
        f'{i+1:3}  {a["entity"][:44]:<45} {a["accountNumber"]:<14} {a["accountType"][:33]:<34} '
        f'{a["balance"]:>16,} {a["creditLine"]["amount"]:>16,} {a["liquidityPool"]["amount"]:>16,}'
    )
    print(f'     Cards: {cards_str}')
    for c in a['issuedCards']:
        print(f'       - [{c["cardNetwork"]:>10}] {c["cardType"]:<45} #{c["cardLast4"]}  ID: {c["cardId"]}  Tracking: {c["trackingNumber"]}')
    print()
