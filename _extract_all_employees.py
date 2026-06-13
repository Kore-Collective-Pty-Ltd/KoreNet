"""Extract all unique employees from ALL payroll evidence runs."""
import os
import json

base = r'C:\Code\KoreNetFinal\KoreNet\deployments\sovereign_evidence\emergency_payroll'
employees = {}  # keyed by beneficiaryId

for run_dir in sorted(os.listdir(base)):
    payments_dir = os.path.join(base, run_dir, 'payments')
    if not os.path.isdir(payments_dir):
        continue
    for pay_dir in os.listdir(payments_dir):
        rec_file = os.path.join(payments_dir, pay_dir, 'payment_record.json')
        if not os.path.isfile(rec_file):
            continue
        try:
            with open(rec_file) as f:
                rec = json.load(f)
            snap = rec.get('crmSnapshot', {})
            emp_id = snap.get('beneficiaryId', '')
            if emp_id and emp_id.startswith('EMP-'):
                if emp_id not in employees:
                    employees[emp_id] = {
                        'employee_id': emp_id,
                        'full_name': snap.get('holder', ''),
                        'account_number': snap.get('account', ''),
                        'bic': snap.get('bic', ''),
                        'currency': snap.get('currency', 'ZAR'),
                        'email': snap.get('email', ''),
                        'salary': snap.get('amount', 0),
                    }
                else:
                    # Update with latest data
                    if snap.get('amount', 0) > 0:
                        employees[emp_id]['salary'] = snap.get('amount', 0)
                    if snap.get('account'):
                        employees[emp_id]['account_number'] = snap.get('account', '')
                    if snap.get('bic'):
                        employees[emp_id]['bic'] = snap.get('bic', '')
                    if snap.get('email'):
                        employees[emp_id]['email'] = snap.get('email', '')
        except:
            pass

print(f'Total unique employees from all payroll runs: {len(employees)}')

# Write to JSON for import
with open('_all_employees_extracted.json', 'w') as f:
    json.dump(list(employees.values()), f, indent=2, default=str)
print(f'Written to _all_employees_extracted.json')

# Show all
for emp in sorted(employees.values(), key=lambda x: x['employee_id']):
    print(f"  {emp['employee_id']:12s} {emp['full_name']:30s} {emp['account_number']:15s} {emp['bic']:12s} {emp['currency']} {emp['email']}")
