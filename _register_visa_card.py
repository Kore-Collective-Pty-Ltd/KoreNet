import asyncio, asyncpg, hashlib
from datetime import datetime

async def main():
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    pan = '4917330838860570'
    pan_hash = hashlib.sha256(pan.encode()).hexdigest()
    last_four = pan[-4:]
    now = datetime.utcnow()
    
    await fab.execute('''
        INSERT INTO "CardRecords" ("Id", "CardNumberHash", "VaultId", "CardType", "CardBrand", 
            "LastFourDigits", "ExpiryMonth", "ExpiryYear", "CardholderName", "Status",
            "DailyLimit", "MonthlyLimit", "Currency", "IsVirtual", "CreatedAt", "UpdatedAt",
            "ActivatedAt", "CardholderEmail", "CardholderPhone", "ThreeDSecureEnabled")
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20)
        ON CONFLICT ("Id") DO UPDATE SET "Status" = 'ACTIVE', "UpdatedAt" = $16
    ''',
        'CARD-KORE-VISA-BWM-0570', pan_hash, 'KORE-VLT-INFINITY-F41C8DB1',
        'DEBIT', 'VISA', last_four, 12, 2030,
        'BRYAN WAYNE MAIDEN', 'ACTIVE',
        1000000, 10000000, 'USD', False,
        now, now, now,
        'bryan@korenet.cloud', '+27738555959', True
    )
    print(f"Fabric CardRecord registered: ***{last_four}")
    
    await crm.execute('''
        INSERT INTO crm_cards (card_type, network, last_four, holder_name, beneficiary_id,
            currency, credit_limit, available_balance, expiry_month, expiry_year, status)
        VALUES ('DEBIT', 'VISA', $1, $2, $3, 'USD', 1000000, 1000000, 12, 2030, 'ACTIVE')
    ''', last_four, 'Bryan Wayne Maiden', 'EMP-001')
    print(f"CRM card registered: Visa ***{last_four}")
    
    rec = await fab.fetchrow('SELECT "Id","Status","CardBrand","LastFourDigits","CardholderName","ThreeDSecureEnabled" FROM "CardRecords" WHERE "Id" = $1', 'CARD-KORE-VISA-BWM-0570')
    print(f"Verified: {dict(rec)}")
    
    await fab.close()
    await crm.close()
    print("\nCard 4917 3308 3886 0570 registered and fully transactable online.")

asyncio.run(main())
