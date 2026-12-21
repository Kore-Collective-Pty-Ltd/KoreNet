// OmegaFinal migration pack loader.
// Reads the sealed pack produced by RB-KORENET-OMEGAFINAL-MIGRATION-001 and loads
// it into omegafinal.* tables on the target SQL store (KoreNetLedgerDb).
// Auth: Authentication=Active Directory Default (workload identity in-cluster).
// Env:  OMEGAFINAL_SQL_CS  - target connection string
//       OMEGAFINAL_PACK    - path to omegafinal-migration-*.json
//       OMEGAFINAL_MI_NAME - AAD principal to keep as contained db_owner

using System.Data;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Data.SqlClient;

var cs = Environment.GetEnvironmentVariable("OMEGAFINAL_SQL_CS")
    ?? throw new InvalidOperationException("OMEGAFINAL_SQL_CS not set");
var packPath = Environment.GetEnvironmentVariable("OMEGAFINAL_PACK")
    ?? throw new InvalidOperationException("OMEGAFINAL_PACK not set");
var miName = Environment.GetEnvironmentVariable("OMEGAFINAL_MI_NAME") ?? "";

using var sha = SHA256.Create();
var packSha = Convert.ToHexString(sha.ComputeHash(File.ReadAllBytes(packPath))).ToLowerInvariant();
Console.WriteLine($"pack={Path.GetFileName(packPath)} sha256={packSha}");

var structures = new Dictionary<string, string[]>
{
    ["vault_pair"] = new[] { "vaultPairId", "bankLegRef", "korenetVaultRef", "currency", "openingBalance", "status", "sourceRowSha256" },
    ["double_entry_journal"] = new[] { "journalId", "debitAccount", "creditAccount", "amount", "currency", "correlationId", "status", "sourceRowSha256" },
    ["bank_confirmation"] = new[] { "bank_confirmationId", "payload", "sourceRowSha256", "sourceTable", "status" },
    ["instrument_binding"] = new[] { "instrumentId", "contractAddress", "chainId", "deployTxHash", "status", "sourceRowSha256", "sourceTable" },
    ["authority_record"] = new[] { "authority_recordId", "payload", "sourceRowSha256", "sourceTable", "status" },
    ["corridor_route"] = new[] { "corridor_routeId", "payload", "sourceRowSha256", "sourceTable", "status" },
    ["evidence_anchor"] = new[] { "evidence_anchorId", "payload", "sourceRowSha256", "sourceTable", "status" },
    ["party_record"] = new[] { "partyId", "partyType", "displayName", "email", "m365ObjectId", "koreId", "kycStatus", "sanctionsStatus", "pepStatus", "riskRating", "payload", "sourceRowSha256", "sourceTable", "status" },
    ["operational_record"] = new[] { "operational_recordId", "payload", "sourceRowSha256", "sourceTable", "status" },
};
var numericCols = new HashSet<string> { "amount", "openingBalance" };

static string Esc(string id) => "[" + id.Replace("]", "]]") + "]";

await using var conn = new SqlConnection(cs);
await conn.OpenAsync();
Console.WriteLine("connected: " + conn.Database);

async Task Exec(string sql)
{
    await using var cmd = new SqlCommand(sql, conn) { CommandTimeout = 300 };
    await cmd.ExecuteNonQueryAsync();
}

// 1. schema + tables
await Exec("IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='omegafinal') EXEC('CREATE SCHEMA omegafinal')");
foreach (var (name, cols) in structures)
{
    var defs = new List<string> { "[loadId] bigint IDENTITY(1,1) NOT NULL PRIMARY KEY" };
    foreach (var c in cols)
    {
        var type = numericCols.Contains(c) ? "decimal(38,9) NULL"
            : c == "payload" ? "nvarchar(max) NULL"
            : c == "sourceRowSha256" ? "nvarchar(64) NULL"
            : "nvarchar(512) NULL";
        defs.Add($"{Esc(c)} {type}");
    }
    defs.Add("[packSha] nvarchar(64) NOT NULL");
    defs.Add("[loadedAt] datetime2 NOT NULL CONSTRAINT DF_" + name + "_loadedAt DEFAULT sysutcdatetime()");
    await Exec($"IF OBJECT_ID('omegafinal.{name}','U') IS NULL CREATE TABLE omegafinal.{Esc(name)} ({string.Join(",", defs)})");
}
await Exec(@"IF OBJECT_ID('omegafinal.migration_manifest','U') IS NULL CREATE TABLE omegafinal.migration_manifest(
    [id] bigint IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [packSha] nvarchar(64) NOT NULL,
    [correlationId] nvarchar(128) NULL,
    [runbookId] nvarchar(128) NULL,
    [preserveEvidenceSha256] nvarchar(64) NULL,
    [targetSpecSha256] nvarchar(64) NULL,
    [countsJson] nvarchar(max) NULL,
    [exceptionsJson] nvarchar(max) NULL,
    [loadedAt] datetime2 NOT NULL DEFAULT sysutcdatetime())");
Console.WriteLine("schema ready");

// 2. persist contained db_owner for the workload identity (survives AD-admin removal)
if (!string.IsNullOrEmpty(miName))
{
    try
    {
        await Exec($"IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name='{miName.Replace("'", "''")}') CREATE USER {Esc(miName)} FROM EXTERNAL PROVIDER");
        await Exec($"ALTER ROLE db_owner ADD MEMBER {Esc(miName)}");
        Console.WriteLine($"contained db_owner ensured: {miName}");
    }
    catch (SqlException ex)
    {
        // Server has no identity with Directory Readers; the MI retains access
        // via the server-level AD admin grant instead.
        Console.WriteLine($"contained user skipped ({ex.Number}): {ex.Message.Split('\n')[0]}");
    }
}

// 3. parse pack
JsonDocument pack;
await using (var fs = File.OpenRead(packPath))
    pack = await JsonDocument.ParseAsync(fs, new JsonDocumentOptions { MaxDepth = 64 });
var root = pack.RootElement;
var declared = root.GetProperty("structureCounts");
var expected = new Dictionary<string, int>();
foreach (var p in declared.EnumerateObject()) expected[p.Name] = p.Value.GetInt32();
var structs = root.GetProperty("structures");

// 4. bulk load per structure
var loadedCounts = new Dictionary<string, int>();
foreach (var (name, cols) in structures)
{
    if (!structs.TryGetProperty(name, out var recs) || recs.ValueKind != JsonValueKind.Array)
    {
        loadedCounts[name] = 0;
        continue;
    }
    var table = new DataTable();
    foreach (var c in cols)
        table.Columns.Add(c, numericCols.Contains(c) ? typeof(decimal) : typeof(string));
    table.Columns.Add("packSha", typeof(string));

    int total = 0;
    using (var bulk = new SqlBulkCopy(conn) { DestinationTableName = $"omegafinal.{name}", BatchSize = 2000, BulkCopyTimeout = 600 })
    {
        foreach (var c in table.Columns.Cast<DataColumn>())
            bulk.ColumnMappings.Add(c.ColumnName, c.ColumnName);
        foreach (var rec in recs.EnumerateArray())
        {
            var row = table.NewRow();
            foreach (var c in cols)
            {
                if (!rec.TryGetProperty(c, out var v) || v.ValueKind == JsonValueKind.Null)
                {
                    row[c] = DBNull.Value;
                }
                else if (numericCols.Contains(c))
                {
                    row[c] = v.ValueKind == JsonValueKind.Number ? v.GetDecimal() : decimal.Parse(v.GetString()!);
                }
                else
                {
                    row[c] = v.ValueKind == JsonValueKind.String ? v.GetString() : v.GetRawText();
                }
            }
            row["packSha"] = packSha;
            table.Rows.Add(row);
            if (table.Rows.Count >= 2000)
            {
                await bulk.WriteToServerAsync(table);
                total += table.Rows.Count;
                table.Clear();
            }
        }
        if (table.Rows.Count > 0)
        {
            await bulk.WriteToServerAsync(table);
            total += table.Rows.Count;
        }
    }
    loadedCounts[name] = total;
    Console.WriteLine($"loaded {name}: {total} (expected {expected.GetValueOrDefault(name)})");
}

// 5. verify counts + write manifest
var mismatches = loadedCounts.Where(kv => kv.Value != expected.GetValueOrDefault(kv.Key)).ToList();
var exceptionsJson = root.GetProperty("reconciliationExceptions").GetRawText();
var countsJson = JsonSerializer.Serialize(loadedCounts);
await using (var cmd = new SqlCommand(
    "INSERT INTO omegafinal.migration_manifest (packSha,correlationId,runbookId,preserveEvidenceSha256,targetSpecSha256,countsJson,exceptionsJson) VALUES (@p,@c,@r,@pe,@ts,@cj,@ej)", conn))
{
    cmd.Parameters.AddWithValue("@p", packSha);
    cmd.Parameters.AddWithValue("@c", root.TryGetProperty("correlationId", out var c0) ? c0.GetString() ?? "" : "");
    cmd.Parameters.AddWithValue("@r", root.TryGetProperty("runbookId", out var r0) ? r0.GetString() ?? "" : "");
    cmd.Parameters.AddWithValue("@pe", root.TryGetProperty("preserveEvidenceSha256", out var pe0) ? pe0.GetString() ?? "" : "");
    cmd.Parameters.AddWithValue("@ts", root.TryGetProperty("targetSpecSha256", out var ts0) ? ts0.GetString() ?? "" : "");
    cmd.Parameters.AddWithValue("@cj", countsJson);
    cmd.Parameters.AddWithValue("@ej", exceptionsJson);
    await cmd.ExecuteNonQueryAsync();
}

var result = new
{
    status = mismatches.Count == 0 ? "LOADED_VERIFIED" : "LOADED_WITH_MISMATCHES",
    packSha,
    loadedCounts,
    expected,
    mismatches,
    target = conn.DataSource + "/" + conn.Database,
};
Console.WriteLine("RESULT " + JsonSerializer.Serialize(result));
return mismatches.Count == 0 ? 0 : 3;
