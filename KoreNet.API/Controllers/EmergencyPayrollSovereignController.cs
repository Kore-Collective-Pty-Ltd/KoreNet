using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Controllers;

/// <summary>
/// Emergency payroll sovereign corridor: hub FNB pairing, bank channel ACK, provision status.
/// </summary>
[ApiController]
[Route("api/v1/sovereign/emergency-payroll")]
[AllowAnonymous]
public class EmergencyPayrollSovereignController : ControllerBase
{
    private const string DefaultPairingConfig = "config/vaults/emergency-payroll-sovereign-vault-pairing.yaml";
    private const string CorridorVaultId = "STANDBANK_ZAR_CORRIDOR";
    private const string AckEvidenceFile = "corridor-bank-channel-ack.json";

    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly IHostEnvironment _environment;
    private readonly ISovereignStackOverrideService _sovereignOverride;
    private readonly ISovereignSignoffOverrideService _signoffOverride;
    private readonly ILogger<EmergencyPayrollSovereignController> _logger;

    public EmergencyPayrollSovereignController(
        IAuditTrail auditTrail,
        IConfiguration configuration,
        IHostEnvironment environment,
        ISovereignStackOverrideService sovereignOverride,
        ISovereignSignoffOverrideService signoffOverride,
        ILogger<EmergencyPayrollSovereignController> logger)
    {
        _auditTrail = auditTrail;
        _configuration = configuration;
        _environment = environment;
        _sovereignOverride = sovereignOverride;
        _signoffOverride = signoffOverride;
        _logger = logger;
    }
    [HttpGet("corridor/status")]
    public IActionResult CorridorStatus()
    {
        var pairing = LoadPairingConfig();
        if (pairing is null)
            return SovereignFailGate.ServiceUnavailable("PAIRING_CONFIG_UNAVAILABLE", "Emergency payroll pairing config not found");

        var hub = FindVault(pairing, "payroll_origin");
        var corridor = FindVault(pairing, "payroll_execution_corridor");
        var hubToCorridor = pairing.GetValueOrDefault("hubToCorridor") as Dictionary<string, object>;

        return Ok(new
        {
            success = true,
            pairingId = pairing.GetValueOrDefault("pairingId"),
            hub = hub,
            corridor = corridor,
            hubToCorridorDefined = hubToCorridor is not null,
            bankChannelAckRequired = ReadBankChannelAckRequired(corridor),
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }
    [HttpGet("{runbookId}/bank-channel-ack")]
    public IActionResult GetBankChannelAck(string runbookId)
    {
        var path = ResolveAckEvidencePath(runbookId);
        if (path is null || !System.IO.File.Exists(path))
            return NotFound(new { success = false, runbookId, error = "missing_bank_ack", detail = "No corridor bank channel ACK recorded" });

        var json = JsonSerializer.Deserialize<Dictionary<string, object>>(System.IO.File.ReadAllText(path));
        return Ok(new { success = true, runbookId, ack = json });
    }
    /// <summary>Record CEO+CFO quorum override attestation for emergency payroll runbook (override must be armed).</summary>
    [HttpPost("{runbookId}/signoff/ceo-cfo-quorum")]
    public async Task<IActionResult> RecordCeoCfoQuorumSignoff(
        string runbookId,
        [FromBody] EmergencyPayrollSignoffRequest? request,
        CancellationToken ct)
    {
        var correlationId = ResolveCorrelationId(request?.CorrelationId);
        var result = await _signoffOverride.RecordSignoffAsync(
            new SovereignSignoffRecordRequest
            {
                GateType = SovereignSignatureGateTypes.CeoCfoQuorum,
                SubjectId = runbookId,
                CorrelationId = correlationId,
                AttestedBy = request?.AttestedBy ?? "sovereign-override",
                Notes = request?.Notes ?? "Emergency payroll CEO+CFO quorum override attestation",
                Workstream = "emergency_payroll",
                Signatories = request?.Signatories
                    ?? new[] { "Bryan Maiden CEO", "Zaheer Sheikh CFO" },
            },
            HttpContext,
            ct);

        if (!result.Success)
        {
            return MapSignoffFail(result);
        }

        return Ok(new { success = true, failGated = true, runbookId, signoff = result.Record });
    }

    /// <summary>Record Guy Vandal Ops process_ack override attestation (override must be armed).</summary>
    [HttpPost("{runbookId}/signoff/process-ack")]
    public async Task<IActionResult> RecordProcessAckSignoff(
        string runbookId,
        [FromBody] EmergencyPayrollSignoffRequest? request,
        CancellationToken ct)
    {
        var correlationId = ResolveCorrelationId(request?.CorrelationId);
        var result = await _signoffOverride.RecordSignoffAsync(
            new SovereignSignoffRecordRequest
            {
                GateType = SovereignSignatureGateTypes.KorenetTreasuryProcessAck,
                SubjectId = runbookId,
                CorrelationId = correlationId,
                AttestedBy = request?.AttestedBy ?? "Guy Vandal Ops",
                Notes = request?.Notes ?? "PROCESS_ACK sovereign override attestation",
                Workstream = "emergency_payroll",
            },
            HttpContext,
            ct);

        if (!result.Success)
        {
            return MapSignoffFail(result);
        }

        return Ok(new { success = true, failGated = true, runbookId, signoff = result.Record });
    }

    /// <summary>Record all integration human gates for a BIC/subject in one call when override is armed.</summary>
    [HttpPost("integration/{subjectId}/signoff-batch")]
    public async Task<IActionResult> RecordIntegrationSignoffBatch(
        string subjectId,
        [FromBody] EmergencyPayrollSignoffRequest? request,
        CancellationToken ct)
    {
        try
        {
            var correlationId = ResolveCorrelationId(request?.CorrelationId);
            var gates = new[]
            {
                SovereignSignatureGateTypes.BankOperations,
                SovereignSignatureGateTypes.BankSignatories,
                SovereignSignatureGateTypes.RegulatorySarb,
                SovereignSignatureGateTypes.BankOfficers2OfN,
            };

            var results = new List<object>();
            var failures = 0;
            foreach (var gate in gates)
            {
                var single = await _signoffOverride.RecordSignoffAsync(
                    new SovereignSignoffRecordRequest
                    {
                        GateType = gate,
                        SubjectId = subjectId,
                        CorrelationId = correlationId,
                        AttestedBy = request?.AttestedBy ?? "sovereign-override",
                        Notes = request?.Notes,
                        Workstream = request?.Workstream ?? "integration_signoff",
                        Signatories = gate == SovereignSignatureGateTypes.BankOfficers2OfN
                            ? request?.Signatories
                                ?? new[] { "Bank Officer 1", "Bank Officer 2" }
                            : request?.Signatories,
                    },
                    HttpContext,
                    ct);

                if (!single.Success)
                {
                    failures++;
                    results.Add(new { gateType = gate, success = false, failGate = single.FailGate, error = single.Error });
                }
                else
                {
                    results.Add(new
                    {
                        gateType = gate,
                        success = true,
                        signatureRef = single.Record!.SignatureRef,
                        evidencePath = single.Record.EvidencePath,
                    });
                }
            }

            return Ok(new
            {
                success = failures == 0,
                failGated = true,
                subjectId,
                correlationId,
                sovereignOverride = _sovereignOverride.Evaluate(HttpContext).Active,
                recorded = gates.Length - failures,
                failed = failures,
                results,
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[EmergencyPayroll] signoff-batch failed subject={SubjectId}", subjectId);
            return SovereignFailGate.Gateway(
                "SIGNOFF_BATCH_EXCEPTION",
                ex.Message,
                new { subjectId, path = Request.Path.Value });
        }
    }

    [HttpPost("{runbookId}/bank-channel-ack")]
    public async Task<IActionResult> RecordBankChannelAck(
        string runbookId,
        [FromBody] EmergencyPayrollBankChannelAckRequest request,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.AckReference))
            return SovereignFailGate.BadRequest("MISSING_ACK_REFERENCE", "AckReference is required (e.g. MT199-ACK-..., ACK-...)");

        if (!IsValidCorridorAckReference(request.AckReference))
            return SovereignFailGate.BadRequest(
                "INVALID_ACK_REFERENCE",
                "AckReference must start with ACK-, ACCP, ACSC, ACSP, MT199-ACK, or BANK-CHANNEL-ACK");

        if (string.IsNullOrWhiteSpace(request.AcknowledgedBy))
            return SovereignFailGate.BadRequest("MISSING_ACKNOWLEDGED_BY", "AcknowledgedBy is required (bank officer or Guy Vandal Ops)");

        var evidenceRoot = _configuration["KoreNet:SovereignEvidenceDir"]
            ?? Path.Combine(_environment.ContentRootPath, "deployments", "sovereign_evidence");
        var packDir = Path.Combine(evidenceRoot, "emergency_payroll", runbookId);
        if (!Directory.Exists(packDir))
            return SovereignFailGate.BadRequest("RUNBOOK_NOT_FOUND", $"Evidence pack not found for runbook {runbookId}");

        var payload = new Dictionary<string, object>
        {
            ["runbook_id"] = runbookId,
            ["corridor_vault_id"] = request.CorridorVaultId ?? CorridorVaultId,
            ["ack_reference"] = request.AckReference.Trim(),
            ["acknowledged_by"] = request.AcknowledgedBy.Trim(),
            ["channel"] = request.Channel ?? "standard-bank-zar",
            ["recorded_at_utc"] = DateTime.UtcNow.ToString("O"),
            ["mt199_reference"] = request.Mt199Reference ?? "",
            ["hub_to_corridor_settlement_id"] = request.HubToCorridorSettlementId ?? "",
            ["valid"] = true,
            ["source"] = request.Source ?? "API"
        };

        var ackPath = Path.Combine(packDir, AckEvidenceFile);
        await System.IO.File.WriteAllTextAsync(ackPath, JsonSerializer.Serialize(payload, new JsonSerializerOptions { WriteIndented = true }), ct);

        await _auditTrail.LogAsync("EmergencyPayroll.BankChannelAck", new
        {
            runbookId,
            request.AckReference,
            request.AcknowledgedBy,
            request.Channel
        });

        _logger.LogInformation(
            "[EmergencyPayroll] Corridor bank channel ACK recorded runbook={RunbookId} ack={AckReference}",
            runbookId,
            request.AckReference);

        return Ok(new
        {
            success = true,
            failGated = true,
            runbookId,
            corridorVaultId = request.CorridorVaultId ?? CorridorVaultId,
            ackReference = request.AckReference,
            evidencePath = ackPath,
            status = "BANK_CHANNEL_ACK_RECORDED",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    private string? ResolveAckEvidencePath(string runbookId)
    {
        var evidenceRoot = _configuration["KoreNet:SovereignEvidenceDir"]
            ?? Path.Combine(_environment.ContentRootPath, "deployments", "sovereign_evidence");
        var path = Path.Combine(evidenceRoot, "emergency_payroll", runbookId, AckEvidenceFile);
        return path;
    }

    private Dictionary<string, object>? LoadPairingConfig()
    {
        var rel = _configuration["EmergencyPayroll:PairingConfigPath"] ?? DefaultPairingConfig;
        var path = Path.IsPathRooted(rel) ? rel : Path.Combine(_environment.ContentRootPath, rel);
        if (!System.IO.File.Exists(path))
            path = Path.Combine(Directory.GetCurrentDirectory(), rel);
        if (!System.IO.File.Exists(path))
            return null;

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();
        using var reader = System.IO.File.OpenText(path);
        var data = deserializer.Deserialize<Dictionary<string, object>>(reader);
        return data;
    }

    private static Dictionary<string, object>? FindVault(Dictionary<string, object> pairing, string role)
    {
        if (!pairing.TryGetValue("vaults", out var vaultsObj) || vaultsObj is not List<object> vaults)
            return null;
        foreach (var item in vaults)
        {
            if (item is not Dictionary<string, object> v)
                continue;
            if (string.Equals(v.GetValueOrDefault("role")?.ToString(), role, StringComparison.OrdinalIgnoreCase))
            {
                var bp = v.GetValueOrDefault("bankProvision") as Dictionary<string, object>;
                return new Dictionary<string, object>
                {
                    ["vault_id"] = v.GetValueOrDefault("vault_id") ?? "",
                    ["state"] = v.GetValueOrDefault("state") ?? "",
                    ["bic"] = v.GetValueOrDefault("bic") ?? v.GetValueOrDefault("swift_bic") ?? "",
                    ["ssi_ref"] = v.GetValueOrDefault("ssi_ref") ?? "",
                    ["bank_channel_ack_required"] = ReadBankChannelAckRequired(v)
                };
            }
        }
        return null;
    }

    private static bool ReadBankChannelAckRequired(Dictionary<string, object>? vault)
    {
        if (vault is null)
            return true;
        if (vault.TryGetValue("bankProvision", out var bpObj) && bpObj is Dictionary<string, object> bp)
            return bp.TryGetValue("bank_channel_ack_required", out var flag) && flag is bool b ? b : true;
        if (vault.TryGetValue("bank_provision", out var bpSnake) && bpSnake is Dictionary<string, object> bp2)
            return bp2.TryGetValue("bank_channel_ack_required", out var flag2) && flag2 is bool b2 ? b2 : true;
        return true;
    }

    private string ResolveCorrelationId(string? fromBody)
    {
        if (!string.IsNullOrWhiteSpace(fromBody))
        {
            return fromBody.Trim();
        }

        if (Request.Headers.TryGetValue("X-Correlation-Id", out var header)
            && !string.IsNullOrWhiteSpace(header.FirstOrDefault()))
        {
            return header.First()!.Trim();
        }

        return $"EPR-SIGNOFF-{Guid.NewGuid().ToString("N")[..16].ToUpperInvariant()}";
    }

    private static IActionResult MapSignoffFail(SovereignSignoffOverrideResult result)
    {
        var gate = result.FailGate ?? "SIGNOFF_OVERRIDE_FAILED";
        return gate == "SOVEREIGN_OVERRIDE_NOT_ARMED"
            ? SovereignFailGate.ServiceUnavailable(gate, result.Error ?? "")
            : SovereignFailGate.BadRequest(gate, result.Error ?? "");
    }

    private static bool IsValidCorridorAckReference(string ackReference)
    {
        var refUpper = (ackReference ?? "").Trim().ToUpperInvariant();
        if (refUpper.Length < 6 || refUpper.StartsWith("ACK-SOVEREIGN-OVERRIDE", StringComparison.Ordinal))
            return false;
        string[] prefixes = { "ACK-", "ACCP", "ACSC", "ACSP", "MT199-ACK", "BANK-CHANNEL-ACK" };
        return prefixes.Any(p => refUpper.StartsWith(p, StringComparison.Ordinal)) || refUpper.StartsWith("ACK", StringComparison.Ordinal);
    }
}

public sealed class EmergencyPayrollSignoffRequest
{
    public string? CorrelationId { get; init; }
    public string? AttestedBy { get; init; }
    public string? Notes { get; init; }
    public string? Workstream { get; init; }
    public IReadOnlyList<string>? Signatories { get; init; }
}

public sealed class EmergencyPayrollBankChannelAckRequest
{
    public string? CorridorVaultId { get; init; }
    public required string AckReference { get; init; }
    public required string AcknowledgedBy { get; init; }
    public string? Channel { get; init; }
    public string? Mt199Reference { get; init; }
    public string? HubToCorridorSettlementId { get; init; }
    public string? Source { get; init; }
}
