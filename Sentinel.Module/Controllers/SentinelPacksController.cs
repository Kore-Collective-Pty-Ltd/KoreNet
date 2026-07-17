using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Module.Services;

namespace Sentinel.Module.Controllers;

/// <summary>
/// REST API controller for incident pack retrieval.
/// GET /api/sentinel/packs/{id}
/// </summary>
[ApiController]
[Route("api/sentinel/packs")]
[Authorize]
public class SentinelPacksController : ControllerBase
{
    private readonly IIncidentPackService _incidentPackService;
    private readonly ILogger<SentinelPacksController> _logger;

    public SentinelPacksController(
        IIncidentPackService incidentPackService,
        ILogger<SentinelPacksController> logger)
    {
        _incidentPackService = incidentPackService;
        _logger = logger;
    }

    /// <summary>
    /// Get an incident pack by ID.
    /// </summary>
    [HttpGet("{id:guid}")]
    [ProducesResponseType(typeof(PackDetailResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetPack(Guid id, CancellationToken cancellationToken)
    {
        var pack = await _incidentPackService.GetPackAsync(id, cancellationToken);

        if (pack == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Pack Not Found",
                Detail = $"Incident pack {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        return Ok(new PackDetailResponse
        {
            PackId = pack.Id,
            TransactionId = pack.TransactionId,
            PackType = pack.PackType,
            EscalationTier = pack.EscalationTier,
            GeneratedAt = pack.GeneratedAt,
            PackHash = pack.PackHash,
            TransactionSummary = pack.TransactionSummary,
            FactualAsk = pack.FactualAsk,
            HasPdf = pack.PdfContent != null,
            PdfSizeBytes = pack.PdfSizeBytes,
            IsSent = pack.IsSent,
            SentAt = pack.SentAt,
            SentBy = pack.SentBy,
            TargetEntity = pack.TargetEntity,
            TargetContactEmail = pack.TargetContactEmail
        });
    }

    /// <summary>
    /// Get incident pack JSON content.
    /// </summary>
    [HttpGet("{id:guid}/json")]
    [ProducesResponseType(typeof(object), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetPackJson(Guid id, CancellationToken cancellationToken)
    {
        var pack = await _incidentPackService.GetPackAsync(id, cancellationToken);

        if (pack == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Pack Not Found",
                Detail = $"Incident pack {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        return Content(pack.JsonContent, "application/json");
    }

    /// <summary>
    /// Download incident pack PDF.
    /// </summary>
    [HttpGet("{id:guid}/pdf")]
    [ProducesResponseType(typeof(FileContentResult), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetPackPdf(Guid id, CancellationToken cancellationToken)
    {
        var pack = await _incidentPackService.GetPackAsync(id, cancellationToken);

        if (pack == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Pack Not Found",
                Detail = $"Incident pack {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        if (pack.PdfContent == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "PDF Not Available",
                Detail = $"PDF content not available for pack {id}",
                Status = StatusCodes.Status404NotFound
            });
        }

        var fileName = $"incident_pack_{pack.TransactionId}_{pack.GeneratedAt:yyyyMMdd_HHmmss}.pdf";
        return File(pack.PdfContent, "application/pdf", fileName);
    }

    /// <summary>
    /// Get all incident packs for a transaction.
    /// </summary>
    [HttpGet("by-transaction/{transactionId:guid}")]
    [ProducesResponseType(typeof(List<PackSummaryResponse>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetPacksByTransaction(Guid transactionId, CancellationToken cancellationToken)
    {
        var packs = await _incidentPackService.GetPacksForTransactionAsync(transactionId, cancellationToken);

        var response = packs.Select(p => new PackSummaryResponse
        {
            PackId = p.Id,
            TransactionId = p.TransactionId,
            PackType = p.PackType,
            EscalationTier = p.EscalationTier,
            GeneratedAt = p.GeneratedAt,
            PackHash = p.PackHash,
            HasPdf = p.PdfContent != null,
            IsSent = p.IsSent
        }).ToList();

        return Ok(response);
    }
}

public class PackDetailResponse
{
    public Guid PackId { get; set; }
    public Guid TransactionId { get; set; }
    public string PackType { get; set; } = string.Empty;
    public int EscalationTier { get; set; }
    public DateTime GeneratedAt { get; set; }
    public string PackHash { get; set; } = string.Empty;
    public string TransactionSummary { get; set; } = string.Empty;
    public string FactualAsk { get; set; } = string.Empty;
    public bool HasPdf { get; set; }
    public long? PdfSizeBytes { get; set; }
    public bool IsSent { get; set; }
    public DateTime? SentAt { get; set; }
    public string? SentBy { get; set; }
    public string? TargetEntity { get; set; }
    public string? TargetContactEmail { get; set; }
}

public class PackSummaryResponse
{
    public Guid PackId { get; set; }
    public Guid TransactionId { get; set; }
    public string PackType { get; set; } = string.Empty;
    public int EscalationTier { get; set; }
    public DateTime GeneratedAt { get; set; }
    public string PackHash { get; set; } = string.Empty;
    public bool HasPdf { get; set; }
    public bool IsSent { get; set; }
}
