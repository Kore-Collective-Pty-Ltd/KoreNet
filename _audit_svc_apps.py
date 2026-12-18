import os, re

BASE = r'C:\Code\KoreNet\KoreNet\services'
issues = {}

for svc in sorted(os.listdir(BASE)):
    app_py = os.path.join(BASE, svc, 'app.py')
    if not os.path.exists(app_py):
        continue
    with open(app_py, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()

    problems = []

    has_hardcoded_url = bool(re.search(r'http://(?!localhost|127\.0\.0\.1)[a-zA-Z0-9.-]+/api', content))
    if has_hardcoded_url:
        problems.append('hardcoded API URL')

    has_health = bool(re.search(r'/health|/healthz|/ping', content))
    if not has_health:
        problems.append('no health endpoint')

    has_error_handling = bool(re.search(r'try:|except\s+|@app.errorhandler|abort\(', content))
    if not has_error_handling:
        problems.append('no error handling')

    if problems:
        issues[svc] = problems

if issues:
    print('Issues in %d services:' % len(issues))
    for svc, probs in issues.items():
        print('  %s: %s' % (svc, ', '.join(probs)))
else:
    print('All services pass: health endpoint + error handling checks')
