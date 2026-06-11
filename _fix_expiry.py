import asyncio, asyncpg

async def main():
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    await fab.execute('UPDATE "CardRecords" SET "ExpiryMonth" = 7, "ExpiryYear" = 2032, "UpdatedAt" = NOW() WHERE "Id" = $1', 'CARD-KORE-VISA-BWM-0570')
    print("Updated expiry to 07/2032")
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    await crm.execute("UPDATE crm_cards SET expiry_month = 7, expiry_year = 2032 WHERE last_four = '0570' AND holder_name = 'Bryan Wayne Maiden'")
    print("CRM updated too")
    await fab.close()
    await crm.close()

asyncio.run(main())
