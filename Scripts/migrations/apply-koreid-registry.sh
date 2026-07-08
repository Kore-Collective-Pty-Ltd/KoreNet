#!/usr/bin/env bash
# =============================================================================
# apply-koreid-registry.sh  —  idempotent KoreID registry migration + seeding
# -----------------------------------------------------------------------------
# Applies, IN ORDER and IDEMPOTENTLY, the KoreID lookup registry to the
# production Fabric database:
#
#   1. create_koreid_lookup_tables.sql                         (base kore_* tables + seed)
#   2. Fabric.Data/Migrations/20260708000001_AddKoreIdRegistryTier2.sql (Tier-1 ext + Tier-2 schema)
#
# Both scripts are idempotent (CREATE TABLE IF NOT EXISTS / INSERT ... ON CONFLICT),
# so re-running is safe. Each is recorded in __EFMigrationsHistory with
# ON CONFLICT DO NOTHING so the applied-set stays visible to EF tooling.
#
# SAFETY MODEL
#   - DRY-RUN by default. Nothing is written unless you pass --apply.
#   - Takes a schema-only + kore_* data snapshot before applying (rollback point).
#   - Verifies row counts after applying.
#
# This is an OPERATOR-RUN maintenance action. It performs `kubectl exec` into the
# postgres pod and runs DDL against production — run it in a maintenance window
# with the appropriate cluster-admin + DB credentials. It is NOT wired to run
# automatically anywhere.
#
# USAGE
#   ./apply-koreid-registry.sh                 # dry-run: shows plan + pending state
#   ./apply-koreid-registry.sh --apply         # actually apply (after snapshot)
#   ./apply-koreid-registry.sh --apply --no-snapshot   # skip pg_dump snapshot (NOT advised)
#
# ENV OVERRIDES (defaults match the repo's apply_migration_*.sh convention)
#   PG_NAMESPACE (default: default)
#   PG_POD       (default: korenet-postgresql-0)
#   PG_USER      (default: postgres)
#   PG_DB        (default: korenet_fabric)
# =============================================================================
set -euo pipefail

APPLY=false
SNAPSHOT=true
for arg in "$@"; do
  case "$arg" in
    --apply)       APPLY=true ;;
    --no-snapshot) SNAPSHOT=false ;;
    -h|--help)     grep '^#' "$0" | sed 's/^# \{0,1\}//' | head -n 40; exit 0 ;;
    *) echo "Unknown arg: $arg" >&2; exit 2 ;;
  esac
done

PG_NAMESPACE="${PG_NAMESPACE:-default}"
PG_POD="${PG_POD:-korenet-postgresql-0}"
PG_USER="${PG_USER:-postgres}"
PG_DB="${PG_DB:-korenet_fabric}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

BASE_SQL="$REPO_ROOT/create_koreid_lookup_tables.sql"
TIER2_SQL="$REPO_ROOT/Fabric.Data/Migrations/20260708000001_AddKoreIdRegistryTier2.sql"

# ordered list: file -> MigrationId recorded in __EFMigrationsHistory
declare -a MIGRATIONS=(
  "$BASE_SQL|00000000000000_CreateKoreIdLookupTables"
  "$TIER2_SQL|20260708000001_AddKoreIdRegistryTier2"
)

log()  { echo "[$(date '+%H:%M:%S')] $*"; }
psqlc(){ kubectl exec -n "$PG_NAMESPACE" "$PG_POD" -- psql -U "$PG_USER" -d "$PG_DB" -tAc "$1"; }

log "Target: pod=$PG_POD ns=$PG_NAMESPACE db=$PG_DB  mode=$([ "$APPLY" = true ] && echo APPLY || echo DRY-RUN)"

# --- preflight: files exist ---
for entry in "${MIGRATIONS[@]}"; do
  f="${entry%%|*}"
  [ -f "$f" ] || { echo "MISSING migration file: $f" >&2; exit 1; }
done

# --- preflight: connectivity + current state ---
log "Checking connectivity + current KoreID state..."
kubectl get pod "$PG_POD" -n "$PG_NAMESPACE" >/dev/null
HAS_HIST=$(psqlc "SELECT to_regclass('public.\"__EFMigrationsHistory\"') IS NOT NULL;" | tr -d '[:space:]')
log "  __EFMigrationsHistory present: $HAS_HIST"
for t in kore_id_type kore_treasury kore_network kore_network_current kore_currency kore_guid_registry; do
  cnt=$(psqlc "SELECT CASE WHEN to_regclass('public.$t') IS NULL THEN 'absent' ELSE (SELECT count(*)::text FROM $t) END;" 2>/dev/null | tr -d '[:space:]' || echo 'absent')
  log "  $t: $cnt"
done

# --- plan: which are already recorded ---
log "Plan:"
for entry in "${MIGRATIONS[@]}"; do
  f="${entry%%|*}"; mid="${entry##*|}"
  applied="no"
  if [ "$HAS_HIST" = "t" ]; then
    r=$(psqlc "SELECT 1 FROM \"__EFMigrationsHistory\" WHERE \"MigrationId\"='$mid';" | tr -d '[:space:]')
    [ "$r" = "1" ] && applied="yes"
  fi
  log "  - $(basename "$f")  [MigrationId=$mid]  recorded=$applied  (idempotent re-apply is safe)"
done

if [ "$APPLY" != true ]; then
  log "DRY-RUN complete. Re-run with --apply to execute (a snapshot is taken first unless --no-snapshot)."
  exit 0
fi

# --- snapshot (rollback point) ---
if [ "$SNAPSHOT" = true ]; then
  TS="$(date '+%Y%m%d%H%M%S')"
  SNAP="/tmp/koreid_snapshot_${TS}.sql"
  log "Taking snapshot of kore_* schema+data -> pod:$SNAP (copy off-pod after)"
  kubectl exec -n "$PG_NAMESPACE" "$PG_POD" -- bash -lc \
    "pg_dump -U $PG_USER -d $PG_DB --schema=public --table='kore_*' --table='__EFMigrationsHistory' > $SNAP && wc -l $SNAP" \
    || log "  WARN: snapshot failed (kore_* may not exist yet on a fresh DB) — continuing"
fi

# --- apply in order, idempotently ---
for entry in "${MIGRATIONS[@]}"; do
  f="${entry%%|*}"; mid="${entry##*|}"
  log "Applying $(basename "$f") ..."
  kubectl exec -i -n "$PG_NAMESPACE" "$PG_POD" -- psql -U "$PG_USER" -d "$PG_DB" -v ON_ERROR_STOP=1 < "$f"
  log "  recording MigrationId=$mid"
  psqlc "INSERT INTO \"__EFMigrationsHistory\" (\"MigrationId\",\"ProductVersion\") VALUES ('$mid','8.0.0') ON CONFLICT (\"MigrationId\") DO NOTHING;" \
    >/dev/null 2>&1 || log "  (could not record MigrationId — history table may live in another schema; safe to ignore)"
done

# --- verify ---
log "Verification (post-apply row counts):"
for t in kore_id_type kore_treasury kore_network kore_network_current kore_currency kore_operation_type kore_guid_registry; do
  cnt=$(psqlc "SELECT CASE WHEN to_regclass('public.$t') IS NULL THEN 'absent' ELSE (SELECT count(*)::text FROM $t) END;" 2>/dev/null | tr -d '[:space:]' || echo 'absent')
  log "  $t: $cnt"
done
log "KoreID registry apply complete."
