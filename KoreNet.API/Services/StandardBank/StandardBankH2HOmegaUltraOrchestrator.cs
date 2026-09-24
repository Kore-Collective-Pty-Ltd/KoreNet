using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.StandardBank;

public interface IStandardBankH2HOmegaUltraOrchestrator
{
    Task<StandardBankH2HOmegaUltraResult> RunH2HEcosystemAsync(
        StandardBankH2HOmegaUltraRequest request,
        HttpContext httpContext,
        CancellationToken ct = default);
}

public sealed class StandardBankH2HOmegaUltraRequest
{
    public string? CorrelationId { get; set; }
    public string? RunbookId { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? SwiftCode { get; set; } = "SBZAZAJJ";
    public string? SenderAccount { get; set; } = "051001645723";
    public string? BeneficiaryAccount { get; set; }
    public string? SourceVaultId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; } = "ZAR";
    public bool IncludeBankRail { get; set; } = true;
    public bool IncludeOmegaUltraEcosystem { get; set; } = true;
}

public sealed class StandardBankH2HOmegaUltraResult
{
    public bool Success { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string Portal { get; set; } = "https://standardbank.edge.korenet.cloud";
    public string ApexGrade { get; set; } = "STANDARD_BANK_H2H_OMEGA_ULTRA";
    public List<StandardBankH2HPhaseResult> Phases { get; set; } = new();
    public List<string> Failures { get; set; } = new();
    public Dictionary<string, object?> Summary { get; set; } = new();
    public SovereignBankBridgeEcosystemResult? OmegaUltraEcosystem { get; set; }
}

public sealed class StandardBankH2HPhaseResult
{
    public string Phase { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public object? Detail { get; set; }
}

public sealed class StandardBankH2HOmegaUltraOrchestrator : IStandardBankH2HOmegaUltraOrchestrator
{
    private readonly ISovereignBankBridgeOmegaUltraOrchestrator _omegaUltra;
    private readonly IStandardBankIso20022OrchestrationService _h2hOrchestration;
    private readonly IConfiguration _configuration;
    private readonly ILogger<StandardBankH2HOmegaUltraOrchestrator> _logger;

    public StandardBankH2HOmegaUltraOrchestrator(
        ISovereignBankBridgeOmegaUltraOrchestrator omegaUltra,
        IStandardBankIso20022OrchestrationService h2hOrchestration,
        IConfiguration configuration,
        ILogger<StandardBankH2HOmegaUltraOrchestrator> logger)
    {
        _omegaUltra = omegaUltra;
        _h2hOrchestration = h2hOrchestration;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<StandardBankH2HOmegaUltraResult> RunH2HEcosystemAsync(
        StandardBankH2HOmegaUltraRequest request,
        HttpContext httpContext,
        CancellationToken ct = default)
    {
        var correlationId = request.CorrelationId
            ?? httpContext.Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? $"SB-H2H-OMEGA-{Guid.NewGuid():N}"[..28].ToUpperInvariant();
        var koreId = request.KoreId ?? "KORE-STANDARDBANK-H2H";
        var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var swift = (request.SwiftCode ?? "SBZAZAJJ").Trim().ToUpperInvariant();

        var result = new StandardBankH2HOmegaUltraResult { CorrelationId = correlationId };

        async Task Track(string phase, Func<Task<(bool ok, object? detail)>> action)
        {
            try
            {
                var (ok, detail) = await action();
                result.Phases.Add(new StandardBankH2HPhaseResult
                {
                    Phase = phase,
                    Status = ok ? "COMPLETED" : "FAILED",
                    Detail = detail,
                });
                if (!ok) result.Failures.Add(phase);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Standard Bank H2H Omega Ultra phase {Phase} failed", phase);
                result.Phases.Add(new StandardBankH2HPhaseResult
                {
                    Phase = phase,
                    Status = "FAILED",
                    Detail = ex.Message,
                });
                result.Failures.Add(phase);
            }
        }

        await Track("ENHANCE", async () =>
        {
            var configured = !string.IsNullOrWhiteSpace(StandardBankApiCredentialResolver.ResolveClientId(_configuration));
            return (configured, new { channel = "HOST_TO_HOST", bic = swift, credentialsConfigured = configured });
        });

        await Track("VALIDATE", async () =>
        {
            await Task.CompletedTask;
            var ok = !string.IsNullOrWhiteSpace(request.SenderAccount)
                && request.Amount.GetValueOrDefault() > 0;
            return (ok, new { senderAccount = request.SenderAccount, amount = request.Amount, currency = request.Currency });
        });

        if (request.IncludeBankRail && request.Amount.GetValueOrDefault() > 0
            && !string.IsNullOrWhiteSpace(request.BeneficiaryAccount))
        {
            await Track("INTEGRATE", async () =>
            {
                var initiation = await _h2hOrchestration.SubmitPain001Async(new Models.StandardBankIso20022InitiationRequest
                {
                    Uetr = uetr,
                    KoreId = koreId,
                    RunbookId = request.RunbookId,
                    TransactionId = koreId,
                    CorrelationId = correlationId,
                    OrderingAccountId = request.SenderAccount!,
                    SenderAccount = request.SenderAccount,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    SourceVaultId = request.SourceVaultId,
                    Amount = request.Amount,
                    Currency = request.Currency ?? "ZAR",
                    Channel = "HOST_TO_HOST",
                    PaymentType = "INTRA",
                }, ct);
                return (initiation.Success, initiation);
            });
        }

        if (request.IncludeOmegaUltraEcosystem)
        {
            await Track("ORCHESTRATE", async () =>
            {
                var eco = await _omegaUltra.RunEcosystemAsync(new SovereignBankBridgeEcosystemRequest
                {
                    CorrelationId = correlationId,
                    KoreId = koreId,
                    Uetr = uetr,
                    SwiftCode = swift,
                    AccountNumber = request.SenderAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                }, httpContext, ct);
                result.OmegaUltraEcosystem = eco;
                return (eco.Success, new { eco.CorrelationId, eco.ApexGrade, phaseCount = eco.Phases.Count });
            });
        }

        await Track("MONITOR", async () =>
        {
            var ack = await _h2hOrchestration.PollAckStateAsync(uetr, ct);
            await Task.CompletedTask;
            return (true, new { uetr, ackState = ack?.InitiationStatus ?? "PENDING" });
        });

        result.Success = result.Failures.Count == 0;
        result.Summary["runbookId"] = request.RunbookId;
        result.Summary["uetr"] = uetr;
        result.Summary["swift"] = swift;
        result.Summary["phaseCount"] = result.Phases.Count;
        result.Summary["failureCount"] = result.Failures.Count;

        return result;
    }
}
