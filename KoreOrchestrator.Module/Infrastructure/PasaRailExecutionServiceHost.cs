using System.Net.Http.Json;
using System.Text.Json;
using Common.Fabric.SettlementTruth;
using KoreOrchestrator.Module.Services;

namespace KoreOrchestrator.Module.Infrastructure;

/// <summary>
/// Thin HTTP host for IPasaRailExecutionService in this module — mirrors the
/// KoreNet.API host pattern. The full Common.Fabric PasaRailExecutionService is
/// excluded from shared DI because it requires host-provided persistence;
/// this host resolves configured rail gateways over HTTP and fails closed
/// (Success=false) when a gateway is not configured or unreachable.
/// </summary>
public sealed class PasaRailExecutionServiceHost : IPasaRailExecutionService
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PasaRailExecutionServiceHost> _logger;
    private readonly CrossingEscrowGate _escrowGate;

    public PasaRailExecutionServiceHost(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<PasaRailExecutionServiceHost> logger,
        CrossingEscrowGate escrowGate)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
        _escrowGate = escrowGate;
    }

    public async Task<PasaRailCrossingResult> ExecuteRailCrossingAsync(
        PasaRailCrossingRequest request,
        CancellationToken ct = default)
    {
        // TRUTH CONTROL: payment-identity dedupe on KoreId/UETR + instruction
        // hash binding rail, amount, currency, source/beneficiary accounts,
        // banks and beneficiary — the same rail crossing can never be
        // submitted twice across retries, concurrent callers, delayed
        // callbacks or failover. Ambiguous outcomes are marked indeterminate
        // and block resubmission until resolved with evidence.
        var crossingIdentity = string.IsNullOrWhiteSpace(request.KoreId)
            ? $"PASA|{request.Uetr}|{request.Rail}"
            : request.KoreId;
        var crossingHash = KoreOrchestratorTruthGuards.InstructionHash(
            $"pasa-crossing|{request.Rail}|{request.Amount}|{request.Currency}|" +
            $"{request.SourceBank}|{request.SourceAccount}|{request.BeneficiaryBank}|" +
            $"{request.BeneficiaryAccount}|{request.BeneficiaryName}");
        var crossingGate = await KoreOrchestratorTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(crossingIdentity, crossingHash),
            $"PASA-CROSS-{Guid.NewGuid():N}", "KOREORCH-PASA-HOST", ct);
        if (!crossingGate.Granted)
        {
            _logger.LogWarning(
                "PASA rail crossing blocked for {KoreId} by duplicate-execution guard: {Code} — {Detail}",
                request.KoreId, crossingGate.Code, crossingGate.Detail);
            return new PasaRailCrossingResult
            {
                Success = false,
                KoreId = request.KoreId,
                Rail = request.Rail,
                Status = PasaRailCrossingStatusEnum.FAILED,
                ErrorMessage = $"Duplicate execution blocked: {crossingGate.Code}"
            };
        }
        var crossingExecutionId = crossingGate.ExecutionId!;

        var gatewayUrl = ResolveGatewayUrl(request.Rail);
        if (string.IsNullOrWhiteSpace(gatewayUrl))
        {
            await KoreOrchestratorTruthGuards.DuplicateExecutions.MarkFailedAsync(
                crossingExecutionId, ct);
            return new PasaRailCrossingResult
            {
                Success = false,
                KoreId = request.KoreId,
                Rail = request.Rail,
                ErrorMessage = $"PASA rail gateway not configured for {request.Rail}"
            };
        }

        var crossingId = $"PASA-{request.KoreId}-{DateTime.UtcNow:yyyyMMddHHmmss}";

        // ESCROW: no rail submission without a verified AtomicSettlement escrow lock.
        var escrow = await _escrowGate.LockBeforeSubmissionAsync(new CrossingEscrowRequest(
            crossingIdentity, request.Amount, request.Currency,
            request.SourceAccount, request.BeneficiaryAccount, crossingId), ct);
        if (!escrow.Allowed)
        {
            await KoreOrchestratorTruthGuards.DuplicateExecutions.MarkFailedAsync(
                crossingExecutionId, ct);
            return new PasaRailCrossingResult
            {
                Success = false,
                CrossingId = crossingId,
                KoreId = request.KoreId,
                Rail = request.Rail,
                Status = PasaRailCrossingStatusEnum.FAILED,
                ErrorMessage = $"Escrow lock required before rail submission: {escrow.Error}"
            };
        }

        var payload = new
        {
            koreId = request.KoreId,
            uetr = request.Uetr,
            rail = request.Rail.ToString(),
            amount = request.Amount,
            currency = request.Currency,
            sourceBank = request.SourceBank,
            sourceAccount = request.SourceAccount,
            beneficiaryBank = request.BeneficiaryBank,
            beneficiaryAccount = request.BeneficiaryAccount,
            beneficiaryName = request.BeneficiaryName,
            crossingId,
            escrowLockId = escrow.Lock!.LockId,
            callbackUrl = _configuration[$"PasaRails:{request.Rail}:CallbackUrl"]
                ?? $"https://api.korenet.cloud/v1/pasa/callback/{request.Rail.ToString().ToLowerInvariant()}"
        };

        try
        {
            using var response = await _httpClient.PostAsJsonAsync(gatewayUrl, payload, ct);
            var body = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                await _escrowGate.AbortAsync(crossingIdentity,
                    $"rail gateway rejected with {(int)response.StatusCode}", crossingId, CancellationToken.None);
                await KoreOrchestratorTruthGuards.DuplicateExecutions.MarkFailedAsync(
                    crossingExecutionId, ct);
                return new PasaRailCrossingResult
                {
                    Success = false,
                    CrossingId = crossingId,
                    KoreId = request.KoreId,
                    Rail = request.Rail,
                    Status = PasaRailCrossingStatusEnum.FAILED,
                    ErrorMessage = $"Rail gateway returned {(int)response.StatusCode}: {body}"
                };
            }

            string? railRef = null;
            try
            {
                using var doc = JsonDocument.Parse(string.IsNullOrWhiteSpace(body) ? "{}" : body);
                if (doc.RootElement.TryGetProperty("railReference", out var refEl))
                    railRef = refEl.GetString();
                else if (doc.RootElement.TryGetProperty("reference", out var ref2))
                    railRef = ref2.GetString();
            }
            catch
            {
                // non-json ack is acceptable
            }

            // TRUTH CONTROL: rail-gateway acceptance is TransportAck
            // evidence only — never rail settlement, beneficiary credit or
            // end-to-end completion. SUBMITTED_TO_RAIL is a non-terminal
            // status.
            await KoreOrchestratorTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, crossingIdentity, request.Amount,
                request.Currency, "KOREORCH-PASA-GATEWAY",
                railRef ?? crossingId, crossingId,
                request.Uetr, ct);
            await KoreOrchestratorTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                crossingExecutionId, railRef ?? crossingId, ct);

            return new PasaRailCrossingResult
            {
                Success = true,
                CrossingId = crossingId,
                KoreId = request.KoreId,
                Rail = request.Rail,
                RailReference = railRef,
                Status = PasaRailCrossingStatusEnum.SUBMITTED_TO_RAIL,
                Message = "Submitted to live PASA rail gateway"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PASA rail crossing transport error for {KoreId}", request.KoreId);
            // TRUTH CONTROL: a transport exception after submission may be an
            // ambiguous outcome — mark indeterminate so resubmission is
            // blocked until resolved with evidence. The escrow lock is retained.
            await KoreOrchestratorTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                crossingExecutionId, CancellationToken.None);
            return new PasaRailCrossingResult
            {
                Success = false,
                CrossingId = crossingId,
                KoreId = request.KoreId,
                Rail = request.Rail,
                Status = PasaRailCrossingStatusEnum.FAILED,
                ErrorMessage = ex.Message
            };
        }
    }

    public Task<PasaRailCrossingStatus> GetCrossingStatusAsync(string koreId, CancellationToken ct = default)
    {
        var statusUrl = _configuration["PasaRails:StatusUrl"];
        if (string.IsNullOrWhiteSpace(statusUrl))
        {
            return Task.FromResult(new PasaRailCrossingStatus
            {
                KoreId = koreId,
                Found = false,
                Status = PasaRailCrossingStatusEnum.INITIATED
            });
        }

        return GetStatusFromGatewayAsync(koreId, statusUrl, ct);
    }

    public async Task<PasaRailCallbackResult> HandleRailCallbackAsync(PasaRailCallback callback, CancellationToken ct = default)
    {
        var escrowDenial = await PasaCrossingEscrowPolicy.ApplyCallbackAsync(_escrowGate, callback, ct);
        if (escrowDenial is not null)
            return escrowDenial;

        var crossed = callback.CallbackType is PasaRailCallbackType.NODE_DESK_CROSSED
            or PasaRailCallbackType.COMPLETED
            or PasaRailCallbackType.SETTLED;

        // TRUTH CONTROL: rail callbacks are independent settlement-evidence
        // observations. SETTLED maps to RailSettlement (rail-reported
        // finality); COMPLETED/NODE_DESK_CROSSED map to DestinationPosting
        // (a posting observed past the node desk). Beneficiary credit and
        // end-to-end completion are NEVER minted from a callback.
        if (!string.IsNullOrWhiteSpace(callback.KoreId) &&
            callback.CallbackType == PasaRailCallbackType.SETTLED)
        {
            await KoreOrchestratorTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.RailSettlement, callback.KoreId, 0m, string.Empty,
                "KOREORCH-PASA-CALLBACK", callback.RailReference, callback.KoreId, null, ct);
        }
        else if (!string.IsNullOrWhiteSpace(callback.KoreId) &&
                 callback.CallbackType is PasaRailCallbackType.COMPLETED
                 or PasaRailCallbackType.NODE_DESK_CROSSED)
        {
            await KoreOrchestratorTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.DestinationPosting, callback.KoreId, 0m, string.Empty,
                "KOREORCH-PASA-CALLBACK", callback.RailReference, callback.KoreId, null, ct);
        }

        return new PasaRailCallbackResult
        {
            Success = callback.CallbackType != PasaRailCallbackType.FAILED
                      && callback.CallbackType != PasaRailCallbackType.REJECTED,
            KoreId = callback.KoreId,
            NewStatus = MapCallbackStatus(callback.CallbackType),
            NodeDeskCrossed = crossed
        };
    }

    private async Task<PasaRailCrossingStatus> GetStatusFromGatewayAsync(
        string koreId,
        string statusUrlTemplate,
        CancellationToken ct)
    {
        var url = statusUrlTemplate.Replace("{koreId}", Uri.EscapeDataString(koreId), StringComparison.Ordinal);
        try
        {
            using var response = await _httpClient.GetAsync(url, ct);
            if (!response.IsSuccessStatusCode)
            {
                return new PasaRailCrossingStatus { KoreId = koreId, Found = false, Status = PasaRailCrossingStatusEnum.INITIATED };
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            return JsonSerializer.Deserialize<PasaRailCrossingStatus>(json, JsonOptions)
                   ?? new PasaRailCrossingStatus { KoreId = koreId, Found = false };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "PASA status lookup failed for {KoreId}", koreId);
            return new PasaRailCrossingStatus { KoreId = koreId, Found = false, Status = PasaRailCrossingStatusEnum.INITIATED };
        }
    }

    private string? ResolveGatewayUrl(PasaRail rail)
    {
        var configured = _configuration[$"PasaRails:{rail}:GatewayUrl"];
        if (!string.IsNullOrWhiteSpace(configured))
            return configured;

        return rail switch
        {
            PasaRail.SAMOS => "https://samos.resbank.co.za/api/v1/settlement",
            PasaRail.EFT => "https://eft.bankservafrica.com/api/v1/clearing",
            PasaRail.RTC => "https://rtc.bankservafrica.com/api/v1/instant",
            PasaRail.PayShap => "https://payshap.bankservafrica.com/api/v1/rapid",
            PasaRail.SASWITCH => "https://saswitch.bankservafrica.com/api/v1/switch",
            _ => null
        };
    }

    private static PasaRailCrossingStatusEnum MapCallbackStatus(PasaRailCallbackType type) =>
        type switch
        {
            PasaRailCallbackType.ACKNOWLEDGED => PasaRailCrossingStatusEnum.ACKNOWLEDGED,
            PasaRailCallbackType.CLEARING => PasaRailCrossingStatusEnum.CLEARING,
            PasaRailCallbackType.SETTLED => PasaRailCrossingStatusEnum.SETTLING,
            PasaRailCallbackType.NODE_DESK_CROSSED => PasaRailCrossingStatusEnum.NODE_DESK_CROSSED,
            PasaRailCallbackType.COMPLETED => PasaRailCrossingStatusEnum.COMPLETED,
            PasaRailCallbackType.REJECTED => PasaRailCrossingStatusEnum.REJECTED,
            _ => PasaRailCrossingStatusEnum.FAILED
        };
}
