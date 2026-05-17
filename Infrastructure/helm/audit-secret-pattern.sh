#!/usr/bin/env bash
# audit-secret-pattern.sh
#
# Validates every chart under Infrastructure/helm/korenet-umbrella/charts/
# against the canonical env-var pattern documented in
# .agents/skills/helm-secret-injection/SKILL.md.
#
# Fails with non-zero exit code if any chart violates the rules. Safe to run
# in CI as a guard against regressions. Running it locally prints a compact
# per-chart status table.
#
# Usage:
#   ./Infrastructure/helm/audit-secret-pattern.sh
#   ./Infrastructure/helm/audit-secret-pattern.sh --verbose

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)"
CHARTS_DIR="${SCRIPT_DIR}/korenet-umbrella/charts"

# Charts that intentionally use CSI-only (Pattern C in SKILL.md). These are
# infrastructure layers that do NOT go through the shared fail-closed C#
# startup path, so inline secretKeyRef is not required.
CSI_ONLY_ALLOWLIST=(
  korechain-besu
  korechain-blockscout
  sentinel-forceclear
)

# Frontend / static-asset charts that render no server-side env: block
# (nginx serving pre-built SPA bundles). They carry no JWT signing, no SB
# client, no DB connection — the critical-secrets requirement is vacuous.
FRONTEND_ALLOWLIST=(
  card-pairing-portal
  cards-portal
)

# Critical env vars every application chart MUST inject inline.
REQUIRED_ENV_VARS=(
  SERVICEBUS_CONNECTION_STRING
  JWT__SecretKey
  DATABASE_CONNECTION_STRING
)

# Marker strings that indicate the old gated anti-pattern.
ANTI_PATTERN_IF_VALUES_ENV='{{- if .Values.env }}'
ANTI_PATTERN_KIND_SLICE='{{- if kindIs "slice" .Values.env }}'

# Marker for the new canonical single-line guard. If critical secrets render
# INSIDE this guard (i.e. before its matching `{{- end }}`), that is also a
# regression — the whole point of the pattern is that the critical block is
# always rendered, unconditional on `.Values.env`.
ANTI_PATTERN_SINGLE_LINE_GUARD='{{- if and .Values.env (kindIs "slice" .Values.env) }}'

verbose=0
if [[ "${1:-}" == "--verbose" ]]; then
  verbose=1
fi

is_csi_only_allowlisted() {
  local name="$1"
  local allowed
  for allowed in "${CSI_ONLY_ALLOWLIST[@]}"; do
    if [[ "$allowed" == "$name" ]]; then
      return 0
    fi
  done
  return 1
}

is_frontend_allowlisted() {
  local name="$1"
  local allowed
  for allowed in "${FRONTEND_ALLOWLIST[@]}"; do
    if [[ "$allowed" == "$name" ]]; then
      return 0
    fi
  done
  return 1
}

fail_count=0
pass_count=0
skip_count=0

declare -a failures=()

for chart_dir in "${CHARTS_DIR}"/*/; do
  chart_name="$(basename "${chart_dir%/}")"
  # Pick the primary workload template. Most charts use deployment.yaml;
  # StatefulSets (korechain-besu) and multi-deployment charts (blockscout,
  # sentinel-forceclear) get matched via glob.
  workload_files=()
  while IFS= read -r -d '' f; do
    workload_files+=("$f")
  done < <(find "${chart_dir}templates" -maxdepth 1 \( \
      -name 'deployment*.yaml' -o -name 'statefulset*.yaml' \
    \) -print0 2>/dev/null || true)

  if [[ ${#workload_files[@]} -eq 0 ]]; then
    skip_count=$((skip_count + 1))
    [[ $verbose -eq 1 ]] && echo "SKIP  $chart_name  (no deployment/statefulset template)"
    continue
  fi

  chart_errors=()
  chart_allowlisted=0
  if is_csi_only_allowlisted "$chart_name"; then
    chart_allowlisted=1
  fi
  if is_frontend_allowlisted "$chart_name"; then
    skip_count=$((skip_count + 1))
    [[ $verbose -eq 1 ]] && echo "SKIP  $chart_name  (frontend allowlist)"
    continue
  fi

  for wf in "${workload_files[@]}"; do
    content="$(cat "$wf")"

    # Anti-pattern: entire env block gated behind .Values.env guards with
    # critical secrets inside.
    if printf '%s' "$content" | awk -v open="$ANTI_PATTERN_IF_VALUES_ENV" \
        -v slice="$ANTI_PATTERN_KIND_SLICE" '
        BEGIN{in_gate=0}
        index($0, open) {in_gate=1; next}
        in_gate && index($0, slice) {ready=1; next}
        ready && /SERVICEBUS_CONNECTION_STRING/ {found=1; exit}
        END{exit found?0:1}
      '; then
      chart_errors+=("anti-pattern: critical secrets inside {{- if .Values.env }} gate in $(basename "$wf")")
    fi

    # Same anti-pattern, expressed with the new single-line guard:
    #   {{- if and .Values.env (kindIs "slice" .Values.env) }}
    #   - name: SERVICEBUS_CONNECTION_STRING         # <-- regression
    #   ...
    #   {{- end }}
    # Flag if SERVICEBUS_CONNECTION_STRING appears between a single-line
    # guard and its matching {{- end }}.
    if printf '%s' "$content" | awk -v guard="$ANTI_PATTERN_SINGLE_LINE_GUARD" '
        BEGIN{in_gate=0}
        index($0, guard) {in_gate=1; next}
        in_gate && /\{\{- end \}\}/ {in_gate=0; next}
        in_gate && /SERVICEBUS_CONNECTION_STRING/ {found=1; exit}
        END{exit found?0:1}
      '; then
      chart_errors+=("anti-pattern: critical secrets inside single-line .Values.env guard in $(basename "$wf")")
    fi

    # Required critical env vars inline (skipped for CSI-only allowlist).
    if [[ $chart_allowlisted -eq 0 ]]; then
      for var in "${REQUIRED_ENV_VARS[@]}"; do
        # sentinel-sa and other Pattern B charts put the critical vars in
        # env: using `- name: VAR` format; we accept either `- name: VAR`
        # or a following `secretKeyRef` reference. The simplest robust
        # check is just literal presence of the env var name inside the
        # file — every working pattern has the name appear at least once.
        if ! grep -q "\b${var}\b" "$wf"; then
          chart_errors+=("missing inline env: ${var} in $(basename "$wf")")
        fi
      done

      # Ordering check: .Values.env (operator extras) must render BEFORE the
      # hardcoded critical secrets block. Kubernetes env-var resolution is
      # last-one-wins, so putting secrets AFTER .Values.env means a
      # malicious or mistaken operator cannot shadow SERVICEBUS_CONNECTION_STRING
      # / DATABASE_CONNECTION_STRING / JWT__SecretKey etc. with a plaintext
      # override. This is the correction applied in the task (c) pass of
      # PR #4524 follow-ups (see .agents/skills/helm-secret-injection/SKILL.md).
      #
      # If both markers are present and the critical block appears BEFORE
      # the .Values.env toYaml emission, flag it.
      values_env_line=$(grep -nE '\{\{- toYaml \.Values\.env' "$wf" | head -1 | cut -d: -f1 || true)
      critical_line=$(grep -nE '\bSERVICEBUS_CONNECTION_STRING\b' "$wf" | head -1 | cut -d: -f1 || true)
      if [[ -n "$values_env_line" && -n "$critical_line" && "$critical_line" -lt "$values_env_line" ]]; then
        chart_errors+=("ordering: critical block appears before .Values.env (operator could shadow secrets) in $(basename "$wf")")
      fi
    fi
  done

  if [[ ${#chart_errors[@]} -gt 0 ]]; then
    fail_count=$((fail_count + 1))
    for err in "${chart_errors[@]}"; do
      failures+=("${chart_name}: ${err}")
      echo "FAIL  ${chart_name}  ${err}"
    done
  else
    pass_count=$((pass_count + 1))
    [[ $verbose -eq 1 ]] && echo "OK    ${chart_name}"
  fi
done

echo "---"
echo "Passed: ${pass_count}"
echo "Failed: ${fail_count}"
echo "Skipped (no workload template): ${skip_count}"

if [[ $fail_count -gt 0 ]]; then
  echo ""
  echo "See .agents/skills/helm-secret-injection/SKILL.md for the canonical pattern."
  exit 1
fi
