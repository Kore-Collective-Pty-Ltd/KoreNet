import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Get all unique banks from existing bank_entities
    banks = await conn.fetch("""
        SELECT DISTINCT name, swift_bic, country 
        FROM crm_bank_entities 
        WHERE swift_bic IS NOT NULL AND swift_bic != ''
        ORDER BY name
    """)
    print(f"Total bank entities: {len(banks)}")
    
    # Check which already have corporate current accounts
    existing = await conn.fetch("SELECT bank_name, swift_bic FROM crm_banking_accounts WHERE account_type = 'CORPORATE_CURRENT'")
    existing_bics = {r['swift_bic'] for r in existing if r['swift_bic']}
    print(f"Already have corporate current: {len(existing_bics)}")
    
    # Create corporate current accounts at every bank that doesn't have one
    created = 0
    for bank in banks:
        bic = bank['swift_bic'].rstrip('X').rstrip('X').rstrip('X')[:8]
        if bic in existing_bics or bank['swift_bic'] in existing_bics:
            continue
        country = bank['country'] or 'ZA'
        # Determine currency from country
        ccy_map = {'ZA':'ZAR','US':'USD','GB':'GBP','DE':'EUR','FR':'EUR','NL':'EUR','CH':'CHF',
                   'AE':'AED','HK':'HKD','SG':'SGD','AU':'AUD','NZ':'NZD','CA':'CAD','JP':'JPY',
                   'CN':'CNY','IN':'INR','NG':'NGN','KE':'KES','EG':'EGP','BR':'BRL','MX':'MXN',
                   'SA':'SAR','QA':'QAR','KW':'KWD','BH':'BHD','OM':'OMR','JO':'JOD','TR':'TRY',
                   'RU':'RUB','PL':'PLN','SE':'SEK','NO':'NOK','DK':'DKK','IE':'EUR','IT':'EUR',
                   'ES':'EUR','PT':'EUR','AT':'EUR','BE':'EUR','FI':'EUR','LU':'EUR','GR':'EUR',
                   'MY':'MYR','TH':'THB','ID':'IDR','PH':'PHP','VN':'VND','PK':'PKR','BD':'BDT',
                   'LK':'LKR','KR':'KRW','TW':'TWD','IL':'ILS','RO':'RON','BG':'BGN','HR':'EUR',
                   'HU':'HUF','CZ':'CZK','UA':'UAH','RS':'RSD','GH':'GHS','TZ':'TZS','UG':'UGX',
                   'MZ':'MZN','ZM':'ZMW','BW':'BWP','NA':'NAD','MU':'MUR','RW':'RWF','ET':'ETB',
                   'MA':'MAD','TN':'TND','AO':'AOA','CD':'CDF','FJ':'FJD','WS':'WST','BS':'BSD'}
        ccy = ccy_map.get(country, 'USD')
        acct_num = f"KORE-{bic[:4]}-{ccy}-001"
        
        try:
            await conn.execute("""
                INSERT INTO crm_banking_accounts (account_number, bank_name, account_type, currency, balance, swift_bic, beneficiary_id, purpose, status)
                VALUES ($1, $2, 'CORPORATE_CURRENT', $3, 0, $4, 'Kore Collective (Pty) Ltd', 'CORPORATE_CURRENT', 'PENDING_ONBOARDING')
            """, acct_num, bank['name'], ccy, bank['swift_bic'])
            created += 1
        except:
            pass
    
    total = await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts WHERE account_type = 'CORPORATE_CURRENT'")
    pending = await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts WHERE status = 'PENDING_ONBOARDING'")
    print(f"\nCreated: {created} new Corporate Current accounts")
    print(f"Total Corporate Current accounts: {total}")
    print(f"Total pending onboarding: {pending}")
    
    await conn.close()

asyncio.run(main())
