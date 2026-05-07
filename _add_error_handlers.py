import os, re

BASE = r'C:\Code\KoreNet\KoreNet\services'

ERROR_HANDLERS = '''

@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad Request", "message": str(e)}), 400

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not Found", "message": str(e)}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method Not Allowed", "message": str(e)}), 405

@app.errorhandler(500)
def internal_error(e):
    return jsonify({"error": "Internal Server Error", "message": "An unexpected error occurred"}), 500

'''

NEEDS_ERROR = [
    'admin-portal', 'aile-dashboard', 'auth-dashboard', 'bank-dashboard',
    'benjii-dashboard', 'command-dashboard', 'compliance-dashboard', 'dex-dashboard',
    'ecostress-lab', 'exchange-dashboard', 'gbcc-dashboard', 'governance-dashboard',
    'irr-dashboard', 'kip-dashboard', 'ledger-dashboard', 'lick-dashboard',
    'one-dashboard', 'overdraft-dashboard', 'sentinel-dashboard', 'settlements-dashboard',
    'superadmin-dashboard', 'swift-dashboard', 'treasury-dashboard', 'vault-dashboard',
]

patched = 0
skipped = 0

for svc in NEEDS_ERROR:
    app_py = os.path.join(BASE, svc, 'app.py')
    if not os.path.exists(app_py):
        print(f'  MISSING: {svc}/app.py')
        skipped += 1
        continue

    with open(app_py, 'r', encoding='utf-8') as f:
        content = f.read()

    # Skip if already has error handlers
    if '@app.errorhandler' in content:
        print(f'  SKIP (already has errorhandler): {svc}')
        skipped += 1
        continue

    # Insert before if __name__ == "__main__":
    if 'if __name__ == "__main__":' in content:
        content = content.replace(
            'if __name__ == "__main__":',
            ERROR_HANDLERS + 'if __name__ == "__main__":'
        )
    else:
        content += ERROR_HANDLERS

    with open(app_py, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f'  PATCHED: {svc}')
    patched += 1

print(f'\nTotal patched: {patched}, skipped: {skipped}')
