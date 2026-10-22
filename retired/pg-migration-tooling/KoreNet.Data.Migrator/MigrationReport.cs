using System.Text;
using System.Text.Json.Serialization;

namespace KoreNet.Data.Migrator;

public class MigrationReport
{
    public DateTime StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public string Status { get; set; } = "IN_PROGRESS";
    public string? FatalError { get; set; }
    public string? VerificationScope { get; set; }
    public Services.LedgerTableDef[] ComparedMappings { get; set; } = [];
    public string SqlServerConnectionHash { get; set; } = "";
    public string PostgresConnectionHash { get; set; } = "";
    public PreFlightResult? PreFlightResult { get; set; }
    public MigrationApplyResult? MigrationResult { get; set; }
    public DataMigrationResult? DataMigrationResult { get; set; }
    public HashValidationResult? HashValidationResult { get; set; }
    public PostVerificationResult? PostVerificationResult { get; set; }

    public string ToMarkdown()
    {
        var sb = new StringBuilder();
        sb.AppendLine("# KoreNet Data Migration Report");
        sb.AppendLine();
        sb.AppendLine($"- **Status**: {Status}");
        if (VerificationScope != null)
            sb.AppendLine($"- **Verification Scope**: {VerificationScope}");
        foreach (var mapping in ComparedMappings)
            sb.AppendLine($"- Comparison: {mapping.SourceName} -> {mapping.TargetName}; key: {mapping.OrderByColumn}");
        sb.AppendLine($"- **Started**: {StartedAt:O}");
        sb.AppendLine($"- **Completed**: {CompletedAt?.ToString("O") ?? "N/A"}");
        sb.AppendLine($"- **Duration**: {(CompletedAt ?? DateTime.UtcNow) - StartedAt}");
        if (FatalError != null)
            sb.AppendLine($"- **Fatal Error**: {FatalError}");
        sb.AppendLine();

        if (PreFlightResult != null)
        {
            sb.AppendLine("## Phase 1: Pre-Flight Validation");
            sb.AppendLine($"- Passed: {PreFlightResult.Passed}");
            sb.AppendLine($"- PostgreSQL Accessible: {PreFlightResult.PostgresAccessible}");
            sb.AppendLine($"- PostgreSQL Table Count: {PreFlightResult.PostgresTableCount}");
            sb.AppendLine($"- PostgreSQL Exact Total Rows: {PreFlightResult.PostgresTotalRows}");
            foreach (var t in PreFlightResult.TableRowCounts)
                sb.AppendLine($"  - {t.Key}: {t.Value:N0} rows");
            sb.AppendLine();
        }

        if (MigrationResult != null)
        {
            sb.AppendLine("## Phase 2: EF Core Migrations");
            sb.AppendLine($"- Success: {MigrationResult.Success}");
            sb.AppendLine($"- Migrations Applied: {MigrationResult.MigrationsApplied}");
            if (MigrationResult.Error != null)
                sb.AppendLine($"- Error: {MigrationResult.Error}");
            sb.AppendLine();
        }

        if (DataMigrationResult != null)
        {
            sb.AppendLine("## Phase 3: Data Migration");
            sb.AppendLine($"- Success: {DataMigrationResult.Success}");
            sb.AppendLine($"- Tables Migrated: {DataMigrationResult.TablesMigrated}");
            sb.AppendLine($"- Total Rows Migrated: {DataMigrationResult.TotalRowsMigrated:N0}");
            sb.AppendLine();
            sb.AppendLine("| Table | Rows | Status | Duration |");
            sb.AppendLine("|-------|------|--------|----------|");
            foreach (var t in DataMigrationResult.TableResults)
                sb.AppendLine($"| {t.TableName} | {t.RowsMigrated:N0} | {t.Status} | {t.Duration} |");
            sb.AppendLine();
        }

        if (HashValidationResult != null)
        {
            sb.AppendLine("## Phase 4: Ledger Hash Validation");
            sb.AppendLine($"- All Passed: {HashValidationResult.AllPassed}");
            sb.AppendLine();
            foreach (var error in HashValidationResult.Errors)
                sb.AppendLine($"- Error: {error}");
            sb.AppendLine("| Table | Source Hash | Target Hash | Match |");
            sb.AppendLine("|-------|----------|---------|-------|");
            foreach (var h in HashValidationResult.TableHashes)
                sb.AppendLine($"| {h.TableName} | {h.SqlServerHash[..12]}... | {h.PostgresHash[..12]}... | {h.Match} |");
            sb.AppendLine();
        }

        if (PostVerificationResult != null)
        {
            sb.AppendLine("## Phase 5: Post-Migration Verification");
            sb.AppendLine($"- Passed: {PostVerificationResult.Passed}");
            sb.AppendLine($"- FK Constraints Valid: {PostVerificationResult.ForeignKeysValid}");
            sb.AppendLine($"- Read Test: {PostVerificationResult.ReadTestPassed}");
            sb.AppendLine($"- Write Test: {PostVerificationResult.WriteTestPassed}");
            sb.AppendLine($"- Transaction Test: {PostVerificationResult.TransactionTestPassed}");
            sb.AppendLine();
        }

        sb.AppendLine("## Rollback Plan");
        sb.AppendLine();
        sb.AppendLine("If any validation failed:");
        sb.AppendLine("1. Preserve current data and routing; this report does not establish a system of record.");
        sb.AppendLine("2. Resolve mapping and verification errors before proposing a cutover.");
        sb.AppendLine("3. Use the approved migration/rollback workflow with verified backup and restore evidence.");
        sb.AppendLine("4. Never truncate or replace target data based on this report alone.");

        return sb.ToString();
    }
}

public class PreFlightResult
{
    public bool Passed { get; set; }
    public bool SqlServerAccessible { get; set; }
    public bool PostgresAccessible { get; set; }
    public bool NoActiveMigrationJob { get; set; }
    public int SqlServerTableCount { get; set; }
    public long SqlServerTotalRows { get; set; }
    public int PostgresTableCount { get; set; }
    public long PostgresTotalRows { get; set; }
    public Dictionary<string, long> TableRowCounts { get; set; } = new();
    public string? Error { get; set; }
}

public class MigrationApplyResult
{
    public bool Success { get; set; }
    public int MigrationsApplied { get; set; }
    public List<string> AppliedMigrations { get; set; } = new();
    public string? Error { get; set; }
}

public class DataMigrationResult
{
    public bool Success { get; set; }
    public int TablesMigrated { get; set; }
    public long TotalRowsMigrated { get; set; }
    public List<TableMigrationResult> TableResults { get; set; } = new();
    public List<string> Errors { get; set; } = new();
}

public class TableMigrationResult
{
    public string TableName { get; set; } = "";
    public long RowsMigrated { get; set; }
    public string Status { get; set; } = "";
    public TimeSpan Duration { get; set; }
    public string? Error { get; set; }
}

public class HashValidationResult
{
    public bool AllPassed { get; set; }
    public List<string> Errors { get; set; } = new();
    public List<TableHashResult> TableHashes { get; set; } = new();
}

public class TableHashResult
{
    public string TableName { get; set; } = "";
    public string SqlServerHash { get; set; } = "";
    public string PostgresHash { get; set; } = "";
    public bool Match { get; set; }
    public long RowCount { get; set; }
}

public class PostVerificationResult
{
    public bool Passed { get; set; }
    public bool ForeignKeysValid { get; set; }
    public bool ReadTestPassed { get; set; }
    public bool WriteTestPassed { get; set; }
    public bool TransactionTestPassed { get; set; }
    public string? Error { get; set; }
}
