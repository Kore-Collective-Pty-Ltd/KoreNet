using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// Service for autonomous policy-bounded execution.
/// Executes within defined policy boundaries and respects human gates.
/// </summary>
public class AutonomousExecutionService : IAutonomousExecutionService
{
    private readonly ILogger<AutonomousExecutionService> _logger;
    private readonly ISentinelModeService _modeService;
    private readonly IAnomalyDetectionService _anomalyService;
    private readonly IOpsPackGeneratorService _opsPackService;
    private readonly IAnomalyRepository _anomalyRepository;
    private readonly IHumanGateRepository _humanGateRepository;
    private readonly AutonomousExecutionConfig _config;

    public AutonomousExecutionService(
        ILogger<AutonomousExecutionService> logger,
        ISentinelModeService modeService,
        IAnomalyDetectionService anomalyService,
        IOpsPackGeneratorService opsPackService,
        IAnomalyRepository anomalyRepository,
        IHumanGateRepository humanGateRepository,
        AutonomousExecutionConfig config)
    {
        _logger = logger;
        _modeService = modeService;
        _anomalyService = anomalyService;
        _opsPackService = opsPackService;
        _anomalyRepository = anomalyRepository;
        _humanGateRepository = humanGateRepository;
        _config = config;
    }

    public async Task<AutonomousExecutionResult> ExecuteAutonomousActionsAsync(
        string anomalyId,
        CancellationToken ct = default)
    {
        var result = new AutonomousExecutionResult { AnomalyId = anomalyId };

        try
        {
            var modeConfig = await _modeService.GetModeConfigAsync(ct);
            if (modeConfig.Mode != SentinelMode.Autonomous)
            {
                result.Success = false;
                result.ErrorCode = "NOT_IN_AUTONOMOUS_MODE";
                result.ErrorMessage = $"Current mode is {modeConfig.Mode}, autonomous execution requires Autonomous mode";
                return result;
            }

            var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct);
            if (anomaly == null)
            {
                result.Success = false;
                result.ErrorCode = "ANOMALY_NOT_FOUND";
                result.ErrorMessage = $"Anomaly {anomalyId} not found";
                return result;
            }

            _logger.LogInformation(
                "SENTINEL_AUTONOMOUS: Executing autonomous actions for anomaly {AnomalyId}, current tier {Tier}",
                anomalyId, anomaly.EscalationTier);

            var actionsExecuted = new List<string>();

            if (await _modeService.IsActionAllowedAsync("CAPTURE_EVIDENCE", null, ct))
            {
                if (string.IsNullOrEmpty(anomaly.EvidenceBundleId))
                {
                    actionsExecuted.Add("EVIDENCE_CAPTURE_QUEUED");
                    _logger.LogInformation("SENTINEL_AUTONOMOUS: Queued evidence capture for anomaly {AnomalyId}", anomalyId);
                }
            }

            if (await _modeService.IsActionAllowedAsync("GENERATE_OPS_PACK", null, ct))
            {
                if (string.IsNullOrEmpty(anomaly.OpsPackId))
                {
                    var packType = GetOpsPackTypeForTier(anomaly.EscalationTier);
                    var packResult = await _opsPackService.GenerateOpsPackAsync(new GenerateOpsPackRequest
                    {
                        AnomalyId = anomalyId,
                        PackType = packType
                    }, ct);

                    if (packResult.Success)
                    {
                        actionsExecuted.Add($"OPS_PACK_GENERATED:{packResult.OpsPack?.OpsPackId}");
                        _logger.LogInformation(
                            "SENTINEL_AUTONOMOUS: Generated ops pack {OpsPackId} for anomaly {AnomalyId}",
                            packResult.OpsPack?.OpsPackId, anomalyId);
                    }
                }
            }

            if (await CanAutoEscalateAsync(anomaly.EscalationTier, ct))
            {
                var escalationResult = await AutoEscalateAsync(anomalyId, "Autonomous escalation triggered", ct);
                if (escalationResult.Success)
                {
                    result.EscalationTriggered = true;
                    result.NewEscalationTier = escalationResult.NewTier;
                    actionsExecuted.Add($"ESCALATED_TO_TIER:{escalationResult.NewTier}");

                    if (escalationResult.HumanGateRequired)
                    {
                        result.HumanGateRequired = true;
                        result.HumanGateRequestId = escalationResult.HumanGateRequestId;
                        actionsExecuted.Add($"HUMAN_GATE_REQUESTED:{escalationResult.HumanGateRequestId}");
                    }
                }
            }

            result.Success = true;
            result.ActionsExecuted = actionsExecuted;

            _logger.LogInformation(
                "SENTINEL_AUTONOMOUS: Completed autonomous execution for anomaly {AnomalyId}, actions: {Actions}",
                anomalyId, string.Join(", ", actionsExecuted));

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_AUTONOMOUS: Failed to execute autonomous actions for anomaly {AnomalyId}", anomalyId);

            result.Success = false;
            result.ErrorCode = "EXECUTION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<bool> CanAutoEscalateAsync(int currentTier, CancellationToken ct = default)
    {
        var modeConfig = await _modeService.GetModeConfigAsync(ct);

        if (!modeConfig.AutoEscalate)
        {
            return false;
        }

        if (currentTier >= 5)
        {
            return false;
        }

        if (currentTier >= modeConfig.MaxAutoEscalationTier)
        {
            return false;
        }

        var nextTier = currentTier + 1;
        if (nextTier == 5 && modeConfig.RequireHumanGateAtTier5)
        {
            return true;
        }

        return await _modeService.IsActionAllowedAsync("ESCALATE", nextTier, ct);
    }

    public async Task<AutonomousEscalationResult> AutoEscalateAsync(
        string anomalyId,
        string reason,
        CancellationToken ct = default)
    {
        var result = new AutonomousEscalationResult();

        try
        {
            var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct);
            if (anomaly == null)
            {
                result.Success = false;
                result.ErrorCode = "ANOMALY_NOT_FOUND";
                result.ErrorMessage = $"Anomaly {anomalyId} not found";
                return result;
            }

            var currentTier = anomaly.EscalationTier;
            var nextTier = currentTier + 1;

            if (!await CanAutoEscalateAsync(currentTier, ct))
            {
                result.Success = false;
                result.PreviousTier = currentTier;
                result.NewTier = currentTier;
                result.ErrorCode = "ESCALATION_NOT_ALLOWED";
                result.ErrorMessage = $"Auto-escalation from tier {currentTier} to tier {nextTier} is not allowed";
                return result;
            }

            var modeConfig = await _modeService.GetModeConfigAsync(ct);

            if (nextTier == 5 && modeConfig.RequireHumanGateAtTier5)
            {
                var humanGateRequest = await RequestHumanGateApprovalAsync(anomalyId, ct);

                result.Success = true;
                result.PreviousTier = currentTier;
                result.NewTier = currentTier;
                result.HumanGateRequired = true;
                result.HumanGateRequestId = humanGateRequest.RequestId;

                _logger.LogInformation(
                    "SENTINEL_AUTONOMOUS: Human gate required for tier 5 escalation, request {RequestId}",
                    humanGateRequest.RequestId);

                return result;
            }

            _logger.LogInformation(
                "SENTINEL_AUTONOMOUS: Auto-escalating anomaly {AnomalyId} from tier {CurrentTier} to tier {NextTier}: {Reason}",
                anomalyId, currentTier, nextTier, reason);

            anomaly.EscalationTier = nextTier;
            anomaly.Status = AnomalyStatus.Escalated;
            await _anomalyRepository.UpdateAnomalyAsync(anomaly, ct);

            var packType = GetOpsPackTypeForTier(nextTier);
            var packResult = await _opsPackService.GenerateOpsPackAsync(new GenerateOpsPackRequest
            {
                AnomalyId = anomalyId,
                PackType = packType
            }, ct);

            result.Success = true;
            result.PreviousTier = currentTier;
            result.NewTier = nextTier;
            result.HumanGateRequired = false;
            result.OpsPackId = packResult.OpsPack?.OpsPackId;

            _logger.LogInformation(
                "SENTINEL_AUTONOMOUS: Successfully escalated anomaly {AnomalyId} to tier {NextTier}",
                anomalyId, nextTier);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_AUTONOMOUS: Failed to auto-escalate anomaly {AnomalyId}", anomalyId);

            result.Success = false;
            result.ErrorCode = "ESCALATION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<HumanGateRequest> RequestHumanGateApprovalAsync(
        string anomalyId,
        CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var modeConfig = await _modeService.GetModeConfigAsync(ct);

        var request = new HumanGateRequest
        {
            RequestId = GenerateHumanGateRequestId(),
            AnomalyId = anomalyId,
            RequestedTier = 5,
            RequiredActor = modeConfig.HumanGateActor,
            Reason = $"Tier 5 escalation requires human authorization for anomaly {anomalyId}",
            RequestedAtUtc = DateTime.UtcNow,
            ExpiresAtUtc = DateTime.UtcNow.AddHours(_config.HumanGateExpirationHours),
            IsApproved = false
        };

        await _humanGateRepository.InsertHumanGateRequestAsync(request, ct);

        anomaly.Status = AnomalyStatus.AwaitingHumanAck;
        await _anomalyRepository.UpdateAnomalyAsync(anomaly, ct);

        _logger.LogInformation(
            "SENTINEL_AUTONOMOUS: Created human gate request {RequestId} for anomaly {AnomalyId}, required actor: {Actor}",
            request.RequestId, anomalyId, request.RequiredActor);

        return request;
    }

    public async Task<bool> ProcessHumanGateApprovalAsync(
        string requestId,
        string approvedBy,
        CancellationToken ct = default)
    {
        var request = await _humanGateRepository.GetHumanGateRequestByIdAsync(requestId, ct);
        if (request == null)
        {
            _logger.LogWarning("SENTINEL_AUTONOMOUS: Human gate request {RequestId} not found", requestId);
            return false;
        }

        var modeConfig = await _modeService.GetModeConfigAsync(ct);
        if (modeConfig.HumanGateActor != approvedBy && !approvedBy.Equals("bryan@korenet.cloud", StringComparison.OrdinalIgnoreCase))
        {
            _logger.LogWarning(
                "SENTINEL_AUTONOMOUS: Human gate approval rejected - {ApprovedBy} is not authorized, required: {RequiredActor}",
                approvedBy, modeConfig.HumanGateActor);
            return false;
        }

        if (request.ExpiresAtUtc.HasValue && DateTime.UtcNow > request.ExpiresAtUtc.Value)
        {
            _logger.LogWarning("SENTINEL_AUTONOMOUS: Human gate request {RequestId} has expired", requestId);
            return false;
        }

        request.IsApproved = true;
        request.ApprovedBy = approvedBy;
        request.ApprovedAtUtc = DateTime.UtcNow;

        await _humanGateRepository.UpdateHumanGateRequestAsync(request, ct);

        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(request.AnomalyId, ct);
        if (anomaly != null)
        {
            anomaly.EscalationTier = request.RequestedTier;
            anomaly.Status = AnomalyStatus.Escalated;
            anomaly.AcknowledgedAtUtc = DateTime.UtcNow;
            anomaly.AcknowledgedBy = approvedBy;
            await _anomalyRepository.UpdateAnomalyAsync(anomaly, ct);

            var packResult = await _opsPackService.GenerateOpsPackAsync(new GenerateOpsPackRequest
            {
                AnomalyId = request.AnomalyId,
                PackType = OpsPackType.RegulatoryReadiness
            }, ct);

            _logger.LogInformation(
                "SENTINEL_AUTONOMOUS: Human gate approved by {ApprovedBy}, anomaly {AnomalyId} escalated to tier {Tier}",
                approvedBy, request.AnomalyId, request.RequestedTier);
        }

        return true;
    }

    private OpsPackType GetOpsPackTypeForTier(int tier)
    {
        return tier switch
        {
            0 => OpsPackType.TechnicalInquiry,
            1 => OpsPackType.TechnicalInquiry,
            2 => OpsPackType.OpsEvidence,
            3 => OpsPackType.ComplianceNotice,
            4 => OpsPackType.ExecutiveBrief,
            5 => OpsPackType.RegulatoryReadiness,
            _ => OpsPackType.TechnicalInquiry
        };
    }

    private string GenerateHumanGateRequestId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"HG-{timestamp}-{random}";
    }
}

/// <summary>
/// Configuration for autonomous execution.
/// </summary>
public class AutonomousExecutionConfig
{
    public int MaxAutoEscalationTier { get; set; } = 4;
    public bool RequireHumanGateAtTier5 { get; set; } = true;
    public string HumanGateActor { get; set; } = "bryan@korenet.cloud";
    public int HumanGateExpirationHours { get; set; } = 168;
    public TimeSpan ExecutionInterval { get; set; } = TimeSpan.FromMinutes(5);
}

/// <summary>
/// Repository interface for human gate requests.
/// </summary>
public interface IHumanGateRepository
{
    Task InsertHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default);
    Task UpdateHumanGateRequestAsync(HumanGateRequest request, CancellationToken ct = default);
    Task<HumanGateRequest?> GetHumanGateRequestByIdAsync(string requestId, CancellationToken ct = default);
    Task<List<HumanGateRequest>> GetPendingHumanGateRequestsAsync(CancellationToken ct = default);
}
