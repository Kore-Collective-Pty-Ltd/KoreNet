import subprocess

portals = [
  'admin-portal','aile-dashboard','auth-dashboard','bank-dashboard','banking-portal',
  'benjii-dashboard','command-dashboard','compliance-dashboard','crm-portal','customer-portal',
  'dex-dashboard','exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard',
  'kip-dashboard','ledger-dashboard','lick-dashboard','ncd-portal','onboarding-portal',
  'one-dashboard','overdraft-dashboard','sentinel-dashboard','settlements-dashboard',
  'superadmin-dashboard','swift-dashboard','treasury-dashboard','vault-dashboard','verification-portal'
]

missing = []
for p in portals:
    r = subprocess.run(
        f'az acr repository show-tags --name korenetsacr --repository {p} -o tsv 2>&1',
        shell=True, capture_output=True, encoding='utf-8', errors='replace'
    )
    if '77.7.38' in r.stdout:
        print(f'OK:      {p}')
    else:
        missing.append(p)
        print(f'MISSING: {p}  (tags: {r.stdout.strip()[:60]})')

print(f'\nSummary: {len(portals)-len(missing)}/29 present, {len(missing)} missing: {missing}')
