using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreID.Module.Services;

public class KoreIDService : IKoreIDService
{
    private readonly ILogger<KoreIDService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly Common.Fabric.Services.IKoreIdService _identifierService;
    private readonly IKoreIdEntanglementService _pairings;
    private readonly IKoreIdEntanglementStore _store;
    private readonly IMessageBus _messageBus;

    public KoreIDService(
        ILogger<KoreIDService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        Common.Fabric.Services.IKoreIdService identifierService,
        IKoreIdEntanglementService pairings,
        IKoreIdEntanglementStore store,
        IMessageBus messageBus)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _identifierService = identifierService;
        _pairings = pairings;
        _store = store;
        _messageBus = messageBus;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(request.Parameters);
        var correlationId = ReadString(request.Parameters, "correlationId");
        if (string.IsNullOrWhiteSpace(correlationId))
            return new ServiceResult(false, "correlationId is required", new());
        try
        {
            var result = new Dictionary<string, object> { ["correlationId"] = correlationId };
            switch (request.Operation)
            {
                case "validate-format":
                    result["valid"] = await ValidateKoreIDAsync(Required(request.Parameters, "koreId"), cancellationToken);
                    result["validationScope"] = "format-only";
                    break;
                case "get-pairing":
                    var pairing = await _pairings.GetEntanglementAsync(Required(request.Parameters, "pairingId"), cancellationToken);
                    result["found"] = pairing is not null;
                    if (pairing is not null)
                        result["pairing"] = new { pairing.PairingId, pairing.KoreIdA, pairing.KoreIdB,
                            pairing.Purpose, pairing.CreatedAtUtc, pairing.Revoked, pairing.RevokedAtUtc, pairing.TokenVersion };
                    break;
                case "verify-pairing":
                    result["valid"] = await _pairings.VerifyEntanglementAsync(
                        Required(request.Parameters, "pairingId"), Required(request.Parameters, "koreIdA"),
                        Required(request.Parameters, "koreIdB"), Required(request.Parameters, "token"), cancellationToken);
                    break;
                default:
                    await _auditTrail.LogAsync("KoreID.OperationRejected", new { correlationId, reason = "unsupported_operation" });
                    return new ServiceResult(false, "Unsupported KoreID operation", result);
            }
            await _structuredLogger.LogInformationAsync("KoreID.OperationCompleted", new { request.Operation, correlationId });
            await _auditTrail.LogAsync("KoreID.Operation", new { request.Operation, correlationId, Success = true });
            return new ServiceResult(true, "Read operation completed", result);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreID operation failed {CorrelationId}", correlationId);
            await _messageBus.PublishAsync("korenet-infrastructure-errors", new
            {
                correlationId, causationId = correlationId, timestampUtc = DateTimeOffset.UtcNow,
                eventType = "koreid.operation.failed", severity = "HIGH", source = "KoreID",
                error = new { code = ex.GetType().Name, message = "KoreID operation failed" }
            });
            return new ServiceResult(false, "KoreID operation failed", new() { ["correlationId"] = correlationId });
        }
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        await _store.CheckReadyAsync();
        return new HealthCheckResult(true, "7.7.7+omegafinal", DateTime.UtcNow);
    }

    public async Task<bool> ValidateKoreIDAsync(string koreId, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var result = await _identifierService.ValidateKoreIdAsync(koreId, cancellationToken);
        return result.IsValid;
    }

    private static string ReadString(Dictionary<string, object> parameters, string key) =>
        parameters.TryGetValue(key, out var value) ? value switch
        {
            string text => text,
            JsonElement { ValueKind: JsonValueKind.String } element => element.GetString() ?? string.Empty,
            _ => string.Empty,
        } : string.Empty;

    private static string Required(Dictionary<string, object> parameters, string key)
    {
        var value = ReadString(parameters, key);
        return !string.IsNullOrWhiteSpace(value) ? value : throw new ArgumentException($"{key} is required");
    }
}
