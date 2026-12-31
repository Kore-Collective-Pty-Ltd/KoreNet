# Retired operational entry point — SQL-only persistence (#7978 / #8558).
# Historical source is preserved in retired/pg-ops-scripts; do not execute it.
param(
    [string]$Sql,
    [string]$BaseUrl
)

$ErrorActionPreference = 'Stop'
throw 'SQL_ONLY_LEGACY_PROBE_RETIRED: Use the authenticated KoreNet gateway SQL read tool (sql_query) against KoreNetProd. Revalidate the schema and use bounded, parameterized queries; no fallback is permitted.'
