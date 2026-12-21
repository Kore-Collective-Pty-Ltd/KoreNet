import subprocess, json

MISSING_SAS = [
    "korenet-benjii-frontend",
    "korenet-fabric-data",
    "korenet-korenet-api",
    "korenet-quest",
    "korenet-settlement-authority",
    "korenet-ual",
    "koreone-card-issuance",
    "ledger-truth",
    "sa-payment-visibility",
    "treasury-assert",
]

created = 0
errors = 0

for sa_name in MISSING_SAS:
    sa = {
        "apiVersion": "v1",
        "kind": "ServiceAccount",
        "metadata": {"name": sa_name, "namespace": "default"}
    }
    r = subprocess.run(
        ["kubectl.exe", "-n", "default", "apply", "-f", "-"],
        input=json.dumps(sa), capture_output=True, text=True
    )
    if r.returncode == 0:
        print(f"Created SA: {sa_name}")
        created += 1
    else:
        print(f"ERROR creating SA {sa_name}: {r.stderr.strip()}")
        errors += 1

print(f"\nSummary: {created} created, {errors} errors")

# Also check korenet namespace
print("\nChecking korenet namespace...")
r = subprocess.run(['kubectl.exe','get','deployment','-n','korenet','-o','json'], capture_output=True, text=True)
items = json.loads(r.stdout)['items']
sa_names = set()
for item in items:
    sa = item.get('spec',{}).get('template',{}).get('spec',{}).get('serviceAccountName','')
    if sa and sa != 'default':
        sa_names.add(sa)

r2 = subprocess.run(['kubectl.exe','get','serviceaccount','-n','korenet','-o','json'], capture_output=True, text=True)
existing_sas = {i['metadata']['name'] for i in json.loads(r2.stdout)['items']}
missing_korenet = sa_names - existing_sas
print(f"Missing SAs in korenet ns: {len(missing_korenet)}")
for s in sorted(missing_korenet):
    print(f"  {s}")

for sa_name in missing_korenet:
    sa = {
        "apiVersion": "v1",
        "kind": "ServiceAccount",
        "metadata": {"name": sa_name, "namespace": "korenet"}
    }
    r = subprocess.run(
        ["kubectl.exe", "-n", "korenet", "apply", "-f", "-"],
        input=json.dumps(sa), capture_output=True, text=True
    )
    if r.returncode == 0:
        print(f"  Created SA: {sa_name}")
    else:
        print(f"  ERROR: {r.stderr.strip()}")
