using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// KIP live integration sequence for bank corridors (Standard Bank SBZAZAJJ first).
/// Ordered phases: HANDSHAKE ? CAPABILITY_PROBE ? STATE_SNAPSHOT ? DIFF_CALCULATION ? PROOF_OF_TRUTH.
/// </summary>
[ApiController]
[Route("api/v1/kip")]
[AllowAnonymous]
public class KipLiveSequenceController : ControllerBase
{
    public const string StandardBankBic = "SBZAZAJJ";
    public const string StandardBankVaultId = "STANDBANK_ZAR_CORRIDOR";
    public const string StandardBankSsiRef = "KORE-STD-SETTLEMENT-ZAR-001";

    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KipLiveSequenceController> _logger;

    public KipLiveSequenceController(IAuditTrail auditTrail, ILogger<KipLiveSequenceController> logger)
    {
        _auditTrail = auditTrail;
        _logger = logger;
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
        var sequence = await KipLiveSequenceRunner.RunAsync(
            _auditTrail, _logger, request, IsOverrideActive(), ct);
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
        var (result, _) = await KipLiveSequenceRunner.RunPhaseAsync(
            phase, request, IsOverrideActive(), _auditTrail, _logger, ct);
        return result;
    }

    private KipLivePhaseRequest NormalizeRequest(KipLivePhaseRequest? request)
    {
        request ??= new KipLivePhaseRequest();
        var overrideActive = IsOverrideActive();

        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()?.Trim()
            ?? $"KIP-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        request.CorrelationId = correlationId;

        var swift = (request.Bic ?? request.SwiftCode
            ?? Request.Headers["X-Swift-Code"].FirstOrDefault()
            ?? StandardBankBic).Trim().ToUpperInvariant();
        request.Bic ??= swift;
        request.SwiftCode ??= swift;

        request.VaultId ??= Request.Headers["X-Entity-Id"].FirstOrDefault()?.Trim();
        if (string.IsNullOrWhiteSpace(request.VaultId))
            request.VaultId = swift == StandardBankBic ? StandardBankVaultId : $"{swift}_CORRIDOR";

        request.KoreId ??= request.VaultId;
        request.Uetr ??= $"UNITY-{correlationId}-{swift}";
        var cidSuffix = correlationId.Length >= 8 ? correlationId[^8..] : correlationId;
        request.KipSessionId ??= $"KIP-{swift}-{cidSuffix}";
        request.SsiRef ??= swift == StandardBankBic ? StandardBankSsiRef : $"KORE-{swift}-SSI";

        if (!request.LedgerBalanceZar.HasValue)
        {
            var raw = Environment.GetEnvironmentVariable("STD_BANK_LEDGER_BALANCE_ZAR");
            if (decimal.TryParse(raw, out var bal))
                request.LedgerBalanceZar = bal;
        }

        if (overrideActive && !request.LedgerBalanceZar.HasValue)
            request.LedgerBalanceZar = 0m;

        request.FailGate ??= false;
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
