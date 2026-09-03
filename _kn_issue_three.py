#!/usr/bin/env python3
"""Surgical KoreID issuance for THREE onboarding users only.

Mints the sovereign identity chain (KoreID -> biometric -> passport -> eSIM)
for exactly the three new HUMAN_USER subjects, using the live KoreIDService
(same claim structure as Scripts/issue_fleet_koreids.py). Idempotent: any slug
that already has an ACTIVE KoreID is skipped. Never touches any other identity.

Usage:
  python kn_issue_three.py --check   # report only, issue nothing
  python kn_issue_three.py --apply   # issue missing identities
"""
from __future__ import annotations
import argparse, json
from korenet_infrastructure.sovereign.koreid_service import KoreIDService

USER_CLASS = "HUMAN_USER"
BIO_CLASS = "BIOMETRIC"
PASS_CLASS = "PASSPORT"
ESIM_CLASS = "ESIM"

PEOPLE = [
    {"slug": "nthengiseni-netshivhumbe", "name": "Nthengiseni Reuben Netshivhumbe",
     "employee_id": "EMP-900001", "email": "nthengiseni.netshivhumbe@korenet.cloud"},
    {"slug": "nndwakhulu-siobo", "name": "Nndwakhulu Junior Siobo",
     "employee_id": "EMP-900002", "email": "nndwakhulu.siobo@korenet.cloud"},
    {"slug": "phemelo-ntsimane", "name": "Phemelo Ntsimane",
     "employee_id": "EMP-900003", "email": "phemelo.ntsimane@korenet.cloud"},
]


def index_by_slug(svc):
    idx = {}
    for rec in svc.list_identities().get("identities", []):
        claims = rec.get("claims") or {}
        slug = claims.get("koreSlug")
        if slug and rec.get("status") == "ACTIVE":
            idx[slug] = rec
    return idx


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    apply = bool(args.apply)

    svc = KoreIDService()
    idx = index_by_slug(svc)
    result = {"mode": "apply" if apply else "check", "subjects": []}

    for p in PEOPLE:
        slug = p["slug"]
        subj = {"slug": slug, "name": p["name"], "email": p["email"], "chain": {}}

        # 1) primary KoreID
        rec = idx.get(slug)
        if rec:
            kid = rec["identity_id"]
            subj["chain"]["koreid"] = {"status": "exists", "id": kid}
        elif not apply:
            kid = None
            subj["chain"]["koreid"] = {"status": "would-issue"}
        else:
            r = svc.issue_identity(p["name"], USER_CLASS, {
                "koreSlug": slug, "kind": "user", "requiresKoreIdToOperate": True,
                "employeeId": p["employee_id"], "email": p["email"],
            })
            kid = r.identity_id
            subj["chain"]["koreid"] = {"status": "issued", "id": kid}

        # refresh index so children parent to freshly-minted ids
        if apply:
            idx = index_by_slug(svc)
            kid = (idx.get(slug) or {}).get("identity_id", kid)

        # 2) biometric (parent = KoreID)
        bio_slug = f"{slug}-bio"
        bio = idx.get(bio_slug)
        if bio:
            bio_kid = bio["identity_id"]
            subj["chain"]["bio"] = {"status": "exists", "id": bio_kid}
        elif not apply:
            bio_kid = None
            subj["chain"]["bio"] = {"status": "would-issue"}
        else:
            r = svc.issue_identity(f"Biometric: {p['name']}", BIO_CLASS, {
                "koreSlug": bio_slug, "kind": "biometric", "koreIdType": "KORE-BIO",
                "holder": slug, "parentKoreId": kid, "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            })
            bio_kid = r.identity_id
            subj["chain"]["bio"] = {"status": "issued", "id": bio_kid}

        # 3) passport (parent = biometric, fallback KoreID)
        pass_slug = f"{slug}-passport"
        pas = idx.get(pass_slug)
        if pas:
            subj["chain"]["passport"] = {"status": "exists", "id": pas["identity_id"]}
        elif not apply:
            subj["chain"]["passport"] = {"status": "would-issue"}
        else:
            r = svc.issue_identity(f"Passport: {p['name']}", PASS_CLASS, {
                "koreSlug": pass_slug, "kind": "passport", "koreIdType": "KORE-PASS",
                "holder": slug, "parentKoreId": bio_kid or kid, "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            })
            subj["chain"]["passport"] = {"status": "issued", "id": r.identity_id}

        # 4) eSIM (parent = KoreID) -- sovereign device credential, no carrier profile
        esim_slug = f"{slug}-esim"
        esi = idx.get(esim_slug)
        if esi:
            subj["chain"]["esim"] = {"status": "exists", "id": esi["identity_id"]}
        elif not apply:
            subj["chain"]["esim"] = {"status": "would-issue"}
        else:
            r = svc.issue_identity(f"eSIM: {p['name']}", ESIM_CLASS, {
                "koreSlug": esim_slug, "kind": "esim", "koreIdType": "KORE-ESIM",
                "holder": slug, "parentKoreId": kid, "chain": "sovereign-identity",
                "requiresKoreIdToOperate": True,
            })
            subj["chain"]["esim"] = {"status": "issued", "id": r.identity_id}

        result["subjects"].append(subj)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
