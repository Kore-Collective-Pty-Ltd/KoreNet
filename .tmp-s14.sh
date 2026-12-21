set -euo pipefail
# Pin the stage-local publish directory so collection, evaluation, and publish
# cannot diverge through inherited environment state.
export RECEIPTS_DIR=receipts
source .azure/pipelines/scripts/korenet777-common.sh
export RUNTIME_RECEIPTS_PATH="$(pwd)/${RECEIPTS_DIR}/runtime-receipts.json"
# This root contains one subdirectory per published artifact. The collectors
# recursively select build catalogs and deployment execution receipts by schema.
RECEIPT_INPUT_ROOT="$(Pipeline.Workspace)/omega777-receipt-artifacts"
connect_aks
mkdir -p verify "${RECEIPTS_DIR}"
declare -A HOSTS=( [CRM]=crm.korenet.cloud [KCM1]=kcm1.korenet.cloud [KCM2]=kcm2.korenet.cloud [CARD]=card.korenet.cloud [NCD]=ncd.korenet.cloud )
declare -A WLS
WLS[CRM]="default:deploy:crm-portal korenet:deploy:korenet-akskoreneet-korecrm"
WLS[KCM1]="default:deploy:kcm1-frontend default:deploy:kcm1-trading-frontend korenet:deploy:korenet-akskoreneet-kcm1-launch"
WLS[KCM2]="default:deploy:cardportal"
WLS[CARD]="default:deploy:cardportal default:deploy:korecard default:deploy:korecardorchestrator default:deploy:korenet-cardprocessor default:deploy:korenet-cardtokenvault"
WLS[NCD]="default:sts:ncd-portal"
export HEALTH_RESULTS=""
for site in CRM KCM1 KCM2 CARD NCD; do
  health_check "https://${HOSTS[$site]}" "$site"
  for wl in ${WLS[$site]}; do
    IFS=':' read -r ns kind name <<< "$wl"
    kubectl get "$kind/$name" -n "$ns" -o json > "verify/${site}-${ns}-${name}.json" 2>/dev/null || true
    pod_image_ids "$ns" "$kind" "$name" > "verify/${site}-${ns}-${name}-imageids.txt" 2>/dev/null || true
  done
done
# Produce the three evidence classes the read-only collector cannot
# self-produce: cluster-authenticated readback, cross-system digest
# synchronization, and non-destructive rollback verification.
export SUPPLEMENTAL_EVIDENCE_DIR="${RECEIPTS_DIR}/supplemental-evidence"
python3 Scripts/produce_golive_supplemental_evidence.py \
  --context "${AKS_CLUSTER}" \
  --output-dir "${SUPPLEMENTAL_EVIDENCE_DIR}" \
  --build-receipt-dir "${RECEIPT_INPUT_ROOT}" \
  --deployment-receipt-dir "${RECEIPT_INPUT_ROOT}" \
  --correlation-id "$(CORRELATION_ID)" || echo "supplemental evidence producer failed - continuing fail-closed"
python3 Scripts/collect_runtime_receipts.py \
  --context "${AKS_CLUSTER}" \
  --resolve-acr \
  --http-probe \
  --include-not-applicable \
  --build-receipt-dir "${RECEIPT_INPUT_ROOT}" \
  --deployment-receipt-dir "${RECEIPT_INPUT_ROOT}" \
  --supplemental-evidence-dir "${SUPPLEMENTAL_EVIDENCE_DIR}" \
  --output "${RUNTIME_RECEIPTS_PATH}"
python3 - <<'PY'
import json, os, datetime
results = {}
for line in os.environ.get('HEALTH_RESULTS','').strip().split('\n'):
    if '|' in line:
        n,u,c,t = line.split('|'); results[n] = {'url':u,'code':c,'seconds':t}
sites = ['CRM','KCM1','KCM2','CARD','NCD']
checks = {s: {'healthReady': results.get(s,{}).get('code')=='200'} for s in sites}
all_pass = all(v['healthReady'] for v in checks.values())
runtime_path = os.environ['RUNTIME_RECEIPTS_PATH']
with open(runtime_path, encoding='utf-8') as receipt_file:
    runtime_receipts = json.load(receipt_file)
receipt_rows = runtime_receipts.get('receipts', [])
integrity_pass = bool(receipt_rows) and all(
    row.get('sourceRuntimeDrift') == 0
    and row.get('healthStatus') == 'PASS'
    and row.get('readinessStatus') == 'PASS'
    for row in receipt_rows
)
status_counts = {}
for row in receipt_rows:
    status_counts[row.get('verificationStatus','UNKNOWN')] = status_counts.get(row.get('verificationStatus','UNKNOWN'), 0) + 1
supplemental_summary = {}
supplemental_blocking = []
for row in receipt_rows:
    sup = (row.get('evidenceSource') or {}).get('supplementalEvidence') or {}
    row_classes = {}
    for cls in ('authenticatedReadback','crossSystemSync','rollbackVerification'):
        st = ((sup.get(cls) or {}).get('status')) or 'MISSING'
        row_classes[cls] = st
        if st in ('FAIL','MISSING','PARTIAL'):
            supplemental_blocking.append(f"{row.get('serviceName')}:{cls}={st}")
    supplemental_summary[row.get('serviceName')] = row_classes
supplemental_ok = bool(receipt_rows) and not supplemental_blocking
out = {
  'correlationId': os.environ.get('CORRELATION_ID',''),
  'generatedAtUtc': datetime.datetime.utcnow().isoformat()+'Z',
  'targets': checks,
  'allHealthReady': all_pass,
  'runtimeIntegrityPass': integrity_pass,
  'runtimeVerificationStatusCounts': status_counts,
  'runtimeReceiptsFile': runtime_path,
  'required': ['runtimeDigest','artifactDigest','sourceRuntimeDrift','health','productionReadback','crossSystemSync','rollbackVerification'],
  'evidenceDir': 'verify/',
  'supplementalEvidenceSummary': supplemental_summary,
  'supplementalBlocking': supplemental_blocking,
  'decisionInput': 'GO' if all_pass and integrity_pass and supplemental_ok else ('CONDITIONAL_GO' if all_pass and integrity_pass else 'HOLD'),
}
with open('runtime-verification.json','w', encoding='utf-8') as verification_file:
    verification_file.write(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
PY
cp -r verify "${RECEIPTS_DIR}/runtime-evidence" 2>/dev/null || true
cp runtime-verification.json "${RECEIPTS_DIR}/runtime-verification.json"
