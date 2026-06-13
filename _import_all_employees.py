"""Import all 232 employees from extracted payroll evidence into crm_payroll_employees."""
import asyncio
import asyncpg
import json
import os

PG = dict(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    user='bryanadmin',
    password='S!exy!@#12345',
    database='korenet_crm',
    ssl='require'
)

# BIC to bank name mapping
BIC_BANK = {
    'FIRNZAJJ': 'First National Bank', 'SBZAZAJJ': 'Standard Bank', 'ABSAZAJJ': 'ABSA Bank',
    'NEDSZAJJ': 'Nedbank', 'IVESZAJJ': 'Investec', 'CABLZAJJ': 'Capitec Bank',
    'RMHAZAJJ': 'Rand Merchant Bank', 'AFRCZAJJ': 'African Bank', 'ZERMZAJJ': 'Zero Bank (SA)',
    'CBZAZAJJXXX': 'Commercial Bank ZA', 'CBZAZAJJ': 'Commercial Bank ZA',
    'TRWIGB2LXXX': 'Wise (UK)', 'TRWIGB2L': 'Wise (UK)',
    'TRWIUS35XXX': 'Wise (US)', 'TRWIUS35': 'Wise (US)', 'TRWIBEB1XXX': 'Wise (EU)',
    'CHASUS33XXX': 'JPMorgan Chase', 'CHASUS33': 'JPMorgan Chase',
    'WHITUS44XXX': 'Wise (US)', 'CITIUS33': 'Citibank', 'CITIUS33XXX': 'Citibank',
    'MIDLGB22': 'HSBC UK', 'BARCGB22': 'Barclays',
    'TDOMCATTTOR': 'TD Bank Canada', 'CMFGUS33': 'Community Federal',
    'FLOCUS32': 'Florida Credit Union', 'EFCUUS33XXX': 'Educational FCU',
    'BUKBGB22XXX': 'Barclays UK', 'LEADUS42': 'Lead Bank',
    'BOFAUS3N': 'Bank of America', 'WFBIUS6S': 'Wells Fargo',
}


async def main():
    with open('/tmp/_all_employees_extracted.json') as f:
        employees = json.load(f)

    conn = await asyncpg.connect(**PG)
    print(f"Connected. Importing {len(employees)} employees...")

    # Get existing
    existing = await conn.fetch("SELECT employee_id FROM crm_payroll_employees")
    existing_ids = {r['employee_id'] for r in existing}
    print(f"Existing in DB: {len(existing_ids)}")

    inserted = 0
    updated = 0

    for emp in employees:
        emp_id = emp['employee_id']
        name = emp['full_name']
        account = emp.get('account_number', '')
        bic = emp.get('bic', '').rstrip('X').rstrip('X').rstrip('X')  # normalize
        bic_full = emp.get('bic', '')
        currency = emp.get('currency', 'ZAR')
        email = emp.get('email', '')
        salary = emp.get('salary', 0)

        # Determine position/department from employee ID range
        if emp_id in ('EMP-001', 'EMP-002', 'EMP-003', 'EMP-004', 'EMP-005'):
            position = 'C-Suite Executive'
            department = 'Executive'
        elif emp_id in ('EMP-006', 'EMP-007', 'EMP-008', 'EMP-009'):
            position = 'Senior Management'
            department = 'Management'
        elif emp_id in ('EMP-010', 'EMP-011', 'EMP-012', 'EMP-013', 'EMP-014', 'EMP-015'):
            position = 'Project Office'
            department = 'Operations'
        else:
            position = 'Operations Staff'
            department = 'Operations'

        bank_name = BIC_BANK.get(bic_full, BIC_BANK.get(bic, f'Bank ({bic_full[:4]})'))

        if emp_id in existing_ids:
            # Update with banking details
            await conn.execute("""
                UPDATE crm_payroll_employees SET
                    account_number = COALESCE(NULLIF($2, ''), account_number),
                    bank_name = COALESCE(NULLIF($3, ''), bank_name),
                    swift_bic = COALESCE(NULLIF($4, ''), swift_bic),
                    email = COALESCE(NULLIF($5, ''), email),
                    salary_usd = CASE WHEN $6 > salary_usd THEN $6 ELSE salary_usd END,
                    currency = $7,
                    status = 'ACTIVE',
                    updated_at = NOW()
                WHERE employee_id = $1
            """, emp_id, account, bank_name, bic_full, email, salary, currency)
            updated += 1
        else:
            # Insert new
            try:
                await conn.execute("""
                    INSERT INTO crm_payroll_employees
                        (employee_id, full_name, position, department, salary_usd, currency,
                         email, account_number, bank_name, swift_bic, status)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'ACTIVE')
                    ON CONFLICT (employee_id) DO UPDATE SET
                        account_number = COALESCE(NULLIF(EXCLUDED.account_number, ''), crm_payroll_employees.account_number),
                        bank_name = COALESCE(NULLIF(EXCLUDED.bank_name, ''), crm_payroll_employees.bank_name),
                        swift_bic = COALESCE(NULLIF(EXCLUDED.swift_bic, ''), crm_payroll_employees.swift_bic),
                        status = 'ACTIVE',
                        updated_at = NOW()
                """, emp_id, name, position, department, salary, currency,
                    email, account, bank_name, bic_full)
                inserted += 1
            except Exception as e:
                print(f"  ERROR {emp_id}: {e}")

    # Final count
    total = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_employees")
    active = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_employees WHERE status = 'ACTIVE'")
    with_bank = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_employees WHERE account_number IS NOT NULL AND account_number != ''")

    print(f"\nResults:")
    print(f"  Inserted: {inserted}")
    print(f"  Updated: {updated}")
    print(f"  Total employees now: {total}")
    print(f"  Active: {active}")
    print(f"  With banking details: {with_bank}")

    await conn.close()
    print("\n✓ Payroll import complete.")

asyncio.run(main())
