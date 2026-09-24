using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ISAPaymentVisibilityStateService
{
    Task<SAPaymentVisibilityEntry> InitiateAsync(SAPaymentInitiationRequest request, CancellationToken ct = default);
    Task<SAPaymentVisibilityEntry> TransitionAsync(string koreId, SAPaymentState targetState, string trigger, Dictionary<string, object>? metadata = null, CancellationToken ct = default);
    Task<SAPaymentVisibilityEntry?> GetByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<List<SAPaymentStateTransition>> GetTransitionHistoryAsync(string koreId, CancellationToken ct = default);
    Task<List<SAPaymentVisibilityEntry>> GetByStateAsync(SAPaymentState state, PasaRailType? rail = null, int limit = 100, CancellationToken ct = default);
}

public sealed class SAPaymentVisibilityStateService : ISAPaymentVisibilityStateService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly ISAVisibilityEventPublisher _eventPublisher;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<SAPaymentVisibilityStateService> _logger;

    private static readonly Dictionary<SAPaymentState, HashSet<SAPaymentState>> ValidTransitions = new()
    {
        [SAPaymentState.INITIATED] = new() { SAPaymentState.SUBMITTED_TO_RAIL, SAPaymentState.FAILED },
        [SAPaymentState.SUBMITTED_TO_RAIL] = new() { SAPaymentState.ACKNOWLEDGED, SAPaymentState.RETURNED, SAPaymentState.FAILED },
        [SAPaymentState.ACKNOWLEDGED] = new() { SAPaymentState.CLEARING, SAPaymentState.COMPLIANCE_HELD, SAPaymentState.RETURNED, SAPaymentState.FAILED },
        [SAPaymentState.CLEARING] = new() { SAPaymentState.SETTLED, SAPaymentState.COMPLIANCE_HELD, SAPaymentState.RETURNED, SAPaymentState.FAILED },
        [SAPaymentState.COMPLIANCE_HELD] = new() { SAPaymentState.HOLD_RELEASED, SAPaymentState.RETURNED, SAPaymentState.FAILED },
        [SAPaymentState.HOLD_RELEASED] = new() { SAPaymentState.CLEARING, SAPaymentState.SETTLED, SAPaymentState.FAILED },
        [SAPaymentState.SETTLED] = new() { SAPaymentState.POSTED, SAPaymentState.SUSPENDED, SAPaymentState.FAILED },
        [SAPaymentState.POSTED] = new() { SAPaymentState.RECONCILED, SAPaymentState.SUSPENDED },
        [SAPaymentState.SUSPENDED] = new() { SAPaymentState.POSTED, SAPaymentState.RECONCILED, SAPaymentState.FAILED },
        [SAPaymentState.RECONCILED] = new(),
        [SAPaymentState.RETURNED] = new(),
        [SAPaymentState.FAILED] = new()
    };

    public SAPaymentVisibilityStateService(
        SAPaymentVisibilityDbContext db,
        IImmutableAuditLogger auditLogger,
        ISAVisibilityEventPublisher eventPublisher,
        SAVisibilityTelemetry telemetry,
        ILogger<SAPaymentVisibilityStateService> logger)
    {
        _db = db;
        _auditLogger = auditLogger;
        _eventPublisher = eventPublisher;
        _telemetry = telemetry;
        _logger = logger;
    }

    public async Task<SAPaymentVisibilityEntry> InitiateAsync(SAPaymentInitiationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Initiating SA payment visibility for KoreId {KoreId} via {Rail}", request.KoreId, request.Rail);

        var entry = new SAPaymentVisibilityEntry
        {
            KoreId = request.KoreId,
            Uetr = request.Uetr,
            CorrelationId = request.CorrelationId,
            State = SAPaymentState.INITIATED,
            Rail = request.Rail,
            Amount = request.Amount,
            Currency = request.Currency,
            SourceBankSwift = request.SourceBankSwift,
            SourceAccount = request.SourceAccount,
            BeneficiaryBankSwift = request.BeneficiaryBankSwift,
            BeneficiaryAccount = request.BeneficiaryAccount,
            BeneficiaryName = request.BeneficiaryName,
            ValueDate = request.ValueDate,
            AuditHashChain = ComputeGenesisHash(request.KoreId)
        };

        _db.VisibilityEntries.Add(entry);
        await _db.SaveChangesAsync(ct);

        var transition = new SAPaymentStateTransition
        {
            VisibilityEntryId = entry.Id,
            KoreId = entry.KoreId,
            FromState = SAPaymentState.INITIATED,
            ToState = SAPaymentState.INITIATED,
            Trigger = "PAYMENT_INITIATION",
            MetadataJson = JsonSerializer.Serialize(new { request.Rail, request.Amount, request.Currency, request.BeneficiaryBankSwift }),
            AuditHash = entry.AuditHashChain,
            PreviousAuditHash = "GENESIS"
        };
        _db.StateTransitions.Add(transition);
        await _db.SaveChangesAsync(ct);

        await _auditLogger.LogAsync(entry.KoreId, "SA_PAYMENT_INITIATED", new { entry.Uetr, entry.Rail, entry.Amount, entry.Currency, entry.BeneficiaryBankSwift }, ct);
        await _eventPublisher.PublishStateChangeAsync(entry, SAPaymentState.INITIATED, SAPaymentState.INITIATED, "PAYMENT_INITIATION", ct);

        _telemetry.RecordStateTransition(SAPaymentState.INITIATED, entry.Rail);
        _telemetry.RecordPaymentInitiated(entry.Rail, entry.Amount);

        _logger.LogInformation("SA payment visibility entry created: Id={Id}, KoreId={KoreId}, State={State}", entry.Id, entry.KoreId, entry.State);

        return entry;
    }

    public async Task<SAPaymentVisibilityEntry> TransitionAsync(
        string koreId,
        SAPaymentState targetState,
        string trigger,
        Dictionary<string, object>? metadata = null,
        CancellationToken ct = default)
    {
        var entry = await _db.VisibilityEntries.FirstOrDefaultAsync(e => e.KoreId == koreId, ct)
            ?? throw new InvalidOperationException($"No visibility entry found for KoreId {koreId}");

        var currentState = entry.State;

        if (!ValidTransitions.TryGetValue(currentState, out var allowedTargets) || !allowedTargets.Contains(targetState))
        {
            _logger.LogWarning("Invalid state transition for {KoreId}: {Current} -> {Target}", koreId, currentState, targetState);
            throw new InvalidOperationException($"Invalid transition from {currentState} to {targetState} for KoreId {koreId}");
        }

        var previousHash = entry.AuditHashChain;
        var transitionData = JsonSerializer.Serialize(new { from = currentState.ToString(), to = targetState.ToString(), trigger, metadata });
        var newHash = ComputeChainHash(previousHash, transitionData);

        entry.PreviousState = currentState;
        entry.State = targetState;
        entry.AuditHashChain = newHash;
        entry.UpdatedAt = DateTime.UtcNow;

        var transition = new SAPaymentStateTransition
        {
            VisibilityEntryId = entry.Id,
            KoreId = koreId,
            FromState = currentState,
            ToState = targetState,
            Trigger = trigger,
            MetadataJson = metadata != null ? JsonSerializer.Serialize(metadata) : "{}",
            AuditHash = newHash,
            PreviousAuditHash = previousHash
        };
        _db.StateTransitions.Add(transition);

        await _db.SaveChangesAsync(ct);

        await _auditLogger.LogAsync(koreId, $"SA_PAYMENT_STATE_{targetState}", new { from = currentState.ToString(), to = targetState.ToString(), trigger, metadata }, ct);
        await _eventPublisher.PublishStateChangeAsync(entry, currentState, targetState, trigger, ct);

        _telemetry.RecordStateTransition(targetState, entry.Rail);

        _logger.LogInformation("SA payment {KoreId} transitioned: {From} -> {To} (trigger: {Trigger})", koreId, currentState, targetState, trigger);

        return entry;
    }

    public async Task<SAPaymentVisibilityEntry?> GetByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        return await _db.VisibilityEntries.FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
    }

    public async Task<List<SAPaymentStateTransition>> GetTransitionHistoryAsync(string koreId, CancellationToken ct = default)
    {
        return await _db.StateTransitions
            .Where(t => t.KoreId == koreId)
            .OrderBy(t => t.TransitionedAt)
            .ToListAsync(ct);
    }

    public async Task<List<SAPaymentVisibilityEntry>> GetByStateAsync(SAPaymentState state, PasaRailType? rail = null, int limit = 100, CancellationToken ct = default)
    {
        var query = _db.VisibilityEntries.Where(e => e.State == state);
        if (rail.HasValue)
            query = query.Where(e => e.Rail == rail.Value);
        return await query.OrderByDescending(e => e.UpdatedAt).Take(limit).ToListAsync(ct);
    }

    private static string ComputeGenesisHash(string koreId)
    {
        var data = $"GENESIS:{koreId}:{DateTime.UtcNow:O}";
        return ComputeSha256(data);
    }

    private static string ComputeChainHash(string previousHash, string data)
    {
        var input = $"{previousHash}:{data}:{DateTime.UtcNow:O}";
        return ComputeSha256(input);
    }

    private static string ComputeSha256(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public sealed class SAPaymentInitiationRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public PasaRailType Rail { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string SourceBankSwift { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string BeneficiaryBankSwift { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
}
