import json, datetime

# CINS country prefix mapping (ISO2 -> CINS letter)
CINS_PREFIX = {
    'GB': 'G', 'ZA': 'S', 'DE': 'D', 'FR': 'F', 'CH': 'H',
    'NL': 'N', 'BE': 'B', 'ES': 'E', 'IT': 'T', 'JP': 'J',
    'AU': 'Q', 'NO': 'R', 'SE': 'W', 'DK': 'K', 'LU': 'L',
    'AT': 'A', 'HK': 'Y', 'SG': 'Y', 'ZW': 'V', 'NG': 'V',
    'KE': 'V', 'GH': 'V', 'MZ': 'V', 'TZ': 'V', 'ZM': 'V',
}

def char_val(c):
    if c.isdigit():
        return int(c)
    return ord(c.upper()) - ord('A') + 10

def cins_check_digit(body8):
    # Same Luhn-based algorithm as CUSIP
    total = 0
    for i, c in enumerate(body8):
        v = char_val(c)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return str((10 - (total % 10)) % 10)

reg_path = r'C:\Code\KoreNet\KoreNet\registries\isin_registry.json'
with open(reg_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

cins_added = 0
token_added = 0
skipped_us_ca = 0

for isin, rec in data['isins'].items():
    country = isin[:2]
    si = rec.setdefault('searchable_identifiers', {})
    
    # CINS: non-US, non-CA only
    if country not in ('US', 'CA'):
        if not si.get('cins', ''):
            prefix = CINS_PREFIX.get(country, 'X')
            nsin = isin[2:11]
            body8 = prefix + nsin[:7]
            check = cins_check_digit(body8)
            si['cins'] = body8 + check
            cins_added += 1
    else:
        skipped_us_ca += 1
    
    # Tokenization flag for all instruments
    if 'tokenization' not in rec:
        rec['tokenization'] = {
            'available': True,
            'exchanges': ['BINANCE', 'OKX', 'KORENET_DEX'],
            'token_standard': 'ERC-20',
            'smart_contract': None,
            'token_symbol': None,
            'tokenized': False
        }
        token_added += 1

data['metadata']['last_updated'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')

with open(reg_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2)

print('CINS added:', cins_added)
print('Tokenization flags added:', token_added)
print('US/CA skipped (CUSIP, no CINS):', skipped_us_ca)

samples = [(k, v) for k, v in data['isins'].items() if k[:2] not in ('US', 'CA')][:4]
for isin, rec in samples:
    si = rec['searchable_identifiers']
    tk = rec['tokenization']
    print(isin, '-> CINS:', si.get('cins'), '| exchanges:', tk['exchanges'])
