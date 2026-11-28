using System.Globalization;
using Grpc.Core;
using KoreNet.AzureSql.Grpc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

// The generated proto types share names with the entities; alias to keep both readable.
using Cert = KoreNet.AzureSql.Entities.Certification;
using Db = KoreNet.AzureSql.Entities.Settlement;
using Ev = KoreNet.AzureSql.Entities.Evidence;
using Kr = KoreNet.AzureSql.Entities.Krpt;
using Pay = KoreNet.AzureSql.Entities.Payments;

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

    /// <summary>
    /// Domains still served by PostgreSQL. Empty: every domain now has a table on
    /// Azure SQL, so no RPC returns UNIMPLEMENTED.
    /// </summary>
    /// <remarks>Public because the host serves it, so the gap is observable.</remarks>
    public static readonly IReadOnlyDictionary<string, string> PendingMigration =
        new Dictionary<string, string>(StringComparer.Ordinal);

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

    // ---------- transactions (payments.payment_instructions) ----------

    public override async Task<TransactionResponse> CreateTransaction(
        TransactionRequest request, ServerCallContext context)
    {
        // transaction_id on the wire is the idempotency key. Replay returns the
        // stored instruction rather than creating a second one (§18A.2).
        var key = request.Metadata.TryGetValue("idempotency_key", out var k) && !string.IsNullOrWhiteSpace(k)
            ? k
            : throw new RpcException(new Status(StatusCode.InvalidArgument,
                "metadata['idempotency_key'] is required. Without it a retried call " +
                "creates a second instruction for the same payment."));

        var existing = await _db.PaymentInstructions.AsNoTracking()
            .FirstOrDefaultAsync(x => x.IdempotencyKey == key, context.CancellationToken);
        if (existing is not null)
        {
            _logger.LogInformation("Instruction {Key} already exists; returning stored copy.", key);
            return ToProto(existing, "already exists");
        }

        var entity = new Pay.PaymentInstruction
        {
            IdempotencyKey = key,
            InstructionType = string.IsNullOrWhiteSpace(request.TransactionType)
                ? "CREDIT_TRANSFER" : request.TransactionType,
            Status = "RECEIVED",
            Tier = Pay.EvidenceTier.Unclassified,
            Amount = Money(request.Amount, nameof(request.Amount)),
            Currency = request.Currency,
            ChargeBearerCode = request.Metadata.TryGetValue("charge_bearer", out var cb)
                && !string.IsNullOrWhiteSpace(cb) ? cb : Pay.ChargeBearer.Shared,
            DebtorAccount = Nullable(request.Sender),
            CreditorAccount = Nullable(request.Receiver),
            CorrelationId = request.Metadata.TryGetValue("correlation_id", out var cid)
                && !string.IsNullOrWhiteSpace(cid) ? cid : Guid.NewGuid().ToString(),
            Uetr = request.Metadata.TryGetValue("uetr", out var u) ? Nullable(u) : null,
            ExternalReference = request.Metadata.TryGetValue("external_reference", out var er)
                ? Nullable(er) : null,
            EndToEndId = request.Metadata.TryGetValue("end_to_end_id", out var e2e)
                ? Nullable(e2e) : null,
            CreatedAt = DateTimeOffset.UtcNow,
            CreatedBy = ResolveCaller(context),
        };

        _db.PaymentInstructions.Add(entity);
        await _db.SaveChangesAsync(context.CancellationToken);
        return ToProto(entity, "created");
    }

    public override async Task<TransactionResponse> GetTransaction(
        GetTransactionRequest request, ServerCallContext context)
    {
        var found = await _db.PaymentInstructions.AsNoTracking()
            .FirstOrDefaultAsync(x => x.IdempotencyKey == request.TransactionId,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No instruction '{request.TransactionId}'."));

        return ToProto(found, "found");
    }

    public override async Task<StatusResponse> UpdateTransactionStatus(
        UpdateStatusRequest request, ServerCallContext context)
    {
        var entity = await _db.PaymentInstructions
            .FirstOrDefaultAsync(x => x.IdempotencyKey == request.TransactionId,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No instruction '{request.TransactionId}'."));

        entity.Status = request.Status;
        await _db.SaveChangesAsync(context.CancellationToken);

        _logger.LogInformation(
            "Instruction {Key} status -> {Status}. reason={Reason} correlationId={CorrelationId}",
            entity.IdempotencyKey, request.Status, request.Reason, entity.CorrelationId);

        return new StatusResponse { Success = true, Message = $"status set to {request.Status}" };
    }

    public override async Task<TransactionListResponse> ListTransactions(
        ListTransactionsRequest request, ServerCallContext context)
    {
        var (page, limit) = Paging(request.Page, request.Limit);
        var q = _db.PaymentInstructions.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(request.StatusFilter))
        {
            q = q.Where(x => x.Status == request.StatusFilter);
        }

        if (!string.IsNullOrWhiteSpace(request.SenderFilter))
        {
            q = q.Where(x => x.DebtorAccount == request.SenderFilter);
        }

        if (!string.IsNullOrWhiteSpace(request.AccountFilter))
        {
            q = q.Where(x => x.DebtorAccount == request.AccountFilter
                          || x.CreditorAccount == request.AccountFilter);
        }

        if (!string.IsNullOrWhiteSpace(request.ReferenceFilter))
        {
            q = q.Where(x => x.ExternalReference == request.ReferenceFilter
                          || x.EndToEndId == request.ReferenceFilter);
        }

        if (Instant(request.DateFrom) is { } from)
        {
            q = q.Where(x => x.CreatedAt >= from);
        }

        if (Instant(request.DateTo) is { } to)
        {
            q = q.Where(x => x.CreatedAt <= to);
        }

        var total = await q.CountAsync(context.CancellationToken);
        var rows = await q.OrderByDescending(x => x.CreatedAt)
            .Skip((page - 1) * limit).Take(limit)
            .ToListAsync(context.CancellationToken);

        var response = new TransactionListResponse { TotalCount = total, Page = page, Limit = limit };
        response.Transactions.AddRange(rows.Select(x => ToProto(x, "listed")));
        return response;
    }

    // ---------- settlement (settlement.settlements) ----------

    public override async Task<SettlementResponse> CreateSettlement(
        SettlementRequest request, ServerCallContext context)
    {
        if (request.TransactionIds.Count != 1)
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument,
                "Exactly one instruction per settlement. A settlement covering several " +
                "instructions cannot be reconciled against a single bank acknowledgement."));
        }

        var key = request.TransactionIds[0];
        var instruction = await _db.PaymentInstructions.AsNoTracking()
            .FirstOrDefaultAsync(x => x.IdempotencyKey == key, context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No instruction '{key}' to settle."));

        var reference = request.Parameters.TryGetValue("settlement_reference", out var r)
            && !string.IsNullOrWhiteSpace(r) ? r : $"SETL-{key}";

        var existing = await _db.Settlements.AsNoTracking()
            .FirstOrDefaultAsync(x => x.SettlementReference == reference, context.CancellationToken);
        if (existing is not null)
        {
            return ToProto(existing, key, "already exists");
        }

        // Always PENDING. Reaching ACKNOWLEDGED or FINAL requires bank evidence,
        // which this call does not carry.
        var entity = new Db.SettlementRecord
        {
            InstructionPk = instruction.InstructionPk,
            SettlementReference = reference,
            State = Db.SettlementState.Pending,
            Amount = Money(request.TotalAmount, nameof(request.TotalAmount)),
            Currency = request.Currency,
            CorrelationId = instruction.CorrelationId,
            CreatedAt = DateTimeOffset.UtcNow,
        };

        _db.Settlements.Add(entity);
        await _db.SaveChangesAsync(context.CancellationToken);
        return ToProto(entity, key, "created as PENDING; bank evidence required for finality");
    }

    public override async Task<SettlementResponse> GetSettlement(
        GetSettlementRequest request, ServerCallContext context)
    {
        var found = await _db.Settlements.AsNoTracking()
            .FirstOrDefaultAsync(x => x.SettlementReference == request.SettlementId,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No settlement '{request.SettlementId}'."));

        var key = await _db.PaymentInstructions.AsNoTracking()
            .Where(x => x.InstructionPk == found.InstructionPk)
            .Select(x => x.IdempotencyKey)
            .FirstOrDefaultAsync(context.CancellationToken) ?? string.Empty;

        return ToProto(found, key, "found");
    }

    public override async Task<StatusResponse> UpdateSettlementStatus(
        UpdateSettlementStatusRequest request, ServerCallContext context)
    {
        if (Db.SettlementState.RequireBankEvidence.Contains(request.Status))
        {
            throw new RpcException(new Status(StatusCode.PermissionDenied,
                $"'{request.Status}' cannot be set through a status update. It asserts that a " +
                "bank acknowledged the payment, so it must be reached by recording the " +
                "acknowledgement itself. A status field is not evidence."));
        }

        if (!Db.SettlementState.All.Contains(request.Status))
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument,
                $"Unknown settlement state '{request.Status}'."));
        }

        var entity = await _db.Settlements
            .FirstOrDefaultAsync(x => x.SettlementReference == request.SettlementId,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No settlement '{request.SettlementId}'."));

        entity.State = request.Status;
        entity.LastError = Nullable(request.Reason);
        if (request.Status == Db.SettlementState.Submitted && entity.SubmittedAt is null)
        {
            entity.SubmittedAt = DateTimeOffset.UtcNow;
        }

        await _db.SaveChangesAsync(context.CancellationToken);
        return new StatusResponse { Success = true, Message = $"state set to {request.Status}" };
    }

    // ---------- audit (evidence.audit_events) ----------

    public override async Task<StatusResponse> CreateAuditEvent(
        AuditEventRequest request, ServerCallContext context)
    {
        var eventId = request.Details.TryGetValue("event_id", out var id) && !string.IsNullOrWhiteSpace(id)
            ? id
            : Guid.NewGuid().ToString("N");

        var already = await _db.AuditEvents.AsNoTracking()
            .AnyAsync(x => x.EventId == eventId, context.CancellationToken);
        if (already)
        {
            return new StatusResponse { Success = true, Message = "already recorded" };
        }

        var actor = Nullable(request.UserId) ?? ResolveCaller(context);
        var occurredAt = Instant(request.Timestamp) ?? DateTimeOffset.UtcNow;

        var previousHash = await _db.AuditEvents.AsNoTracking()
            .OrderByDescending(x => x.EventPk)
            .Select(x => x.EntryHash)
            .FirstOrDefaultAsync(context.CancellationToken);

        var entity = new Ev.AuditEvent
        {
            EventId = eventId,
            EventType = request.EventType,
            EntityType = request.EntityType,
            EntityId = request.EntityId,
            Action = request.Action,
            Actor = actor,
            CorrelationId = request.Details.TryGetValue("correlation_id", out var cid)
                && !string.IsNullOrWhiteSpace(cid) ? cid : Guid.NewGuid().ToString(),
            Uetr = request.Details.TryGetValue("uetr", out var u) ? Nullable(u) : null,
            KoreId = request.Details.TryGetValue("kore_id", out var k) ? Nullable(k) : null,
            OccurredAt = occurredAt,
            RecordedAt = DateTimeOffset.UtcNow,
            Detail = request.Details.Count == 0 ? null : string.Join(";",
                request.Details.OrderBy(p => p.Key, StringComparer.Ordinal)
                    .Select(p => $"{p.Key}={p.Value}")),
            PreviousHash = previousHash,
        };

        // Computed here, never taken from the caller: a chain hash supplied by the
        // party being audited proves nothing.
        entity.EntryHash = ComputeEntryHash(entity);

        _db.AuditEvents.Add(entity);
        try
        {
            await _db.SaveChangesAsync(context.CancellationToken);
        }
        catch (DbUpdateException ex)
        {
            // The chain trigger rejects a concurrent writer that read the same
            // predecessor. Failing is correct; the caller retries onto the new tip.
            _db.ChangeTracker.Clear();
            throw new RpcException(new Status(StatusCode.Aborted,
                "Audit chain advanced concurrently; retry. " + ex.GetBaseException().Message));
        }

        return new StatusResponse { Success = true, Message = entity.EntryHash };
    }

    public override async Task<AuditTrailResponse> GetAuditTrail(
        AuditTrailRequest request, ServerCallContext context)
    {
        var q = _db.AuditEvents.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(request.EntityId))
        {
            q = q.Where(x => x.EntityId == request.EntityId);
        }

        if (!string.IsNullOrWhiteSpace(request.EntityType))
        {
            q = q.Where(x => x.EntityType == request.EntityType);
        }

        if (Instant(request.DateFrom) is { } from)
        {
            q = q.Where(x => x.OccurredAt >= from);
        }

        if (Instant(request.DateTo) is { } to)
        {
            q = q.Where(x => x.OccurredAt <= to);
        }

        var total = await q.CountAsync(context.CancellationToken);
        var limit = request.Limit is < 1 or > 1000 ? 200 : request.Limit;
        var rows = await q.OrderBy(x => x.EventPk).Take(limit)
            .ToListAsync(context.CancellationToken);

        var response = new AuditTrailResponse { TotalCount = total };
        foreach (var x in rows)
        {
            var e = new Grpc.AuditEvent
            {
                EventId = x.EventId,
                EventType = x.EventType,
                EntityId = x.EntityId,
                EntityType = x.EntityType,
                Action = x.Action,
                UserId = x.Actor,
                Timestamp = Text(x.OccurredAt),
            };
            e.Details.Add("entry_hash", x.EntryHash);
            e.Details.Add("previous_hash", x.PreviousHash ?? string.Empty);
            e.Details.Add("correlation_id", x.CorrelationId);
            e.Details.Add("recorded_at", Text(x.RecordedAt));
            response.Events.Add(e);
        }

        return response;
    }

    /// <summary>SHA-256 over the event's identifying fields and its predecessor's hash.</summary>
    internal static string ComputeEntryHash(Ev.AuditEvent e)
    {
        var payload = string.Join("\u001f",
            e.PreviousHash ?? string.Empty,
            e.EventId, e.EventType, e.EntityType, e.EntityId, e.Action, e.Actor,
            e.CorrelationId, e.Uetr ?? string.Empty, e.KoreId ?? string.Empty,
            e.OccurredAt.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
            e.Detail ?? string.Empty);

        return Convert.ToHexString(
            System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
    }

    // ---------- compliance (certification.*) ----------

    public override async Task<ComplianceCheckResponse> RunComplianceCheck(
        ComplianceCheckRequest request, ServerCallContext context)
    {
        var reference = request.Parameters.TryGetValue("check_reference", out var r)
            && !string.IsNullOrWhiteSpace(r) ? r : $"CHK-{Guid.NewGuid():N}";

        var existing = await _db.ComplianceChecks.AsNoTracking()
            .FirstOrDefaultAsync(x => x.CheckReference == reference, context.CancellationToken);
        if (existing is not null)
        {
            return await BuildComplianceResponseAsync(existing.CheckPk, context);
        }

        // Recorded as PENDING. A screening result is the screener's to report;
        // this call registers that one was requested, not that it passed.
        var entity = new Cert.ComplianceCheck
        {
            CheckReference = reference,
            Regulation = request.Regulations.FirstOrDefault() ?? "UNSPECIFIED",
            EntityType = request.EntityType,
            EntityId = request.EntityId,
            Status = Cert.ComplianceStatus.Pending,
            BlockingViolationCount = 0,
            PerformedAt = DateTimeOffset.UtcNow,
            PerformedBy = ResolveCaller(context),
            CorrelationId = request.Parameters.TryGetValue("correlation_id", out var cid)
                && !string.IsNullOrWhiteSpace(cid) ? cid : Guid.NewGuid().ToString(),
        };

        _db.ComplianceChecks.Add(entity);
        await _db.SaveChangesAsync(context.CancellationToken);
        return await BuildComplianceResponseAsync(entity.CheckPk, context);
    }

    public override async Task<ComplianceReportResponse> GetComplianceReport(
        ComplianceReportRequest request, ServerCallContext context)
    {
        var q = _db.ComplianceChecks.AsNoTracking().AsQueryable();

        if (request.Regulations.Count > 0)
        {
            q = q.Where(x => request.Regulations.Contains(x.Regulation));
        }

        if (Instant(request.DateFrom) is { } from)
        {
            q = q.Where(x => x.PerformedAt >= from);
        }

        if (Instant(request.DateTo) is { } to)
        {
            q = q.Where(x => x.PerformedAt <= to);
        }

        var total = await q.CountAsync(context.CancellationToken);
        var passed = await q.CountAsync(x => x.Status == Cert.ComplianceStatus.Pass,
            context.CancellationToken);
        var blocked = await q.CountAsync(x => x.BlockingViolationCount > 0,
            context.CancellationToken);

        return new ComplianceReportResponse
        {
            ReportId = $"RPT-{Guid.NewGuid():N}",
            // Counts, not a verdict. A report that a screen ran is not a clearance.
            Status = $"checks={total} passed={passed} withBlockingViolations={blocked}",
            GeneratedAt = Text(DateTimeOffset.UtcNow),
        };
    }

    // ---------- KRPT (krpt.*) ----------

    public override async Task<StatusResponse> TriggerKRPT(
        KRPTTriggerRequest request, ServerCallContext context)
    {
        var krptId = request.Parameters.TryGetValue("krpt_id", out var k)
            && !string.IsNullOrWhiteSpace(k) ? k : $"KRPT-{Guid.NewGuid():N}";

        if (await _db.KrptRuns.AsNoTracking()
                .AnyAsync(x => x.KrptId == krptId, context.CancellationToken))
        {
            return new StatusResponse { Success = true, Message = $"{krptId} already exists" };
        }

        if (!int.TryParse(request.Parameters.GetValueOrDefault("signature_threshold"),
                NumberStyles.Integer, CultureInfo.InvariantCulture, out var threshold)
            || threshold < 1)
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument,
                "parameters['signature_threshold'] must be a positive integer."));
        }

        // Always DRAFT. Authorisation requires signatures that do not exist yet,
        // and the database refuses AUTHORISED below threshold regardless.
        var entity = new Kr.KrptRun
        {
            KrptId = krptId,
            Issuer = ResolveCaller(context),
            VaultId = request.EntityId,
            InstructionType = request.TriggerType,
            Amount = Money(request.Parameters.GetValueOrDefault("amount", "0"), "amount"),
            Currency = request.Parameters.GetValueOrDefault("currency", "EUR"),
            TargetVaultId = Nullable(request.Parameters.GetValueOrDefault("target_vault_id")),
            OperationReference = request.Parameters.GetValueOrDefault("operation_reference", krptId),
            SignatureThreshold = threshold,
            Status = Kr.KrptStatus.Draft,
            CreatedAt = DateTimeOffset.UtcNow,
            CorrelationId = request.Parameters.GetValueOrDefault("correlation_id")
                ?? Guid.NewGuid().ToString(),
        };

        _db.KrptRuns.Add(entity);
        await _db.SaveChangesAsync(context.CancellationToken);

        return new StatusResponse
        {
            Success = true,
            Message = $"{krptId} created as DRAFT; {threshold} signature(s) required",
        };
    }

    public override async Task<KRPTStatusResponse> GetKRPTStatus(
        KRPTStatusRequest request, ServerCallContext context)
    {
        var run = await _db.KrptRuns.AsNoTracking()
            .FirstOrDefaultAsync(x => x.KrptId == request.TriggerId, context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"No KRPT '{request.TriggerId}'."));

        var signatures = await _db.KrptSignatures.AsNoTracking()
            .Where(x => x.RunPk == run.RunPk)
            .ToListAsync(context.CancellationToken);

        var response = new KRPTStatusResponse
        {
            TriggerId = run.KrptId,
            Status = run.Status,
            TriggerType = run.InstructionType,
            CreatedAt = Text(run.CreatedAt),
            CompletedAt = run.ExecutedAt is null ? string.Empty : Text(run.ExecutedAt.Value),
        };

        response.Results.Add("signature_threshold",
            run.SignatureThreshold.ToString(CultureInfo.InvariantCulture));
        response.Results.Add("signatures_collected",
            signatures.Count.ToString(CultureInfo.InvariantCulture));
        // Distinguished so an automated signature is not read as human approval.
        response.Results.Add("human_signatures",
            signatures.Count(s => s.SignerKind == Kr.SignerKind.Human)
                .ToString(CultureInfo.InvariantCulture));
        response.Results.Add("vault_id", run.VaultId);
        response.Results.Add("amount", Text(run.Amount));
        response.Results.Add("currency", run.Currency);
        response.Results.Add("correlation_id", run.CorrelationId);
        return response;
    }

    private async Task<ComplianceCheckResponse> BuildComplianceResponseAsync(
        long checkPk, ServerCallContext context)
    {
        var check = await _db.ComplianceChecks.AsNoTracking()
            .FirstAsync(x => x.CheckPk == checkPk, context.CancellationToken);
        var violations = await _db.ComplianceViolations.AsNoTracking()
            .Where(x => x.CheckPk == checkPk)
            .ToListAsync(context.CancellationToken);

        var response = new ComplianceCheckResponse
        {
            CheckId = check.CheckReference,
            Status = check.Status,
            CompletedAt = Text(check.PerformedAt),
            ComplianceScore = (double?)check.Score ?? 0d,
        };

        foreach (var v in violations)
        {
            response.Violations.Add(new ComplianceViolation
            {
                Regulation = v.Regulation,
                ViolationType = v.ViolationType,
                Description = v.Description,
                Severity = v.Severity,
            });
        }

        return response;
    }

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

    private static TransactionResponse ToProto(Pay.PaymentInstruction x, string message)
    {
        var r = new TransactionResponse
        {
            TransactionId = x.IdempotencyKey,
            Status = x.Status,
            Amount = Text(x.Amount),
            Currency = x.Currency,
            Sender = x.DebtorAccount ?? string.Empty,
            Receiver = x.CreditorAccount ?? string.Empty,
            CreatedAt = Text(x.CreatedAt),
            UpdatedAt = Text(x.CreatedAt),
            Message = message,
        };

        r.Metadata.Add("tier", x.Tier);
        r.Metadata.Add("charge_bearer", x.ChargeBearerCode);
        r.Metadata.Add("correlation_id", x.CorrelationId);
        r.Metadata.Add("instruction_type", x.InstructionType);
        if (x.Uetr is not null)
        {
            r.Metadata.Add("uetr", x.Uetr);
        }

        if (x.ExternalReference is not null)
        {
            r.Metadata.Add("external_reference", x.ExternalReference);
        }

        // Externally assigned; present only once the counterparty supplied it.
        if (x.BankReference is not null)
        {
            r.Metadata.Add("bank_reference", x.BankReference);
        }

        if (x.ProviderReference is not null)
        {
            r.Metadata.Add("provider_reference", x.ProviderReference);
        }

        return r;
    }

    private static SettlementResponse ToProto(Db.SettlementRecord x, string instructionKey, string message)
    {
        var r = new SettlementResponse
        {
            SettlementId = x.SettlementReference,
            Status = x.State,
            TotalAmount = Text(x.Amount),
            Currency = x.Currency,
            CreatedAt = Text(x.CreatedAt),
            UpdatedAt = Text(x.BecameFinalAt ?? x.AcknowledgedAt ?? x.SubmittedAt ?? x.CreatedAt),
            Message = message,
        };

        if (!string.IsNullOrEmpty(instructionKey))
        {
            r.TransactionIds.Add(instructionKey);
        }

        return r;
    }

    private static string Text(decimal d) => d.ToString(CultureInfo.InvariantCulture);

    /// <summary>
    /// Caller identity from request metadata. Neither HttpContext nor
    /// AuthContext.PeerIdentity is safe here: the first throws when the service is
    /// not hosted by ASP.NET Core, the second throws when no peer identity is set.
    /// </summary>
    private static string ResolveCaller(ServerCallContext context)
    {
        var caller = context.RequestHeaders?
            .FirstOrDefault(h => string.Equals(h.Key, "x-kore-caller", StringComparison.OrdinalIgnoreCase))?
            .Value;

        return string.IsNullOrWhiteSpace(caller) ? "korenet-data-service" : caller;
    }

    private static string Text(DateTimeOffset d) => d.ToString("O", CultureInfo.InvariantCulture);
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
