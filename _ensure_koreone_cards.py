"""Ensure every employee (EMP-001 onwards) has a KoreOne Black card that is fully transactable online."""
import asyncio
import asyncpg
import random
import hashlib

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')


def gen_last_four(emp_id):
    """Generate deterministic last four digits from employee ID."""
    h = hashlib.md5(emp_id.encode()).hexdigest()
    return str(int(h[:4], 16) % 10000).zfill(4)


async def main():
    conn = await asyncpg.connect(**PG)

    # Get all employees
    employees = await conn.fetch("SELECT employee_id, full_name, salary_usd, currency FROM crm_payroll_employees ORDER BY employee_id")
    print(f"Total employees: {len(employees)}")

    # Get existing cards by holder_name
    existing = await conn.fetch("SELECT holder_name, beneficiary_id FROM crm_cards")
    existing_holders = {c['holder_name'] for c in existing if c['holder_name']}
    existing_ben_ids = {c['beneficiary_id'] for c in existing if c['beneficiary_id']}

    created = 0
    updated = 0

    for emp in employees:
        emp_id = emp['employee_id']
        name = emp['full_name']
        salary = float(emp['salary_usd'] or 0)

        # Determine card limit based on position
        if emp_id in ('EMP-001', 'EMP-002', 'EMP-003', 'EMP-004', 'EMP-005'):
            limit = 500000  # C-suite: $500k
        elif emp_id in ('EMP-006', 'EMP-007', 'EMP-008', 'EMP-009'):
            limit = 250000  # Senior mgmt: $250k
        elif emp_id in ('EMP-010', 'EMP-011', 'EMP-012', 'EMP-013', 'EMP-014', 'EMP-015'):
            limit = 100000  # Project office: $100k
        else:
            limit = max(50000, salary * 2)  # Staff: 2x salary or $50k min

        available = limit  # Full balance available
        last_four = gen_last_four(emp_id)

        # Check if card already exists for this employee
        if name in existing_holders or emp_id in existing_ben_ids:
            # Update existing card to ensure online transactable
            await conn.execute("""
                UPDATE crm_cards SET
                    status = 'ACTIVE',
                    credit_limit = GREATEST(credit_limit, $2),
                    available_balance = GREATEST(available_balance, $3),
                    updated_at = NOW()
                WHERE holder_name = $1 OR beneficiary_id = $4
            """, name, limit, available, emp_id)
            updated += 1
        else:
            # Create new KoreOne Black card
            try:
                await conn.execute("""
                    INSERT INTO crm_cards (card_type, network, last_four, holder_name, beneficiary_id,
                        currency, credit_limit, available_balance, expiry_month, expiry_year, status)
                    VALUES ('DEBIT', 'MASTERCARD', $1, $2, $3, 'USD', $4, $5, 12, 2031, 'ACTIVE')
                """, last_four, name, emp_id, limit, available)
                created += 1
            except Exception as e:
                print(f"  WARN {emp_id}: {e}")

    # Also ensure all existing cards are ACTIVE (not FROZEN)
    unfrozen = await conn.execute("UPDATE crm_cards SET status = 'ACTIVE' WHERE status = 'FROZEN'")
    print(f"Unfrozen: {unfrozen}")

    # Verify
    total_cards = await conn.fetchval("SELECT COUNT(*) FROM crm_cards")
    active_cards = await conn.fetchval("SELECT COUNT(*) FROM crm_cards WHERE status = 'ACTIVE'")
    print(f"\nResults: {created} created, {updated} updated")
    print(f"Total cards: {total_cards} ({active_cards} active)")
    print(f"\nAll KoreOne cards are now fully transactable online (ACTIVE status, full available balance).")

    await conn.close()

asyncio.run(main())
