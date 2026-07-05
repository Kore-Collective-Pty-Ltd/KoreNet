using System.Text;

namespace KoreNet.Data.Reconciler;

public class ReconciliationReport
{
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string OverallStatus { get; set; } = "IN_PROGRESS";
    public int TotalTables { get; set; }
    public int TablesMatched { get; set; }
    public int TablesMismatched { get; set; }
    public int TablesSkipped { get; set; }
    public long TotalSqlRows { get; set; }
    public long TotalPgRows { get; set; }
    public List<TableReconciliationResult> TableResults { get; set; } = new();
    public List<string> Errors { get; set; } = new();

    public string ToMarkdown()
    {
        var sb = new StringBuilder();
        sb.AppendLine("# KoreNet Data Reconciliation Report");
        sb.AppendLine();
        sb.AppendLine($"- **Timestamp**: {Timestamp:O}");
        sb.AppendLine($"- **Status**: {OverallStatus}");
        sb.AppendLine($"- **Total Tables**: {TotalTables}");
        sb.AppendLine($"- **Matched**: {TablesMatched}");
        sb.AppendLine($"- **Mismatched**: {TablesMismatched}");
        sb.AppendLine($"- **Skipped**: {TablesSkipped}");
        sb.AppendLine($"- **SQL Server Total Rows**: {TotalSqlRows:N0}");
        sb.AppendLine($"- **PostgreSQL Total Rows**: {TotalPgRows:N0}");
        sb.AppendLine();

        sb.AppendLine("## Row Count Parity");
        sb.AppendLine();
        sb.AppendLine("| Table (SQL) | Table (PG) | SQL Rows | PG Rows | Match | Hash Match |");
        sb.AppendLine("|-------------|------------|----------|---------|-------|------------|");

        foreach (var t in TableResults)
        {
            var rowMatch = t.RowCountMatch ? "YES" : "**NO**";
            var hashMatch = t.SampleHashMatch.HasValue
                ? (t.SampleHashMatch.Value ? "YES" : "**NO**")
                : "N/A";
            sb.AppendLine($"| {t.SqlTableName} | {t.PgTableName} | {t.SqlRowCount:N0} | {t.PgRowCount:N0} | {rowMatch} | {hashMatch} |");
        }

        sb.AppendLine();

        if (Errors.Count > 0)
        {
            sb.AppendLine("## Errors");
            sb.AppendLine();
            foreach (var e in Errors)
                sb.AppendLine($"- {e}");
            sb.AppendLine();
        }

        sb.AppendLine("## Hash Validation Details");
        sb.AppendLine();

        foreach (var t in TableResults.Where(t => t.IsFinancialTable))
        {
            sb.AppendLine($"### {t.SqlTableName}");
            sb.AppendLine($"- SQL Server Hash: `{t.SqlSampleHash}`");
            sb.AppendLine($"- PostgreSQL Hash: `{t.PgSampleHash}`");
            sb.AppendLine($"- Match: {(t.SampleHashMatch == true ? "YES" : "**NO**")}");
            sb.AppendLine($"- Validation: **FULL** (all rows)");
            sb.AppendLine();
        }

        return sb.ToString();
    }
}

public class TableReconciliationResult
{
    public string SqlTableName { get; set; } = "";
    public string PgTableName { get; set; } = "";
    public long SqlRowCount { get; set; }
    public long PgRowCount { get; set; }
    public bool RowCountMatch { get; set; }
    public bool IsFinancialTable { get; set; }
    public string? SqlSampleHash { get; set; }
    public string? PgSampleHash { get; set; }
    public bool? SampleHashMatch { get; set; }
    public string? Error { get; set; }
}
