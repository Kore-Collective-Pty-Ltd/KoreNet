using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Evidence &amp; Document API (§46/§47/§58): evidence-pack generation, retrieval
/// and hash verification; document factory generation and retrieval. Actor flows
/// via X-Kore-Actor header — same convention as OnboardingController.
/// </summary>
[ApiController]
public class EvidenceController : ControllerBase
{
    private readonly EvidencePackService _packs;
    private readonly DocumentFactoryService _docs;

    public EvidenceController(EvidencePackService packs, DocumentFactoryService docs)
    {
        _packs = packs; _docs = docs;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /onboarding/{id}/evidence-pack — assemble + persist a versioned §58 pack.</summary>
    [HttpPost("api/onboarding/{id}/evidence-pack")]
    public async Task<IActionResult> GeneratePack(string id, CancellationToken ct)
    {
        var pack = await _packs.GenerateAsync(id, Actor, ct);
        return Created($"/api/onboarding/{id}/evidence-pack/{pack.PackId}", new
        {
            pack.PackId, pack.OnboardingId, pack.TenantId, pack.Version, pack.Hash, pack.CreatedAt
        });
    }

    /// <summary>GET /onboarding/{id}/evidence-pack — pack version lineage.</summary>
    [HttpGet("api/onboarding/{id}/evidence-pack")]
    public async Task<IActionResult> ListPacks(string id, CancellationToken ct)
        => Ok(await _packs.ListAsync(id, ct));

    /// <summary>GET /onboarding/{id}/evidence-pack/latest — newest pack.</summary>
    [HttpGet("api/onboarding/{id}/evidence-pack/latest")]
    public async Task<IActionResult> LatestPack(string id, CancellationToken ct)
    {
        var pack = await _packs.LatestAsync(id, ct);
        return pack is null ? NotFound() : Ok(pack);
    }

    /// <summary>GET /onboarding/{id}/evidence-pack/{packId} — a specific pack.</summary>
    [HttpGet("api/onboarding/{id}/evidence-pack/{packId:guid}")]
    public async Task<IActionResult> GetPack(string id, Guid packId, CancellationToken ct)
    {
        var pack = await _packs.GetAsync(packId, ct);
        return pack is null || (pack.OnboardingId != id && pack.TenantId != id)
            ? NotFound() : Ok(pack);
    }

    /// <summary>GET /onboarding/{id}/evidence-pack/{packId}/verify — recompute hash, detect tamper (§47).</summary>
    [HttpGet("api/onboarding/{id}/evidence-pack/{packId:guid}/verify")]
    public async Task<IActionResult> VerifyPack(string id, Guid packId, CancellationToken ct)
        => Ok(await _packs.VerifyAsync(packId, ct));

    /// <summary>POST /onboarding/{id}/documents/{docType} — render + sign a document (json + markdown rows).</summary>
    [HttpPost("api/onboarding/{id}/documents/{docType}")]
    public async Task<IActionResult> GenerateDocument(string id, string docType, CancellationToken ct)
    {
        var docs = await _docs.GenerateAsync(id, docType, Actor, ct);
        return Ok(docs.Select(d => new
        {
            d.DocumentId, d.DocType, d.Format, d.Title, d.Version, d.Hash, d.Signature, d.CreatedAt
        }));
    }

    /// <summary>GET /documents/{docId} — fetch a generated document (body included).</summary>
    [HttpGet("api/documents/{docId:guid}")]
    public async Task<IActionResult> GetDocument(Guid docId, CancellationToken ct)
    {
        var doc = await _docs.GetAsync(docId, ct);
        return doc is null ? NotFound() : Ok(doc);
    }

    /// <summary>GET /onboarding/{id}/documents?docType= — list generated documents.</summary>
    [HttpGet("api/onboarding/{id}/documents")]
    public async Task<IActionResult> ListDocuments(
        string id, [FromQuery] string? docType, CancellationToken ct)
        => Ok(await _docs.ListAsync(id, docType, ct));
}
