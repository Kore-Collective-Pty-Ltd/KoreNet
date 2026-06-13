import asyncio, asyncpg

async def main():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Seed new Corporate Current Accounts at JPM, Citi, BoA, BNY, Wells Fargo, Truist
    banks = [
        ('JPMorgan Chase', 'CHASUS33', 'US', 'USD', '405 Lexington Ave, New York, NY 10174'),
        ('Citibank N.A.', 'CITIUS33', 'US', 'USD', '388 Greenwich St, New York, NY 10013'),
        ('Bank of America', 'BOFAUS3N', 'US', 'USD', '100 N Tryon St, Charlotte, NC 28255'),
        ('BNY Mellon', 'IRVTUS3N', 'US', 'USD', '240 Greenwich St, New York, NY 10286'),
        ('Wells Fargo', 'WFBIUS6S', 'US', 'USD', '420 Montgomery St, San Francisco, CA 94104'),
        ('Truist Financial', 'SNTRUS3A', 'US', 'USD', '214 N Tryon St, Charlotte, NC 28202'),
    ]
    
    created = 0
    for bank_name, bic, country, ccy, address in banks:
        acct_num = f"KORE-{bic[:4]}-{ccy}-001"
        try:
            await conn.execute("""
                INSERT INTO crm_banking_accounts (account_number, iban, bank_name, account_type, currency, balance, swift_bic, beneficiary_id, purpose, status)
                VALUES ($1, $2, $3, 'CORPORATE_CURRENT', $4, 0, $5, 'Kore Collective (Pty) Ltd', 'CORPORATE_CURRENT', 'PENDING_ONBOARDING')
                ON CONFLICT DO NOTHING
            """, acct_num, f"US{bic[:4]}00{acct_num}", bank_name, ccy, bic)
            created += 1
            print(f"  Created: {bank_name} ({bic}) - Corporate Current Account - {ccy} - PENDING_ONBOARDING")
        except Exception as e:
            print(f"  {bank_name}: {e}")
    
    total = await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts WHERE account_type = 'CORPORATE_CURRENT'")
    pending = await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts WHERE status = 'PENDING_ONBOARDING'")
    print(f"\nTotal Corporate Current accounts: {total}")
    print(f"Pending onboarding: {pending}")
    
    await conn.close()

asyncio.run(main())
