using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 15 — Autonomous Control Handover.
/// Transfers runtime supervision to Sentinel and GBCC.
/// These systems enforce corridor governance, risk monitoring, and compliance validation.
/// </summary>
public interface IAutonomousControlHandoverService
{
    Task<ControlHandoverResult> ExecuteHandoverAsync(CancellationToken ct = default);
}

public class AutonomousControlHandoverService : IAutonomousControlHandoverService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<AutonomousControlHandoverService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public AutonomousControlHandoverService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<AutonomousControlHandoverService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<ControlHandoverResult> ExecuteHandoverAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 15] Starting autonomous control handover to Sentinel and GBCC");

        var sentinelUrl = _config["GoLiveEndpoints:SentinelEngine"]
            ?? _config["SystemEndpoints:SentinelEngine"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_ENGINE_URL")
            ?? "http://sentinel-engine:5004";

        var gbccUrl = _config["GoLiveEndpoints:GBCC"]
            ?? _config["SystemEndpoints:GBCC"]
            ?? Environment.GetEnvironmentVariable("KORE_GBCC_URL")
            ?? Environment.GetEnvironmentVariable("GBCC_URL")
            ?? "http://gbcc:8080";

        var handoverId = $"HND-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var governanceRules = new List<string>();
        var riskMonitors = new List<string>();
        var complianceValidators = new List<string>();

        // 1. Activate corridor governance rules in Sentinel
        _logger.LogInformation("[SECTION 15] Activating corridor governance in Sentinel");
        try
        {
            var govTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var governancePayload = JsonSerializer.Serialize(new
            {
                handoverId,
                rules = new[]
                {
                    "CORRIDOR_EXECUTION_GATE",
                    "SETTLEMENT_FINALITY_ENFORCEMENT",
                    "POSTING_AUTHORIZATION_CHAIN",
                    "DRIFT_THRESHOLD_ENFORCEMENT",
                    "SUSPENSE_LIMIT_ENFORCEMENT",
                    "VAULT_MIRROR_CONSISTENCY"
                },
                lickSignature = _lickSigner.Sign($"GOVERNANCE_ACTIVATE:{handoverId}", govTs),
                lickTimestamp = govTs
            });

            var content = new StringContent(governancePayload, System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync(
                $"{sentinelUrl}/api/v1/governance/activate", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("[SECTION 15] Sentinel governance activation returned HTTP {StatusCode} — FAIL CLOSED", response.StatusCode);
                throw new InvalidOperationException($"Sentinel governance activation failed: HTTP {response.StatusCode}");
            }

            var responseContent = await response.Content.ReadAsStringAsync(ct);
            var activatedRules = JsonSerializer.Deserialize<List<string>>(responseContent,
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<string>();
            governanceRules.AddRange(activatedRules);
            _logger.LogInformation("[SECTION 15] Activated {Count} governance rules in Sentinel", governanceRules.Count);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel unreachable for governance activation — FAIL CLOSED");
            throw; // FAIL CLOSED — Sentinel is a critical safety subsystem
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel governance activation timed out — FAIL CLOSED");
            throw; // FAIL CLOSED — Sentinel is a critical safety subsystem
        }
        catch (InvalidOperationException)
        {
            throw; // Already logged above — FAIL CLOSED
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel governance activation failed");
            throw; // FAIL CLOSED
        }

        // 2. Activate risk monitoring in Sentinel
        _logger.LogInformation("[SECTION 15] Activating risk monitoring in Sentinel");
        try
        {
            var riskTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var riskPayload = JsonSerializer.Serialize(new
            {
                handoverId,
                monitors = new[]
                {
                    "COUNTERPARTY_RISK",
                    "LIQUIDITY_RISK",
                    "SETTLEMENT_RISK",
                    "OPERATIONAL_RISK",
                    "CONCENTRATION_RISK",
                    "FX_EXPOSURE_RISK"
                },
                lickSignature = _lickSigner.Sign($"RISK_ACTIVATE:{handoverId}", riskTs),
                lickTimestamp = riskTs
            });

            var content = new StringContent(riskPayload, System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync(
                $"{sentinelUrl}/api/v1/risk/activate", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("[SECTION 15] Sentinel risk monitoring returned HTTP {StatusCode} — FAIL CLOSED", response.StatusCode);
                throw new InvalidOperationException($"Sentinel risk monitoring activation failed: HTTP {response.StatusCode}");
            }

            var responseContent = await response.Content.ReadAsStringAsync(ct);
            var activatedMonitors = JsonSerializer.Deserialize<List<string>>(responseContent,
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<string>();
            riskMonitors.AddRange(activatedMonitors);
            _logger.LogInformation("[SECTION 15] Activated {Count} risk monitors in Sentinel", riskMonitors.Count);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel unreachable for risk monitoring activation — FAIL CLOSED");
            throw; // FAIL CLOSED — Sentinel is a critical safety subsystem
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel risk monitoring activation timed out — FAIL CLOSED");
            throw; // FAIL CLOSED — Sentinel is a critical safety subsystem
        }
        catch (InvalidOperationException)
        {
            throw; // Already logged above — FAIL CLOSED
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 15] Sentinel risk monitoring activation failed");
            throw; // FAIL CLOSED
        }

        // 3. Activate compliance validation in GBCC
        _logger.LogInformation("[SECTION 15] Activating compliance validation in GBCC");
        try
        {
            var compTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var compliancePayload = JsonSerializer.Serialize(new
            {
                handoverId,
                validators = new[]
                {
                    "AML_SCREENING",
                    "SANCTIONS_CHECK",
                    "KYC_VERIFICATION",
                    "REGULATORY_REPORTING",
                    "TRANSACTION_MONITORING",
                    "CROSS_BORDER_COMPLIANCE"
                },
                lickSignature = _lickSigner.Sign($"COMPLIANCE_ACTIVATE:{handoverId}", compTs),
                lickTimestamp = compTs
            });

            var content = new StringContent(compliancePayload, System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync(
                $"{gbccUrl}/api/v1/compliance/activate", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("[SECTION 15] GBCC compliance activation returned HTTP {StatusCode} — FAIL CLOSED", response.StatusCode);
                throw new InvalidOperationException($"GBCC compliance activation failed: HTTP {response.StatusCode}");
            }

            var responseContent = await response.Content.ReadAsStringAsync(ct);
            var activatedValidators = JsonSerializer.Deserialize<List<string>>(responseContent,
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<string>();
            complianceValidators.AddRange(activatedValidators);
            _logger.LogInformation("[SECTION 15] Activated {Count} compliance validators in GBCC", complianceValidators.Count);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "[SECTION 15] GBCC unreachable for compliance activation — FAIL CLOSED");
            throw; // FAIL CLOSED — GBCC is a critical safety subsystem
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "[SECTION 15] GBCC compliance activation timed out — FAIL CLOSED");
            throw; // FAIL CLOSED — GBCC is a critical safety subsystem
        }
        catch (InvalidOperationException)
        {
            throw; // Already logged above — FAIL CLOSED
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 15] GBCC compliance activation failed");
            throw; // FAIL CLOSED
        }

        var resultPayload = JsonSerializer.Serialize(new
        {
            handoverId,
            governanceRules = governanceRules.Count,
            riskMonitors = riskMonitors.Count,
            complianceValidators = complianceValidators.Count
        });
        var lickSignature = _lickSigner.Sign(resultPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        // Success only if ALL three safety subsystems activated (AND logic — banking FAIL CLOSED)
        var handoverSuccess = governanceRules.Count > 0 && riskMonitors.Count > 0 && complianceValidators.Count > 0;

        var result = new ControlHandoverResult(
            Success: handoverSuccess,
            HandoverId: handoverId,
            TransferredTo: "Sentinel+GBCC",
            GovernanceRulesActivated: governanceRules,
            RiskMonitorsActivated: riskMonitors,
            ComplianceValidatorsActivated: complianceValidators,
            HandoverAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        await _auditTrail.LogAsync("AutonomousControlHandover", new
        {
            result.HandoverId,
            result.TransferredTo,
            GovernanceRules = governanceRules.Count,
            RiskMonitors = riskMonitors.Count,
            ComplianceValidators = complianceValidators.Count
        });

        _logger.LogInformation("[SECTION 15] Autonomous control handover complete to {Target}", result.TransferredTo);
        return result;
    }
}
