#nullable enable
using System.Globalization;
using System.Text.RegularExpressions;
using System.Xml.Linq;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public class FinancialMessage
{
    public string KoreId { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public string Format { get; set; } = string.Empty;
    public DateTime IngestedAt { get; set; } = DateTime.UtcNow;
    public string Status { get; set; } = "INGESTED";

    // Metadata parsed HONESTLY from the source message. Null when the field is
    // not literally present in the ingested content — never synthesised.
    public string? Uetr { get; set; }
    public string? Reference { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? DebtorBic { get; set; }
    public string? CreditorBic { get; set; }
    public string? Direction { get; set; }
}

public interface IFinancialMessageIngestor
{
    Task<List<FinancialMessage>> GetMessages(DateTime from, DateTime to);
    Task<string> IngestMessage(string content, string format);
    Task<object> GenerateReport(string criteria);
}

/// <summary>
/// Capture-and-query ingestor for genuine financial messages (SWIFT MT and
/// ISO 20022 MX) handed to Sentinel by the PACS / KorePulse controllers.
/// It persists exactly what it is given, extracts only metadata that is
/// literally present in the source, and never fabricates a settlement or
/// confirmation. Fail-closed: no database connection => it throws; empty
/// content => it throws. No in-memory fallback.
/// </summary>
public class FinancialMessageIngestor : IFinancialMessageIngestor
{
    private readonly ILogger<FinancialMessageIngestor> _logger;
    private readonly string _connectionString;

    private static bool _schemaInitialised;
    private static readonly SemaphoreSlim _schemaLock = new(1, 1);

    public FinancialMessageIngestor(SentinelDbContext db, ILogger<FinancialMessageIngestor> logger)
    {
        _logger = logger;
        _connectionString = db.Database.GetConnectionString()
            ?? throw new InvalidOperationException(
                "FinancialMessageIngestor requires a SQL Server connection string (fail-closed).");
    }

    public async Task<string> IngestMessage(string content, string format)
    {
        if (string.IsNullOrWhiteSpace(content))
            throw new ArgumentException("Cannot ingest an empty financial message (fail-closed).", nameof(content));

        var correlationId = Guid.NewGuid().ToString();
        var normalisedFormat = string.IsNullOrWhiteSpace(format) ? "UNKNOWN" : format.Trim();
        var koreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmssfff}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

        var meta = ParseMetadata(content, normalisedFormat);
        var ingestedAt = DateTime.UtcNow;

        await EnsureSchemaAsync();

        const string insert = @"
            INSERT INTO dbo.sentinel_financial_messages
              (kore_id, format, status, content, uetr, reference, amount, currency, debtor_bic, creditor_bic, direction, ingested_at)
            VALUES (@k, @f, @s, @c, @u, @r, @a, @cur, @db, @cb, @dir, @ts)";

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = insert;
        cmd.AddParam("k", koreId);
        cmd.AddParam("f", normalisedFormat);
        cmd.AddParam("s", "INGESTED");
        cmd.AddParam("c", content);
        cmd.AddParam("u", meta.Uetr);
        cmd.AddParam("r", meta.Reference);
        cmd.AddParam("a", meta.Amount);
        cmd.AddParam("cur", meta.Currency);
        cmd.AddParam("db", meta.DebtorBic);
        cmd.AddParam("cb", meta.CreditorBic);
        cmd.AddParam("dir", meta.Direction);
        cmd.AddParam("ts", ingestedAt);
        await cmd.ExecuteNonQueryAsync();

        _logger.LogInformation(
            "Ingested {Format} financial message {KoreId} (uetr={Uetr}, ref={Reference}, dir={Direction}, correlationId={CorrelationId})",
            normalisedFormat, koreId, meta.Uetr ?? "-", meta.Reference ?? "-", meta.Direction ?? "-", correlationId);

        return koreId;
    }

    public async Task<List<FinancialMessage>> GetMessages(DateTime from, DateTime to)
    {
        await EnsureSchemaAsync();

        const string sql = @"
            SELECT kore_id, format, status, content, uetr, reference, amount, currency, debtor_bic, creditor_bic, direction, ingested_at
            FROM dbo.sentinel_financial_messages
            WHERE ingested_at >= @from AND ingested_at <= @to
            ORDER BY ingested_at DESC
            OFFSET 0 ROWS FETCH NEXT 1000 ROWS ONLY";

        var results = new List<FinancialMessage>();
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        cmd.AddParam("from", DateTime.SpecifyKind(from, DateTimeKind.Utc));
        cmd.AddParam("to", DateTime.SpecifyKind(to, DateTimeKind.Utc));
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            results.Add(new FinancialMessage
            {
                KoreId = reader.GetString(0),
                Format = reader.GetString(1),
                Status = reader.GetString(2),
                Content = reader.GetString(3),
                Uetr = reader.IsDBNull(4) ? null : reader.GetString(4),
                Reference = reader.IsDBNull(5) ? null : reader.GetString(5),
                Amount = reader.IsDBNull(6) ? null : reader.GetDecimal(6),
                Currency = reader.IsDBNull(7) ? null : reader.GetString(7),
                DebtorBic = reader.IsDBNull(8) ? null : reader.GetString(8),
                CreditorBic = reader.IsDBNull(9) ? null : reader.GetString(9),
                Direction = reader.IsDBNull(10) ? null : reader.GetString(10),
                IngestedAt = reader.GetFieldValue<DateTime>(11)
            });
        }

        _logger.LogInformation("Retrieved {Count} financial messages from {From} to {To}", results.Count, from, to);
        return results;
    }

    public async Task<object> GenerateReport(string criteria)
    {
        await EnsureSchemaAsync();

        var filter = criteria?.Trim() ?? string.Empty;
        const string sql = @"
            SELECT format,
                   COALESCE(direction, 'UNKNOWN') AS direction,
                   count(*)                        AS n,
                   count(DISTINCT uetr)            AS uetrs,
                   count(DISTINCT currency)        AS currencies,
                   min(ingested_at)                AS first_seen,
                   max(ingested_at)                AS last_seen
            FROM dbo.sentinel_financial_messages
            WHERE (@crit = '' OR format LIKE '%' + @crit + '%')
            GROUP BY format, COALESCE(direction, 'UNKNOWN')
            ORDER BY n DESC";

        var groups = new List<object>();
        long total = 0;
        DateTime? earliest = null;
        DateTime? latest = null;

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        cmd.AddParam("crit", filter);
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            var n = reader.GetInt64(2);
            total += n;
            var first = reader.IsDBNull(5) ? (DateTime?)null : reader.GetFieldValue<DateTime>(5);
            var last = reader.IsDBNull(6) ? (DateTime?)null : reader.GetFieldValue<DateTime>(6);
            if (first.HasValue && (earliest is null || first < earliest)) earliest = first;
            if (last.HasValue && (latest is null || last > latest)) latest = last;

            groups.Add(new
            {
                format = reader.GetString(0),
                direction = reader.GetString(1),
                count = n,
                distinctUetrs = reader.GetInt64(3),
                distinctCurrencies = reader.GetInt64(4),
                firstSeen = first,
                lastSeen = last
            });
        }

        _logger.LogInformation("Generated financial message report (criteria='{Criteria}', total={Total})", filter, total);

        return new
        {
            criteria = filter,
            generatedAt = DateTime.UtcNow,
            totalMessages = total,
            earliest,
            latest,
            groups
        };
    }

    private async Task EnsureSchemaAsync()
    {
        if (_schemaInitialised) return;
        await _schemaLock.WaitAsync();
        try
        {
            if (_schemaInitialised) return;

            const string ddl = @"
                IF OBJECT_ID(N'dbo.sentinel_financial_messages', 'U') IS NULL
                CREATE TABLE dbo.sentinel_financial_messages (
                    kore_id       nvarchar(64)  NOT NULL CONSTRAINT PK_sentinel_financial_messages PRIMARY KEY,
                    format        nvarchar(32)  NOT NULL,
                    status        nvarchar(32)  NOT NULL,
                    content       nvarchar(max) NOT NULL,
                    uetr          nvarchar(64)  NULL,
                    reference     nvarchar(128) NULL,
                    amount        decimal(30,8) NULL,
                    currency      nvarchar(8)   NULL,
                    debtor_bic    nvarchar(16)  NULL,
                    creditor_bic  nvarchar(16)  NULL,
                    direction     nvarchar(16)  NULL,
                    ingested_at   datetime2(6)  NOT NULL
                );
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_sfm_ingested_at' AND object_id = OBJECT_ID(N'dbo.sentinel_financial_messages'))
                CREATE INDEX ix_sfm_ingested_at ON dbo.sentinel_financial_messages (ingested_at);
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_sfm_format' AND object_id = OBJECT_ID(N'dbo.sentinel_financial_messages'))
                CREATE INDEX ix_sfm_format ON dbo.sentinel_financial_messages (format);
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_sfm_uetr' AND object_id = OBJECT_ID(N'dbo.sentinel_financial_messages'))
                CREATE INDEX ix_sfm_uetr ON dbo.sentinel_financial_messages (uetr);";

            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = ddl;
            await cmd.ExecuteNonQueryAsync();
            _schemaInitialised = true;
        }
        finally
        {
            _schemaLock.Release();
        }
    }

    // ---------------------------------------------------------------- parsing

    private sealed record ParsedMetadata(
        string? Uetr, string? Reference, decimal? Amount, string? Currency,
        string? DebtorBic, string? CreditorBic, string? Direction);

    private ParsedMetadata ParseMetadata(string content, string format)
    {
        try
        {
            var trimmed = content.TrimStart();
            if (trimmed.StartsWith("<"))
                return ParseIso20022(content, format);
            if (content.Contains(":20:") || content.Contains("{1:") || content.Contains(":32A:") || content.Contains(":32B:"))
                return ParseSwiftMt(content, format);
            return new ParsedMetadata(null, null, null, null, null, null, DirectionFromFormat(format, null));
        }
        catch (Exception ex)
        {
            // Metadata extraction is best-effort; the raw message is still stored
            // verbatim. Never fabricate values on a parse failure.
            _logger.LogWarning(ex, "Financial message metadata parse failed for format {Format}; storing raw content only", format);
            return new ParsedMetadata(null, null, null, null, null, null, DirectionFromFormat(format, null));
        }
    }

    private static ParsedMetadata ParseIso20022(string content, string format)
    {
        var doc = XDocument.Parse(content);
        var root = doc.Root;
        if (root is null)
            return new ParsedMetadata(null, null, null, null, null, null, DirectionFromFormat(format, null));

        string? Local(params string[] names) =>
            root.Descendants().FirstOrDefault(e => names.Contains(e.Name.LocalName))?.Value?.Trim();

        var amtEl = root.Descendants()
            .FirstOrDefault(e => e.Name.LocalName is "IntrBkSttlmAmt" or "InstdAmt" or "TtlIntrBkSttlmAmt" or "Amt");
        decimal? amount = amtEl is not null &&
            decimal.TryParse(amtEl.Value, NumberStyles.Any, CultureInfo.InvariantCulture, out var a) ? a : null;
        var currency = amtEl?.Attribute("Ccy")?.Value;

        string? BicOf(string agentLocalName) => root.Descendants()
            .FirstOrDefault(e => e.Name.LocalName == agentLocalName)?
            .Descendants().FirstOrDefault(e => e.Name.LocalName is "BICFI" or "BIC")?.Value?.Trim();

        var cdtDbt = Local("CdtDbtInd");
        var direction = cdtDbt switch
        {
            "CRDT" => "INWARD",
            "DBIT" => "OUTWARD",
            _ => DirectionFromFormat(format, null)
        };

        return new ParsedMetadata(
            Uetr: Local("UETR"),
            Reference: Local("EndToEndId", "OrgnlEndToEndId", "TxId", "OrgnlTxId", "MsgId"),
            Amount: amount,
            Currency: currency,
            DebtorBic: BicOf("DbtrAgt"),
            CreditorBic: BicOf("CdtrAgt"),
            Direction: direction);
    }

    private static ParsedMetadata ParseSwiftMt(string content, string format)
    {
        string? Field(string tag)
        {
            var m = Regex.Match(content, $@"(?m)^:{Regex.Escape(tag)}:(.*)$");
            return m.Success ? m.Groups[1].Value.Trim() : null;
        }

        decimal? amount = null;
        string? currency = null;
        var f32 = Field("32A") ?? Field("32B");
        if (f32 is not null)
        {
            var m = Regex.Match(f32, @"^(?:\d{6})?(?<ccy>[A-Z]{3})(?<amt>[\d.,]+)$");
            if (m.Success)
            {
                currency = m.Groups["ccy"].Value;
                var raw = m.Groups["amt"].Value.Replace(".", string.Empty).Replace(",", ".");
                if (decimal.TryParse(raw, NumberStyles.Any, CultureInfo.InvariantCulture, out var a))
                    amount = a;
            }
        }

        var uetrMatch = Regex.Match(content, @"\{121:([0-9a-fA-F\-]{36})\}");
        var uetr = uetrMatch.Success ? uetrMatch.Groups[1].Value : null;

        return new ParsedMetadata(
            Uetr: uetr,
            Reference: Field("20"),
            Amount: amount,
            Currency: currency,
            DebtorBic: null,
            CreditorBic: null,
            Direction: DirectionFromFormat(format, content));
    }

    private static string DirectionFromFormat(string format, string? content)
    {
        var f = format.ToLowerInvariant();
        if (f.Contains("910") || f.Contains("940") || f.Contains("950")) return "INWARD";
        if (f.Contains("103") || f.Contains("pacs.008") || f.Contains("pain.001") || f.Contains("101")) return "OUTWARD";
        if (f.Contains("pacs.002")) return "STATUS";
        return "UNKNOWN";
    }
}
