using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;
using Sentinel.Module.Services;
using System.Security.Cryptography;

namespace Sentinel.Module.Controllers;

/// <summary>
/// REST API controller for evidence ingestion.
/// POST /api/sentinel/observations
/// </summary>
[ApiController]
[Route("api/sentinel/observations")]
[Authorize]
public class SentinelObservationsController : ControllerBase
{
    private readonly IEvidenceIngestionService _evidenceIngestionService;
    private readonly ILogger<SentinelObservationsController> _logger;

    public SentinelObservationsController(
        IEvidenceIngestionService evidenceIngestionService,
        ILogger<SentinelObservationsController> logger)
    {
        _evidenceIngestionService = evidenceIngestionService;
        _logger = logger;
    }

    /// <summary>
    /// Ingest external observation (evidence) for a transaction.
    /// </summary>
    /// <param name="request">Observation ingestion request</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Ingestion result</returns>
    [HttpPost]
    [ProducesResponseType(typeof(ObservationIngestionResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> IngestObservation(
        [FromBody] ObservationIngestionRequest request,
        CancellationToken cancellationToken)
    {
        var correlationId = GetCorrelationId();

        _logger.LogInformation(
            "Received observation ingestion request for transaction {TransactionId}, type {EvidenceType}, correlation {CorrelationId}",
            request.TransactionId, request.EvidenceType, correlationId);

        // Validate request
        if (request.TransactionId == Guid.Empty)
        {
            return BadRequest(new ProblemDetails
            {
                Title = "Invalid Request",
                Detail = "TransactionId is required",
                Status = StatusCodes.Status400BadRequest
            });
        }

        // Map request to internal model
        var ingestionRequest = new EvidenceIngestionRequest
        {
            TransactionId = request.TransactionId,
            EvidenceType = request.EvidenceType,
            Source = request.Source,
            ObservedAt = request.ObservedAt ?? DateTime.UtcNow,
            RawPayload = request.Payload != null ? Convert.FromBase64String(request.Payload) : null,
            ContentType = request.ContentType,
            ExternalReference = request.ExternalReference,
            CorrelationId = correlationId,
            SourceIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
            UserAgent = Request.Headers.UserAgent.ToString(),
            Metadata = request.Metadata
        };

        var result = await _evidenceIngestionService.IngestObservationAsync(ingestionRequest, cancellationToken);

        if (!result.Success)
        {
            if (result.ErrorCode == "TRANSACTION_NOT_FOUND")
            {
                return NotFound(new ProblemDetails
                {
                    Title = "Transaction Not Found",
                    Detail = result.ErrorMessage,
                    Status = StatusCodes.Status404NotFound
                });
            }

            return BadRequest(new ProblemDetails
            {
                Title = "Ingestion Failed",
                Detail = result.ErrorMessage,
                Status = StatusCodes.Status400BadRequest
            });
        }

        var response = new ObservationIngestionResponse
        {
            Success = true,
            ObservationId = result.ObservationId,
            IsDuplicate = result.IsDuplicate,
            ExistingObservationId = result.ExistingObservationId,
            PayloadHash = result.PayloadHash,
            QualifiesForTransition = result.QualifiesForTransition,
            TransitionOccurred = result.TransitionResult?.TransitionOccurred ?? false,
            NewState = result.TransitionResult?.NewState?.ToString()
        };

        return Ok(response);
    }

    private Guid GetCorrelationId()
    {
        if (Request.Headers.TryGetValue("X-Correlation-Id", out var correlationHeader) &&
            Guid.TryParse(correlationHeader.FirstOrDefault(), out var correlationId))
        {
            return correlationId;
        }

        if (Request.Headers.TryGetValue("X-KoreID", out var koreIdHeader) &&
            Guid.TryParse(koreIdHeader.FirstOrDefault(), out var koreId))
        {
            return koreId;
        }

        return new Guid(RandomNumberGenerator.GetBytes(16));
    }
}

/// <summary>
/// Request model for observation ingestion API.
/// </summary>
public class ObservationIngestionRequest
{
    /// <summary>Transaction ID to associate evidence with</summary>
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence being ingested</summary>
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Source of the evidence</summary>
    public EvidenceSource Source { get; set; }

    /// <summary>Timestamp when evidence was observed externally (optional, defaults to now)</summary>
    public DateTime? ObservedAt { get; set; }

    /// <summary>Base64-encoded payload (optional)</summary>
    public string? Payload { get; set; }

    /// <summary>Content type of the payload</summary>
    public string? ContentType { get; set; }

    /// <summary>External reference from the evidence</summary>
    public string? ExternalReference { get; set; }

    /// <summary>Additional metadata</summary>
    public Dictionary<string, object>? Metadata { get; set; }
}

/// <summary>
/// Response model for observation ingestion API.
/// </summary>
public class ObservationIngestionResponse
{
    /// <summary>Whether the ingestion was successful</summary>
    public bool Success { get; set; }

    /// <summary>ID of the created observation (if successful)</summary>
    public Guid? ObservationId { get; set; }

    /// <summary>Whether this was a duplicate</summary>
    public bool IsDuplicate { get; set; }

    /// <summary>ID of the existing observation if duplicate</summary>
    public Guid? ExistingObservationId { get; set; }

    /// <summary>SHA-256 hash of the payload</summary>
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Whether the evidence qualifies for state transition</summary>
    public bool QualifiesForTransition { get; set; }

    /// <summary>Whether a state transition occurred</summary>
    public bool TransitionOccurred { get; set; }

    /// <summary>New state if transition occurred</summary>
    public string? NewState { get; set; }
}
