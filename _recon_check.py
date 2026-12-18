# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
import json
d = json.load(open("_recon_test_out/employee_final_recon.json"))
for r in d:
    e = r["employee"]; rec = r["reconciliation"]
    print(e["fullName"], "|", e["country"], "| overall:", r["overallStatus"])
    print("   M1 policy:", rec["m1Token"]["policyMode"], "| KMIRROR:", rec["kmirror"]["status"], "used=", rec["kmirror"]["used"])
    print("   visibility:", rec["customerVisibility"]["apoState"], "spendable=", rec["customerVisibility"]["spendable"])
    dt = r["destinationCountryTax"]
    print("   dest tax:", dt["country"], "|", dt["authority"], "|", dt["taxAmount"], "|", dt["status"])
    print("   domains:", ", ".join("{}={}".format(k, v["status"]) for k, v in rec.items()))
s = json.load(open("_recon_test_out/final_recon_manifest.json"))["summary"]
print("SUMMARY net:", s["netDisbursementByCurrency"])
print("SUMMARY PAYE:", s["payeTaxByCurrency"], "| UIF:", s["uifLabourByCurrency"])
print("SUMMARY destTax:", s["destinationCountryTaxByCountry"], "| kmirrorUsed:", s["kmirrorUsed"])
