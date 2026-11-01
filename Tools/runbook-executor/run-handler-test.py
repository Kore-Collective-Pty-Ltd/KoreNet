import os, sys
os.environ["KORENET_RUNBOOK_ID"] = "RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001"
os.environ["KORENET_CONFIRMATION_PHRASE"] = "CONFIRM RUNBOOK EXECUTION: RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001"
os.environ["KORENET_CORRELATION_ID"] = "diag-0000-0000-0000-dryrun"
os.environ["KORENET_RUNBOOK_PARAMETERS"] = "{}"
sys.path.insert(0, "/app/Scripts")
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
sys.path.insert(0, "/app")
sys.argv = ["rb_investec_fnb_kore_chain_zar5000_001.py"]
exec(open("/app/Scripts/rb_investec_fnb_kore_chain_zar5000_001.py").read())
