using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace KoreNet.API.Handlers.Sentinel;

/// <summary>
/// Sentinel Force Clear API Controller - Gateway-only exposure
/// All business logic is delegated to internal Sentinel.Service via gRPC
/// </summary>
[ApiController]
[Route("api/v1/sentinel")]
[Authorize]
public class SentinelController : ControllerBase
{
    private readonly ILogger<SentinelController> _logger;
    private readonly IConfiguration _configuration;
    private readonly ISentinelGrpcClient _sentinelClient;
    private readonly HttpClient _httpClient;

    public SentinelController(
        ILogger<SentinelController> logger,
        IConfiguration configuration,
        ISentinelGrpcClient sentinelClient,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _sentinelClient = sentinelClient;
        _httpClient = httpClientFactory.CreateClient("ServiceBus");
    }

    /// <summary>
    /// POST /sentinel/funds/event
    /// Validate and publish fund event to Service Bus topic bank.funds.events
    /// Returns 202 Accepted + correlationId
    /// </summary>
    [HttpPost("funds/event")]
    [ProducesResponseType(typeof(EventAcceptedResponse), 202)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> PublishFundEvent([FromBody] FundEventRequest request)
    {
        _logger.LogInformation("Received fund event for bank {BankName}, account {AccountNumber}", request.BankName, request.AccountNumber);

        try
        {
            // Validate request
            var validationResult = ValidateFundEventRequest(request);
            if (!validationResult.IsValid)
            {
                return BadRequest(new ErrorResponse { Message = validationResult.ErrorMessage });
            }

            // Generate correlation ID
            var correlationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

            // Publish to Service Bus via internal API
            var published = await PublishToServiceBusAsync("bank.funds.events", request, correlationId);
            if (!published)
            {
                _logger.LogWarning("Failed to publish fund event to Service Bus, falling back to direct evaluation");
                // Fall back to direct evaluation
                var result = await _sentinelClient.EvaluateAsync(request, correlationId);
                return Accepted(new EventAcceptedResponse
                {
                    CorrelationId = correlationId,
                    Message = "Fund event evaluated directly (Service Bus unavailable)",
                    DecisionId = result.DecisionId
                });
            }

            return Accepted(new EventAcceptedResponse
            {
                CorrelationId = correlationId,
                Message = "Fund event accepted for processing"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error publishing fund event");
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// POST /sentinel/ledger/signal
    /// Publish ledger signal to Service Bus topic bank.ledger.signals
    /// Returns 202 Accepted + correlationId
    /// </summary>
    [HttpPost("ledger/signal")]
    [ProducesResponseType(typeof(EventAcceptedResponse), 202)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> PublishLedgerSignal([FromBody] LedgerSignalRequest request)
    {
        _logger.LogInformation("Received ledger signal for bank {BankName}, type {SignalType}", request.BankName, request.SignalType);

        try
        {
            // Validate request
            if (string.IsNullOrEmpty(request.BankName) || string.IsNullOrEmpty(request.SignalType))
            {
                return BadRequest(new ErrorResponse { Message = "BankName and SignalType are required" });
            }

            // Generate correlation ID
            var correlationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

            // Publish to Service Bus
            var published = await PublishToServiceBusAsync("bank.ledger.signals", request, correlationId);
            if (!published)
            {
                return StatusCode(503, new ErrorResponse { Message = "Service Bus unavailable" });
            }

            return Accepted(new EventAcceptedResponse
            {
                CorrelationId = correlationId,
                Message = "Ledger signal accepted for processing"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error publishing ledger signal");
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// POST /sentinel/evaluate
    /// Direct evaluate path for urgent cases - calls Sentinel gRPC Evaluate
    /// Returns Decision JSON
    /// </summary>
    [HttpPost("evaluate")]
    [ProducesResponseType(typeof(EvaluateResponse), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> Evaluate([FromBody] FundEventRequest request)
    {
        _logger.LogInformation("Direct evaluation request for bank {BankName}, account {AccountNumber}", request.BankName, request.AccountNumber);

        try
        {
            // Validate request
            var validationResult = ValidateFundEventRequest(request);
            if (!validationResult.IsValid)
            {
                return BadRequest(new ErrorResponse { Message = validationResult.ErrorMessage });
            }

            // Generate correlation ID
            var correlationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

            // Call Sentinel gRPC service directly
            var result = await _sentinelClient.EvaluateAsync(request, correlationId);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in direct evaluation");
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// GET /sentinel/decisions/{decisionId}
    /// Read decision from Cosmos DB (Decisions container)
    /// Returns decision + evidence refs
    /// </summary>
    [HttpGet("decisions/{decisionId}")]
    [ProducesResponseType(typeof(DecisionResponse), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 404)]
    public async Task<IActionResult> GetDecision(string decisionId)
    {
        _logger.LogInformation("Getting decision {DecisionId}", decisionId);

        try
        {
            var decision = await _sentinelClient.GetDecisionAsync(decisionId);

            if (decision == null)
            {
                return NotFound(new ErrorResponse { Message = $"Decision not found: {decisionId}" });
            }

            return Ok(decision);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting decision {DecisionId}", decisionId);
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// POST /sentinel/evidence/package
    /// Request evidence packaging (only after Sentinel approval)
    /// Returns regulator-ready evidence package
    /// </summary>
    [HttpPost("evidence/package")]
    [ProducesResponseType(typeof(EvidencePackageResponse), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> PackageEvidence([FromBody] PackageEvidenceRequest request)
    {
        _logger.LogInformation("Packaging evidence for decision {DecisionId}", request.DecisionId);

        try
        {
            if (string.IsNullOrEmpty(request.DecisionId))
            {
                return BadRequest(new ErrorResponse { Message = "DecisionId is required" });
            }

            // Call Sentinel gRPC service
            var package = await _sentinelClient.PackageEvidenceAsync(
                request.DecisionId,
                request.IncludePdfLayout,
                request.IncludeZip);

            return Ok(package);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error packaging evidence for decision {DecisionId}", request.DecisionId);
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// POST /sentinel/clearance/dispatch
    /// Dispatch clearance commands to bank adapters
    /// Requires LICK signature and user approval
    /// </summary>
    [HttpPost("clearance/dispatch")]
    [ProducesResponseType(typeof(ClearanceResponse), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> DispatchClearance([FromBody] DispatchClearanceRequest request)
    {
        _logger.LogInformation("Dispatching clearance for decision {DecisionId}", request.DecisionId);

        try
        {
            // Validate request
            if (string.IsNullOrEmpty(request.DecisionId))
            {
                return BadRequest(new ErrorResponse { Message = "DecisionId is required" });
            }

            if (string.IsNullOrEmpty(request.LickSignature))
            {
                return BadRequest(new ErrorResponse { Message = "LICK signature is required for clearance" });
            }

            if (string.IsNullOrEmpty(request.UserApprovalId))
            {
                return BadRequest(new ErrorResponse { Message = "User approval is required for clearance" });
            }

            // Call Sentinel gRPC service
            var result = await _sentinelClient.DispatchClearanceAsync(request);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error dispatching clearance for decision {DecisionId}", request.DecisionId);
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// GET /sentinel/merkle-root
    /// Get merkle root for a time period
    /// </summary>
    [HttpGet("merkle-root")]
    [ProducesResponseType(typeof(MerkleRootResponse), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 404)]
    public async Task<IActionResult> GetMerkleRoot([FromQuery] DateTime? periodStart, [FromQuery] DateTime? periodEnd)
    {
        _logger.LogInformation("Getting merkle root for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);

        try
        {
            var start = periodStart ?? DateTime.UtcNow.AddHours(-1);
            var end = periodEnd ?? DateTime.UtcNow;

            var merkleRoot = await _sentinelClient.GetMerkleRootAsync(start, end);

            if (merkleRoot == null)
            {
                return NotFound(new ErrorResponse { Message = "Merkle root not found for the specified period" });
            }

            return Ok(merkleRoot);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting merkle root");
            return StatusCode(500, new ErrorResponse { Message = "Internal server error" });
        }
    }

    /// <summary>
    /// GET /sentinel/health
    /// Health check endpoint
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(HealthResponse), 200)]
    public IActionResult Health()
    {
        return Ok(new HealthResponse
        {
            Status = "healthy",
            Timestamp = DateTime.UtcNow,
            Version = "7.7.7"
        });
    }

    private ValidationResult ValidateFundEventRequest(FundEventRequest request)
    {
        if (string.IsNullOrEmpty(request.BankName))
            return new ValidationResult { IsValid = false, ErrorMessage = "BankName is required" };

        if (string.IsNullOrEmpty(request.AccountNumber))
            return new ValidationResult { IsValid = false, ErrorMessage = "AccountNumber is required" };

        return new ValidationResult { IsValid = true };
    }

    private async Task<bool> PublishToServiceBusAsync(string topic, object message, string correlationId)
    {
        try
        {
            var serviceBusEndpoint = _configuration["ServiceBus:HttpEndpoint"];
            if (string.IsNullOrEmpty(serviceBusEndpoint))
            {
                _logger.LogWarning("Service Bus HTTP endpoint not configured");
                return false;
            }

            var json = JsonSerializer.Serialize(new
            {
                topic,
                message,
                correlationId,
                timestamp = DateTime.UtcNow
            });

            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync($"{serviceBusEndpoint}/publish", content);

            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error publishing to Service Bus topic {Topic}", topic);
            return false;
        }
    }
}

// DTOs
public class FundEventRequest
{
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
    public string BankName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountType { get; set; } = "CURRENT";
    public string KoreId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string Trn { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public bool InternalLedgerRecognition { get; set; }
    public bool CustomerVisible { get; set; }
    public bool Posted { get; set; }
    public bool Spendable { get; set; }
    public bool RestrictionFlag { get; set; }
    public string RestrictionReason { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool LegalBasisDocumented { get; set; }
    public int RestrictionAppliedAcrossUnrelatedAccounts { get; set; }
    public int RestrictionAppliedAcrossCustodians { get; set; }
    public DateTime? InternalRecognitionTime { get; set; }
    public DateTime? PostingTime { get; set; }
    public string SignalType { get; set; } = "FUND_EVENT";
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class LedgerSignalRequest
{
    public string SignalId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
    public string BankName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string SignalType { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string Trn { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class PackageEvidenceRequest
{
    public string DecisionId { get; set; } = string.Empty;
    public bool IncludePdfLayout { get; set; } = true;
    public bool IncludeZip { get; set; } = true;
}

public class DispatchClearanceRequest
{
    public string DecisionId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public List<string> Actions { get; set; } = new();
    public string LickSignature { get; set; } = string.Empty;
    public string UserApprovalId { get; set; } = string.Empty;
}

public class EventAcceptedResponse
{
    public string CorrelationId { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public string? DecisionId { get; set; }
}

public class EvaluateResponse
{
    public bool Success { get; set; }
    public string DecisionId { get; set; } = string.Empty;
    public string Classification { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public string FundStatus { get; set; } = string.Empty;
    public List<string> TriggeredRules { get; set; } = new();
    public List<string> RequiredActions { get; set; } = new();
    public string EvidenceHash { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
}

public class DecisionResponse
{
    public string DecisionId { get; set; } = string.Empty;
    public string EventId { get; set; } = string.Empty;
    public string Classification { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public string FundStatus { get; set; } = string.Empty;
    public string? ClearanceId { get; set; }
    public List<string> TriggeredRules { get; set; } = new();
    public List<string> EvidenceIds { get; set; } = new();
    public DateTime CreatedAt { get; set; }
    public DateTime UpdatedAt { get; set; }
}

public class EvidencePackageResponse
{
    public string PackageId { get; set; } = string.Empty;
    public string PackageHash { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public int EvidenceCount { get; set; }
    public byte[]? JsonContent { get; set; }
    public byte[]? PdfLayoutJson { get; set; }
    public byte[]? ZipContent { get; set; }
}

public class ClearanceResponse
{
    public bool Success { get; set; }
    public string ClearanceId { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public List<ActionResultDto> ActionResults { get; set; } = new();
    public RefusalRecordDto? RefusalRecord { get; set; }
    public string? ErrorMessage { get; set; }
}

public class ActionResultDto
{
    public string Action { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string AdapterAck { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
}

public class RefusalRecordDto
{
    public string RefusalId { get; set; } = string.Empty;
    public string DecisionMaker { get; set; } = string.Empty;
    public string Department { get; set; } = string.Empty;
    public string LegalBasisCitation { get; set; } = string.Empty;
    public string Duration { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public bool RegulatoryEscalationReady { get; set; }
    public DateTime RefusedAt { get; set; }
}

public class MerkleRootResponse
{
    public string MerkleRoot { get; set; } = string.Empty;
    public int EvidenceCount { get; set; }
    public DateTime PeriodStart { get; set; }
    public DateTime PeriodEnd { get; set; }
}

public class HealthResponse
{
    public string Status { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Version { get; set; } = string.Empty;
}

public class ErrorResponse
{
    public string Message { get; set; } = string.Empty;
}

public class ValidationResult
{
    public bool IsValid { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}
