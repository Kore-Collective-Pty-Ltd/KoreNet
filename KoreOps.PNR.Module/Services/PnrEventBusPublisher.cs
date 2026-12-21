using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrEventBusPublisher
{
    Task<bool> PublishAsync(PnrEventEnvelope envelope, CancellationToken ct = default);
}

public sealed class PnrEventBusPublisher : IPnrEventBusPublisher
{
    private readonly IMessageBus _messageBus;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrEventBusPublisher> _logger;

    public PnrEventBusPublisher(
        IMessageBus messageBus,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<PnrEventBusPublisher> logger)
    {
        _messageBus = messageBus;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<bool> PublishAsync(PnrEventEnvelope envelope, CancellationToken ct = default)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var messageId = $"PNR-{envelope.EventType}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var signature = _lickSigner.Sign(
            $"PNR:{messageId}:{envelope.CorrelationId}:{envelope.CausationId}:{envelope.EventType}", ts);

        var message = new
        {
            MessageId = messageId,
            envelope.EventType,
            envelope.CorrelationId,
            envelope.CausationId,
            envelope.TenantId,
            envelope.EmittedAtUtc,
            envelope.Payload,
            LickSignature = signature,
            Timestamp = ts
        };

        try
        {
            // Until dedicated pnr.* queues exist (MFA-gated ARM provision), route via hub queue.
            var hubQueue = _configuration["PnrControlPlane:EventBusHubQueue"];
            var targetQueue = string.IsNullOrWhiteSpace(hubQueue) ? envelope.EventType : hubQueue;
            await _messageBus.PublishAsync(targetQueue, message);
            await _auditTrail.LogAsync("PnrEventPublished", new
            {
                messageId,
                envelope.EventType,
                envelope.CorrelationId,
                envelope.CausationId,
                envelope.TenantId
            });
            _logger.LogInformation(
                "PNR event published: {EventType} correlationId={CorrelationId}",
                envelope.EventType, envelope.CorrelationId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PNR event publish failed: {EventType}", envelope.EventType);
            return false;
        }
    }
}
