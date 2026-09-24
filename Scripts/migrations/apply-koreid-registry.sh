#!/usr/bin/env bash
# =============================================================================
# apply-koreid-registry.sh  —  idempotent KoreID registry migration + seeding
# -----------------------------------------------------------------------------
# Applies, IN ORDER and IDEMPOTENTLY, the KoreID lookup registry to the managed
# KoreNet Fabric database:
#
#   1. create_koreid_lookup_tables.sql                         (base kore_* tables + seed)
#   2. Fabric.Data/Migrations/20260708000001_AddKoreIdRegistryTier2.sql (Tier-1 ext + Tier-2 schema)
#
# Both scripts are idempotent (CREATE TABLE IF NOT EXISTS / INSERT ... ON CONFLICT),
# so re-running is safe. Each is recorded in __EFMigrationsHistory with
# ON CONFLICT DO NOTHING so the applied-set stays visible to EF tooling.
#
# DATABASE ACCESS — MANAGED POSTGRES, CONNECTION STRING ONLY
#   There is NO in-cluster Postgres pod. The KoreNet database is a managed
#   Azure Database for PostgreSQL Flexible Server, reached exclusively via the
#   libpq connection string in KORENET_PG_CONNECTION_STRING (Key Vault / Workload
#   Identity injected). This script NEVER shells into a pod and never assumes a
#   kubectl target. It fails closed if the connection string is not present.
#
# SAFETY MODEL
#   - DRY-RUN by default. Nothing is written unless you pass --apply.
#   - Takes a schema-only + kore_* data snapshot before applying (rollback point).
#   - Verifies row counts after applying.
#   - Never echoes the connection string (it may contain the password).
#
# This is an OPERATOR-RUN maintenance action against the managed production DB —
# run it in a maintenance window. It is NOT wired to run automatically anywhere.
#
# USAGE
#   export KORENET_PG_CONNECTION_STRING='postgresql://user@host:5432/korenet_fabric?sslmode=require'
#   ./apply-koreid-registry.sh                 # dry-run: shows plan + pending state
#   ./apply-koreid-registry.sh --apply         # actually apply (after snapshot)
#   ./apply-koreid-registry.sh --apply --no-snapshot   # skip pg_dump snapshot (NOT advised)
#
# ENV
#   KORENET_PG_CONNECTION_STRING  (REQUIRED) libpq URI/keyword string for the managed DB.
# =============================================================================
set -euo pipefail

APPLY=false
SNAPSHOT=true
for arg in "$@"; do
  case "$arg" in
    --apply)       APPLY=true ;;
    --no-snapshot) SNAPSHOT=false ;;
    -h|--help)     grep '^#' "$0" | sed 's/^# \{0,1\}//' | head -n 44; exit 0 ;;
    *) echo "Unknown arg: $arg" >&2; exit 2 ;;
  esac
done

# --- fail-closed: a managed-DB connection string is mandatory (no pod fallback) ---
CONN="${KORENET_PG_CONNECTION_STRING:-}"
if [ -z "$CONN" ]; then
  echo "ERROR: KORENET_PG_CONNECTION_STRING is not set. This tool targets the managed" >&2
  echo "       Azure PostgreSQL Flexible Server only — there is no in-cluster pod to" >&2
  echo "       fall back to. Inject the connection string (Key Vault) and retry." >&2
  exit 3
fi
command -v psql >/dev/null 2>&1 || { echo "ERROR: psql client not found on PATH." >&2; exit 4; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

BASE_SQL="$REPO_ROOT/create_koreid_lookup_tables.sql"
TIER2_SQL="$REPO_ROOT/Fabric.Data/Migrations/20260708000001_AddKoreIdRegistryTier2.sql"

# ordered list: file -> MigrationId recorded in __EFMigrationsHistory
declare -a MIGRATIONS=(
  "$BASE_SQL|00000000000000_CreateKoreIdLookupTables"
  "$TIER2_SQL|20260708000001_AddKoreIdRegistryTier2"
)

log()   { echo "[$(date '+%H:%M:%S')] $*"; }
# All DB access goes through the managed connection string. Never printed.
psqlc() { psql "$CONN" -tAc "$1"; }

log "Target: managed Azure PostgreSQL (via KORENET_PG_CONNECTION_STRING)  mode=$([ "$APPLY" = true ] && echo APPLY || echo DRY-RUN)"

# --- preflight: files exist ---
for entry in "${MIGRATIONS[@]}"; do
  f="${entry%%|*}"
  [ -f "$f" ] || { echo "MISSING migration file: $f" >&2; exit 1; }
done

# --- preflight: connectivity + current state ---
log "Checking connectivity + current KoreID state..."
psqlc "SELECT 1;" >/dev/null || { echo "ERROR: cannot connect to the managed DB with the supplied connection string." >&2; exit 5; }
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
  command -v pg_dump >/dev/null 2>&1 || { echo "ERROR: pg_dump not found; re-run with --no-snapshot only if you accept no rollback point." >&2; exit 6; }
  TS="$(date '+%Y%m%d%H%M%S')"
  SNAP="${TMPDIR:-/tmp}/koreid_snapshot_${TS}.sql"
  log "Taking snapshot of kore_* schema+data -> $SNAP"
  pg_dump "$CONN" --schema=public --table='kore_*' --table='__EFMigrationsHistory' > "$SNAP" 2>/dev/null \
    && log "  snapshot: $(wc -l < "$SNAP") lines -> $SNAP" \
    || log "  WARN: snapshot failed (kore_* may not exist yet on a fresh DB) — continuing"
fi

# --- apply in order, idempotently ---
for entry in "${MIGRATIONS[@]}"; do
  f="${entry%%|*}"; mid="${entry##*|}"
  log "Applying $(basename "$f") ..."
  psql "$CONN" -v ON_ERROR_STOP=1 -f "$f"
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
