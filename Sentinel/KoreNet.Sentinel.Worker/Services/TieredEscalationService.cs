using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the tiered escalation service.
/// </summary>
public interface ITieredEscalationService
{
    /// <summary>
    /// Creates a new escalation case for a transaction.
    /// </summary>
    Task<EscalationCase> CreateCaseAsync(Guid koreId, string correlationId, CancellationToken ct = default);

    /// <summary>
    /// Creates a new escalation case for a transaction with bank-specific SLA overrides.
    /// </summary>
    Task<EscalationCase> CreateCaseAsync(Guid koreId, string correlationId, string? swiftBic, string? country = null, CancellationToken ct = default);

    /// <summary>
    /// Gets the effective SLA hours for a tier based on bank configuration.
    /// </summary>
    int GetEffectiveSlaHours(int tier, string? swiftBic, string? country = null);

    /// <summary>
    /// Gets the effective policies for a transaction based on bank configuration.
    /// </summary>
    BankPoliciesConfig GetEffectivePolicies(string? swiftBic, string? country = null);

    /// <summary>
    /// Gets the bank configuration for a SWIFT BIC.
    /// </summary>
    BankSlaConfig? GetBankConfig(string? swiftBic, string? country = null);

    /// <summary>
    /// Gets an escalation case by KoreId.
    /// </summary>
    Task<EscalationCase?> GetCaseByKoreIdAsync(Guid koreId, CancellationToken ct = default);

    /// <summary>
    /// Gets cases due for escalation.
    /// </summary>
    Task<IReadOnlyList<EscalationCase>> GetCasesDueForEscalationAsync(int maxRecords = 100, CancellationToken ct = default);

    /// <summary>
    /// Processes tier escalation for a case.
    /// </summary>
    Task<TierEscalationResult> EscalateTierAsync(EscalationCase escalationCase, CancellationToken ct = default);

    /// <summary>
    /// Processes acknowledgment for a case.
    /// </summary>
    Task<TierEscalationResult> ProcessAcknowledgmentAsync(Guid koreId, string acknowledgedBy, string? note = null, CancellationToken ct = default);

    /// <summary>
    /// Requests human gate authorization for Tier 5.
    /// </summary>
    Task<HumanGateAuthorizationRequest> RequestHumanGateAuthorizationAsync(EscalationCase escalationCase, CancellationToken ct = default);

    /// <summary>
    /// Processes human gate authorization response.
    /// </summary>
    Task<TierEscalationResult> ProcessHumanGateResponseAsync(HumanGateAuthorizationResponse response, CancellationToken ct = default);

    /// <summary>
    /// Closes an escalation case.
    /// </summary>
    Task<TierEscalationResult> CloseCaseAsync(Guid koreId, string resolution, string closedBy, CancellationToken ct = default);

    /// <summary>
    /// Gets the audit trail for a case.
    /// </summary>
    Task<IReadOnlyList<EscalationAuditEntry>> GetAuditTrailAsync(string caseId, CancellationToken ct = default);

    /// <summary>
    /// Verifies the audit trail integrity.
    /// </summary>
    Task<bool> VerifyAuditTrailIntegrityAsync(string caseId, CancellationToken ct = default);
}

/// <summary>
/// Result of a tier escalation operation.
/// </summary>
public class TierEscalationResult
{
    public bool Success { get; set; }
    public string CaseId { get; set; } = string.Empty;
    public Guid KoreId { get; set; }
    public int PreviousTier { get; set; }
    public int CurrentTier { get; set; }
    public string CurrentTierName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public List<string> ActionsExecuted { get; set; } = new();
    public DateTime? NextEscalationAt { get; set; }
    public bool RequiresHumanGate { get; set; }
    public HumanGateAuthorizationRequest? HumanGateRequest { get; set; }
    public string? ErrorMessage { get; set; }
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Implementation of the tiered escalation service.
/// </summary>
public class TieredEscalationService : ITieredEscalationService
{
    private readonly SentinelTieredConfig _config;
    private readonly IEnumerable<IEscalationChannelService> _escalationChannels;
    private readonly ILogger<TieredEscalationService> _logger;

    private readonly Dictionary<string, EscalationCase> _cases = new();
    private readonly Dictionary<string, List<EscalationAuditEntry>> _auditTrails = new();
    private readonly Dictionary<string, HumanGateAuthorizationRequest> _pendingHumanGates = new();
    private readonly object _lock = new();

    public TieredEscalationService(
        IOptions<SentinelTieredConfig> config,
        IEnumerable<IEscalationChannelService> escalationChannels,
        ILogger<TieredEscalationService> logger)
    {
        _config = config.Value;
        _escalationChannels = escalationChannels;
        _logger = logger;
    }

    public Task<EscalationCase> CreateCaseAsync(Guid koreId, string correlationId, CancellationToken ct = default)
    {
        var caseId = $"ESC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}".Substring(0, 32);
        var tier0 = _config.Tiers.FirstOrDefault(t => t.Tier == 0);

        var escalationCase = new EscalationCase
        {
            CaseId = caseId,
            KoreId = koreId,
            CorrelationId = correlationId,
            CurrentTier = 0,
            CurrentTierName = tier0?.Name ?? TierNames.OBSERVATION,
            Status = CaseStatuses.OPEN,
            CreatedAt = DateTime.UtcNow,
            TierEnteredAt = DateTime.UtcNow,
            NextEscalationAt = DateTime.UtcNow.Add(_config.Timers.GetSlaTimeSpan(0))
        };

        lock (_lock)
        {
            _cases[caseId] = escalationCase;
            _auditTrails[caseId] = new List<EscalationAuditEntry>();
        }

        var auditEntry = CreateAuditEntry(escalationCase, "CASE_CREATED", new
        {
            KoreId = koreId,
            CorrelationId = correlationId,
            InitialTier = 0,
            InitialTierName = escalationCase.CurrentTierName
        });

        AddAuditEntry(caseId, auditEntry);
        escalationCase.AuditHash = auditEntry.Hash;

        _logger.LogInformation(
            "Created escalation case {CaseId} for KoreId {KoreId} at Tier 0 ({TierName})",
            caseId, koreId, escalationCase.CurrentTierName);

        return Task.FromResult(escalationCase); // Production: sync result wrapped
    }

    public Task<EscalationCase?> GetCaseByKoreIdAsync(Guid koreId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            var escalationCase = _cases.Values.FirstOrDefault(c => c.KoreId == koreId && c.Status != CaseStatuses.CLOSED);
            return Task.FromResult(escalationCase); // Production: sync result wrapped
        }
    }

    public Task<IReadOnlyList<EscalationCase>> GetCasesDueForEscalationAsync(int maxRecords = 100, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;

        lock (_lock)
        {
            var dueForEscalation = _cases.Values
                .Where(c => c.Status == CaseStatuses.OPEN &&
                           c.NextEscalationAt.HasValue &&
                           c.NextEscalationAt.Value <= now &&
                           c.CurrentTier < 5)
                .OrderBy(c => c.NextEscalationAt)
                .Take(maxRecords)
                .ToList();

            return Task.FromResult<IReadOnlyList<EscalationCase>>(dueForEscalation);
        }
    }

    public async Task<TierEscalationResult> EscalateTierAsync(EscalationCase escalationCase, CancellationToken ct = default)
    {
        var result = new TierEscalationResult
        {
            CaseId = escalationCase.CaseId,
            KoreId = escalationCase.KoreId,
            PreviousTier = escalationCase.CurrentTier
        };

        try
        {
            var previousTier = escalationCase.CurrentTier;
            var nextTier = previousTier + 1;

            if (nextTier > 5)
            {
                result.Success = false;
                result.ErrorMessage = "Maximum tier (5) already reached";
                result.CurrentTier = previousTier;
                return result;
            }

            var tierDef = _config.Tiers.FirstOrDefault(t => t.Tier == nextTier);
            if (tierDef == null)
            {
                result.Success = false;
                result.ErrorMessage = $"Tier {nextTier} definition not found";
                result.CurrentTier = previousTier;
                return result;
            }

            if (tierDef.RequiresHumanAck && !tierDef.Auto)
            {
                var humanGateRequest = await RequestHumanGateAuthorizationAsync(escalationCase, ct);
                
                escalationCase.Status = CaseStatuses.PENDING_HUMAN_GATE;
                escalationCase.NextEscalationAt = null;

                result.Success = true;
                result.CurrentTier = previousTier;
                result.CurrentTierName = escalationCase.CurrentTierName;
                result.Status = CaseStatuses.PENDING_HUMAN_GATE;
                result.RequiresHumanGate = true;
                result.HumanGateRequest = humanGateRequest;

                var auditEntry = CreateAuditEntry(escalationCase, "HUMAN_GATE_REQUESTED", new
                {
                    RequestId = humanGateRequest.RequestId,
                    TargetTier = nextTier,
                    RequiredActor = humanGateRequest.RequiredActor,
                    ExpiresAt = humanGateRequest.ExpiresAt
                });
                AddAuditEntry(escalationCase.CaseId, auditEntry);
                escalationCase.AuditHash = auditEntry.Hash;

                _logger.LogInformation(
                    "Human gate authorization requested for case {CaseId} to escalate to Tier {Tier}",
                    escalationCase.CaseId, nextTier);

                return result;
            }

            escalationCase.CurrentTier = nextTier;
            escalationCase.CurrentTierName = tierDef.Name;
            escalationCase.TierEnteredAt = DateTime.UtcNow;
            escalationCase.Status = CaseStatuses.ESCALATED;

            if (nextTier < 5)
            {
                escalationCase.NextEscalationAt = DateTime.UtcNow.Add(_config.Timers.GetSlaTimeSpan(nextTier));
            }
            else
            {
                escalationCase.NextEscalationAt = null;
            }

            var actionsExecuted = await ExecuteTierActionsAsync(escalationCase, tierDef, ct);
            result.ActionsExecuted = actionsExecuted;

            var escalationAuditEntry = CreateAuditEntry(escalationCase, "TIER_ESCALATED", new
            {
                PreviousTier = previousTier,
                NewTier = nextTier,
                TierName = tierDef.Name,
                ActionsExecuted = actionsExecuted,
                NextEscalationAt = escalationCase.NextEscalationAt
            });
            AddAuditEntry(escalationCase.CaseId, escalationAuditEntry);
            escalationCase.AuditHash = escalationAuditEntry.Hash;

            result.Success = true;
            result.CurrentTier = nextTier;
            result.CurrentTierName = tierDef.Name;
            result.Status = escalationCase.Status;
            result.NextEscalationAt = escalationCase.NextEscalationAt;
            result.AuditHash = escalationAuditEntry.Hash;

            _logger.LogInformation(
                "Escalated case {CaseId} from Tier {PreviousTier} to Tier {CurrentTier} ({TierName}). Actions: {Actions}",
                escalationCase.CaseId, previousTier, nextTier, tierDef.Name, string.Join(", ", actionsExecuted));

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error escalating case {CaseId}", escalationCase.CaseId);
            throw;
        }
    }

    public Task<TierEscalationResult> ProcessAcknowledgmentAsync(Guid koreId, string acknowledgedBy, string? note = null, CancellationToken ct = default)
    {
        var result = new TierEscalationResult { KoreId = koreId };

        lock (_lock)
        {
            var escalationCase = _cases.Values.FirstOrDefault(c => c.KoreId == koreId && c.Status != CaseStatuses.CLOSED);
            if (escalationCase == null)
            {
                result.Success = false;
                result.ErrorMessage = "Case not found";
                return Task.FromResult(result); // Production: sync result wrapped
            }

            var previousTier = escalationCase.CurrentTier;
            escalationCase.Status = CaseStatuses.RESOLVED;
            escalationCase.Resolution = $"Acknowledged by {acknowledgedBy}. {note}";
            escalationCase.ClosedAt = DateTime.UtcNow;
            escalationCase.NextEscalationAt = null;

            var auditEntry = CreateAuditEntry(escalationCase, "ACKNOWLEDGMENT_RECEIVED", new
            {
                AcknowledgedBy = acknowledgedBy,
                Note = note,
                PreviousTier = previousTier
            });
            AddAuditEntry(escalationCase.CaseId, auditEntry);
            escalationCase.AuditHash = auditEntry.Hash;

            result.Success = true;
            result.CaseId = escalationCase.CaseId;
            result.PreviousTier = previousTier;
            result.CurrentTier = escalationCase.CurrentTier;
            result.CurrentTierName = escalationCase.CurrentTierName;
            result.Status = escalationCase.Status;
            result.AuditHash = auditEntry.Hash;

            _logger.LogInformation(
                "Acknowledgment received for case {CaseId} from {AcknowledgedBy}",
                escalationCase.CaseId, acknowledgedBy);

            return Task.FromResult(result); // Production: sync result wrapped
        }
    }

    public Task<HumanGateAuthorizationRequest> RequestHumanGateAuthorizationAsync(EscalationCase escalationCase, CancellationToken ct = default)
    {
        var request = new HumanGateAuthorizationRequest
        {
            CaseId = escalationCase.CaseId,
            KoreId = escalationCase.KoreId,
            Tier = 5,
            Action = TierActions.PREP_REGULATORY_PACK,
            RequiredActor = _config.Authority.HumanGate.RequiredActor,
            RequestedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddHours(24),
            EvidencePack = escalationCase.EvidencePack,
            Status = "PENDING"
        };

        lock (_lock)
        {
            _pendingHumanGates[request.RequestId] = request;
        }

        _logger.LogInformation(
            "Human gate authorization request {RequestId} created for case {CaseId}. Required actor: {RequiredActor}",
            request.RequestId, escalationCase.CaseId, request.RequiredActor);

        return Task.FromResult(request); // Production: sync result wrapped
    }

    public async Task<TierEscalationResult> ProcessHumanGateResponseAsync(HumanGateAuthorizationResponse response, CancellationToken ct = default)
    {
        var result = new TierEscalationResult();

        HumanGateAuthorizationRequest? request;
        lock (_lock)
        {
            _pendingHumanGates.TryGetValue(response.RequestId, out request);
        }

        if (request == null)
        {
            result.Success = false;
            result.ErrorMessage = "Human gate request not found";
            return result;
        }

        if (request.Status != "PENDING")
        {
            result.Success = false;
            result.ErrorMessage = $"Human gate request already processed: {request.Status}";
            return result;
        }

        if (DateTime.UtcNow > request.ExpiresAt)
        {
            request.Status = "EXPIRED";
            result.Success = false;
            result.ErrorMessage = "Human gate request has expired";
            return result;
        }

        if (_config.Authority.HumanGate.EnforceStrictIdentity &&
            !response.Actor.Equals(request.RequiredActor, StringComparison.OrdinalIgnoreCase))
        {
            result.Success = false;
            result.ErrorMessage = $"Unauthorized actor. Required: {request.RequiredActor}, Got: {response.Actor}";
            return result;
        }

        EscalationCase? escalationCase;
        lock (_lock)
        {
            escalationCase = _cases.Values.FirstOrDefault(c => c.CaseId == request.CaseId);
        }

        if (escalationCase == null)
        {
            result.Success = false;
            result.ErrorMessage = "Case not found";
            return result;
        }

        if (response.Authorized)
        {
            request.Status = "APPROVED";
            request.AuthorizedBy = response.Actor;
            request.AuthorizedAt = response.Timestamp;

            var tier5Def = _config.Tiers.FirstOrDefault(t => t.Tier == 5);
            if (tier5Def != null)
            {
                escalationCase.CurrentTier = 5;
                escalationCase.CurrentTierName = tier5Def.Name;
                escalationCase.TierEnteredAt = DateTime.UtcNow;
                escalationCase.Status = CaseStatuses.ESCALATED;
                escalationCase.HumanAckBy = response.Actor;
                escalationCase.HumanAckAt = response.Timestamp;
                escalationCase.NextEscalationAt = null;

                var actionsExecuted = await ExecuteTierActionsAsync(escalationCase, tier5Def, ct);

                var auditEntry = CreateAuditEntry(escalationCase, "HUMAN_GATE_APPROVED", new
                {
                    RequestId = request.RequestId,
                    AuthorizedBy = response.Actor,
                    AuthorizedAt = response.Timestamp,
                    ActionsExecuted = actionsExecuted
                });
                AddAuditEntry(escalationCase.CaseId, auditEntry);
                escalationCase.AuditHash = auditEntry.Hash;

                result.Success = true;
                result.CaseId = escalationCase.CaseId;
                result.KoreId = escalationCase.KoreId;
                result.PreviousTier = 4;
                result.CurrentTier = 5;
                result.CurrentTierName = tier5Def.Name;
                result.Status = escalationCase.Status;
                result.ActionsExecuted = actionsExecuted;
                result.AuditHash = auditEntry.Hash;

                _logger.LogInformation(
                    "Human gate approved for case {CaseId}. Escalated to Tier 5 by {AuthorizedBy}",
                    escalationCase.CaseId, response.Actor);
            }
        }
        else
        {
            request.Status = "DENIED";
            request.DenialReason = response.DenialReason;

            var auditEntry = CreateAuditEntry(escalationCase, "HUMAN_GATE_DENIED", new
            {
                RequestId = request.RequestId,
                DeniedBy = response.Actor,
                DenialReason = response.DenialReason
            });
            AddAuditEntry(escalationCase.CaseId, auditEntry);
            escalationCase.AuditHash = auditEntry.Hash;

            escalationCase.Status = CaseStatuses.OPEN;
            escalationCase.NextEscalationAt = DateTime.UtcNow.AddHours(24);

            result.Success = true;
            result.CaseId = escalationCase.CaseId;
            result.KoreId = escalationCase.KoreId;
            result.CurrentTier = escalationCase.CurrentTier;
            result.CurrentTierName = escalationCase.CurrentTierName;
            result.Status = escalationCase.Status;
            result.AuditHash = auditEntry.Hash;

            _logger.LogInformation(
                "Human gate denied for case {CaseId} by {DeniedBy}. Reason: {Reason}",
                escalationCase.CaseId, response.Actor, response.DenialReason);
        }

        return result;
    }

    public Task<TierEscalationResult> CloseCaseAsync(Guid koreId, string resolution, string closedBy, CancellationToken ct = default)
    {
        var result = new TierEscalationResult { KoreId = koreId };

        lock (_lock)
        {
            var escalationCase = _cases.Values.FirstOrDefault(c => c.KoreId == koreId && c.Status != CaseStatuses.CLOSED);
            if (escalationCase == null)
            {
                result.Success = false;
                result.ErrorMessage = "Case not found";
                return Task.FromResult(result); // Production: sync result wrapped
            }

            escalationCase.Status = CaseStatuses.CLOSED;
            escalationCase.Resolution = resolution;
            escalationCase.ClosedAt = DateTime.UtcNow;
            escalationCase.NextEscalationAt = null;

            var auditEntry = CreateAuditEntry(escalationCase, "CASE_CLOSED", new
            {
                Resolution = resolution,
                ClosedBy = closedBy,
                FinalTier = escalationCase.CurrentTier
            });
            AddAuditEntry(escalationCase.CaseId, auditEntry);
            escalationCase.AuditHash = auditEntry.Hash;

            result.Success = true;
            result.CaseId = escalationCase.CaseId;
            result.CurrentTier = escalationCase.CurrentTier;
            result.CurrentTierName = escalationCase.CurrentTierName;
            result.Status = escalationCase.Status;
            result.AuditHash = auditEntry.Hash;

            _logger.LogInformation(
                "Case {CaseId} closed by {ClosedBy}. Resolution: {Resolution}",
                escalationCase.CaseId, closedBy, resolution);

            return Task.FromResult(result); // Production: sync result wrapped
        }
    }

    public Task<IReadOnlyList<EscalationAuditEntry>> GetAuditTrailAsync(string caseId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_auditTrails.TryGetValue(caseId, out var trail))
            {
                return Task.FromResult<IReadOnlyList<EscalationAuditEntry>>(trail.ToList());
            }
            return Task.FromResult<IReadOnlyList<EscalationAuditEntry>>(new List<EscalationAuditEntry>());
        }
    }

    public Task<bool> VerifyAuditTrailIntegrityAsync(string caseId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_auditTrails.TryGetValue(caseId, out var trail) || trail.Count == 0)
            {
                return Task.FromResult(true); // Production: sync result wrapped
            }

            string? previousHash = null;
            foreach (var entry in trail)
            {
                if (entry.PreviousHash != previousHash)
                {
                    _logger.LogWarning(
                        "Audit trail integrity violation for case {CaseId} at entry {EntryId}: Previous hash mismatch",
                        caseId, entry.EntryId);
                    return Task.FromResult(false); // Production: sync result wrapped
                }

                if (!entry.VerifyHash())
                {
                    _logger.LogWarning(
                        "Audit trail integrity violation for case {CaseId} at entry {EntryId}: Hash verification failed",
                        caseId, entry.EntryId);
                    return Task.FromResult(false); // Production: sync result wrapped
                }

                previousHash = entry.Hash;
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }
    }

    private async Task<List<string>> ExecuteTierActionsAsync(EscalationCase escalationCase, TierDefinition tierDef, CancellationToken ct)
    {
        var actionsExecuted = new List<string>();

        foreach (var action in tierDef.Actions)
        {
            try
            {
                switch (action)
                {
                    case TierActions.START_TIMER:
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.CORRELATE_IDS:
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.PASSIVE_POLL:
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.SEND_TECH_INQUIRY:
                        await SendTechnicalInquiryAsync(escalationCase, ct);
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.SEND_OPS_EVIDENCE:
                        await SendOpsEvidencePackAsync(escalationCase, ct);
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.REQUEST_CLASSIFICATION:
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.ISSUE_COMPLIANCE_NOTICE:
                        await SendComplianceNoticeAsync(escalationCase, ct);
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.ISSUE_EXEC_BRIEF:
                        await SendExecutiveBriefAsync(escalationCase, ct);
                        actionsExecuted.Add(action);
                        break;

                    case TierActions.PREP_REGULATORY_PACK:
                        await PrepareRegulatoryPackAsync(escalationCase, ct);
                        actionsExecuted.Add(action);
                        break;

                    default:
                        _logger.LogWarning("Unknown tier action: {Action}", action);
                        break;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing tier action {Action} for case {CaseId}", action, escalationCase.CaseId);
                if (_config.GlobalPolicies.NoSilentFailures)
                {
                    throw;
                }
            }
        }

        return actionsExecuted;
    }

    /// <summary>
    /// Builds an EscalationPayload from the case, carrying all transaction context
    /// so Bank/KORS/GBCC channels can route and partition correctly.
    /// </summary>
    private static EscalationPayload BuildPayloadFromCase(EscalationCase escalationCase, string escalationIdPrefix)
    {
        return new EscalationPayload
        {
            KoreId = escalationCase.KoreId,
            TransferId = escalationCase.TransferId,
            Rail = escalationCase.Rail,
            Bank = escalationCase.Bank,
            BeneficiaryName = escalationCase.BeneficiaryName,
            BeneficiaryAccount = escalationCase.BeneficiaryAccount,
            Amount = escalationCase.Amount,
            Currency = escalationCase.Currency,
            ValueDate = escalationCase.ValueDate,
            EscalationLevel = escalationCase.CurrentTier,
            FirstCreditConfirmedAt = escalationCase.FirstCreditConfirmedAt ?? DateTime.MinValue,
            TimeSinceCreditConfirmed = escalationCase.TimeSinceCreditConfirmed ?? TimeSpan.Zero,
            Uetr = escalationCase.Uetr,
            EftConfirmationId = escalationCase.EftConfirmationId,
            CreditConfirmationId = escalationCase.CreditConfirmationId,
            EscalationId = $"{escalationIdPrefix}-{escalationCase.CaseId}",
            EscalationTimestamp = DateTime.UtcNow
        };
    }

    private async Task SendTechnicalInquiryAsync(EscalationCase escalationCase, CancellationToken ct)
    {
        var payload = BuildPayloadFromCase(escalationCase, "TECH-INQ");

        // Tier 1: Teams + Email for internal ops, Bank channel for bank-specific routing,
        // KORS for corridor monitoring visibility
        foreach (var channel in _escalationChannels.Where(c => c.IsConfigured))
        {
            if (channel.ChannelName.Equals("Teams", StringComparison.OrdinalIgnoreCase) ||
                channel.ChannelName.Equals("Email", StringComparison.OrdinalIgnoreCase) ||
                channel.ChannelName.Equals("Bank", StringComparison.OrdinalIgnoreCase) ||
                channel.ChannelName.Equals("KORS", StringComparison.OrdinalIgnoreCase))
            {
                await channel.SendEscalationAsync(payload);
            }
        }
    }

    private async Task SendOpsEvidencePackAsync(EscalationCase escalationCase, CancellationToken ct)
    {
        var payload = BuildPayloadFromCase(escalationCase, "OPS-EVD");

        // Tier 2: All channels — full ops evidence broadcast including Bank, KORS, and GBCC
        foreach (var channel in _escalationChannels.Where(c => c.IsConfigured))
        {
            await channel.SendEscalationAsync(payload);
        }
    }

    private async Task SendComplianceNoticeAsync(EscalationCase escalationCase, CancellationToken ct)
    {
        var payload = BuildPayloadFromCase(escalationCase, "COMP-NOT");

        // Tier 3: All channels — compliance notice triggers GBCC per-bank automation
        // and KORS corridor evaluation
        foreach (var channel in _escalationChannels.Where(c => c.IsConfigured))
        {
            await channel.SendEscalationAsync(payload);
        }
    }

    private async Task SendExecutiveBriefAsync(EscalationCase escalationCase, CancellationToken ct)
    {
        var payload = BuildPayloadFromCase(escalationCase, "EXEC-BRF");

        // Tier 4: All channels — executive brief triggers GBCC regulator pack generation
        // and KORS corridor block candidacy
        foreach (var channel in _escalationChannels.Where(c => c.IsConfigured))
        {
            await channel.SendEscalationAsync(payload);
        }
    }

    private Task PrepareRegulatoryPackAsync(EscalationCase escalationCase, CancellationToken ct)
    {
        _logger.LogInformation(
            "Preparing regulatory pack for case {CaseId}. This action requires human gate authorization.",
            escalationCase.CaseId);

        return Task.CompletedTask;
    }

    private EscalationAuditEntry CreateAuditEntry(EscalationCase escalationCase, string action, object details)
    {
        string? previousHash = null;
        lock (_lock)
        {
            if (_auditTrails.TryGetValue(escalationCase.CaseId, out var trail) && trail.Count > 0)
            {
                previousHash = trail.Last().Hash;
            }
        }

        var entry = new EscalationAuditEntry
        {
            CaseId = escalationCase.CaseId,
            KoreId = escalationCase.KoreId,
            Tier = escalationCase.CurrentTier,
            Action = action,
            Details = JsonSerializer.Serialize(details),
            Actor = "SENTINEL_SYSTEM",
            Timestamp = DateTime.UtcNow,
            PreviousHash = previousHash
        };

        entry.SetHash();
        return entry;
    }

    private void AddAuditEntry(string caseId, EscalationAuditEntry entry)
    {
        lock (_lock)
        {
            if (!_auditTrails.ContainsKey(caseId))
            {
                _auditTrails[caseId] = new List<EscalationAuditEntry>();
            }
            _auditTrails[caseId].Add(entry);
        }

        if (_config.GlobalPolicies.RecordAlways)
        {
            _logger.LogDebug(
                "Audit entry recorded for case {CaseId}: {Action} (Hash: {Hash})",
                caseId, entry.Action, entry.Hash);
        }
    }

    /// <summary>
    /// Creates a new escalation case with bank-specific SLA overrides.
    /// </summary>
    public Task<EscalationCase> CreateCaseAsync(Guid koreId, string correlationId, string? swiftBic, string? country = null, CancellationToken ct = default)
    {
        var caseId = $"ESC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}".Substring(0, 32);
        var tier0 = _config.Tiers.FirstOrDefault(t => t.Tier == 0);

        // Get bank-specific SLA if available
        var effectiveSlaHours = GetEffectiveSlaHours(0, swiftBic, country);
        var effectivePolicies = GetEffectivePolicies(swiftBic, country);
        var bankConfig = GetBankConfig(swiftBic, country);

        var escalationCase = new EscalationCase
        {
            CaseId = caseId,
            KoreId = koreId,
            CorrelationId = correlationId,
            CurrentTier = 0,
            CurrentTierName = tier0?.Name ?? TierNames.OBSERVATION,
            Status = CaseStatuses.OPEN,
            CreatedAt = DateTime.UtcNow,
            TierEnteredAt = DateTime.UtcNow,
            NextEscalationAt = CalculateNextEscalationTime(effectiveSlaHours, effectivePolicies),
            Bank = swiftBic ?? string.Empty
        };

        lock (_lock)
        {
            _cases[caseId] = escalationCase;
            _auditTrails[caseId] = new List<EscalationAuditEntry>();
        }

        var auditEntry = CreateAuditEntry(escalationCase, "CASE_CREATED", new
        {
            KoreId = koreId,
            CorrelationId = correlationId,
            InitialTier = 0,
            InitialTierName = escalationCase.CurrentTierName,
            SwiftBic = swiftBic,
            Country = country,
            BankConfigApplied = bankConfig != null,
            EffectiveSlaHours = effectiveSlaHours,
            BusinessHoursOnly = effectivePolicies.BusinessHoursOnly
        });

        AddAuditEntry(caseId, auditEntry);
        escalationCase.AuditHash = auditEntry.Hash;

        _logger.LogInformation(
            "Created escalation case {CaseId} for KoreId {KoreId} at Tier 0 ({TierName}). SWIFT BIC: {SwiftBic}, SLA: {SlaHours}h, BusinessHoursOnly: {BusinessHoursOnly}",
            caseId, koreId, escalationCase.CurrentTierName, swiftBic ?? "N/A", effectiveSlaHours, effectivePolicies.BusinessHoursOnly);

        return Task.FromResult(escalationCase); // Production: sync result wrapped
    }

    /// <summary>
    /// Gets the effective SLA hours for a tier based on bank configuration.
    /// </summary>
    public int GetEffectiveSlaHours(int tier, string? swiftBic, string? country = null)
    {
        return _config.SlaOverrides.GetEffectiveSlaHours(tier, swiftBic, country);
    }

    /// <summary>
    /// Gets the effective policies for a transaction based on bank configuration.
    /// </summary>
    public BankPoliciesConfig GetEffectivePolicies(string? swiftBic, string? country = null)
    {
        return _config.SlaOverrides.GetEffectivePolicies(swiftBic, country);
    }

    /// <summary>
    /// Gets the bank configuration for a SWIFT BIC.
    /// </summary>
    public BankSlaConfig? GetBankConfig(string? swiftBic, string? country = null)
    {
        return _config.SlaOverrides.GetBankConfig(swiftBic, country);
    }

    /// <summary>
    /// Calculates the next escalation time considering business hours policy.
    /// </summary>
    private DateTime CalculateNextEscalationTime(int slaHours, BankPoliciesConfig policies)
    {
        var baseTime = DateTime.UtcNow.AddHours(slaHours);

        if (policies.BusinessHoursOnly)
        {
            // Skip weekends if business hours only
            while (baseTime.DayOfWeek == DayOfWeek.Saturday || baseTime.DayOfWeek == DayOfWeek.Sunday)
            {
                baseTime = baseTime.AddDays(1);
            }

            // If escalate_weekends is false, ensure we don't escalate on weekends
            if (!policies.EscalateWeekends)
            {
                if (baseTime.DayOfWeek == DayOfWeek.Saturday)
                    baseTime = baseTime.AddDays(2);
                else if (baseTime.DayOfWeek == DayOfWeek.Sunday)
                    baseTime = baseTime.AddDays(1);
            }
        }

        return baseTime;
    }
}
