using System.Text.Json;
using Common.Fabric.Messaging;
using Common.Fabric.Services.TreasuryTransfer;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using KoreNet.API.Controllers;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services.CoreLedger;

/// <summary>
/// CoreLedger deposit records. A deposit is an internal KoreNet ledger entry in
/// <c>fabric.TreasuryTransfers</c>; it never instructs a bank and is never marked
/// complete without a bank-originated UETR.
/// </summary>
public interface ICoreLedgerDepositService
{
    Task<CoreLedgerDepositResult> CreateAsync(CreateDepositRequest request, string initiatedBy, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<CoreLedgerDepositResult>> CreateBulkAsync(IReadOnlyList<CreateDepositRequest> requests, string initiatedBy, string correlationId, CancellationToken ct = default);
    Task<CoreLedgerDepositResult?> VerifyAsync(string depositId, string correlationId, CancellationToken ct = default);
    Task<CoreLedgerDepositView?> GetAsync(string depositId, CancellationToken ct = default);
    Task<CoreLedgerDepositPage> ListAsync(string? bankId, string? depositType, int page, int pageSize, CancellationToken ct = default);
}

public static class CoreLedgerDeposits
{
    public const string TransferType = "coreledger_deposit";
    public const string Recipient = "KORENET-CORELEDGER";
    public const string StatusAwaitingBankEvidence = "AWAITING_BANK_EVIDENCE";
    public const string StatusRejected = "REJECTED";
    public const string StatusCompleted = "COMPLETED";
    public const string StatusBankConfirmedUnreconciled = "BANK_CONFIRMED_UNRECONCILED";
    public const string WorkflowType = "CORELEDGER_DEPOSIT_INTAKE";
    public const string EventHub = "coreledger-events";
    public const string EvidenceUnverified = "UNVERIFIED_AT_BANK";
    public const string VaultLinkReferenceOnly = "REFERENCE_ONLY";
    public const string EvidenceUetrRecorded = "BANK_UETR_RECORDED";
    public const int MaxBulk = 100;
    public const int MaxPageSize = 200;

    public static readonly IReadOnlyList<string> WorkflowPhases = new[]
    {
        "LICK_VERIFIED", "LEDGER_RECORDED", "COMPLIANCE_REVIEW", "AWAITING_BANK_EVIDENCE",
    };
}

public sealed class CoreLedgerDepositResult
{
    public bool Accepted { get; init; }
    public bool AlreadyExists { get; init; }
    public string? TransferId { get; init; }
    public string Status { get; init; } = "";
    public string? BankId { get; init; }
    public decimal Amount { get; init; }
    public string? Currency { get; init; }
    public string? Reference { get; init; }
    public string? WorkflowId { get; init; }
    public string EvidenceState { get; init; } = CoreLedgerDeposits.EvidenceUnverified;
    public DateTime? CreatedAt { get; init; }
    public string? Error { get; init; }
}

public sealed class CoreLedgerDepositEventView
{
    public string EventType { get; init; } = "";
    public string Step { get; init; } = "";
    public bool Success { get; init; }
    public string? Message { get; init; }
    public DateTime Timestamp { get; init; }
}

public sealed class CoreLedgerDepositView
{
    public string TransferId { get; init; } = "";
    public string BankId { get; init; } = "";
    public string? BankSwift { get; init; }
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "";
    public string? DepositType { get; init; }
    public string Status { get; init; } = "";
    public string? Reference { get; init; }
    public string? Uetr { get; init; }
    public string EvidenceState { get; init; } = CoreLedgerDeposits.EvidenceUnverified;
    public string? ErrorMessage { get; init; }
    public DateTime CreatedAt { get; init; }
    public DateTime? CompletedAt { get; init; }
    public DateTime? FailedAt { get; init; }
    public string? InitiatedBy { get; init; }
    public JsonElement? Instrument { get; init; }
    public JsonElement? Parties { get; init; }
    public IReadOnlyList<CoreLedgerDepositEventView> Events { get; init; } = Array.Empty<CoreLedgerDepositEventView>();
}

public sealed class CoreLedgerDepositPage
{
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int Total { get; init; }
    public IReadOnlyList<CoreLedgerDepositView> Items { get; init; } = Array.Empty<CoreLedgerDepositView>();
    public IReadOnlyList<CoreLedgerDepositTotal> Totals { get; init; } = Array.Empty<CoreLedgerDepositTotal>();
}

public sealed class CoreLedgerDepositTotal
{
    public string Currency { get; init; } = "";
    public string Status { get; init; } = "";
    public int Count { get; init; }
    public decimal Amount { get; init; }
}

public sealed class CoreLedgerDepositService : ICoreLedgerDepositService
{
    private readonly FabricDbContext _context;
    private readonly IWorkflowEngineService _workflowEngine;
    private readonly IKoreEventHubPublisher? _eventHub;
    private readonly KoreNet.API.Messaging.IEventPublisher? _errorBus;
    private readonly IBankTreasuryConnectorFactory? _bankConnectors;
    private readonly ICoreLedgerVaultPairingResolver? _vaultPairings;
    private readonly ILogger<CoreLedgerDepositService> _logger;

    public CoreLedgerDepositService(
        FabricDbContext context,
        IWorkflowEngineService workflowEngine,
        ILogger<CoreLedgerDepositService> logger,
        IKoreEventHubPublisher? eventHub = null,
        KoreNet.API.Messaging.IEventPublisher? errorBus = null,
        IBankTreasuryConnectorFactory? bankConnectors = null,
        ICoreLedgerVaultPairingResolver? vaultPairings = null)
    {
        _vaultPairings = vaultPairings;
        _bankConnectors = bankConnectors;
        _errorBus = errorBus;
        _context = context;
        _workflowEngine = workflowEngine;
        _logger = logger;
        _eventHub = eventHub;
    }

    public async Task<CoreLedgerDepositResult> CreateAsync(
        CreateDepositRequest request, string initiatedBy, string correlationId, CancellationToken ct = default)
    {
        var validationError = Validate(request);
        if (validationError != null)
            return Rejected(request, validationError);

        var currency = request.Currency!.Trim().ToUpperInvariant();
        var reference = string.IsNullOrWhiteSpace(request.Reference) ? null : request.Reference.Trim();

        if (reference != null)
        {
            var existing = await _context.TreasuryTransfers.AsNoTracking()
                .FirstOrDefaultAsync(t => t.TransferType == CoreLedgerDeposits.TransferType
                    && t.FromVaultId == request.BankId
                    && t.ProviderReference == reference, ct);
            if (existing != null)
                return Existing(existing);
        }

        var now = DateTime.UtcNow;
        var bankBic = string.IsNullOrWhiteSpace(request.BankSwift) ? request.BankId : request.BankSwift.Trim();
        var vaultLink = _vaultPairings?.Resolve(bankBic, currency)
            ?? new CoreLedgerVaultLink(CoreLedgerVaultLink.NotFound, null, null, null, Array.Empty<string>());
        var transferId = reference == null ? $"CLDEP-{Guid.NewGuid():N}" : DeterministicTransferId(request.BankId, reference);
        var transfer = new TreasuryTransfer
        {
            TransferId = transferId,
            FromVaultId = request.BankId,
            ToRecipientCode = CoreLedgerDeposits.Recipient,
            Amount = request.Amount,
            Currency = currency,
            TransferType = CoreLedgerDeposits.TransferType,
            Status = CoreLedgerDeposits.StatusAwaitingBankEvidence,
            MovementStatus = null,
            Provider = bankBic,
            Method = request.DepositType ?? "COURTESY_DEPOSIT",
            DestinationDetails = JsonSerializer.Serialize(new
            {
                request.InstrumentType, request.NcdIsin, request.NcdFaceValue, request.NcdIssueDate,
                request.NcdMaturityDate, request.NcdMaturityYears, request.NcdInterestRate, request.ClearstreamRegistered,
            }),
            Metadata = JsonSerializer.Serialize(new
            {
                request.BankName, request.BankSwift, request.BankLei, request.BankCountry,
                request.DepositorName, request.DepositorRegistration, request.DepositorLei,
                correlationId, evidenceState = CoreLedgerDeposits.EvidenceUnverified,
                pairedVaultId = vaultLink.VaultId, vaultPairingId = vaultLink.PairingId,
                vaultLinkStatus = vaultLink.Status, vaultLinkMode = CoreLedgerDeposits.VaultLinkReferenceOnly,
            }),
            ProviderReference = reference,
            InitiatedBy = initiatedBy,
            CreatedAt = now,
        };

        _context.TreasuryTransfers.Add(transfer);
        AddEvent(transferId, "coreledger.deposit.lick_verified", "LICK_VERIFIED", true, "LICK signature verified", correlationId);
        AddEvent(transferId, "coreledger.deposit.recorded", "LEDGER_RECORDED", true,
            $"Internal ledger entry {request.Amount} {currency} for {request.BankId}", correlationId);
        AddEvent(transferId, "coreledger.deposit.vault_linked", "VAULT_LINK", vaultLink.Status == CoreLedgerVaultLink.Linked,
            vaultLink.Status switch
            {
                CoreLedgerVaultLink.Linked => $"Reference-only link to vault {vaultLink.VaultId} ({vaultLink.PairingId}, {vaultLink.Source}); no vault balance changed",
                CoreLedgerVaultLink.Ambiguous => $"Not linked: multiple paired vaults for {currency}: {string.Join(", ", vaultLink.Candidates)}",
                _ => $"Not linked: no paired vault configured for {bankBic} {currency}",
            }, correlationId);
        if (vaultLink.Status != CoreLedgerVaultLink.Linked && _vaultPairings?.LoadErrors is { Count: > 0 } loadErrors)
        {
            await RouteErrorAsync("CORELEDGER_VAULT_PAIRING_UNREADABLE",
                $"Vault link for {bankBic} {currency} may be incomplete; unreadable pairing config: {string.Join("; ", loadErrors)}",
                transferId, correlationId, ct);
        }
        try
        {
            await _context.SaveChangesAsync(ct);
        }
        catch (DbUpdateException) when (reference != null)
        {
            _context.ChangeTracker.Clear();
            var winner = await _context.TreasuryTransfers.AsNoTracking()
                .FirstOrDefaultAsync(t => t.TransferId == transferId, ct);
            if (winner == null)
                throw;
            return Existing(winner);
        }

        var workflowId = await StartWorkflowAsync(transfer, correlationId, ct);
        await CheckBankAdapterAsync(transfer, correlationId, ct);
        await _context.SaveChangesAsync(ct);

        _logger.LogInformation(
            "CoreLedger deposit recorded: {TransferId} amount={Amount} {Currency} bank={BankId} workflow={WorkflowId}",
            transferId, transfer.Amount, currency, transfer.FromVaultId, workflowId);

        await PublishAsync(transfer, workflowId, correlationId, ct);

        return new CoreLedgerDepositResult
        {
            Accepted = true,
            TransferId = transferId,
            Status = transfer.Status,
            BankId = transfer.FromVaultId,
            Amount = transfer.Amount,
            Currency = currency,
            Reference = reference,
            WorkflowId = workflowId,
            EvidenceState = EvidenceState(transfer),
            CreatedAt = now,
        };
    }

    public async Task<CoreLedgerDepositResult?> VerifyAsync(string depositId, string correlationId, CancellationToken ct = default)
    {
        var transfer = await _context.TreasuryTransfers
            .FirstOrDefaultAsync(t => t.TransferId == depositId && t.TransferType == CoreLedgerDeposits.TransferType, ct);
        if (transfer == null)
            return null;

        if (transfer.Status == CoreLedgerDeposits.StatusAwaitingBankEvidence)
        {
            await CheckBankAdapterAsync(transfer, correlationId, ct);
            await _context.SaveChangesAsync(ct);
        }

        return new CoreLedgerDepositResult
        {
            Accepted = true,
            AlreadyExists = true,
            TransferId = transfer.TransferId,
            Status = transfer.Status,
            BankId = transfer.FromVaultId,
            Amount = transfer.Amount,
            Currency = transfer.Currency,
            Reference = transfer.ProviderReference,
            EvidenceState = EvidenceState(transfer),
            CreatedAt = transfer.CreatedAt,
        };
    }

    private async Task CheckBankAdapterAsync(TreasuryTransfer transfer, string correlationId, CancellationToken ct)
    {
        if (_bankConnectors == null)
        {
            AddAwaitingEvent(transfer.TransferId, "No bank adapter registry available", correlationId);
            return;
        }

        try
        {
            var bankKey = transfer.Provider ?? transfer.FromVaultId;
            var connector = _bankConnectors.GetConnector(bankKey);
            AddEvent(transfer.TransferId, "coreledger.deposit.bank_adapter_resolved", "BANK_ADAPTER", true,
                $"{bankKey} -> {connector.BankIdentifier} ({connector.BankBic}) apiExecution={connector.SupportsApiExecution}",
                correlationId);

            if (string.IsNullOrWhiteSpace(transfer.ProviderReference))
            {
                AddAwaitingEvent(transfer.TransferId, "No bank reference supplied to query the bank adapter", correlationId);
                return;
            }

            var status = await connector.QueryStatusAsync(transfer.ProviderReference, transfer.Uetr, ct);
            var referenceMatches = string.Equals(
                status.BankReference?.Trim(), transfer.ProviderReference.Trim(), StringComparison.OrdinalIgnoreCase);
            if (status.Success && status.IsCompleted && !status.IsFailed
                && referenceMatches && !string.IsNullOrWhiteSpace(status.UETR))
            {
                transfer.Uetr = status.UETR;
                transfer.Status = CoreLedgerDeposits.StatusBankConfirmedUnreconciled;
                AddEvent(transfer.TransferId, "coreledger.deposit.bank_confirmed", "BANK_CONFIRMED", true,
                    $"{connector.BankIdentifier} confirmed {status.BankReference} UETR {status.UETR}; amount/currency pending statement reconciliation",
                    correlationId);
                return;
            }

            AddAwaitingEvent(transfer.TransferId,
                $"{connector.BankIdentifier} status {status.Status}: {status.StatusDescription ?? status.ErrorMessage}",
                correlationId);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "{CorrelationId} CoreLedger bank adapter check failed for {TransferId}",
                correlationId, transfer.TransferId);
            AddEvent(transfer.TransferId, "coreledger.deposit.bank_adapter_failed", "BANK_ADAPTER_FAILED", false,
                Truncate(ex.Message, 1000), correlationId, "BANK_ADAPTER_FAILED");
            await RouteErrorAsync("CORELEDGER_BANK_ADAPTER_FAILED", ex.Message, transfer.TransferId, correlationId, ct);
            AddAwaitingEvent(transfer.TransferId, "Bank adapter unavailable", correlationId);
        }
    }

    private void AddAwaitingEvent(string transferId, string reason, string correlationId) =>
        AddEvent(transferId, "coreledger.deposit.awaiting_bank_evidence", "AWAITING_EVIDENCE", true,
            $"No bank-originated UETR recorded; deposit stays unverified at bank. {reason}", correlationId);

    public async Task<IReadOnlyList<CoreLedgerDepositResult>> CreateBulkAsync(
        IReadOnlyList<CreateDepositRequest> requests, string initiatedBy, string correlationId, CancellationToken ct = default)
    {
        if (requests.Count == 0 || requests.Count > CoreLedgerDeposits.MaxBulk)
            throw new ArgumentException($"Bulk deposits must contain 1-{CoreLedgerDeposits.MaxBulk} items.", nameof(requests));

        var results = new List<CoreLedgerDepositResult>(requests.Count);
        for (var i = 0; i < requests.Count; i++)
            results.Add(await CreateAsync(requests[i], initiatedBy, $"{correlationId}:{i}", ct));
        return results;
    }

    public async Task<CoreLedgerDepositView?> GetAsync(string depositId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(depositId))
            return null;

        var transfer = await _context.TreasuryTransfers.AsNoTracking()
            .FirstOrDefaultAsync(t => t.TransferId == depositId && t.TransferType == CoreLedgerDeposits.TransferType, ct);
        if (transfer == null)
            return null;

        var events = await _context.TreasuryTransferEvents.AsNoTracking()
            .Where(e => e.TransferId == depositId)
            .OrderBy(e => e.Timestamp)
            .Select(e => new CoreLedgerDepositEventView
            {
                EventType = e.EventType, Step = e.Step, Success = e.Success, Message = e.Message, Timestamp = e.Timestamp,
            })
            .ToListAsync(ct);

        return ToView(transfer, events);
    }

    public async Task<CoreLedgerDepositPage> ListAsync(
        string? bankId, string? depositType, int page, int pageSize, CancellationToken ct = default)
    {
        page = Math.Max(1, page);
        pageSize = Math.Clamp(pageSize, 1, CoreLedgerDeposits.MaxPageSize);

        var query = _context.TreasuryTransfers.AsNoTracking()
            .Where(t => t.TransferType == CoreLedgerDeposits.TransferType);
        if (!string.IsNullOrWhiteSpace(bankId))
            query = query.Where(t => t.FromVaultId == bankId || t.Provider == bankId);
        if (!string.IsNullOrWhiteSpace(depositType))
            query = query.Where(t => t.Method == depositType);

        var total = await query.CountAsync(ct);
        var rows = await query
            .OrderByDescending(t => t.CreatedAt)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(ct);
        var totals = await query
            .GroupBy(t => new { t.Currency, t.Status })
            .Select(g => new CoreLedgerDepositTotal
            {
                Currency = g.Key.Currency, Status = g.Key.Status, Count = g.Count(), Amount = g.Sum(t => t.Amount),
            })
            .ToListAsync(ct);

        return new CoreLedgerDepositPage
        {
            Page = page,
            PageSize = pageSize,
            Total = total,
            Items = rows.Select(r => ToView(r, Array.Empty<CoreLedgerDepositEventView>())).ToList(),
            Totals = totals.OrderBy(t => t.Currency).ThenBy(t => t.Status).ToList(),
        };
    }

    private static string? Validate(CreateDepositRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.BankId))
            return "BankId is required.";
        if (request.BankId.Length > 50)
            return "BankId must be 50 characters or fewer.";
        if (request.Amount <= 0)
            return "Amount must be greater than zero.";
        if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Trim().Length != 3
            || !request.Currency.Trim().All(char.IsLetter))
            return "Currency must be a 3-letter ISO 4217 code.";
        if (request.Reference is { Length: > 200 })
            return "Reference must be 200 characters or fewer.";
        return null;
    }

    private static CoreLedgerDepositResult Existing(TreasuryTransfer existing) => new()
    {
        Accepted = true,
        AlreadyExists = true,
        TransferId = existing.TransferId,
        Status = existing.Status,
        BankId = existing.FromVaultId,
        Amount = existing.Amount,
        Currency = existing.Currency,
        Reference = existing.ProviderReference,
        EvidenceState = EvidenceState(existing),
        CreatedAt = existing.CreatedAt,
    };

    private static string DeterministicTransferId(string bankId, string reference)
    {
        var hash = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes($"{bankId}\n{reference}"));
        return $"CLDEP-{Convert.ToHexString(hash)[..32].ToLowerInvariant()}";
    }

    private static CoreLedgerDepositResult Rejected(CreateDepositRequest? request, string error) => new()
    {
        Accepted = false,
        Status = CoreLedgerDeposits.StatusRejected,
        BankId = request?.BankId,
        Amount = request?.Amount ?? 0,
        Currency = request?.Currency,
        Reference = request?.Reference,
        Error = error,
    };

    private async Task<string?> StartWorkflowAsync(TreasuryTransfer transfer, string correlationId, CancellationToken ct)
    {
        var parameters = new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["transferId"] = transfer.TransferId,
            ["bankId"] = transfer.FromVaultId,
            ["amount"] = transfer.Amount,
            ["currency"] = transfer.Currency,
            ["evidenceState"] = CoreLedgerDeposits.EvidenceUnverified,
        };
        var steps = CoreLedgerDeposits.WorkflowPhases.Select((phase, i) => new WorkflowStepDefinition
        {
            StepId = $"S{i + 1:D3}",
            StepName = phase,
            StepType = phase == "COMPLIANCE_REVIEW" ? "WAIT" : "AUDIT",
            Parameters = new Dictionary<string, object>(parameters) { ["phase"] = phase },
            Dependencies = i == 0 ? new List<string>() : new List<string> { $"S{i:D3}" },
        }).ToList();

        try
        {
            var workflowId = await _workflowEngine.StartWorkflowAsync(new WorkflowEngineDefinition
            {
                WorkflowType = CoreLedgerDeposits.WorkflowType,
                Name = $"coreledger-deposit-{transfer.TransferId}",
                Steps = steps,
                Configuration = new Dictionary<string, object>(parameters),
                Parameters = new Dictionary<string, object> { ["correlationId"] = correlationId },
            });
            AddEvent(transfer.TransferId, "coreledger.deposit.workflow_started", "BPM_STARTED", true,
                $"{CoreLedgerDeposits.WorkflowType} {workflowId}", correlationId);
            return workflowId;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CoreLedger deposit workflow start failed for {TransferId}", transfer.TransferId);
            AddEvent(transfer.TransferId, "coreledger.deposit.workflow_failed", "BPM_FAILED", false,
                Truncate(ex.Message, 1000), correlationId, "BPM_START_FAILED");
            await RouteErrorAsync("CORELEDGER_BPM_START_FAILED", ex.Message, transfer.TransferId, correlationId, ct);
            return null;
        }
    }

    private async Task PublishAsync(TreasuryTransfer transfer, string? workflowId, string correlationId, CancellationToken ct)
    {
        if (_eventHub == null)
            return;
        try
        {
            await _eventHub.SendAsync(
                CoreLedgerDeposits.EventHub,
                transfer.TransferId,
                JsonSerializer.Serialize(new
                {
                    event_type = "coreledger.deposit.created",
                    transfer_id = transfer.TransferId,
                    bank_id = transfer.FromVaultId,
                    bank_swift = transfer.Provider,
                    amount = transfer.Amount,
                    currency = transfer.Currency,
                    deposit_type = transfer.Method,
                    status = transfer.Status,
                    evidence_state = CoreLedgerDeposits.EvidenceUnverified,
                    workflow_id = workflowId,
                    correlation_id = correlationId,
                    initiated_by = transfer.InitiatedBy,
                    created_at = transfer.CreatedAt.ToString("O"),
                }),
                ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CoreLedger deposit event publish failed for {TransferId}", transfer.TransferId);
            await RouteErrorAsync("CORELEDGER_EVENT_PUBLISH_FAILED", ex.Message, transfer.TransferId, correlationId, ct);
        }
    }

    private async Task RouteErrorAsync(string code, string message, string transferId, string correlationId, CancellationToken ct)
    {
        if (_errorBus == null)
            return;
        try
        {
            await _errorBus.PublishAsync("korenet-infrastructure-errors", new
            {
                code,
                message = Truncate(message, 1000),
                transferId,
                correlationId,
                source = "korenet-api.coreledger",
                severity = "HIGH",
                timestamp = DateTime.UtcNow,
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "{CorrelationId} CoreLedger error-sink publish failed for {TransferId}", correlationId, transferId);
        }
    }

    private void AddEvent(string transferId, string eventType, string step, bool success, string? message,
        string correlationId, string? errorCode = null)
    {
        _context.TreasuryTransferEvents.Add(new TreasuryTransferEventEntity
        {
            Id = Guid.NewGuid(),
            EventId = $"CLEVT-{Guid.NewGuid():N}",
            TransferId = transferId,
            EventType = eventType,
            Step = step,
            Timestamp = DateTime.UtcNow,
            Success = success,
            Message = Truncate(message, 1000),
            ErrorCode = errorCode,
            Details = JsonSerializer.Serialize(new { correlationId }),
        });
    }

    private static string EvidenceState(TreasuryTransfer t) =>
        string.IsNullOrWhiteSpace(t.Uetr) ? CoreLedgerDeposits.EvidenceUnverified : CoreLedgerDeposits.EvidenceUetrRecorded;

    private CoreLedgerDepositView ToView(TreasuryTransfer t, IReadOnlyList<CoreLedgerDepositEventView> events) => new()
    {
        TransferId = t.TransferId,
        BankId = t.FromVaultId,
        BankSwift = t.Provider,
        Amount = t.Amount,
        Currency = t.Currency,
        DepositType = t.Method,
        Status = t.Status,
        Reference = t.ProviderReference,
        Uetr = t.Uetr,
        EvidenceState = EvidenceState(t),
        ErrorMessage = t.ErrorMessage,
        CreatedAt = t.CreatedAt,
        CompletedAt = t.CompletedAt,
        FailedAt = t.FailedAt,
        InitiatedBy = t.InitiatedBy,
        Instrument = ParseJson(t.TransferId, nameof(t.DestinationDetails), t.DestinationDetails),
        Parties = ParseJson(t.TransferId, nameof(t.Metadata), t.Metadata),
        Events = events,
    };

    private JsonElement? ParseJson(string transferId, string field, string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return null;
        try
        {
            using var doc = JsonDocument.Parse(json);
            return doc.RootElement.Clone();
        }
        catch (JsonException ex)
        {
            _logger.LogWarning(ex, "CoreLedger deposit {TransferId} has malformed {Field} JSON", transferId, field);
            return null;
        }
    }

    private static string? Truncate(string? value, int max) =>
        value == null || value.Length <= max ? value : value[..max];
}
