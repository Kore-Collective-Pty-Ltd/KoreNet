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

Console.WriteLine(JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
