"""KoreNet Universal Library exporter — §58 machine-readable libraries.

Fetches GET {base}/api/library/export from a running UniversalOnboarding.Module
and writes each §58 library view to library/*.json:

    korenet_universal_library.json        (objects + relationships)
    korenet_products|modules|features|addons.json
    korenet_financial|central_bank|national_payments|regulatory|
        sovereign|securities|enterprise|industry_library.json
    korenet_party_types|templates|roles.json
    kore_academy_courses|specialties|certifications|exams.json
    korenet_connectors|workflows|runbooks|playbooks|policies|controls.json
    korenet_dashboards|data_objects|country_packs|regulatory_packs|questions.json

Usage:
    python Scripts/export_universal_library.py [--base http://localhost:5000]
                                               [--actor export@korenet]
                                               [--out library]

The API is the single source of truth — this script never fabricates state;
it only materialises what the service returns.
"""

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# export bundle key -> output filename (bundle keys already use §58 names)
BUNDLE_MAP = {
    "korenet_universal_library": "korenet_universal_library.json",
    "korenet_products": "korenet_products.json",
    "korenet_modules": "korenet_modules.json",
    "korenet_features": "korenet_features.json",
    "korenet_addons": "korenet_addons.json",
    "korenet_financial_library": "korenet_financial_library.json",
    "korenet_central_bank_library": "korenet_central_bank_library.json",
    "korenet_national_payments_library": "korenet_national_payments_library.json",
    "korenet_regulatory_library": "korenet_regulatory_library.json",
    "korenet_sovereign_library": "korenet_sovereign_library.json",
    "korenet_securities_library": "korenet_securities_library.json",
    "korenet_enterprise_library": "korenet_enterprise_library.json",
    "korenet_industry_library": "korenet_industry_library.json",
    "korenet_party_types": "korenet_party_types.json",
    "korenet_templates": "korenet_templates.json",
    "korenet_roles": "korenet_roles.json",
    "kore_academy_courses": "kore_academy_courses.json",
    "kore_academy_specialties": "kore_academy_specialties.json",
    "kore_academy_certifications": "kore_academy_certifications.json",
    "kore_academy_exams": "kore_academy_exams.json",
    "korenet_connectors": "korenet_connectors.json",
    "korenet_workflows": "korenet_workflows.json",
    "korenet_runbooks": "korenet_runbooks.json",
    "korenet_playbooks": "korenet_playbooks.json",
    "korenet_policies": "korenet_policies.json",
    "korenet_controls": "korenet_controls.json",
    "korenet_dashboards": "korenet_dashboards.json",
    "korenet_data_objects": "korenet_data_objects.json",
    "korenet_country_packs": "korenet_country_packs.json",
    "korenet_regulatory_packs": "korenet_regulatory_packs.json",
    "korenet_questions": "korenet_questions.json",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Export the KoreNet Universal Library (§58).")
    ap.add_argument("--base", default=os.environ.get("ONBOARDING_BASE", "http://localhost:5000"),
                    help="UniversalOnboarding.Module base URL (env ONBOARDING_BASE).")
    ap.add_argument("--actor", default=os.environ.get("KORE_ACTOR", "export:universal-library"),
                    help="X-Kore-Actor header value.")
    ap.add_argument("--out", default=os.path.join(ROOT, "library"),
                    help="Output directory for the §58 JSON files.")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    url = args.base.rstrip("/") + "/api/library/export"
    req = urllib.request.Request(url, headers={"X-Kore-Actor": args.actor,
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            bundle = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        print(f"export failed: cannot reach {url} — {exc}", file=sys.stderr)
        return 2

    os.makedirs(args.out, exist_ok=True)
    meta = {
        "schema": bundle.get("schema"),
        "generated": bundle.get("generated"),
        "exportedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": url,
    }

    written = []
    for key, filename in BUNDLE_MAP.items():
        if key not in bundle:
            print(f"warning: bundle missing '{key}' — skipped", file=sys.stderr)
            continue
        payload = {"_meta": meta, "library": key, "items": bundle[key]} \
            if key != "korenet_universal_library" else \
            {"_meta": meta, **bundle[key]}
        path = os.path.join(args.out, filename)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
        count = len(bundle[key]) if isinstance(bundle[key], list) else \
            len(bundle[key].get("objects", []))
        written.append((filename, count))

    for name, count in written:
        print(f"  {name}: {count} objects")
    print(f"exported {len(written)} libraries -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
