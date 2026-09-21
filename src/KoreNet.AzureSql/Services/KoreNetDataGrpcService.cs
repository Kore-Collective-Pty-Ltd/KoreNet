using System.Globalization;
using Grpc.Core;
using KoreNet.AzureSql.Grpc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

// The generated proto types share names with the entities; alias to keep both readable.
using Db = KoreNet.AzureSql.Entities.Settlement;

namespace KoreNet.AzureSql.Services;

/// <summary>
/// The Azure SQL data boundary. Modules call this instead of opening their own
/// connection to another module's tables (architecture §3C.1).
/// </summary>
/// <remarks>
/// RPCs whose tables have not yet been migrated to Azure SQL throw
/// <see cref="StatusCode.Unimplemented"/>. They do not return an empty result:
/// an empty page is indistinguishable from "no data" and would let a caller
/// conclude there are no transactions when the table simply does not exist here
/// yet.
/// </remarks>
public sealed class KoreNetDataGrpcService : KoreNetDataService.KoreNetDataServiceBase
{
    private readonly KoreNetSqlDbContext _db;
    private readonly ILogger<KoreNetDataGrpcService> _logger;

    public KoreNetDataGrpcService(KoreNetSqlDbContext db, ILogger<KoreNetDataGrpcService> logger)
    {
        _db = db;
        _logger = logger;
    }

    /// <summary>Domains still served by PostgreSQL, with the migration each awaits.</summary>
    internal static readonly IReadOnlyDictionary<string, string> PendingMigration =
        new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["transactions"] = "settlement.transactions",
            ["settlement"] = "settlement.settlements",
            ["audit"] = "evidence.audit_events",
            ["compliance"] = "certification.compliance_checks",
            ["krpt"] = "krpt.trigger_runs",
        };

    private static RpcException NotYetMigrated(string domain)
    {
        var table = PendingMigration[domain];
        return new RpcException(new Status(
            StatusCode.Unimplemented,
            $"The '{domain}' domain is not yet on Azure SQL. It awaits the migration " +
            $"that creates {table}. This call fails rather than returning an empty " +
            $"result, which a caller could not distinguish from 'no data'."));
    }

    // ---------- bank statements ----------

    public override async Task<BankStatementResponse> IngestBankStatement(
        IngestBankStatementRequest request, ServerCallContext context)
    {
        var s = request.Statement
            ?? throw new RpcException(new Status(StatusCode.InvalidArgument, "statement is required"));

        var existing = await _db.BankStatements
            .AsNoTracking()
            .FirstOrDefaultAsync(x => x.BankBic == s.BankBic && x.StatementId == s.StatementId,
                context.CancellationToken);

        if (existing is not null)
        {
            // Replay is expected: collectors re-read the same file. Return what is
            // already stored rather than creating a second copy.
            _logger.LogInformation(
                "Statement {Bic}/{StatementId} already ingested; returning stored copy. correlationId={CorrelationId}",
                s.BankBic, s.StatementId, request.CorrelationId);
            return await BuildResponseAsync(existing.StatementPk, "already ingested", context);
        }

        var entity = new Db.BankStatement
        {
            BankBic = s.BankBic,
            StatementId = s.StatementId,
            AccountIdentifier = s.AccountIdentifier,
            AccountName = Nullable(s.AccountName),
            Currency = s.Currency,
            OpeningBalance = Money(s.OpeningBalance, nameof(s.OpeningBalance)),
            ClosingBalance = Money(s.ClosingBalance, nameof(s.ClosingBalance)),
            CreditTotal = Money(s.CreditTotal, nameof(s.CreditTotal)),
            DebitTotal = Money(s.DebitTotal, nameof(s.DebitTotal)),
            EntryCount = s.EntryCount,
            Balanced = s.Balanced,
            StatementDate = Date(s.StatementDate),
            PeriodFrom = Instant(s.PeriodFrom),
            PeriodTo = Instant(s.PeriodTo),
            SourceChannel = s.SourceChannel,
            SourceFormat = s.SourceFormat,
            SourceFileName = s.SourceFileName,
            SourceSha256 = s.SourceSha256,
            CollectedAt = Instant(s.CollectedAt) ?? DateTimeOffset.UtcNow,
            IngestedAt = DateTimeOffset.UtcNow,
            CorrelationId = Nullable(request.CorrelationId),
        };

        foreach (var e in request.Entries)
        {
            entity.Entries.Add(new Db.BankStatementEntry
            {
                EntryRef = e.EntryRef,
                Side = e.Side,
                Amount = Money(e.Amount, nameof(e.Amount)),
                Currency = e.Currency,
                ValueDate = Date(e.ValueDate),
                BookingDate = Date(e.BookingDate),
                Counterparty = Nullable(e.Counterparty),
                CounterpartyAccount = Nullable(e.CounterpartyAccount),
                Remittance = Nullable(e.Remittance),
                Uetr = Nullable(e.Uetr),
                EndToEndId = Nullable(e.EndToEndId),
                BankReference = Nullable(e.BankReference),
            });
        }

        _db.BankStatements.Add(entity);
        await _db.SaveChangesAsync(context.CancellationToken);

        return await BuildResponseAsync(entity.StatementPk, "ingested", context);
    }

    public override async Task<BankStatementResponse> GetBankStatement(
        GetBankStatementRequest request, ServerCallContext context)
    {
        var found = await _db.BankStatements.AsNoTracking()
            .FirstOrDefaultAsync(x => x.BankBic == request.BankBic
                                   && x.StatementId == request.StatementId,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No statement {request.BankBic}/{request.StatementId}."));

        return await BuildResponseAsync(found.StatementPk, "found", context);
    }

    public override async Task<BankStatementListResponse> ListBankStatements(
        ListBankStatementsRequest request, ServerCallContext context)
    {
        var (page, limit) = Paging(request.Page, request.Limit);
        var q = _db.BankStatements.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(request.BankBic))
        {
            q = q.Where(x => x.BankBic == request.BankBic);
        }

        if (!string.IsNullOrWhiteSpace(request.AccountIdentifier))
        {
            q = q.Where(x => x.AccountIdentifier == request.AccountIdentifier);
        }

        if (request.UnbalancedOnly)
        {
            q = q.Where(x => !x.Balanced);
        }

        var total = await q.CountAsync(context.CancellationToken);
        var rows = await q.OrderByDescending(x => x.CollectedAt)
            .Skip((page - 1) * limit).Take(limit)
            .ToListAsync(context.CancellationToken);

        var response = new BankStatementListResponse { TotalCount = total, Page = page, Limit = limit };
        response.Statements.AddRange(rows.Select(ToProto));
        return response;
    }

    public override async Task<StatementEntryListResponse> ListStatementEntries(
        ListStatementEntriesRequest request, ServerCallContext context)
    {
        var (page, limit) = Paging(request.Page, request.Limit);
        var q = _db.BankStatementEntries.AsNoTracking()
            .Where(x => x.StatementPk == request.StatementPk);

        var total = await q.CountAsync(context.CancellationToken);
        var rows = await q.OrderBy(x => x.EntryPk)
            .Skip((page - 1) * limit).Take(limit)
            .ToListAsync(context.CancellationToken);

        var response = new StatementEntryListResponse { TotalCount = total };
        response.Entries.AddRange(rows.Select(ToProto));
        return response;
    }

    public override async Task<StatementEntryListResponse> FindEntryByUetr(
        FindEntryByUetrRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request.Uetr))
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument, "uetr is required"));
        }

        // uetr is CS_AS collated, so this comparison is case-sensitive in the database.
        var rows = await _db.BankStatementEntries.AsNoTracking()
            .Where(x => x.Uetr == request.Uetr)
            .OrderBy(x => x.EntryPk)
            .ToListAsync(context.CancellationToken);

        var response = new StatementEntryListResponse { TotalCount = rows.Count };
        response.Entries.AddRange(rows.Select(ToProto));
        return response;
    }

    public override async Task<StatusResponse> RecordCollectionAttempt(
        RecordCollectionAttemptRequest request, ServerCallContext context)
    {
        _db.BankStatementCollections.Add(new Db.BankStatementCollection
        {
            BankBic = request.BankBic,
            AccountIdentifier = Nullable(request.AccountIdentifier),
            SourceChannel = request.SourceChannel,
            AttemptedAt = DateTimeOffset.UtcNow,
            Outcome = request.Outcome,
            FilesFound = request.FilesFound,
            StatementsIngested = request.StatementsIngested,
            Detail = Nullable(request.Detail),
            CorrelationId = Nullable(request.CorrelationId),
        });

        await _db.SaveChangesAsync(context.CancellationToken);
        return new StatusResponse { Success = true, Message = "recorded" };
    }

    // ---------- carried over, pending migration ----------

    public override Task<TransactionResponse> CreateTransaction(TransactionRequest r, ServerCallContext c)
        => throw NotYetMigrated("transactions");

    public override Task<TransactionResponse> GetTransaction(GetTransactionRequest r, ServerCallContext c)
        => throw NotYetMigrated("transactions");

    public override Task<StatusResponse> UpdateTransactionStatus(UpdateStatusRequest r, ServerCallContext c)
        => throw NotYetMigrated("transactions");

    public override Task<TransactionListResponse> ListTransactions(ListTransactionsRequest r, ServerCallContext c)
        => throw NotYetMigrated("transactions");

    public override Task<SettlementResponse> CreateSettlement(SettlementRequest r, ServerCallContext c)
        => throw NotYetMigrated("settlement");

    public override Task<SettlementResponse> GetSettlement(GetSettlementRequest r, ServerCallContext c)
        => throw NotYetMigrated("settlement");

    public override Task<StatusResponse> UpdateSettlementStatus(UpdateSettlementStatusRequest r, ServerCallContext c)
        => throw NotYetMigrated("settlement");

    public override Task<StatusResponse> CreateAuditEvent(AuditEventRequest r, ServerCallContext c)
        => throw NotYetMigrated("audit");

    public override Task<AuditTrailResponse> GetAuditTrail(AuditTrailRequest r, ServerCallContext c)
        => throw NotYetMigrated("audit");

    public override Task<ComplianceCheckResponse> RunComplianceCheck(ComplianceCheckRequest r, ServerCallContext c)
        => throw NotYetMigrated("compliance");

    public override Task<ComplianceReportResponse> GetComplianceReport(ComplianceReportRequest r, ServerCallContext c)
        => throw NotYetMigrated("compliance");

    public override Task<StatusResponse> TriggerKRPT(KRPTTriggerRequest r, ServerCallContext c)
        => throw NotYetMigrated("krpt");

    public override Task<KRPTStatusResponse> GetKRPTStatus(KRPTStatusRequest r, ServerCallContext c)
        => throw NotYetMigrated("krpt");

    public override async Task<HealthCheckResponse> HealthCheck(
        HealthCheckRequest request, ServerCallContext context)
    {
        var reachable = await _db.Database.CanConnectAsync(context.CancellationToken);
        var response = new HealthCheckResponse
        {
            Status = reachable ? "SERVING" : "NOT_SERVING",
            Version = typeof(KoreNetDataGrpcService).Assembly.GetName().Version?.ToString() ?? "unknown",
            Timestamp = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture),
        };
        response.Dependencies.Add("azure-sql", reachable ? "reachable" : "unreachable");
        return response;
    }

    // ---------- conversion ----------

    private async Task<BankStatementResponse> BuildResponseAsync(
        long statementPk, string message, ServerCallContext context)
    {
        var statement = await _db.BankStatements.AsNoTracking()
            .FirstAsync(x => x.StatementPk == statementPk, context.CancellationToken);
        var entries = await _db.BankStatementEntries.AsNoTracking()
            .Where(x => x.StatementPk == statementPk)
            .OrderBy(x => x.EntryPk)
            .ToListAsync(context.CancellationToken);

        var response = new BankStatementResponse
        {
            Statement = ToProto(statement),
            Message = message,
        };
        response.Entries.AddRange(entries.Select(ToProto));
        return response;
    }

    private static Grpc.BankStatement ToProto(Db.BankStatement x) => new()
    {
        StatementPk = x.StatementPk,
        BankBic = x.BankBic,
        StatementId = x.StatementId,
        AccountIdentifier = x.AccountIdentifier,
        AccountName = x.AccountName ?? string.Empty,
        Currency = x.Currency,
        OpeningBalance = Text(x.OpeningBalance),
        ClosingBalance = Text(x.ClosingBalance),
        CreditTotal = Text(x.CreditTotal),
        DebitTotal = Text(x.DebitTotal),
        EntryCount = x.EntryCount,
        Balanced = x.Balanced,
        StatementDate = x.StatementDate?.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) ?? string.Empty,
        PeriodFrom = Text(x.PeriodFrom),
        PeriodTo = Text(x.PeriodTo),
        SourceChannel = x.SourceChannel,
        SourceFormat = x.SourceFormat,
        SourceFileName = x.SourceFileName,
        SourceSha256 = x.SourceSha256,
        CollectedAt = Text(x.CollectedAt),
        IngestedAt = Text(x.IngestedAt),
        CorrelationId = x.CorrelationId ?? string.Empty,
    };

    private static Grpc.StatementEntry ToProto(Db.BankStatementEntry x) => new()
    {
        EntryPk = x.EntryPk,
        StatementPk = x.StatementPk,
        EntryRef = x.EntryRef,
        Side = x.Side,
        Amount = Text(x.Amount),
        Currency = x.Currency,
        ValueDate = x.ValueDate?.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) ?? string.Empty,
        BookingDate = x.BookingDate?.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) ?? string.Empty,
        Counterparty = x.Counterparty ?? string.Empty,
        CounterpartyAccount = x.CounterpartyAccount ?? string.Empty,
        Remittance = x.Remittance ?? string.Empty,
        Uetr = x.Uetr ?? string.Empty,
        EndToEndId = x.EndToEndId ?? string.Empty,
        BankReference = x.BankReference ?? string.Empty,
    };

    private static string Text(decimal d) => d.ToString(CultureInfo.InvariantCulture);

    private static string Text(DateTimeOffset? d) =>
        d?.ToString("O", CultureInfo.InvariantCulture) ?? string.Empty;

    private static string? Nullable(string? s) => string.IsNullOrWhiteSpace(s) ? null : s;

    /// <summary>Parses a decimal string. Rejects rather than rounding or defaulting to zero.</summary>
    internal static decimal Money(string value, string field)
    {
        if (!decimal.TryParse(value, NumberStyles.Number, CultureInfo.InvariantCulture, out var d))
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument,
                $"{field} is not a valid decimal: '{value}'. Money is never inferred or defaulted."));
        }

        return d;
    }

    private static DateOnly? Date(string value) =>
        DateOnly.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) ? d : null;

    private static DateTimeOffset? Instant(string value) =>
        DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture,
            DateTimeStyles.RoundtripKind, out var d) ? d : null;

    internal static (int Page, int Limit) Paging(int page, int limit) =>
        (page < 1 ? 1 : page, limit is < 1 or > 500 ? 100 : limit);
}
