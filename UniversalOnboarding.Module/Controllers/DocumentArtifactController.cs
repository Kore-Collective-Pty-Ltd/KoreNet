using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Document artifact API (§58): render generated documents to binary PDF
/// artifacts, fetch them, and verify content-hash integrity. Actor via
/// X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/documents")]
public class DocumentArtifactController : ControllerBase
{
    private readonly DocumentRenderService _svc;
    private readonly ILogger<DocumentArtifactController> _logger;

    public DocumentArtifactController(
        DocumentRenderService svc, ILogger<DocumentArtifactController> logger)
    {
        _svc = svc;
        _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /api/documents/{documentId}/render — produce a PDF artifact.</summary>
    [HttpPost("{documentId:guid}/render")]
    public async Task<IActionResult> Render(Guid documentId, CancellationToken ct)
    {
        try
        {
            var artifact = await _svc.RenderAsync(documentId, Actor, ct);
            return Created($"/api/documents/artifacts/{artifact.ArtifactId}", new
            {
                artifact.ArtifactId, artifact.DocumentId, artifact.Version,
                artifact.Hash, artifact.PageCount, artifact.ContentType,
                artifact.GeneratedAt
            });
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/documents/{documentId}/artifacts — artifact list for a document.</summary>
    [HttpGet("{documentId:guid}/artifacts")]
    public async Task<IActionResult> Artifacts(Guid documentId, CancellationToken ct)
        => Ok((await _svc.ForDocumentAsync(documentId, ct))
            .Select(a => new
            {
                a.ArtifactId, a.DocumentId, a.Version, a.Hash,
                a.PageCount, a.ContentType, a.GeneratedAt, a.GeneratedBy
            }));

    /// <summary>GET /api/documents/artifacts/{artifactId} — artifact metadata.</summary>
    [HttpGet("artifacts/{artifactId:guid}")]
    public async Task<IActionResult> Get(Guid artifactId, CancellationToken ct)
    {
        try
        {
            var a = await _svc.RequireAsync(artifactId, ct);
            return Ok(new
            {
                a.ArtifactId, a.DocumentId, a.Version, a.Hash,
                a.PageCount, a.ContentType, a.GeneratedAt, a.GeneratedBy
            });
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/documents/artifacts/{artifactId}/pdf — the binary payload.</summary>
    [HttpGet("artifacts/{artifactId:guid}/pdf")]
    public async Task<IActionResult> Pdf(Guid artifactId, CancellationToken ct)
    {
        try
        {
            var a = await _svc.RequireAsync(artifactId, ct);
            return File(a.Content, a.ContentType, $"document-{a.DocumentId:N}-v{a.Version}.pdf");
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/documents/artifacts/{artifactId}/verify — hash integrity check.</summary>
    [HttpGet("artifacts/{artifactId:guid}/verify")]
    public async Task<IActionResult> Verify(Guid artifactId, CancellationToken ct)
    {
        try
        {
            var valid = await _svc.VerifyHashAsync(artifactId, ct);
            return Ok(new { artifactId, valid });
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }
}
