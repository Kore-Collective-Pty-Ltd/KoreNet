#!/usr/bin/env bash
set -euo pipefail

NS="${NS:-default}"
POD="${POD:-}"
UETR="${UETR:-}"
KORE_ID="${KORE_ID:-}"
VAULT_ID="${VAULT_ID:-}"
JWT="${JWT_BEARER:-${KORENET_PROD_TOKEN:-}}"

if [[ -z "${POD}" || -z "${UETR}" || -z "${KORE_ID}" || -z "${VAULT_ID}" ]]; then
  echo "usage: NS=<namespace> POD=<pod> UETR=<uetr> KORE_ID=<kore-id> VAULT_ID=<vault-id> [JWT_BEARER|KORENET_PROD_TOKEN set in env]" >&2
  exit 2
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ART_DIR="${REPO_ROOT}/docs/artifacts/${UETR}"
mkdir -p "${ART_DIR}"

copy_into_pod() {
  local src="$1" dst="$2"
  kubectl -n "${NS}" cp "${src}" "${POD}:${dst}"
}

copy_from_pod() {
  local src="$1" dst="$2"
  kubectl -n "${NS}" cp "${POD}:${src}" "${dst}"
}

exec_pod() {
  if [[ -n "${JWT}" ]]; then
    kubectl -n "${NS}" exec "${POD}" -- env JWT_BEARER="${JWT}" KORENET_PROD_TOKEN="${JWT}" bash -lc "$*"
  else
    kubectl -n "${NS}" exec "${POD}" -- bash -lc "$*"
  fi
}

TMP_DIR_IN_POD="/tmp/ppw_${UETR}"
exec_pod "rm -rf ${TMP_DIR_IN_POD} && mkdir -p ${TMP_DIR_IN_POD}"

copy_into_pod "${REPO_ROOT}/tools/resolve_transfer_and_vault.py" "${TMP_DIR_IN_POD}/resolve_transfer_and_vault.py"
copy_into_pod "${REPO_ROOT}/scripts/prod/postpaymentreport.py" "${TMP_DIR_IN_POD}/postpaymentreport.py"
copy_into_pod "${REPO_ROOT}/tools/postpaymentreport_client.py" "${TMP_DIR_IN_POD}/postpaymentreport_client.py"
copy_into_pod "${REPO_ROOT}/execute_release_workflow_for_transfer.py" "${TMP_DIR_IN_POD}/execute_release_workflow_for_transfer.py"
copy_into_pod "${REPO_ROOT}/scripts/fabric_ops/run_release_and_kip_via_fabric.py" "${TMP_DIR_IN_POD}/run_release_and_kip_via_fabric.py"

exec_pod "python3 ${TMP_DIR_IN_POD}/resolve_transfer_and_vault.py --uetr ${UETR} > ${TMP_DIR_IN_POD}/resolver.json || true"
copy_from_pod "${TMP_DIR_IN_POD}/resolver.json" "${ART_DIR}/resolver.json.tmp" || true
if [[ -f "${ART_DIR}/resolver.json.tmp" ]]; then
  mv -f "${ART_DIR}/resolver.json.tmp" "${ART_DIR}/resolver.json"
fi

PID="$(python3 - <<'PY'
import json,sys,os
p=os.environ.get("RESOLVER_PATH") or (sys.argv[1] if len(sys.argv)>1 else "")
if not p or not os.path.exists(p):
    print(""); raise SystemExit(0)
try:
    j=json.load(open(p))
except Exception:
    print(""); raise SystemExit(0)
t=j.get("transfer") or {}
for k in ("pid","PID","Pid","transferId","TransferId","id","Id"):
    if isinstance(t,dict) and t.get(k):
        print(str(t[k])); raise SystemExit(0)
print("")
PY
RESOLVER_PATH="${ART_DIR}/resolver.json"
)"

if [[ -z "${PID}" ]]; then
  echo "warn: PID unresolved by resolver; attempting server hints or manual PID required" >&2
fi

if [[ -n "${PID}" ]]; then
  exec_pod "python3 ${TMP_DIR_IN_POD}/postpaymentreport.py --uetr ${UETR} --pid ${PID} --force-complete > ${TMP_DIR_IN_POD}/ppr_path.txt || true"
  exec_pod "cat ${TMP_DIR_IN_POD}/ppr_path.txt || true"
  PPR_DIR_IN_POD="$(kubectl -n "${NS}" exec "${POD}" -- bash -lc "tail -n1 ${TMP_DIR_IN_POD}/ppr_path.txt 2>/dev/null || true")"
  if [[ -n "${PPR_DIR_IN_POD}" ]]; then
    exec_pod "tar -czf ${TMP_DIR_IN_POD}/ppr.tgz -C \"${PPR_DIR_IN_POD}\" ."
    copy_from_pod "${TMP_DIR_IN_POD}/ppr.tgz" "${ART_DIR}/ppr.tgz"
    mkdir -p "${ART_DIR}/postpaymentreport_${UETR}_${PID}"
    tar -xzf "${ART_DIR}/ppr.tgz" -C "${ART_DIR}/postpaymentreport_${UETR}_${PID}" || true
  fi
fi

exec_pod "python3 ${TMP_DIR_IN_POD}/execute_release_workflow_for_transfer.py --vault-id ${VAULT_ID} --kore-id ${KORE_ID} --preserve-escrow --out-json ${TMP_DIR_IN_POD}/release_workflow.json || true"
copy_from_pod "${TMP_DIR_IN_POD}/release_workflow.json" "${ART_DIR}/release_workflow.json" || true

exec_pod "python3 ${TMP_DIR_IN_POD}/run_release_and_kip_via_fabric.py > ${TMP_DIR_IN_POD}/fabric_out.txt || true"
for f in release_workflow.json resync_results.json reconciliation.json; do
  if kubectl -n "${NS}" exec "${POD}" -- bash -lc "test -f /root/artifacts/wf_truist_1m/${f}"; then
    copy_from_pod "/root/artifacts/wf_truist_1m/${f}" "${ART_DIR}/fabric_${f}"
  elif kubectl -n "${NS}" exec "${POD}" -- bash -lc "test -f ${TMP_DIR_IN_POD}/${f}"; then
    copy_from_pod "${TMP_DIR_IN_POD}/${f}" "${ART_DIR}/fabric_${f}"
  fi
done

python3 - <<'PY'
import json,os,sys
u=os.environ["UETR"]; k=os.environ["KORE_ID"]; v=os.environ["VAULT_ID"]
art=sys.argv[1]
pid=""
resf=os.path.join(art,"resolver.json")
if os.path.exists(resf):
  try:
    j=json.load(open(resf)); t=j.get("transfer") or {}
    for k2 in ("pid","PID","Pid","transferId","TransferId","id","Id"):
      if isinstance(t,dict) and t.get(k2): pid=str(t[k2]); break
  except Exception: pass
sumj={"uetr":u,"kore_id":k,"pid":pid,"vault_id":v,"artifacts_dir":art}
open(os.path.join(art,"summary.json"),"w").write(json.dumps(sumj,indent=2))
print(art)
PY
"${ART_DIR}"

echo "Artifacts ready at: ${ART_DIR}"
