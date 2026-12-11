# -*- coding: utf-8 -*-
"""One-shot remediation: strip fabricated claims from *-dashboard/*-portal
Flask surfaces and replace them with truthful `unverified` panels.

Directive §3/§4/§8 remediation:
  - canned sub-pages ("module fully operational. LICK verified.") ->
    truth_panel.unverified_panel(...)
  - fabricated home TEMPLATE .main content -> static unverified panel listing
    the service's real endpoints
  - fake "LIVE" badges -> "UNVERIFIED"
  - static /health (status: healthy, tier: sovereign-production) ->
    process-liveness-only payload
  - static /health/ready -> process-scope readiness

Usage: python truth_remediation.py [--apply]
"""
from __future__ import annotations

import re
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "shared"))
import truth_panel  # noqa: E402

MARKERS = ("fully operational", "LICK verified", "Sovereign production", "99.99%")
BODY_RE = re.compile(r'body\s*=\s*"""(?P<body>.*?)"""', re.S)
TEMPLATE_RE = re.compile(r'^(?P<name>[A-Z_]*TEMPLATE)\s*=\s*"""(?P<tpl>.*?)(?P<end></html>\s*""")', re.S | re.M)
HEADER_TITLE_RE = re.compile(r'class="page-header">(.*?)<')
SVC_RE = re.compile(r'"service"\s*:\s*"([a-zA-Z0-9_-]+)"')
ROUTE_RE = re.compile(r'@app\.(?:route|get)\("([^"]+)"')


def find_main_bounds(tpl: str):
    """Return (start_inner, end_inner) of `<div class="main">` balanced block."""
    m = re.search(r'<div class="main">', tpl)
    if not m:
        return None
    i = m.end()
    depth = 1
    tag_re = re.compile(r'</?div[\s>]')
    for t in tag_re.finditer(tpl, i):
        tag = tpl[t.start():t.start() + 5]
        if tag.startswith("</"):
            depth -= 1
            if depth == 0:
                return i, t.start()
        else:
            depth += 1
    return None


def service_name(src: str, fallback: str) -> str:
    m = SVC_RE.search(src)
    return m.group(1) if m else fallback


def real_endpoints(src: str):
    out = []
    for r in ROUTE_RE.finditer(src):
        p = r.group(1)
        if p.startswith("/api") or p.startswith("/health"):
            out.append((p, "live service endpoint"))
    return out


def process_file(path: pathlib.Path, apply: bool, log: list):
    src = path.read_text(encoding="utf-8")
    svc = service_name(src, path.parent.name)
    changed = False

    # 1. canned sub-page bodies
    def body_sub(m):
        nonlocal changed
        b = m.group("body")
        if not any(k in b for k in MARKERS):
            return m.group(0)
        tm = HEADER_TITLE_RE.search(b)
        title = tm.group(1).strip() if tm else "Module"
        title = re.sub(r'<[^>]+>', "", title).strip() or "Module"
        changed = True
        return (
            "body = truth_panel.unverified_panel("
            f"{title!r}, service={svc!r}, "
            "dependency='module telemetry source (no upstream API wired)')"
        )

    src = BODY_RE.sub(body_sub, src)

    # 2. import truth_panel
    if "truth_panel" in src and "import truth_panel" not in src:
        if "from korenet_auth import" in src:
            src = src.replace(
                "from korenet_auth import register_auth  # noqa: E402",
                "from korenet_auth import register_auth  # noqa: E402\nimport truth_panel  # noqa: E402",
                1,
            )
        else:
            src = re.sub(
                r"(_sys\.path\.insert\(0, _shared\)\n)",
                r"\1import truth_panel  # noqa: E402\n",
                src,
                count=1,
            )
        changed = True

    # 3. home TEMPLATE .main content -> static unverified panel
    def tpl_sub(m):
        nonlocal changed
        name, tpl, end = m.group("name"), m.group("tpl"), m.group("end")
        if not any(k in tpl for k in MARKERS) and '<div class="main">' not in tpl:
            return m.group(0)
        bounds = find_main_bounds(tpl)
        if not bounds:
            return m.group(0)
        s, e = bounds
        inner = tpl[s:e]
        # only replace when inner contains fabricated claims or fetch-free
        # static dashboards; keep if inner already runs live fetches
        has_markers = any(k in inner for k in MARKERS) or re.search(
            r'class="value', inner)
        if not has_markers:
            return m.group(0)
        eps = real_endpoints(src)
        panel = truth_panel.unverified_panel(
            f"{svc} — dashboard",
            service=svc,
            dependency="wired telemetry source",
            endpoints=eps or None,
        )
        tpl = tpl[:s] + "\n" + panel + tpl[e:]
        tpl = tpl.replace('<span class="live">LIVE</span>',
                          '<span class="live" style="color:#fbbf24">UNVERIFIED</span>')
        changed = True
        return f"{name} = \"\"\"{tpl}{end}"

    src = TEMPLATE_RE.sub(tpl_sub, src)

    # also fix LIVE badge in PAGE_TEMPLATE shell
    src = src.replace('<span class="live">LIVE</span>',
                      '<span class="live" style="color:#fbbf24">UNVERIFIED</span>')

    # 4. static /health -> process liveness
    def health_sub(m):
        nonlocal changed
        body = m.group(0)
        if '"healthy"' not in body:
            return body
        if re.search(r'\w+\(', body.split("jsonify", 1)[1]):  # computed health — keep
            log.append(f"{path.parent.name}: /health computes values — left for review")
            return body
        changed = True
        return (f'def health():\n    return jsonify(truth_panel.process_health({svc!r}))')

    src = re.sub(
        r'def health\(\):\s*\n\s+return jsonify\(\s*\{[^{}]*\}\s*\)',
        health_sub, src,
    )

    # 5. static /health/ready -> process-scope readiness
    def ready_sub(m):
        nonlocal changed
        body = m.group(0)
        if re.search(r'\w+\(', body.split("jsonify", 1)[1]):
            return body
        changed = True
        return (
            'def ready():\n    return jsonify({"status": "ready", '
            f'"service": {svc!r}, "scope": "process_only", '
            '"checks": {}, "blocked": None})'
        )

    src = re.sub(
        r'def ready\(\):\s*\n\s+return jsonify\(\s*\{[^{}]*\}\s*\)',
        ready_sub, src,
    )

    return src if changed else None


def main():
    apply = "--apply" in sys.argv
    log: list = []
    touched = []
    for app in sorted(ROOT.glob("*/app.py")):
        src = app.read_text(encoding="utf-8", errors="replace")
        if not any(k in src for k in MARKERS + ('"healthy"', '"ready"')):
            continue
        new = process_file(app, apply, log)
        if new is not None and new != src:
            touched.append(str(app.relative_to(ROOT)))
            if apply:
                app.write_text(new, encoding="utf-8")
    print("TOUCHED:" if apply else "WOULD TOUCH:")
    for t in touched:
        print("  ", t)
    print("NOTES:")
    for n in log:
        print("  ", n)


if __name__ == "__main__":
    main()
