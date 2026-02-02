using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;
using System.Security.Cryptography;

namespace Sentinel.Krpt.Api.Services;

public interface IEscalationStateMachine
{
    CaseActionResponse ProcessAction(EscalationCase escalationCase, CaseActionRequest request);
    HumanAckResponse ProcessHumanAck(EscalationCase escalationCase, HumanAckRequest request);
    bool CanTransitionTo(EscalationCase escalationCase, int targetTier);
    DateTime CalculateSlaDeadline(EscalationCase escalationCase, int tier);
}

public sealed class EscalationStateMachine : IEscalationStateMachine
{
    private readonly ILogger<EscalationStateMachine> _logger;
    private readonly MergedSentinelConfig _config;
    private readonly IPdfGenerator _pdfGenerator;

    private static readonly Dictionary<int, CaseState> TierToState = new()
    {
        { 0, CaseState.TIER_0_OBSERVATION },
        { 1, CaseState.TIER_1_TECH_NUDGE },
        { 2, CaseState.TIER_2_OPS_ESCALATION },
        { 3, CaseState.TIER_3_COMPLIANCE_NOTICE },
        { 4, CaseState.TIER_4_EXEC_NOTICE },
        { 5, CaseState.TIER_5_REGULATORY_READY_DRAFT }
    };

    public EscalationStateMachine(
        ILogger<EscalationStateMachine> logger,
        MergedSentinelConfig config,
        IPdfGenerator pdfGenerator)
    {
        _logger = logger;
        _config = config;
        _pdfGenerator = pdfGenerator;
    }

    public CaseActionResponse ProcessAction(EscalationCase escalationCase, CaseActionRequest request)
    {
        _logger.LogInformation("Processing action {Action} for case {KoreId} at tier {Tier}",
            request.Action, escalationCase.KoreId, escalationCase.Tier);

        try
        {
            return request.Action.ToUpperInvariant() switch
            {
                "ENTER_TIER" => HandleEnterTier(escalationCase, request),
                "CLOSE_CASE" => HandleCloseCase(escalationCase, request),
                "PREP_TIER5_REGULATORY_PACK" => HandlePrepTier5(escalationCase, request),
                "RECORD_RESPONSE" => HandleRecordResponse(escalationCase, request),
                _ => new CaseActionResponse
                {
                    Success = false,
                    KoreId = escalationCase.KoreId,
                    NewState = escalationCase.State,
                    NewTier = escalationCase.Tier,
                    Error = $"Unknown action: {request.Action}"
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing action {Action} for case {KoreId}", request.Action, escalationCase.KoreId);

            if (_config.Core.Invariants.NoSilentFailures)
            {
                throw;
            }

            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = ex.Message
            };
        }
    }

    private CaseActionResponse HandleEnterTier(EscalationCase escalationCase, CaseActionRequest request)
    {
        var targetTier = request.TargetTier ?? (escalationCase.Tier + 1);

        if (!CanTransitionTo(escalationCase, targetTier))
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = $"Cannot transition from tier {escalationCase.Tier} to tier {targetTier}. Monotonic escalation enforced."
            };
        }

        var tierConfig = _config.EscalationPolicy.Sentinel.Tiers.FirstOrDefault(t => t.Tier == targetTier);
        if (tierConfig == null)
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = $"Tier {targetTier} not configured"
            };
        }

        if (targetTier == 5 && tierConfig.PrepOnly)
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = "Tier 5 is prep-only. Use PREP_TIER5_REGULATORY_PACK action instead."
            };
        }

        var previousTier = escalationCase.Tier;
        var previousState = escalationCase.State;

        escalationCase.Tier = targetTier;
        escalationCase.State = TierToState[targetTier];
        escalationCase.TierEnteredAt = DateTime.UtcNow;
        escalationCase.SlaDeadlineAt = CalculateSlaDeadline(escalationCase, targetTier);
        escalationCase.UpdatedAt = DateTime.UtcNow;

        var generatedArtifacts = new List<string>();
        foreach (var action in tierConfig.Actions)
        {
            var artifact = ExecuteTierAction(escalationCase, action);
            if (artifact != null)
                generatedArtifacts.Add(artifact);
        }

        escalationCase.NextAction = DetermineNextAction(tierConfig);

        var eventId = GenerateEventId();
        escalationCase.Events.Add(new EscalationEvent
        {
            EventId = eventId,
            KoreId = escalationCase.KoreId,
            Timestamp = DateTime.UtcNow,
            Tier = targetTier,
            Action = $"ENTER_TIER_{targetTier}",
            Outcome = $"Transitioned from tier {previousTier} ({previousState}) to tier {targetTier} ({escalationCase.State})"
        });

        _logger.LogInformation("Case {KoreId} transitioned from tier {PreviousTier} to tier {NewTier}",
            escalationCase.KoreId, previousTier, targetTier);

        return new CaseActionResponse
        {
            Success = true,
            KoreId = escalationCase.KoreId,
            NewState = escalationCase.State,
            NewTier = escalationCase.Tier,
            EventId = eventId,
            GeneratedArtifacts = generatedArtifacts
        };
    }

    private CaseActionResponse HandleCloseCase(EscalationCase escalationCase, CaseActionRequest request)
    {
        var previousState = escalationCase.State;
        var previousTier = escalationCase.Tier;

        escalationCase.State = CaseState.CLOSED;
        escalationCase.AckStatus = AckStatus.ACK_RECEIVED;
        escalationCase.UpdatedAt = DateTime.UtcNow;

        var eventId = GenerateEventId();
        escalationCase.Events.Add(new EscalationEvent
        {
            EventId = eventId,
            KoreId = escalationCase.KoreId,
            Timestamp = DateTime.UtcNow,
            Tier = escalationCase.Tier,
            Action = "CLOSE_CASE",
            Outcome = $"Case closed from tier {previousTier} ({previousState}). ACK received."
        });

        _logger.LogInformation("Case {KoreId} closed from tier {Tier}", escalationCase.KoreId, previousTier);

        return new CaseActionResponse
        {
            Success = true,
            KoreId = escalationCase.KoreId,
            NewState = CaseState.CLOSED,
            NewTier = escalationCase.Tier,
            EventId = eventId
        };
    }

    private CaseActionResponse HandlePrepTier5(EscalationCase escalationCase, CaseActionRequest request)
    {
        if (escalationCase.Tier != 4)
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = $"Can only prepare Tier 5 from Tier 4. Current tier: {escalationCase.Tier}"
            };
        }

        var tierConfig = _config.EscalationPolicy.Sentinel.Tiers.FirstOrDefault(t => t.Tier == 5);
        if (tierConfig == null || !tierConfig.PrepOnly)
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = "Tier 5 configuration not found or not marked as prep-only"
            };
        }

        escalationCase.Tier = 5;
        escalationCase.State = CaseState.TIER_5_REGULATORY_READY_DRAFT;
        escalationCase.TierEnteredAt = DateTime.UtcNow;
        escalationCase.UpdatedAt = DateTime.UtcNow;

        var generatedArtifacts = new List<string>();
        foreach (var action in tierConfig.Actions)
        {
            var artifact = ExecuteTierAction(escalationCase, action);
            if (artifact != null)
                generatedArtifacts.Add(artifact);
        }

        escalationCase.NextAction = "AWAITING_HUMAN_GATE_AUTHORIZATION";

        var eventId = GenerateEventId();
        escalationCase.Events.Add(new EscalationEvent
        {
            EventId = eventId,
            KoreId = escalationCase.KoreId,
            Timestamp = DateTime.UtcNow,
            Tier = 5,
            Action = "PREP_TIER5_REGULATORY_PACK",
            Outcome = "Tier 5 regulatory pack prepared. Awaiting human gate authorization for submission."
        });

        _logger.LogInformation("Case {KoreId} prepared for Tier 5. Awaiting human gate authorization.", escalationCase.KoreId);

        return new CaseActionResponse
        {
            Success = true,
            KoreId = escalationCase.KoreId,
            NewState = CaseState.TIER_5_REGULATORY_READY_DRAFT,
            NewTier = 5,
            EventId = eventId,
            GeneratedArtifacts = generatedArtifacts
        };
    }

    private CaseActionResponse HandleRecordResponse(EscalationCase escalationCase, CaseActionRequest request)
    {
        if (string.IsNullOrEmpty(request.ResponseClassification))
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = "Response classification is required"
            };
        }

        if (!Enum.TryParse<ResponseClassification>(request.ResponseClassification, true, out var classification))
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                NewState = escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = $"Invalid response classification: {request.ResponseClassification}"
            };
        }

        escalationCase.LastResponseClassification = classification;
        escalationCase.LastContactAt = DateTime.UtcNow;
        escalationCase.UpdatedAt = DateTime.UtcNow;

        var eventId = GenerateEventId();
        escalationCase.Events.Add(new EscalationEvent
        {
            EventId = eventId,
            KoreId = escalationCase.KoreId,
            Timestamp = DateTime.UtcNow,
            Tier = escalationCase.Tier,
            Action = "RECORD_RESPONSE",
            Outcome = $"Response recorded: {classification}"
        });

        _logger.LogInformation("Case {KoreId} response recorded: {Classification}", escalationCase.KoreId, classification);

        return new CaseActionResponse
        {
            Success = true,
            KoreId = escalationCase.KoreId,
            NewState = escalationCase.State,
            NewTier = escalationCase.Tier,
            EventId = eventId
        };
    }

    public HumanAckResponse ProcessHumanAck(EscalationCase escalationCase, HumanAckRequest request)
    {
        _logger.LogInformation("Processing human ACK for case {KoreId} from actor {Actor}",
            escalationCase.KoreId, request.Actor);

        if (escalationCase.State != CaseState.TIER_5_REGULATORY_READY_DRAFT)
        {
            return new HumanAckResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                Error = $"Human ACK only valid for TIER_5_REGULATORY_READY_DRAFT state. Current state: {escalationCase.State}"
            };
        }

        var humanGate = _config.Core.Authority.HumanGate;

        if (humanGate.EnforceStrictIdentity)
        {
            if (request.Actor != humanGate.RequiredActor)
            {
                _logger.LogWarning("Human ACK actor mismatch. Expected: {Expected}, Got: {Actual}",
                    humanGate.RequiredActor, request.Actor);

                return new HumanAckResponse
                {
                    Success = false,
                    KoreId = escalationCase.KoreId,
                    Error = $"Actor mismatch. Required actor: {humanGate.RequiredActor}, provided: {request.Actor}"
                };
            }
        }
        else if (!humanGate.AllowedActors.Contains(request.Actor))
        {
            return new HumanAckResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                Error = $"Actor {request.Actor} not in allowed actors list"
            };
        }

        if (request.RequestedAction != "AUTHORIZE_REGULATORY_SUBMISSION")
        {
            return new HumanAckResponse
            {
                Success = false,
                KoreId = escalationCase.KoreId,
                Error = $"Invalid requested action: {request.RequestedAction}. Expected: AUTHORIZE_REGULATORY_SUBMISSION"
            };
        }

        escalationCase.State = CaseState.READY_FOR_SUBMISSION;
        escalationCase.UpdatedAt = DateTime.UtcNow;
        escalationCase.NextAction = "SUBMIT_TO_REGULATOR";

        var eventId = GenerateEventId();
        escalationCase.Events.Add(new EscalationEvent
        {
            EventId = eventId,
            KoreId = escalationCase.KoreId,
            Timestamp = DateTime.UtcNow,
            Tier = 5,
            Action = "HUMAN_ACK_AUTHORIZE_REGULATORY_SUBMISSION",
            Outcome = "Human gate authorization granted. Case marked READY_FOR_SUBMISSION.",
            Actor = request.Actor
        });

        _logger.LogInformation("Case {KoreId} authorized for regulatory submission by {Actor}",
            escalationCase.KoreId, request.Actor);

        return new HumanAckResponse
        {
            Success = true,
            KoreId = escalationCase.KoreId,
            NewState = CaseState.READY_FOR_SUBMISSION,
            EventId = eventId
        };
    }

    public bool CanTransitionTo(EscalationCase escalationCase, int targetTier)
    {
        if (!_config.Core.Invariants.MonotonicEscalation)
            return targetTier >= 0 && targetTier <= 5;

        if (escalationCase.State == CaseState.CLOSED)
            return false;

        if (escalationCase.State == CaseState.READY_FOR_SUBMISSION)
            return false;

        return targetTier > escalationCase.Tier && targetTier <= 5;
    }

    public DateTime CalculateSlaDeadline(EscalationCase escalationCase, int tier)
    {
        var slaConfig = GetSlaConfigForBank(escalationCase.Bank);

        var hours = tier switch
        {
            0 => slaConfig.Tier0Hours,
            1 => slaConfig.Tier1Hours,
            2 => slaConfig.Tier2Hours,
            3 => slaConfig.Tier3Hours,
            4 => slaConfig.Tier4Hours,
            _ => 168
        };

        return DateTime.UtcNow.AddHours(hours);
    }

    private BankSlaTimersConfig GetSlaConfigForBank(string bank)
    {
        var slaOverrides = _config.SlaOverrides.Sentinel.SlaOverrides;

        foreach (var (bankName, bankConfig) in slaOverrides.Banks)
        {
            if (bankConfig.Match.SwiftBic?.Contains(bank) == true)
                return bankConfig.Sla;

            if (bankConfig.Match.SwiftBicPrefix != null)
            {
                foreach (var prefix in bankConfig.Match.SwiftBicPrefix)
                {
                    if (bank.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
                        return bankConfig.Sla;
                }
            }
        }

        var defaultSla = slaOverrides.Default;
        return new BankSlaTimersConfig
        {
            Tier0Hours = defaultSla.Tier0Hours,
            Tier1Hours = defaultSla.Tier1Hours,
            Tier2Hours = defaultSla.Tier2Hours,
            Tier3Hours = defaultSla.Tier3Hours,
            Tier4Hours = defaultSla.Tier4Hours
        };
    }

    private string? ExecuteTierAction(EscalationCase escalationCase, string action)
    {
        if (action.StartsWith("GENERATE_DOC:"))
        {
            var docType = action.Substring("GENERATE_DOC:".Length);
            return _pdfGenerator.GenerateDocument(escalationCase, docType);
        }

        _logger.LogDebug("Executing tier action: {Action} for case {KoreId}", action, escalationCase.KoreId);
        return null;
    }

    private static string DetermineNextAction(TierConfig tierConfig)
    {
        if (tierConfig.NextOnSlaBreach.HasValue)
            return $"AWAIT_SLA_OR_ACK (escalates to tier {tierConfig.NextOnSlaBreach} on breach)";
        if (tierConfig.NextOnNoResponse.HasValue)
            return $"AWAIT_RESPONSE (escalates to tier {tierConfig.NextOnNoResponse} on no response)";
        if (tierConfig.NextOnSilence.HasValue)
            return $"AWAIT_RESPONSE (escalates to tier {tierConfig.NextOnSilence} on silence)";
        if (tierConfig.NextOnDenialOrSilence.HasValue)
            return $"AWAIT_RESPONSE (escalates to tier {tierConfig.NextOnDenialOrSilence} on denial/silence)";
        if (tierConfig.HumanGate != null)
            return "AWAITING_HUMAN_GATE_AUTHORIZATION";

        return "MONITOR";
    }

    private static string GenerateEventId()
    {
        return $"EVT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant()}";
    }
}
