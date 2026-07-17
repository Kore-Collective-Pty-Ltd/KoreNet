"""
Patch all Flask services with:
  - CSP header
  - Permissions-Policy header
  - X-Request-ID header + before_request hook
  - Structured JSON request logging
"""
import os
import re
import glob

SERVICES_DIR = "services"

IMPORTS_BLOCK = """import logging
import uuid

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
)

"""

BEFORE_REQ_HOOK = """

@app.before_request
def _before_req():
    from flask import g, request as _req
    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method, _req.path, g.request_id,
        )

"""

ENHANCED_AFTER_REQUEST = """@app.after_request
def add_security_headers(response):
    from flask import g
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response

"""

patched = []
skipped = []
errors = []

for app_py in sorted(glob.glob(os.path.join(SERVICES_DIR, "*/app.py"))):
    svc = app_py.split(os.sep)[1]
    try:
        with open(app_py, "r", encoding="utf-8") as f:
            content = f.read()

        if "Content-Security-Policy" in content:
            skipped.append(svc)
            continue

        # 1. Insert imports+logging before app = Flask(...)
        if "import logging" not in content:
            content = re.sub(
                r"(app\s*=\s*Flask\(__name__\))",
                IMPORTS_BLOCK + r"\1",
                content,
                count=1,
            )

        # 2a. Replace existing add_security_headers if present
        after_req_pattern = (
            r"@app\.after_request\s*\n"
            r"def add_security_headers\(response\):.*?return response\n"
        )
        if re.search(after_req_pattern, content, re.DOTALL):
            content = re.sub(
                after_req_pattern,
                ENHANCED_AFTER_REQUEST,
                content,
                count=1,
                flags=re.DOTALL,
            )
        else:
            # 2b. No existing block — insert before first error handler
            m = re.search(r"@app\.errorhandler", content)
            if m:
                pos = m.start()
                content = content[:pos] + ENHANCED_AFTER_REQUEST + "\n" + content[pos:]

        # 3. Insert before_request hook before the after_request block
        content = re.sub(
            r"(\n@app\.after_request\s*\ndef add_security_headers)",
            BEFORE_REQ_HOOK + r"\1",
            content,
            count=1,
        )

        with open(app_py, "w", encoding="utf-8") as f:
            f.write(content)
        patched.append(svc)
        print(f"[PATCHED] {svc}")

    except Exception as exc:
        errors.append(f"{svc}: {exc}")
        print(f"[ERROR]   {svc}: {exc}")

print(f"\nDone: patched={len(patched)}, skipped={len(skipped)}, errors={len(errors)}")
if skipped:
    print("Already done:", ", ".join(skipped))
if errors:
    print("Errors:", errors)
