# -*- coding: utf-8 -*-
"""Scan top-level *.Module and services/* / src/* dirs; classify persistence posture.

PERSISTED   : module contains EF/Npgsql/Dapper/SqlClient/psycopg2 persistence code
FILE_BASED  : no DB persistence, but writes files (json/jsonl/sqlite)
IN_MEMORY   : no DB/file persistence; state held in process collections
NO_STATE    : no persistence signals found at all
"""
import os, re, json

ROOT = r'C:\Code\KoreNetFinal\KoreNet'
SKIP = {'.git', '.stubs', '.buildctx-edge', 'bin', 'obj', 'node_modules', '.vs',
        'TestResults', 'packages', '.cursor', 'docs', 'Documentation',
        'OMEGAFINAL-LIBRARY', '.github', 'Infrastructure', 'helm', 'k8s',
        'tests', 'Tests', 'test'}
EXTS = {'.cs', '.py', '.ts', '.js'}

PERSIST = re.compile(
    r'DbContext|DbSet|UseNpgsql|Npgsql|SqlConnection|SqlCommand|Dapper|'
    r'DbConnection|psycopg2|sqlalchemy|asyncpg|pyodbc|Microsoft\.Data\.SqlClient',
    re.IGNORECASE)
SQLITE = re.compile(r'sqlite3|\.db\b|\.sqlite', re.IGNORECASE)
FILEWR = re.compile(r'File\.Write|File\.Append|StreamWriter|\.jsonl|json\.dump|'
                    r'open\([^)]*[\'"][wa]', re.IGNORECASE)
MEM = re.compile(
    r'ConcurrentDictionary|ConcurrentBag|ConcurrentQueue|'
    r'UseInMemoryDatabase|InMemoryStore|InMemoryRepository|'
    r'static\s+(readonly\s+)?(Dictionary|List|HashSet|Queue)|'
    r'_\w+\s*=\s*\[\]|_\w+\s*=\s*\{\}|self\._\w+\s*=\s*dict\(\)|'
    r'self\._\w+\s*=\s*list\(\)|self\._\w+\s*=\s*\{\}',
    re.IGNORECASE)

def iter_files(d):
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = [x for x in dirnames if x not in SKIP]
        for f in filenames:
            if os.path.splitext(f)[1] in EXTS:
                yield os.path.join(dirpath, f)

def scan_dir(d):
    hits = {'persist': 0, 'sqlite': 0, 'file': 0, 'mem': 0, 'files_mem': []}
    for fp in iter_files(d):
        try:
            txt = open(fp, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        if PERSIST.search(txt):
            hits['persist'] += 1
        if SQLITE.search(txt):
            hits['sqlite'] += 1
        if FILEWR.search(txt):
            hits['file'] += 1
        if MEM.search(txt):
            hits['mem'] += 1
            if len(hits['files_mem']) < 8:
                hits['files_mem'].append(os.path.relpath(fp, ROOT))
    return hits

def classify(h):
    if h['persist']:
        return 'PERSISTED'
    if h['sqlite'] or h['file']:
        return 'FILE_OR_SQLITE_ONLY'
    if h['mem']:
        return 'IN_MEMORY_ONLY'
    return 'NO_STATE_SIGNALS'

results = {}
entries = [d for d in os.listdir(ROOT)
           if os.path.isdir(os.path.join(ROOT, d)) and d.endswith('.Module')]
targets = [(d, os.path.join(ROOT, d)) for d in sorted(entries)]
for top in ('services', 'src'):
    tp = os.path.join(ROOT, top)
    if os.path.isdir(tp):
        for sub in sorted(os.listdir(tp)):
            sp = os.path.join(tp, sub)
            if os.path.isdir(sp):
                targets.append((f'{top}/{sub}', sp))

for name, path in targets:
    h = scan_dir(path)
    results[name] = {'class': classify(h), **{k: h[k] for k in ('persist', 'sqlite', 'file', 'mem')},
                     'mem_files': h['files_mem']}

summary = {}
for name, r in results.items():
    summary.setdefault(r['class'], []).append(name)

print('=== SUMMARY ===')
for cls in ('IN_MEMORY_ONLY', 'FILE_OR_SQLITE_ONLY', 'NO_STATE_SIGNALS', 'PERSISTED'):
    names = summary.get(cls, [])
    print(f'\n{cls} ({len(names)}):')
    for n in names:
        r = results[n]
        extra = f"  [mem={r['mem']}]"
        print(f'  {n}{extra}')

out = os.path.join(ROOT, 'Scripts', 'inmemory_scan_results.json')
json.dump(results, open(out, 'w'), indent=1)
print(f'\nFull results: {out}')
