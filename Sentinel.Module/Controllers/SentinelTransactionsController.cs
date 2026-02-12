using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Services;
using System.Security.Cryptography;

namespace Sentinel.Module.Controllers;

/// <summary>
/// REST API controller for transaction operations.
/// </summary>
[ApiController]
[Route("api/sentinel/transactions")]
[Authorize]
public class SentinelTransactionsController : ControllerBase
{
    private readonly SentinelDbContext _dbContext;
    private readonly IStateTransitionEngine _stateTransitionEngine;
    private readonly ISlaEngine _slaEngine;
    private readonly IIncidentPackService _incidentPackService;
    private readonly ILogger<SentinelTransactionsController> _logger;

    public SentinelTransactionsController(
        SentinelDbContext dbContext,
        IStateTransitionEngine stateTransitionEngine,
        ISlaEngine slaEngine,
        IIncidentPackService incidentPackService,
        ILogger<SentinelTransactionsController> logger)
    {
        _dbContext = dbContext;
        _stateTransitionEngine = stateTransitionEngine;
        _slaEngine = slaEngine;
        _incidentPackService = incidentPackService;
        _logger = logger;
    }

    /// <summary>
    /// Create a new transaction for Sentinel monitoring.
    /// </summary>
    [HttpPost]
    [ProducesResponseType(typeof(TransactionResponse), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> CreateTransaction(
        [FromBody] CreateTransactionRequest request,
        CancellationToken cancellationToken)
    {
        var correlationId = GetCorrelationId();

        // Sanitize user input for logging to prevent log injection
        var sanitizedKoreId = SanitizeForLogging(request.KoreId);
        _logger.LogInformation(
            "Creating transaction {KoreId} for Sentinel monitoring, correlation {CorrelationId}",
            sanitizedKoreId, correlationId);

        // Check for duplicate KoreId
        var existing = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.KoreId == request.KoreId, cancellationToken);

        if (existing != null)
        {
            return BadRequest(new ProblemDetails
            {
                Title = "Duplicate KoreId",
                Detail = $"Transaction with KoreId {request.KoreId} already exists",
                Status = StatusCodes.Status400BadRequest
            });
        }

        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = request.KoreId,
            Amount = request.Amount,
            Currency = request.Currency,
            RailType = request.RailType,
            Direction = request.Direction,
            ExternalPrimaryReference = request.ExternalPrimaryReference,
            CurrentState = TransactionState.CREATED,
            StateVersion = 1,
            CorrelationId = correlationId,
            Counterparty = request.Counterparty,
            BeneficiaryName = request.BeneficiaryName,
            BeneficiaryAccount = request.BeneficiaryAccount,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);

        // Create initial state transition
        var initialTransition = new TransactionStateTransition
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            FromState = TransactionState.CREATED,
            ToState = TransactionState.CREATED,
            StateVersion = 1,
            Trigger = "TRANSACTION_CREATED",
            Actor = "SENTINEL_API",
            TransitionedAt = DateTime.UtcNow,
            CorrelationId = correlationId,
            RecordHash = ComputeHash($"{transaction.Id}|CREATED|1|{DateTime.UtcNow:O}"),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.StateTransitions.Add(initialTransition);

        // Create TRANSACTION_CREATED event
        var createdEvent = new SentinelEvent
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EventType = SentinelEventType.TRANSACTION_CREATED,
            Severity = Severity.INFO,
            OccurredAt = DateTime.UtcNow,
            Description = $"Transaction {request.KoreId} created for Sentinel monitoring",
            Actor = "SENTINEL_API",
            CorrelationId = correlationId,
            KoreId = request.KoreId,
            NewState = TransactionState.CREATED,
            EventHash = ComputeHash($"{transaction.Id}|TRANSACTION_CREATED|{DateTime.UtcNow:O}"),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.SentinelEvents.Add(createdEvent);

        await _dbContext.SaveChangesAsync(cancellationToken);

        // Create expected evidence based on rail type
        await _slaEngine.CreateExpectedEvidenceAsync(transaction.Id, request.RailType, cancellationToken);

        var response = MapToResponse(transaction);
        return CreatedAtAction(nameof(GetTransaction), new { id = transaction.Id }, response);
    }

    /// <summary>
    /// Get a transaction by ID.
    /// </summary>
    [HttpGet("{id:guid}")]
    [ProducesResponseType(typeof(TransactionResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetTransaction(Guid id, CancellationToken cancellationToken)
    {
        var transaction = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);

        if (transaction == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Transaction Not Found",
                Detail = $"Transaction {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        return Ok(MapToResponse(transaction));
    }

    /// <summary>
    /// Get transaction timeline (state transitions and events).
    /// </summary>
    [HttpGet("{id:guid}/timeline")]
    [ProducesResponseType(typeof(TransactionTimelineResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetTimeline(Guid id, CancellationToken cancellationToken)
    {
        var transaction = await _dbContext.Transactions
            .Include(t => t.StateTransitions)
            .Include(t => t.SentinelEvents)
            .Include(t => t.ExternalObservations)
            .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);

        if (transaction == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Transaction Not Found",
                Detail = $"Transaction {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        var response = new TransactionTimelineResponse
        {
            TransactionId = transaction.Id,
            KoreId = transaction.KoreId,
            CurrentState = transaction.CurrentState.ToString(),
            StateVersion = transaction.StateVersion,
            StateTransitions = transaction.StateTransitions
                .OrderBy(t => t.TransitionedAt)
                .Select(t => new StateTransitionEntry
                {
                    Id = t.Id,
                    FromState = t.FromState.ToString(),
                    ToState = t.ToState.ToString(),
                    Trigger = t.Trigger,
                    TransitionedAt = t.TransitionedAt,
                    EvidenceId = t.EvidenceId
                }).ToList(),
            Events = transaction.SentinelEvents
                .OrderBy(e => e.OccurredAt)
                .Select(e => new EventEntry
                {
                    Id = e.Id,
                    EventType = e.EventType.ToString(),
                    Severity = e.Severity.ToString(),
                    Description = e.Description,
                    OccurredAt = e.OccurredAt
                }).ToList(),
            Observations = transaction.ExternalObservations
                .OrderBy(o => o.ObservedAt)
                .Select(o => new ObservationEntry
                {
                    Id = o.Id,
                    EvidenceType = o.EvidenceType.ToString(),
                    Source = o.Source.ToString(),
                    ObservedAt = o.ObservedAt,
                    PayloadHash = o.PayloadHash,
                    QualifiesForTransition = o.QualifiesForTransition
                }).ToList()
        };

        return Ok(response);
    }

    /// <summary>
    /// Evaluate a transaction for state transitions.
    /// </summary>
    [HttpPost("{id:guid}/evaluate")]
    [ProducesResponseType(typeof(EvaluationResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> EvaluateTransaction(Guid id, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Evaluating transaction {TransactionId}", id);

        var result = await _stateTransitionEngine.EvaluateTransactionAsync(id, cancellationToken);

        if (result.ErrorMessage?.Contains("not found") == true)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Transaction Not Found",
                Detail = result.ErrorMessage,
                Status = StatusCodes.Status404NotFound
            });
        }

        return Ok(new EvaluationResponse
        {
            TransitionOccurred = result.TransitionOccurred,
            PreviousState = result.PreviousState?.ToString(),
            NewState = result.NewState?.ToString(),
            TransitionId = result.TransitionId,
            Trigger = result.Trigger
        });
    }

    /// <summary>
    /// Generate an incident pack for a transaction.
    /// </summary>
    [HttpPost("{id:guid}/incident-pack")]
    [ProducesResponseType(typeof(IncidentPackResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GenerateIncidentPack(
        Guid id,
        [FromQuery] int? tier,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating incident pack for transaction {TransactionId}", id);

        var transaction = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);

        if (transaction == null)
        {
            return NotFound(new ProblemDetails
            {
                Title = "Transaction Not Found",
                Detail = $"Transaction {id} not found",
                Status = StatusCodes.Status404NotFound
            });
        }

        var escalationTier = tier ?? transaction.EscalationTier;
        var pack = await _incidentPackService.GenerateIncidentPackAsync(id, escalationTier, cancellationToken);

        return Ok(new IncidentPackResponse
        {
            PackId = pack.Id,
            TransactionId = pack.TransactionId,
            PackType = pack.PackType,
            EscalationTier = pack.EscalationTier,
            GeneratedAt = pack.GeneratedAt,
            PackHash = pack.PackHash,
            HasPdf = pack.PdfContent != null,
            PdfSizeBytes = pack.PdfSizeBytes
        });
    }

    private TransactionResponse MapToResponse(SentinelTransaction transaction)
    {
        return new TransactionResponse
        {
            Id = transaction.Id,
            KoreId = transaction.KoreId,
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            RailType = transaction.RailType.ToString(),
            Direction = transaction.Direction.ToString(),
            ExternalPrimaryReference = transaction.ExternalPrimaryReference,
            CurrentState = transaction.CurrentState.ToString(),
            StateVersion = transaction.StateVersion,
            EscalationTier = transaction.EscalationTier,
            IsFrozen = transaction.IsFrozen,
            Counterparty = transaction.Counterparty,
            BeneficiaryName = transaction.BeneficiaryName,
            BeneficiaryAccount = transaction.BeneficiaryAccount,
            CreatedAt = transaction.CreatedAt,
            UpdatedAt = transaction.UpdatedAt
        };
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

    private string ComputeHash(string data)
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var hashBytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    /// <summary>
    /// Sanitizes user input for safe logging to prevent log injection attacks.
    /// Removes newlines, carriage returns, and other control characters.
    /// </summary>
    private static string SanitizeForLogging(string? input)
    {
        if (string.IsNullOrEmpty(input))
        {
            return "[empty]";
        }

        // Remove control characters and limit length to prevent log flooding
        var sanitized = new string(input
            .Where(c => !char.IsControl(c))
            .Take(100)
            .ToArray());

        return string.IsNullOrEmpty(sanitized) ? "[invalid]" : sanitized;
    }
}

// Request/Response models
public class CreateTransactionRequest
{
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public RailType RailType { get; set; }
    public TransactionDirection Direction { get; set; }
    public string? ExternalPrimaryReference { get; set; }
    public string? Counterparty { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
}

public class TransactionResponse
{
    public Guid Id { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string RailType { get; set; } = string.Empty;
    public string Direction { get; set; } = string.Empty;
    public string? ExternalPrimaryReference { get; set; }
    public string CurrentState { get; set; } = string.Empty;
    public int StateVersion { get; set; }
    public int EscalationTier { get; set; }
    public bool IsFrozen { get; set; }
    public string? Counterparty { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime? UpdatedAt { get; set; }
}

public class TransactionTimelineResponse
{
    public Guid TransactionId { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string CurrentState { get; set; } = string.Empty;
    public int StateVersion { get; set; }
    public List<StateTransitionEntry> StateTransitions { get; set; } = new();
    public List<EventEntry> Events { get; set; } = new();
    public List<ObservationEntry> Observations { get; set; } = new();
}

public class StateTransitionEntry
{
    public Guid Id { get; set; }
    public string FromState { get; set; } = string.Empty;
    public string ToState { get; set; } = string.Empty;
    public string? Trigger { get; set; }
    public DateTime TransitionedAt { get; set; }
    public Guid? EvidenceId { get; set; }
}

public class EventEntry
{
    public Guid Id { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string? Description { get; set; }
    public DateTime OccurredAt { get; set; }
}

public class ObservationEntry
{
    public Guid Id { get; set; }
    public string EvidenceType { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public DateTime ObservedAt { get; set; }
    public string PayloadHash { get; set; } = string.Empty;
    public bool QualifiesForTransition { get; set; }
}

public class EvaluationResponse
{
    public bool TransitionOccurred { get; set; }
    public string? PreviousState { get; set; }
    public string? NewState { get; set; }
    public Guid? TransitionId { get; set; }
    public string? Trigger { get; set; }
}

public class IncidentPackResponse
{
    public Guid PackId { get; set; }
    public Guid TransactionId { get; set; }
    public string PackType { get; set; } = string.Empty;
    public int EscalationTier { get; set; }
    public DateTime GeneratedAt { get; set; }
    public string PackHash { get; set; } = string.Empty;
    public bool HasPdf { get; set; }
    public long? PdfSizeBytes { get; set; }
}
