import re

checks = [
    ('services/ncd-portal/app.py', [
        'include_archived',
        '_is_archived',
        'def api_archive_instrument',
        'def api_unarchive_instrument',
        'archiveInstrument',
        'toggleArchiveView',
        'Show Archive',
        'NOT_FOUND.*public registry',
    ]),
    ('services/crm-portal/app.py', [
        'include_archived',
        'is_archived',
        'def archive_instrument',
        'def unarchive_instrument',
        'ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS is_archived',
    ]),
    ('services/crm-portal/templates/index.html', [
        'toggleInstrumentArchive',
        'crmArchiveInstrument',
        'crmUnarchiveInstrument',
        'Show Archive',
        '_insShowArchive',
        'ARCHIVED',
    ]),
]

all_ok = True
for path, patterns in checks:
    with open(path, encoding='utf-8', errors='replace') as f:
        content = f.read()
    print(path + ':')
    for p in patterns:
        found = bool(re.search(p, content))
        status = 'OK' if found else 'MISSING'
        if not found:
            all_ok = False
        print(f'  {status}  {p}')

print()
print('ALL OK' if all_ok else 'SOME MISSING - check above')
