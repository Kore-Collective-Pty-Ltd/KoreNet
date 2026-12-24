import os, json, hashlib, datetime, glob

out = {'scannedAtUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'documents': [], 'homeEvidence': []}
docroot = r'C:/Users/BryanMaiden/Documents'
if os.path.isdir(docroot):
    for fp in glob.glob(docroot + '/**/*', recursive=True):
        low = fp.lower()
        if os.path.isfile(fp) and any(k in low for k in ('korenet', 'pop', 'standardbank', 'bank', 'usettl', 'ncd', 'evidence', 'omega', 'card', 'settle')):
            try:
                st = os.stat(fp)
                h = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
                out['documents'].append({'file': fp.replace('\\', '/'), 'bytes': st.st_size,
                                         'mtimeUtc': datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat(),
                                         'sha256': h})
            except Exception as e:
                out['documents'].append({'file': fp, 'error': str(e)})

home = r'C:/Users/BryanMaiden'
pats = ['*manifest*', '*omega*', '*777*', '*ncd*', '*usettl*', '*sent*transfer*', '*golive*', '*evidence*']
seen = set()
for pat in pats:
    for fp in glob.glob(home + '/' + pat):
        if fp in seen or not os.path.isfile(fp):
            continue
        seen.add(fp)
        try:
            st = os.stat(fp)
            out['homeEvidence'].append({'file': fp.replace('\\', '/'), 'bytes': st.st_size,
                                        'mtimeUtc': datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat()})
        except Exception as e:
            out['homeEvidence'].append({'file': fp, 'error': str(e)})

dst = r'C:/Users/BryanMaiden/source/repos/Kore-Collective-Pty-Ltd/KoreNet/deliverables/omega-777-v1.4/_t6_local_evidence.json'
json.dump(out, open(dst, 'w'), indent=2)
print('documents:', len(out['documents']), 'homeEvidence:', len(out['homeEvidence']))
for d in out['documents'][:25]:
    print(d.get('file'), d.get('bytes'))
