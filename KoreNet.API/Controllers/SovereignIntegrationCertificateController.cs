using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// Sovereign bank integration certificates - consolidates 8/8 signoff evidence into an attestable artifact.
/// Operational only; does not execute payments.
/// </summary>
[ApiController]
[Route("api/v1/sovereign/integration")]
[AllowAnonymous]
public class SovereignIntegrationCertificateController : ControllerBase
{
    private readonly ISovereignSignoffOverrideService _signoffOverride;
    private readonly ISovereignStackOverrideService _sovereignOverride;
    private readonly IConfiguration _configuration;
    private readonly IHostEnvironment _environment;
    private readonly ILogger<SovereignIntegrationCertificateController> _logger;

    public SovereignIntegrationCertificateController(
        ISovereignSignoffOverrideService signoffOverride,
        ISovereignStackOverrideService sovereignOverride,
        IConfiguration configuration,
        IHostEnvironment environment,
        ILogger<SovereignIntegrationCertificateController> logger)
    {
        _signoffOverride = signoffOverride;
        _configuration = configuration;
        _environment = environment;
        _sovereignOverride = sovereignOverride;
        _logger = logger;
    }

    [HttpGet("{swift}/certificate")]
    public async Task<IActionResult> GetCertificate(string swift, CancellationToken ct)
    {
        var bic = NormalizeSwift(swift);
        var path = ResolveCertificatePath(bic);
        if (path is null || !System.IO.File.Exists(path))
        {
            var gap = await _signoffOverride.BuildGapDetailsAsync(bic, ct);
            return NotFound(new
            {
                success = false,
                swift = bic,
                error = "INTEGRATION_CERTIFICATE_NOT_FOUND",
                detail = "Run certificate/issue or Scripts/generate_integration_certificates.py",
                signoffGapDetails = gap,
            });
        }

        var json = await System.IO.File.ReadAllTextAsync(path, ct);
        var doc = JsonSerializer.Deserialize<Dictionary<string, object>>(json);
        return Ok(new { success = true, failGated = true, swift = bic, certificate = doc, path });
    }

    [HttpPost("{swift}/certificate/issue")]
    public async Task<IActionResult> IssueCertificate(
        string swift,
        [FromBody] IntegrationCertificateIssueRequest? request,
        CancellationToken ct)
    {
        var bic = NormalizeSwift(swift);
        var correlationId = ResolveCorrelationId(request?.CorrelationId);
        var gap = await _signoffOverride.BuildGapDetailsAsync(bic, ct);
        var overrideActive = _sovereignOverride.Evaluate(HttpContext).Active;

        if (gap.SatisfiedGates < 8 && !overrideActive && request?.AllowPartial != true)
        {
            return SovereignFailGate.BadRequest(
                "SIGNOFF_INCOMPLETE",
                $"Integration certificate requires 8/8 gates; satisfied={gap.SatisfiedGates}",
                new { swift = bic, signoffGapDetails = gap });
        }

        var issuedAt = DateTime.UtcNow;
        var certId = $"INTCERT-{bic}-{issuedAt:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
        var gateRefs = new List<object>();
        foreach (var g in gap.Gates)
        {
            gateRefs.Add(new
            {
                g.GateType,
                g.Description,
                g.Category,
                g.SignatureRef,
                evidencePath = NormalizeEvidencePath(g.EvidencePath, bic),
                g.AttestedAtUtc,
            });
        }

        var digest = JsonSerializer.Serialize(new { bic, correlationId, gateRefs });
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(digest))).ToLowerInvariant();

        var cert = new Dictionary<string, object>
        {
            ["certificateType"] = "SOVEREIGN_INTEGRATION_CERTIFICATE",
            ["certificateId"] = certId,
            ["recordType"] = "INTEGRATION_CERTIFICATE",
            ["swift"] = bic,
            ["corridor"] = request?.Corridor ?? $"{bic}_CORRIDOR",
            ["bankName"] = request?.BankName ?? bic,
            ["issuedAtUtc"] = issuedAt.ToString("O"),
            ["expiresAtUtc"] = issuedAt.AddYears(1).ToString("O"),
            ["correlationId"] = correlationId,
            ["certificateHash"] = $"sha256:{hash}",
            ["sovereignOverride"] = overrideActive,
            ["signoffStatus"] = new
            {
                gap.TotalGates,
                gap.SatisfiedGates,
                gap.PendingGates,
                gap.AllHumanSigned,
                gap.AllIntegrationGatesSigned,
                ok8of8 = gap.SatisfiedGates >= 8,
                gates = gateRefs,
            },
            ["auditPassportRef"] = request?.AuditPassportRef,
            ["apiRoutes"] = new
            {
                issue = $"/api/v1/sovereign/integration/{bic}/certificate/issue",
                get = $"/api/v1/sovereign/integration/{bic}/certificate",
                signoffGates = $"/api/v1/sovereign/signoff/{bic}",
                orchestrateAll = "/api/v1/sovereign/stack/orchestrate-all",
                auditPassport = "/api/v1/sovereign/stack/audit-passport/issue",
            },
            ["authorityChain"] = new[] { "KORENET", "SOVEREIGN", "INTEGRATION_SIGNOFF", "AUDIT_PASSPORT" },
        };

        var outDir = Path.Combine(ResolveEvidenceRoot(), "integration_certificates", bic);
        Directory.CreateDirectory(outDir);
        var outPath = Path.Combine(outDir, "integration_certificate.json");
        await System.IO.File.WriteAllTextAsync(
            outPath,
            JsonSerializer.Serialize(cert, new JsonSerializerOptions { WriteIndented = true }),
            ct);

        _logger.LogInformation(
            "[IntegrationCertificate] Issued {CertId} for {Swift} gates={Satisfied}/{Total}",
            certId,
            bic,
            gap.SatisfiedGates,
            gap.TotalGates);

        return Ok(new
        {
            success = true,
            failGated = true,
            swift = bic,
            certificateId = certId,
            path = outPath,
            certificate = cert,
            signoffGapDetails = gap,
        });
    }

    private string ResolveEvidenceRoot() =>
        _configuration["KoreNet:SovereignEvidenceDir"]
        ?? Path.Combine(_environment.ContentRootPath, "deployments", "sovereign_evidence");

    private string? ResolveCertificatePath(string swift)
    {
        var path = Path.Combine(ResolveEvidenceRoot(), "integration_certificates", swift, "integration_certificate.json");
        return path;
    }

    private static string NormalizeSwift(string swift) =>
        (swift ?? string.Empty).Trim().ToUpperInvariant();

    private static string? NormalizeEvidencePath(string? raw, string swift)
    {
        if (string.IsNullOrWhiteSpace(raw))
        {
            return null;
        }

        return raw.Replace("/tmp/korenet/sovereign_evidence/", "deployments/sovereign_evidence/", StringComparison.OrdinalIgnoreCase)
            .Replace($"signoff_overrides/{swift}/", $"deployments/sovereign_evidence/signoff_overrides/{swift}/", StringComparison.OrdinalIgnoreCase);
    }

    private string ResolveCorrelationId(string? fromBody)
    {
        if (!string.IsNullOrWhiteSpace(fromBody))
        {
            return fromBody.Trim();
        }

        if (Request.Headers.TryGetValue("X-Correlation-Id", out var header)
            && !string.IsNullOrWhiteSpace(header))
        {
            return header.ToString().Trim();
        }

        return $"SOV-INTCERT-{Guid.NewGuid().ToString("N")[..16].ToUpperInvariant()}";
    }
}

public sealed class IntegrationCertificateIssueRequest
{
    public string? CorrelationId { get; init; }
    public string? Corridor { get; init; }
    public string? BankName { get; init; }
    public string? AuditPassportRef { get; init; }
    public bool AllowPartial { get; init; }
}
