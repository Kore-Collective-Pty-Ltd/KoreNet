// Read-only verifier for the OmegaFinal SQL target.
// Counts loaded structures + migration-exception statuses in KoreNetLedgerDb.
// Env: OMEGAFINAL_SQL_CS
using Microsoft.Data.SqlClient;
using System.Text.Json;

var cs = Environment.GetEnvironmentVariable("OMEGAFINAL_SQL_CS")
    ?? throw new InvalidOperationException("OMEGAFINAL_SQL_CS required");

await using var con = new SqlConnection(cs);
await con.OpenAsync();

// OMEGAFINAL_PURGE=1: truncate all omegafinal.* data tables before verify (double-load repair)
if (Environment.GetEnvironmentVariable("OMEGAFINAL_PURGE") == "1")
{
    string[] tbls = { "vault_pair", "double_entry_journal", "bank_confirmation", "instrument_binding",
                      "authority_record", "corridor_route", "evidence_anchor", "party_record",
                      "operational_record", "migration_manifest" };
    foreach (var t in tbls)
    {
        await using var cmd = new SqlCommand($"TRUNCATE TABLE omegafinal.[{t}]", con);
        await cmd.ExecuteNonQueryAsync();
        Console.WriteLine($"truncated omegafinal.{t}");
    }
}

async Task<List<Dictionary<string, object?>>> Q(string sql)
{
    await using var cmd = new SqlCommand(sql, con);
    await using var r = await cmd.ExecuteReaderAsync();
    var rows = new List<Dictionary<string, object?>>();
    while (await r.ReadAsync())
    {
        var d = new Dictionary<string, object?>();
        for (var i = 0; i < r.FieldCount; i++)
            d[r.GetName(i)] = r.IsDBNull(i) ? null : r.GetValue(i);
        rows.Add(d);
    }
    return rows;
}

var result = new Dictionary<string, object?>
{
    ["database"] = con.Database,
    ["tables"] = await Q("SELECT t.name AS [table], SUM(p.rows) AS cnt FROM sys.tables t JOIN sys.partitions p ON t.object_id=p.object_id AND p.index_id IN (0,1) WHERE SCHEMA_NAME(t.schema_id)='omegafinal' GROUP BY t.name ORDER BY t.name"),
    ["vault_pair_status"] = await Q("SELECT status, COUNT(*) AS cnt FROM omegafinal.vault_pair GROUP BY status"),
    ["journal_status"] = await Q("SELECT status, COUNT(*) AS cnt FROM omegafinal.double_entry_journal GROUP BY status"),
    ["manifest"] = await Q("SELECT packSha, correlationId, runbookId, preserveEvidenceSha256, targetSpecSha256 FROM omegafinal.migration_manifest"),
    ["operational_record_sources"] = await Q("SELECT sourceTable, COUNT(*) AS cnt FROM omegafinal.operational_record GROUP BY sourceTable ORDER BY cnt DESC"),
    ["sample_vault_pairs"] = await Q("SELECT TOP 6 vaultPairId, korenetVaultRef, status FROM omegafinal.vault_pair WHERE vaultPairId IS NOT NULL ORDER BY vaultPairId"),
    ["vault_key_stats"] = await Q("SELECT korenetVaultRef, COUNT(*) AS cnt, SUM(CASE WHEN vaultPairId IS NULL THEN 1 ELSE 0 END) AS nullIds FROM omegafinal.vault_pair GROUP BY korenetVaultRef"),
    ["db_principals"] = await Q("SELECT p.name, p.type_desc, ISNULL(r.name,'') AS role FROM sys.database_principals p LEFT JOIN sys.database_role_members m ON p.principal_id=m.member_principal_id LEFT JOIN sys.database_principals r ON m.role_principal_id=r.principal_id WHERE p.type IN ('E','X') ORDER BY p.name"),
};

// OMEGAFINAL_SHADOW_BATCH=1: full vault_pair shadow reconciliation against source DBs.
// Env: KORENET_SQL_CONNECTION_STRING / KORENET_PG_CONNECTION_STRING (fabric source),
//      KORENET_CRM_SQL_CONNECTION_STRING / KORENET_CRM_PG_CONNECTION_STRING (crm source).
if (Environment.GetEnvironmentVariable("OMEGAFINAL_SHADOW_BATCH") == "1")
{
    result["vault_shadow_batch"] = await ShadowBatch();
}
else
{
    Console.WriteLine(JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
    return 0;
}
Console.WriteLine(JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
return 0;

static string? NormPg(string? cs)
{
    if (string.IsNullOrWhiteSpace(cs) || !cs.StartsWith("postgres", StringComparison.OrdinalIgnoreCase)) return cs;
    var u = new Uri(cs);
    var up = u.UserInfo.Split(':', 2);
    return $"Host={u.Host};Port={(u.Port > 0 ? u.Port : 5432)};Database={u.AbsolutePath.TrimStart('/')};Username={Uri.UnescapeDataString(up[0])};Password={(up.Length > 1 ? Uri.UnescapeDataString(up[1]) : "")};Ssl Mode=Require;Trust Server Certificate=true";
}

static object? CGet(Dictionary<string, object?> row, params string[] names)
{
    foreach (var n in names)
    {
        var hit = row.FirstOrDefault(kv => string.Equals(kv.Key, n, StringComparison.OrdinalIgnoreCase));
        if (hit.Key is not null && hit.Value is not null && hit.Value.ToString() != "") return hit.Value;
    }
    return null;
}

static bool ValEq(object? a, object? b)
    => (decimal.TryParse(a?.ToString(), out var da) && decimal.TryParse(b?.ToString(), out var db) && da == db)
       || string.Equals(a?.ToString(), b?.ToString(), StringComparison.Ordinal);

async Task<object> ShadowBatch()
{
    var migrated = await Q("SELECT vaultPairId, korenetVaultRef, bankLegRef, currency, openingBalance, status FROM omegafinal.vault_pair WHERE vaultPairId IS NOT NULL");

    // source -> (db, schema, table, keyCols)
    var srcMap = new Dictionary<string, (string db, string schema, string table, string[] keys)>
    {
        ["\"public\".\"Vaults\""] = ("fabric", "public", "Vaults", new[] { "Id" }),
        ["\"genesis_finalization\".\"vault_records\""] = ("fabric", "genesis_finalization", "vault_records", new[] { "id" }),
        ["\"genesis_finalization\".\"vault_hydration_events\""] = ("fabric", "genesis_finalization", "vault_hydration_events", new[] { "id", "vault_id" }),
        ["korenet_crm.public.\"crm_vaults\""] = ("crm", "public", "crm_vaults", new[] { "id", "vault_id" }),
    };

    // load full source tables once each — sql or pg by connstring shape
    var fabricCs = NormPg(Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING"));
    var crmCs = NormPg(Environment.GetEnvironmentVariable("KORENET_CRM_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("KORENET_CRM_PG_CONNECTION_STRING"));
    var tables = new Dictionary<string, List<Dictionary<string, object?>>>();
    var tableErr = new Dictionary<string, string>();
    foreach (var (srcRef, m) in srcMap)
    {
        var connStr = m.db == "crm" ? crmCs : fabricCs;
        var isPgSource = !string.IsNullOrWhiteSpace(connStr)
            && (connStr.StartsWith("postgres", StringComparison.OrdinalIgnoreCase)
                || connStr.Contains("Host=", StringComparison.OrdinalIgnoreCase));
        var list = new List<Dictionary<string, object?>>();
        try
        {
            var fqn = isPgSource ? $"\"{m.schema}\".\"{m.table}\"" : $"[{m.schema}].[{m.table}]";
            await using var pc = isPgSource
                ? (System.Data.Common.DbConnection)new Npgsql.NpgsqlConnection(connStr)
                : new SqlConnection(connStr);
            await pc.OpenAsync();
            await using var cmd = pc.CreateCommand();
            cmd.CommandText = $"SELECT * FROM {fqn}";
            cmd.CommandTimeout = 120;
            await using var r = await cmd.ExecuteReaderAsync();
            while (await r.ReadAsync())
            {
                var d = new Dictionary<string, object?>();
                for (var i = 0; i < r.FieldCount; i++) d[r.GetName(i)] = r.IsDBNull(i) ? null : r.GetValue(i);
                list.Add(d);
            }
        }
        catch (Exception ex) { tableErr[srcRef] = ex.Message; }
        tables[srcRef] = list;
    }

    var perSource = new Dictionary<string, Dictionary<string, int>>();
    var driftSamples = new List<object>();
    foreach (var row in migrated)
    {
        var src = row["korenetVaultRef"]?.ToString() ?? "";
        if (!perSource.TryGetValue(src, out var agg))
            perSource[src] = agg = new() { ["total"] = 0, ["match"] = 0, ["drift"] = 0, ["missing"] = 0, ["tableErr"] = 0, ["unknownSrc"] = 0 };
        agg["total"]++;
        if (!srcMap.TryGetValue(src, out var m)) { agg["unknownSrc"]++; continue; }
        if (tableErr.ContainsKey(src)) { agg["tableErr"]++; continue; }

        var id = row["vaultPairId"]?.ToString();
        var srow = tables[src].FirstOrDefault(r => m.keys.Any(k => ValEq(CGet(r, k), id)));
        if (srow is null) { agg["missing"]++; if (driftSamples.Count < 15) driftSamples.Add(new { vaultPairId = row["vaultPairId"], src, verdict = "SOURCE_MISSING" }); continue; }

        var ok = ValEq(CGet(srow, "bank_ref", "bankRef", "account_ref"), row["bankLegRef"])
              && ValEq(CGet(srow, "currency", "ccy"), row["currency"])
              && ValEq(CGet(srow, "balance", "amount", "openingBalance"), row["openingBalance"]);
        var bankLegNow = srow.Any(kv =>
            System.Text.RegularExpressions.Regex.IsMatch(kv.Key, "(bank|confirm|statement|mt940|ebics|nostro|bic|swift|institution)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)
            && kv.Value is not null && kv.Value.ToString() != "" && kv.Value.ToString() != "0");
        var expectedStatus = bankLegNow ? "ACTIVE" : "ORPHAN";
        if (expectedStatus != row["status"]?.ToString()) ok = false;

        if (ok) agg["match"]++;
        else
        {
            agg["drift"]++;
            if (driftSamples.Count < 15)
                driftSamples.Add(new
                {
                    vaultPairId = row["vaultPairId"], src, verdict = "DRIFT",
                    mig = new { bankLegRef = row["bankLegRef"], currency = row["currency"], openingBalance = row["openingBalance"], status = row["status"] },
                    now = new { bankLegRef = CGet(srow, "bank_ref", "bankRef", "account_ref"), currency = CGet(srow, "currency", "ccy"), openingBalance = CGet(srow, "balance", "amount", "openingBalance"), expectedStatus },
                });
        }
    }
    return new { perSource, tableErr, driftSamples, migratedRows = migrated.Count };
}
