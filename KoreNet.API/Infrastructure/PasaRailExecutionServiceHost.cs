using System.Net.Http.Json;
using System.Text.Json;
using Common.Fabric.SettlementTruth;

namespace KoreNet.API.Infrastructure;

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
        var gatewayUrl = ResolveGatewayUrl(request.Rail);
        if (string.IsNullOrWhiteSpace(gatewayUrl))
        {
            return new PasaRailCrossingResult
            {
                Success = false,
                KoreId = request.KoreId,
                Rail = request.Rail,
                ErrorMessage = $"PASA rail gateway not configured for {request.Rail}"
            };
        }

        var crossingId = $"PASA-{request.KoreId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var crossingReference = string.IsNullOrWhiteSpace(request.KoreId)
            ? $"PASA|{request.Uetr}|{request.Rail}"
            : request.KoreId;

        // ESCROW: no rail submission without a verified AtomicSettlement escrow lock.
        var escrow = await _escrowGate.LockBeforeSubmissionAsync(new CrossingEscrowRequest(
            crossingReference, request.Amount, request.Currency,
            request.SourceAccount, request.BeneficiaryAccount, crossingId), ct);
        if (!escrow.Allowed)
        {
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
                await _escrowGate.AbortAsync(crossingReference,
                    $"rail gateway rejected with {(int)response.StatusCode}", crossingId, CancellationToken.None);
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
            // Ambiguous outcome: the escrow lock is retained until resolved with evidence.
            _logger.LogError(ex, "PASA rail crossing transport error for {KoreId}; escrow lock retained", request.KoreId);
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
