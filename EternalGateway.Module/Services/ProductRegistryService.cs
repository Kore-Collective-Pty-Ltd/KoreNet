using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace EternalGateway.Module.Services;

public interface IProductRegistryService
{
    Task<SovereignProductEntitlement> RegisterAsync(
        string personSovereignId,
        string productCode,
        string productSovereignId,
        string issuerSovereignId,
        string? externalRef,
        string? entitlementDetail,
        Guid? treatyId,
        DateTimeOffset? expiresAt,
        CancellationToken ct);

    Task<IReadOnlyList<SovereignProductEntitlement>> GetByPersonAsync(
        string personSovereignId, CancellationToken ct);

    Task<IReadOnlyList<SovereignProductEntitlement>> GetByProductAsync(
        string productCode, CancellationToken ct);

    Task<bool> IsEntitledAsync(
        string personSovereignId, string productCode, CancellationToken ct);

    Task SuspendAsync(Guid entitlementId, string reason, CancellationToken ct);
    Task RevokeAsync(Guid entitlementId, string reason, CancellationToken ct);
}

/// <summary>
/// Registers and serves per-person product entitlements on Eternal Gateway —
/// KoreID, passport, eSIM, KoreSafe vault, card, and benefits — each bound to
/// a product sovereign surface under an issuer sovereign.
/// </summary>
public sealed class ProductRegistryService : IProductRegistryService
{
    private readonly FabricDbContext _db;
    private readonly ServiceBusSender _sender;
    private readonly ILogger<ProductRegistryService> _logger;

    public ProductRegistryService(
        FabricDbContext db,
        ServiceBusSender sender,
        ILogger<ProductRegistryService> logger)
    {
        _db = db;
        _sender = sender;
        _logger = logger;
    }

    public async Task<SovereignProductEntitlement> RegisterAsync(
        string personSovereignId,
        string productCode,
        string productSovereignId,
        string issuerSovereignId,
        string? externalRef,
        string? entitlementDetail,
        Guid? treatyId,
        DateTimeOffset? expiresAt,
        CancellationToken ct)
    {
        var correlationId = Guid.NewGuid();
        var code = productCode.Trim().ToUpperInvariant();

        var existing = await _db.EternalGatewayProductEntitlements
            .Where(e =>
                e.PersonSovereignId == personSovereignId &&
                e.ProductCode == code &&
                e.ProductSovereignId == productSovereignId &&
                e.Status == "ACTIVE")
            .FirstOrDefaultAsync(ct);

        if (existing is not null)
        {
            _logger.LogInformation(
                "Product entitlement registration is idempotent; returning existing. EntitlementId={EntitlementId} Person={Person} Product={Product} CorrelationId={CorrelationId}",
                existing.EntitlementId, personSovereignId, code, correlationId);
            return existing;
        }

        var entitlement = new SovereignProductEntitlement
        {
            PersonSovereignId = personSovereignId,
            ProductCode = code,
            ProductSovereignId = productSovereignId,
            IssuerSovereignId = issuerSovereignId,
            ExternalRef = externalRef,
            EntitlementDetail = entitlementDetail,
            TreatyId = treatyId,
            ExpiresAt = expiresAt
        };

        _db.EternalGatewayProductEntitlements.Add(entitlement);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Product entitlement registered. EntitlementId={EntitlementId} Person={Person} Product={Product} ProductSovereign={ProductSovereign} CorrelationId={CorrelationId}",
            entitlement.EntitlementId, personSovereignId, code, productSovereignId, correlationId);

        _ = PublishEventAsync(entitlement, "PRODUCT_ENTITLEMENT_REGISTERED", correlationId);
        return entitlement;
    }

    public async Task<IReadOnlyList<SovereignProductEntitlement>> GetByPersonAsync(
        string personSovereignId, CancellationToken ct) =>
        await _db.EternalGatewayProductEntitlements
            .Where(e => e.PersonSovereignId == personSovereignId && e.Status == "ACTIVE")
            .OrderBy(e => e.ProductCode)
            .ToListAsync(ct);

    public async Task<IReadOnlyList<SovereignProductEntitlement>> GetByProductAsync(
        string productCode, CancellationToken ct) =>
        await _db.EternalGatewayProductEntitlements
            .Where(e => e.ProductCode == productCode.ToUpperInvariant() && e.Status == "ACTIVE")
            .OrderBy(e => e.PersonSovereignId)
            .ToListAsync(ct);

    public async Task<bool> IsEntitledAsync(
        string personSovereignId, string productCode, CancellationToken ct)
    {
        var now = DateTimeOffset.UtcNow;
        return await _db.EternalGatewayProductEntitlements.AnyAsync(e =>
            e.PersonSovereignId == personSovereignId &&
            e.ProductCode == productCode.ToUpperInvariant() &&
            e.Status == "ACTIVE" &&
            (e.ExpiresAt == null || e.ExpiresAt > now), ct);
    }

    public async Task SuspendAsync(Guid entitlementId, string reason, CancellationToken ct)
    {
        var entitlement = await _db.EternalGatewayProductEntitlements.FindAsync([entitlementId], ct)
            ?? throw new KeyNotFoundException($"Entitlement {entitlementId} not found.");
        entitlement.Suspend();
        await _db.SaveChangesAsync(ct);
        _ = PublishEventAsync(entitlement, "PRODUCT_ENTITLEMENT_SUSPENDED", Guid.NewGuid());
    }

    public async Task RevokeAsync(Guid entitlementId, string reason, CancellationToken ct)
    {
        var entitlement = await _db.EternalGatewayProductEntitlements.FindAsync([entitlementId], ct)
            ?? throw new KeyNotFoundException($"Entitlement {entitlementId} not found.");
        entitlement.Revoke();
        await _db.SaveChangesAsync(ct);
        _ = PublishEventAsync(entitlement, "PRODUCT_ENTITLEMENT_REVOKED", Guid.NewGuid());
    }

    private async Task PublishEventAsync(
        SovereignProductEntitlement entitlement, string eventType, Guid correlationId)
    {
        try
        {
            var payload = new
            {
                EventType = eventType,
                entitlement.EntitlementId,
                entitlement.PersonSovereignId,
                entitlement.ProductCode,
                entitlement.ProductSovereignId,
                entitlement.IssuerSovereignId,
                entitlement.Status,
                CorrelationId = correlationId,
                Timestamp = DateTimeOffset.UtcNow
            };
            var message = new ServiceBusMessage(JsonSerializer.Serialize(payload))
            {
                CorrelationId = correlationId.ToString(),
                Subject = eventType
            };
            EventEnvelopeStamping.Apply(message, payload, "service:eternal-gateway-module"); // PUB-05
            await _sender.SendMessageAsync(message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Failed to publish product entitlement event. EventType={EventType} EntitlementId={EntitlementId} CorrelationId={CorrelationId}",
                eventType, entitlement.EntitlementId, correlationId);
        }
    }
}
