using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Bulk onboarding API (§63) — secure batch submission of users, beneficiaries,
/// vendors, branches and entities. JSON records or CSV migration payloads;
/// every record is validated before hitting the engine. Actor identity flows
/// via the X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/onboarding/bulk")]
public class BulkOnboardingController : ControllerBase
{
    private readonly BulkOnboardingService _svc;
    private readonly ILogger<BulkOnboardingController> _logger;

    public BulkOnboardingController(BulkOnboardingService svc, ILogger<BulkOnboardingController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record BulkJsonBody(string Kind, List<JsonObject>? Records, Guid? BatchId);
    public record BulkCsvBody(string Kind, string Csv, Guid? BatchId);

    /// <summary>
    /// POST /api/onboarding/bulk — process a JSON record array as one batch.
    /// Optional batchId makes client retries idempotent: a known id returns
    /// the original batch unchanged.
    /// </summary>
    [HttpPost]
    public async Task<IActionResult> Submit([FromBody] BulkJsonBody body, CancellationToken ct)
    {
        var batch = await _svc.ProcessAsync(
            body.Kind, body.Records ?? new List<JsonObject>(), Actor, "bulk", body.BatchId, ct);
        _logger.LogInformation("Bulk batch {BatchId} ({Kind}) processed: {Succeeded}/{Total} ok by {Actor}",
            batch.BatchId, batch.Kind, batch.Succeeded, batch.Total, Actor);
        return Created($"/api/onboarding/bulk/{batch.BatchId}", Projection(batch));
    }

    /// <summary>
    /// POST /api/onboarding/bulk/csv — approved migration payload. Body carries
    /// the CSV as a raw string: { "kind": "USER", "csv": "displayName,email\n…" }.
    /// First row is the header; quoted fields, embedded commas and "" escapes
    /// are supported.
    /// </summary>
    [HttpPost("csv")]
    public async Task<IActionResult> SubmitCsv([FromBody] BulkCsvBody body, CancellationToken ct)
    {
        var batch = await _svc.ProcessCsvAsync(body.Kind, body.Csv, Actor, body.BatchId, ct);
        _logger.LogInformation("Bulk CSV batch {BatchId} ({Kind}) processed: {Succeeded}/{Total} ok by {Actor}",
            batch.BatchId, batch.Kind, batch.Succeeded, batch.Total, Actor);
        return Created($"/api/onboarding/bulk/{batch.BatchId}", Projection(batch));
    }

    /// <summary>GET /api/onboarding/bulk/{batchId} — batch detail incl. per-record results.</summary>
    [HttpGet("{batchId:guid}")]
    public async Task<IActionResult> Get(Guid batchId, CancellationToken ct)
    {
        var batch = await _svc.GetBatchAsync(batchId, ct);
        return batch is null ? NotFound() : Ok(Projection(batch));
    }

    /// <summary>GET /api/onboarding/bulk?kind= — list batches, newest first.</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? kind,
        [FromQuery] int take = 100, CancellationToken ct = default)
        => Ok((await _svc.ListBatchesAsync(kind, take, ct)).Select(Projection));

    private static object Projection(BulkBatchEntity b) => new
    {
        b.BatchId,
        b.Kind,
        b.EntryChannel,
        b.SubmittedBy,
        b.CorrelationId,
        b.Total,
        b.Succeeded,
        b.Failed,
        b.CreatedAt,
        b.CompletedAt,
        results = JsonNode.Parse(b.ResultsJson)
    };
}
