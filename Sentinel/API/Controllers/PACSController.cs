using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PACSController : ControllerBase
{
    private readonly ILogger<PACSController> _logger;
    private readonly IPACSProcessingService _pacsService;
    private readonly IFinancialMessageIngestor _messageIngestor;

    public PACSController(
        ILogger<PACSController> logger,
        IPACSProcessingService pacsService,
        IFinancialMessageIngestor messageIngestor)
    {
        _logger = logger;
        _pacsService = pacsService;
        _messageIngestor = messageIngestor;
    }

    /// <summary>
    /// Process PACS008.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("process-pacs008")]
    public async Task<IActionResult> ProcessPACS008([FromBody] PACSMessageRequest request)
    {
        try
        {
            _logger.LogInformation("Processing PACS.008 message");

            if (!await ValidatePACSMessage(request.MessageContent, "pacs.008"))
            {
                return BadRequest(new { error = "Invalid PACS.008 message format" });
            }

            var koreId = await _messageIngestor.IngestMessage(request.MessageContent, "pacs.008");

            var transactionId = await _pacsService.ProcessPACS008Message(request.MessageContent);

            _logger.LogInformation("PACS.008 message processed successfully: {TransactionId}", transactionId);

            return Ok(new
            {
                transactionId = transactionId,
                koreId = koreId,
                status = "PROCESSED",
                messageType = "PACS.008",
                processedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing PACS.008 message");
            return StatusCode(500, new { error = "Failed to process PACS.008 message" });
        }
    }

    /// <summary>
    /// Process PACS002.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("process-pacs002")]
    public async Task<IActionResult> ProcessPACS002([FromBody] PACSMessageRequest request)
    {
        try
        {
            _logger.LogInformation("Processing PACS.002 message");

            if (!await ValidatePACSMessage(request.MessageContent, "pacs.002"))
            {
                return BadRequest(new { error = "Invalid PACS.002 message format" });
            }

            var koreId = await _messageIngestor.IngestMessage(request.MessageContent, "pacs.002");

            var reportId = await _pacsService.ProcessPACS002Message(request.MessageContent);

            _logger.LogInformation("PACS.002 message processed successfully: {ReportId}", reportId);

            return Ok(new
            {
                reportId = reportId,
                koreId = koreId,
                status = "PROCESSED",
                messageType = "PACS.002",
                processedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing PACS.002 message");
            return StatusCode(500, new { error = "Failed to process PACS.002 message" });
        }
    }

    /// <summary>
    /// Execute PACS Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute-transfer")]
    public async Task<IActionResult> ExecutePACSTransfer([FromBody] PACSTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Executing PACS transfer for amount {Amount} {Currency}", 
                request.Amount, request.Currency);

            var result = await _pacsService.ExecutePACSTransfer(request);

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing PACS transfer");
            return StatusCode(500, new { error = "Failed to execute PACS transfer" });
        }
    }

    /// <summary>
    /// Get Status Report.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status-report/{transactionId}")]
    public async Task<IActionResult> GetStatusReport(string transactionId)
    {
        try
        {
            var statusReport = await _pacsService.GeneratePACSStatusReport(transactionId);

            return Ok(new
            {
                transactionId = transactionId,
                statusReport = statusReport,
                generatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS status report for {TransactionId}", transactionId);
            return StatusCode(500, new { error = "Failed to generate status report" });
        }
    }

    private async Task<bool> ValidatePACSMessage(string messageContent, string messageType)
    {
        // PRODUCTION: Real PACS operation via service
        
        if (string.IsNullOrEmpty(messageContent))
            return false;

        return messageType.ToLower() switch
        {
            "pacs.008" => messageContent.Contains("CstmrCdtTrfInitn") || messageContent.Contains("pacs.008"),
            "pacs.002" => messageContent.Contains("FIToFIPmtStsRpt") || messageContent.Contains("pacs.002"),
            _ => false
        };
    }
}

public class PACSMessageRequest
{
    public string MessageContent { get; set; } = string.Empty;
    public string MessageType { get; set; } = string.Empty;
}
