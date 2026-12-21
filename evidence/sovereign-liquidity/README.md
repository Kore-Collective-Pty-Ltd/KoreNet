# Sovereign Liquidity Evidence Pack

Production LICK-sealed evidence tree for the multi-chain liquidity governance pack.

**Status:** Production attested ? phases A?E approvals, quorum SEALED, PNR armed (evidence).  
**Runbook:** `docs/treasury/sovereign-liquidity/RUNBOOK_PRODUCTION_DEPLOY.md` (`sovereign-liquidity-production-deploy-v1`)  
**SPENDABLE:** governed by `spendable_gates.py` section 9.2 (bridge live arm requires `--execute`)

Populate and refresh via:

```bash
python docs/treasury/sovereign-liquidity/scripts/reconstruct_quorum.py --wire-ceremony
python docs/treasury/sovereign-liquidity/scripts/implement_evidence_stubs.py --correlation-id <id>
python docs/treasury/sovereign-liquidity/scripts/finalize_quorum.py finalize --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-quorum-finalize-v1"
python docs/treasury/sovereign-liquidity/scripts/finalize_quorum.py seal --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-quorum-finalize-v1"
python Scripts/execute_sovereign_liquidity_production_deploy_v1.py --dry-run --skip-alie-live
```

**Sign-off:** Role forms in `signatures/` ? see [signatures/README.md](signatures/README.md).

Structure mirrors `AUDIT_EVIDENCE_PACK.md` Section F. All JSON artifacts are ATTESTED with LICK seals (no TEMPLATE/PENDING placeholders after implement pass).
