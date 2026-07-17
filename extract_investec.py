import json

with open(r'C:\Code\KoreNetFinal\KoreNet\all_34_investec_accounts.json') as f:
    data = json.load(f)

rows = []
for item in data:
    entity = item.get('entity', '')
    r = item.get('result', {})
    acc_num = r.get('accountNumber', '')
    kore_id = r.get('koreId', '')
    status = r.get('status', '')
    meta = r.get('metadata', {})
    is_kore = meta.get('isKoreCollective', False)
    cl = r.get('creditLine', {})
    cl_amount = cl.get('amount', '')
    cl_status = cl.get('status', '')
    lc = r.get('limitConfiguration', {})
    daily = lc.get('dailyTransactionLimit', '')
    annual = lc.get('annualLimit', '')
    currency = lc.get('currency', '')
    # card
    card = item.get('card', {})
    if card and card.get('cardId'):
        card_id = card.get('cardId', '')
        card_last4 = card.get('cardLast4', '')
        card_network = card.get('cardNetwork', '')
        card_status = card.get('status', '')
        card_str = f"{card_id} | ****{card_last4} | {card_network} | {card_status}"
    else:
        card_str = 'None'
    
    # Determine account type
    if entity == 'Attorneys Trust Account':
        acc_type = 'Trust Account'
    elif is_kore:
        acc_type = 'Institutional / Collective'
    elif entity in ['NOMFC', 'Ambient', 'Strategic Five', 'Morrison Connect']:
        acc_type = 'Corporate / Business'
    else:
        acc_type = 'Private Banking / Individual'

    rows.append({
        'entity': entity,
        'acc_num': acc_num,
        'kore_id': kore_id,
        'status': status,
        'acc_type': acc_type,
        'cl_amount': cl_amount,
        'cl_currency': currency,
        'cl_status': cl_status,
        'daily_limit': daily,
        'annual_limit': annual,
        'card': card_str,
    })

print(f"{'#':<4} {'Entity':<45} {'Account Number':<15} {'KORE ID':<30} {'Type':<30} {'Credit Line':<25} {'CL Status':<12} {'Daily Limit':<20} {'Annual Limit':<20} {'Card'}")
print('-' * 300)
for i, row in enumerate(rows, 1):
    cl_display = f"{row['cl_amount']:,} {row['cl_currency']}" if isinstance(row['cl_amount'], (int, float)) else f"{row['cl_amount']} {row['cl_currency']}"
    daily_display = f"{row['daily_limit']:,}" if isinstance(row['daily_limit'], (int, float)) else str(row['daily_limit'])
    annual_display = f"{row['annual_limit']:,}" if isinstance(row['annual_limit'], (int, float)) else str(row['annual_limit'])
    print(f"{i:<4} {row['entity']:<45} {row['acc_num']:<15} {row['kore_id']:<30} {row['acc_type']:<30} {cl_display:<25} {row['cl_status']:<12} {daily_display:<20} {annual_display:<20} {row['card']}")

# Also check result keys for balance/liquidity
print("\n\n--- CHECKING RESULT KEYS ---")
r0 = data[0].get('result', {})
print("Result keys:", list(r0.keys()))
print("Item keys:", list(data[0].keys()))
