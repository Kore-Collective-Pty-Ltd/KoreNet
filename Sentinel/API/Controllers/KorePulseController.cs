using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class KorePulseController : ControllerBase
{
    private readonly IFinancialMessageIngestor _ingestor;
    private readonly ILogger<KorePulseController> _logger;

    public KorePulseController(IFinancialMessageIngestor ingestor, ILogger<KorePulseController> logger)
    {
        _ingestor = ingestor;
        _logger = logger;
    }

    [HttpGet("traces")]
    public async Task<IActionResult> GetTraces([FromQuery] DateTime? from, [FromQuery] DateTime? to)
    {
        try
        {
            var messages = await _ingestor.GetMessages(from ?? DateTime.UtcNow.AddDays(-7), to ?? DateTime.UtcNow);
            return Ok(messages);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving traces");
            return StatusCode(500, new { error = "Trace retrieval failed" });
        }
    }

    [HttpGet("mt103")]
    public async Task<IActionResult> GetMT103Messages([FromQuery] DateTime? from, [FromQuery] DateTime? to)
    {
        try
        {
            var messages = await _ingestor.GetMessages(from ?? DateTime.UtcNow.AddDays(-7), to ?? DateTime.UtcNow);
            var mt103Messages = messages.Where(m => m.Format.ToUpper() == "SWIFT" || m.Format.ToUpper() == "MT103");
            return Ok(mt103Messages);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving MT103 messages");
            return StatusCode(500, new { error = "MT103 retrieval failed" });
        }
    }

    [HttpPost("ingest")]
    public async Task<IActionResult> IngestMessage([FromBody] IngestRequest request)
    {
        try
        {
            var koreId = await _ingestor.IngestMessage(request.Content, request.Format);
            return Ok(new { KoreId = koreId, Status = "Ingested" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error ingesting message");
            return StatusCode(500, new { error = "Message ingestion failed" });
        }
    }

    [HttpPost("report")]
    public async Task<IActionResult> GenerateReport([FromBody] ReportRequest request)
    {
        try
        {
            var report = await _ingestor.GenerateReport(request.Criteria);
            return Ok(report);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating report");
            return StatusCode(500, new { error = "Report generation failed" });
        }
    }
}

public class IngestRequest
{
    public string Content { get; set; } = string.Empty;
    public string Format { get; set; } = string.Empty;
}

public class ReportRequest
{
    public string ReportType { get; set; } = "";
    public DateTime? PeriodStart { get; set; }
    public DateTime? PeriodEnd { get; set; }
    public string ReportType { get; set; } = "";
    public DateTime? PeriodStart { get; set; }
    public DateTime? PeriodEnd { get; set; }
    public string Criteria { get; set; } = string.Empty;
}
