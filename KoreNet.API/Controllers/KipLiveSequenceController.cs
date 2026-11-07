using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// KIP live integration sequence for bank corridors (Standard Bank SBZAZAJJ first).
/// Ordered phases: HANDSHAKE ? CAPABILITY_PROBE ? STATE_SNAPSHOT ? DIFF_CALCULATION ? PROOF_OF_TRUTH.
/// </summary>
[ApiController]
[Route("api/v1/kip")]
[Authorize]
public class KipLiveSequenceController : ControllerBase
{
    public const string StandardBankBic = "SBZAZAJJ";
    public const string StandardBankVaultId = "STANDBANK_ZAR_CORRIDOR";
    public const string StandardBankSsiRef = "KORE-STD-SETTLEMENT-ZAR-001";

    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KipLiveSequenceController> _logger;
    private readonly IKipPairingVerifier _pairingVerifier;
    private readonly IConfiguration _configuration;

    public KipLiveSequenceController(
        IAuditTrail auditTrail,
        ILogger<KipLiveSequenceController> logger,
        IKipPairingVerifier pairingVerifier,
        IConfiguration configuration)
    {
        _auditTrail = auditTrail;
        _logger = logger;
        _pairingVerifier = pairingVerifier;
        _configuration = configuration;
    }

    [HttpPost("handshake")]
    public Task<IActionResult> Handshake([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
        => RunPhase("HANDSHAKE", request, ct);

    [HttpPost("capability-probe")]
    public Task<IActionResult> CapabilityProbe([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
        => RunPhase("CAPABILITY_PROBE", request, ct);

    [HttpPost("state-snapshot")]
    public Task<IActionResult> StateSnapshot([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
        => RunPhase("STATE_SNAPSHOT", request, ct);

    [HttpPost("diff-calculation")]
    public Task<IActionResult> DiffCalculation([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
        => RunPhase("DIFF_CALCULATION", request, ct);

    [HttpPost("proof-of-truth")]
    public Task<IActionResult> ProofOfTruth([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
        => RunPhase("PROOF_OF_TRUTH", request, ct);

    [HttpPost("live-sequence")]
    public async Task<IActionResult> LiveSequence([FromBody] KipLivePhaseRequest? request, CancellationToken ct)
    {
        request = NormalizeRequest(request);
        var missing = ValidateRequired(request);
        if (missing is not null) return BadRequest(missing);
        var sequence = await KipLiveSequenceRunner.RunAsync(
            _auditTrail, _logger, request, IsOverrideActive(),
            _pairingVerifier, AllowSkipEnv(), ct);
        return Ok(new
        {
            success = sequence.Success,
            failGated = request.FailGate ?? false,
            sequence.KipSessionId,
            sequence.CorrelationId,
            swiftCode = sequence.SwiftCode,
            vaultId = sequence.VaultId,
            phaseOrder = sequence.PhaseOrder,
            phases = sequence.Phases,
            haltedAt = sequence.HaltedAt,
            overrideSoftPass = sequence.OverrideSoftPass,
            status = sequence.Status,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    private async Task<IActionResult> RunPhase(string phase, KipLivePhaseRequest? request, CancellationToken ct)
    {
        request = NormalizeRequest(request);
        var missing = ValidateRequired(request);
        if (missing is not null) return BadRequest(missing);
        var (result, _) = await KipLiveSequenceRunner.RunPhaseAsync(
            phase, request, IsOverrideActive(), _auditTrail, _logger,
            _pairingVerifier, AllowSkipEnv(), ct);
        return result;
    }

    /// <summary>
    /// A live-sequence run must name its corridor explicitly. The endpoint
    /// previously defaulted every missing field to Standard Bank values, which
    /// let an unqualified request mint a "successful" Standard Bank sequence.
    /// </summary>
    private static object? ValidateRequired(KipLivePhaseRequest request)
    {
        var missing = new List<string>();
        if (string.IsNullOrWhiteSpace(request.Bic) && string.IsNullOrWhiteSpace(request.SwiftCode))
            missing.Add("bic/swiftCode");
        if (string.IsNullOrWhiteSpace(request.VaultId))
            missing.Add("vaultId");
        return missing.Count == 0
            ? null
            : new { error = "required fields missing", missing };
    }

    private bool AllowSkipEnv() =>
        string.Equals(_configuration["KipLive:AllowSkipHandshakeEnv"], "true", StringComparison.OrdinalIgnoreCase);

    private KipLivePhaseRequest NormalizeRequest(KipLivePhaseRequest? request)
    {
        request ??= new KipLivePhaseRequest();
        var overrideActive = IsOverrideActive();

        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()?.Trim()
            ?? $"KIP-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        request.CorrelationId = correlationId;

        var swift = (request.Bic ?? request.SwiftCode
            ?? Request.Headers["X-Swift-Code"].FirstOrDefault())?.Trim().ToUpperInvariant();
        if (!string.IsNullOrWhiteSpace(swift))
        {
            request.Bic ??= swift;
            request.SwiftCode ??= swift;
        }

        request.VaultId ??= Request.Headers["X-Entity-Id"].FirstOrDefault()?.Trim();

        request.KoreId ??= request.VaultId;
        if (!string.IsNullOrWhiteSpace(swift))
        {
            request.Uetr ??= $"UNITY-{correlationId}-{swift}";
            var cidSuffix = correlationId.Length >= 8 ? correlationId[^8..] : correlationId;
            request.KipSessionId ??= $"KIP-{swift}-{cidSuffix}";
            request.SsiRef ??= swift == StandardBankBic ? StandardBankSsiRef : $"KORE-{swift}-SSI";
        }
        else
        {
            request.Uetr ??= $"UNITY-{correlationId}";
            var cidSuffix = correlationId.Length >= 8 ? correlationId[^8..] : correlationId;
            request.KipSessionId ??= $"KIP-{cidSuffix}";
        }

        if (!request.LedgerBalanceZar.HasValue)
        {
            var raw = Environment.GetEnvironmentVariable("STD_BANK_LEDGER_BALANCE_ZAR");
            if (decimal.TryParse(raw, out var bal))
                request.LedgerBalanceZar = bal;
        }

        if (overrideActive && !request.LedgerBalanceZar.HasValue)
            request.LedgerBalanceZar = 0m;

        // Fail-closed: a phase failure must gate the sequence unless the caller
        // explicitly opts out AND a sovereign override is active.
        request.FailGate ??= true;
        return request;
    }

    private bool IsOverrideActive() =>
        global::Common.Fabric.Security.SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
        || global::Common.Fabric.Security.SovereignStackOverridePolicy.HasOverrideEnvironment();
}

public class KipLivePhaseRequest
{
    public string? KipSessionId { get; set; }
    public string? CorrelationId { get; set; }
    public string? KoreId { get; set; }
    public string? VaultId { get; set; }
    public string? Uetr { get; set; }
    public string? SwiftCode { get; set; }
    public string? Bic { get; set; }
    public string? SsiRef { get; set; }
    public decimal? LedgerBalanceZar { get; set; }
    public decimal? KoreledgerBalanceZar { get; set; }
    public decimal? DriftToleranceZar { get; set; }
    public bool? FailGate { get; set; }
}
