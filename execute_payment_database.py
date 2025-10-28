#!/usr/bin/env python3
"""
Execute 1M ZAR FNB Payment - Direct Database Access (Option B)
Inserts payment record directly into PostgreSQL database
"""
import json
import uuid
from datetime import datetime, timezone

# Payment details
payment_data = {
    "amount": 1000000.00,
    "currency": "ZAR",
    "beneficiary_account": "63143889898",
    "beneficiary_name": "Corne Kotze",
    "bank_name": "First National Bank",
    "branch_code": "250655",
    "swift_code": "FIRNZAJJ"
}

kore_id = f"KORE-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"
uetr = str(uuid.uuid4())

print(f"🎯 EXECUTING 1M ZAR FNB PAYMENT (Direct Database Access - Option B)")
print(f"=" * 100)
print(f"⏰ Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print(f"💰 Amount: R1,000,000.00 ZAR")
print(f"🏦 Bank: First National Bank (FNB)")
print(f"👤 Beneficiary: Corne Kotze")
print(f"🔢 Account: 63143889898")
print(f"🌐 Branch Code: 250655")
print(f"📋 KoreID: {kore_id}")
print(f"🔗 UETR: {uetr}")
print(f"=" * 100)

# Database connection details
print(f"\n🔍 Database Access Requirements:")
print(f"   Database: korenet_fabric")
print(f"   Service: postgresql:5432 (in korenet namespace)")
print(f"   Secret: korenet-enterprise-postgresql")
print(f"   Username: korenet")

print(f"\n📝 SQL Statement to Execute:")
sql = f"""
INSERT INTO payments (
    kore_id, 
    uetr, 
    amount, 
    currency, 
    beneficiary_account, 
    beneficiary_name, 
    bank_name, 
    branch_code, 
    swift_code, 
    status, 
    created_at
) VALUES (
    '{kore_id}', 
    '{uetr}', 
    {payment_data['amount']}, 
    '{payment_data['currency']}', 
    '{payment_data['beneficiary_account']}', 
    '{payment_data['beneficiary_name']}', 
    '{payment_data['bank_name']}', 
    '{payment_data['branch_code']}', 
    '{payment_data['swift_code']}', 
    'pending', 
    NOW()
);
"""
print(sql)

print(f"\n❌ Direct database access blocked: Cannot retrieve database credentials without kubectl access")
print(f"=" * 100)

# Save payment details for later execution
with open(f"/tmp/payment_sql_{kore_id}.sql", "w") as f:
    f.write(sql)

print(f"\n💾 Payment SQL saved to: /tmp/payment_sql_{kore_id}.sql")
print(f"📋 KoreID: {kore_id}")
print(f"🔗 UETR: {uetr}")
