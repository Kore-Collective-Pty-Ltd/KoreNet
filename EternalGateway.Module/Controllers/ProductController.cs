using EternalGateway.Module.Services;
using Fabric.Data.Data.Models;
using Microsoft.AspNetCore.Mvc;

namespace EternalGateway.Module.Controllers;

/// <summary>
/// Per-person product entitlement registry — KoreID, passport, eSIM,
/// KoreSafe vault, card and benefits bound to product sovereign surfaces.
/// </summary>
[ApiController]
[Route("api/v1/products")]
public sealed class ProductController : ControllerBase
{
    private readonly IProductRegistryService _registry;

    public ProductController(IProductRegistryService registry) => _registry = registry;

    /// <summary>All active entitlements for a person sovereign.</summary>
    [HttpGet("person/{*personSovereignId}")]
    public async Task<IActionResult> GetByPerson(string personSovereignId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(personSovereignId)) return BadRequest("personSovereignId is required.");
        return Ok(await _registry.GetByPersonAsync(personSovereignId, ct));
    }

    /// <summary>All active entitlements for a product code (KOREID|PASSPORT|ESIM|KORESAFE_VAULT|CARD|BENEFITS).</summary>
    [HttpGet("by-product/{productCode}")]
    public async Task<IActionResult> GetByProduct(string productCode, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(productCode)) return BadRequest("productCode is required.");
        return Ok(await _registry.GetByProductAsync(productCode, ct));
    }

    /// <summary>Whether a person holds an active entitlement for a product.</summary>
    [HttpGet("entitled")]
    public async Task<IActionResult> IsEntitled(
        [FromQuery] string personSovereignId, [FromQuery] string productCode, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(personSovereignId) || string.IsNullOrWhiteSpace(productCode))
            return BadRequest("personSovereignId and productCode are required.");

        var entitled = await _registry.IsEntitledAsync(personSovereignId, productCode, ct);
        return Ok(new { Entitled = entitled, PersonSovereignId = personSovereignId, ProductCode = productCode.ToUpperInvariant() });
    }

    /// <summary>Register one product entitlement for a person. Idempotent.</summary>
    [HttpPost("register")]
    public async Task<IActionResult> Register([FromBody] RegisterProductRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        if (!SovereignProductEntitlement.ProductCodes.Contains(req.ProductCode))
            return BadRequest($"productCode must be one of: {string.Join(',', SovereignProductEntitlement.ProductCodes)}");

        var entitlement = await _registry.RegisterAsync(
            req.PersonSovereignId, req.ProductCode, req.ProductSovereignId,
            req.IssuerSovereignId, req.ExternalRef, req.EntitlementDetail,
            req.TreatyId, req.ExpiresAt, ct);

        return Ok(entitlement);
    }

    /// <summary>Register a person's full product set in one call. Idempotent per entitlement.</summary>
    [HttpPost("register/batch")]
    public async Task<IActionResult> RegisterBatch([FromBody] RegisterProductBatchRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        if (req.Products.Count == 0 || req.Products.Count > 64)
            return BadRequest("products must contain 1..64 product codes.");

        var invalid = req.Products
            .Where(p => !SovereignProductEntitlement.ProductCodes.Contains(p))
            .ToList();
        if (invalid.Count > 0)
            return BadRequest($"Unknown product codes: {string.Join(',', invalid)}");

        var results = new List<SovereignProductEntitlement>(req.Products.Count);
        foreach (var code in req.Products)
        {
            results.Add(await _registry.RegisterAsync(
                req.PersonSovereignId, code,
                req.ProductSovereignIds.TryGetValue(code, out var ps) ? ps : $"sovereign/product/{code.ToLowerInvariant().Replace('_', '-')}",
                req.IssuerSovereignId,
                req.ExternalRefs?.TryGetValue(code, out var er) == true ? er : null,
                req.EntitlementDetail, req.TreatyId, req.ExpiresAt, ct));
        }

        return Ok(new
        {
            PersonSovereignId = req.PersonSovereignId,
            Registered = results.Select(r => new { r.EntitlementId, r.ProductCode, r.ProductSovereignId, r.Status })
        });
    }

    [HttpPost("{entitlementId:guid}/suspend")]
    public async Task<IActionResult> Suspend(Guid entitlementId, [FromBody] ReasonRequest req, CancellationToken ct)
    {
        try
        {
            await _registry.SuspendAsync(entitlementId, req.Reason, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
    }

    [HttpPost("{entitlementId:guid}/revoke")]
    public async Task<IActionResult> Revoke(Guid entitlementId, [FromBody] ReasonRequest req, CancellationToken ct)
    {
        try
        {
            await _registry.RevokeAsync(entitlementId, req.Reason, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
    }
}

public sealed record RegisterProductRequest
{
    public required string PersonSovereignId { get; init; }
    public required string ProductCode { get; init; }
    public required string ProductSovereignId { get; init; }
    public required string IssuerSovereignId { get; init; }
    public string? ExternalRef { get; init; }
    public string? EntitlementDetail { get; init; }
    public Guid? TreatyId { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
}

public sealed record RegisterProductBatchRequest
{
    public required string PersonSovereignId { get; init; }
    public required IReadOnlyList<string> Products { get; init; }
    public required string IssuerSovereignId { get; init; }

    /// <summary>Optional per-product sovereign override; defaults to sovereign/product/&lt;code-slug&gt;.</summary>
    public IReadOnlyDictionary<string, string> ProductSovereignIds { get; init; } =
        new Dictionary<string, string>();

    public IReadOnlyDictionary<string, string>? ExternalRefs { get; init; }
    public string? EntitlementDetail { get; init; }
    public Guid? TreatyId { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
}
