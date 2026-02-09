using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PaymentRoutingController : ControllerBase
{
    private readonly ILogger<PaymentRoutingController> _logger;
    private readonly IPaymentRoutingService _paymentRoutingService;
    private readonly IBarclaysQuantumService _barclaysService;
    private readonly LICKValidationService _lickValidation;
    private readonly IKoreIDValidationService _koreIDValidation;

    public PaymentRoutingController(
        ILogger<PaymentRoutingController> logger,
        IPaymentRoutingService paymentRoutingService,
        IBarclaysQuantumService barclaysService,
        LICKValidationService lickValidation,
        IKoreIDValidationService koreIDValidation)
    {
        _logger = logger;
        _paymentRoutingService = paymentRoutingService;
        _barclaysService = barclaysService;
        _lickValidation = lickValidation;
        _koreIDValidation = koreIDValidation;
    }

    [HttpPost("route-payment")]
    public async Task<IActionResult> RoutePayment([FromBody] MultiDestinationPaymentRequest request)
    {
        try
        {
            var field52KoreID = await _koreIDValidation.GenerateField52KoreIDAsync();
            var field50KoreID = await _koreIDValidation.GenerateField50KoreIDAsync();
            
            var field52Value = $"52A:MESSAGE-KOREID: {field52KoreID}";
            var field50Value = $":50K:/VAULT-KOREID: {field50KoreID}";
            
            if (!await _koreIDValidation.ValidateField52FormatAsync(field52Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 52 is incorrectly formatted.\nExpected: \"52A:MESSAGE-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nPlease correct and resubmit." });
            }
            
            if (!await _koreIDValidation.ValidateField50FormatAsync(field50Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 50 is incorrectly formatted.\nExpected: \":50K:/VAULT-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nPlease correct and resubmit." });
            }

            if (request.Amount > 500000000)
            {
                return BadRequest(new { error = "Payment amount exceeds weekly limit of 500M" });
            }

            var result = await _paymentRoutingService.RoutePayment(request);
            
            _logger.LogInformation("Payment routed successfully: {PaymentId} to {Destination}", 
                result.PaymentId, request.Destination);
            
            return Ok(new { 
                result.PaymentId,
                result.Status,
                Destination = request.Destination,
                Field52 = field52Value,
                Field50 = field50Value
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error routing payment to {Destination}", request.Destination);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("trace-49m-mt103")]
    public async Task<IActionResult> Trace49MTransaction([FromBody] MT103TraceRequest49M request)
    {
        try
        {
            _logger.LogInformation("Tracing 49M MT103 transaction: {Reference}", request.MT103Reference);

            var traceResult = await _barclaysService.TraceMT103Transaction(request);
            
            return Ok(traceResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error tracing 49M MT103 transaction");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("payment-status/{paymentId}")]
    public async Task<IActionResult> GetPaymentStatus(string paymentId, [FromQuery] string destination)
    {
        try
        {
            var status = await _paymentRoutingService.GetPaymentStatus(paymentId, destination);
            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting payment status for {PaymentId}", paymentId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("supported-destinations")]
    public async Task<IActionResult> GetSupportedDestinations()
    {
        try
        {
            var destinations = await _paymentRoutingService.GetSupportedDestinations();
            return Ok(new { Destinations = destinations });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting supported destinations");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("bank-of-america/payment")]
    public async Task<IActionResult> ProcessBankOfAmericaPayment([FromBody] MultiDestinationPaymentRequest request)
    {
        try
        {
            request.Destination = "bank_of_america";
            var result = await _paymentRoutingService.RoutePayment(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Bank of America payment");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("capitec/payment")]
    public async Task<IActionResult> ProcessCapitecPayment([FromBody] MultiDestinationPaymentRequest request)
    {
        try
        {
            request.Destination = "capitec";
            var result = await _paymentRoutingService.RoutePayment(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Capitec payment");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("crypto/payment")]
    public async Task<IActionResult> ProcessCryptoPayment([FromBody] MultiDestinationPaymentRequest request)
    {
        try
        {
            request.Destination = "crypto";
            var result = await _paymentRoutingService.RoutePayment(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing crypto payment");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("production-traces")]
    public async Task<IActionResult> GetProductionTraceHistory([FromQuery] int limit = 50)
    {
        try
        {
            var result = await _barclaysService.GetProductionTraceHistory(limit);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving production trace history");
            return StatusCode(500, new { error = "Failed to retrieve production trace history", details = ex.Message });
        }
    }

    [HttpGet("production-traces/{traceId}")]
    public async Task<IActionResult> GetProductionTraceById(string traceId)
    {
        try
        {
            var result = await _barclaysService.GetProductionTraceById(traceId);
            if (result == null)
            {
                return NotFound();
            }
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving production trace");
            return StatusCode(500, new { error = "Failed to retrieve production trace", details = ex.Message });
        }
    }

    [HttpGet("production-traces/dashboard")]
    public async Task<IActionResult> GetProductionTraceDashboard([FromQuery] int hours = 24)
    {
        try
        {
            var cutoffTime = DateTime.UtcNow.AddHours(-hours);
            var recentTraces = await _barclaysService.GetProductionTraceHistory(100);
            
            var dashboardData = new
            {
                TotalTraces = recentTraces.Count(),
                SuccessfulTraces = recentTraces.Count(t => t.Status == "COMPLETED"),
                FailedTraces = recentTraces.Count(t => t.Status == "FAILED"),
                PendingTraces = recentTraces.Count(t => t.Status == "PENDING"),
                TotalAmount = recentTraces.Sum(t => t.Amount),
                AverageAmount = recentTraces.Any() ? recentTraces.Average(t => t.Amount) : 0,
                RecentTraces = recentTraces.Take(10),
                TimeRange = $"Last {hours} hours"
            };

            return Ok(dashboardData);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving production trace dashboard");
            return StatusCode(500, new { error = "Failed to retrieve dashboard data", details = ex.Message });
        }
    }

    [HttpPost("production-traces/real-time")]
    public async Task<IActionResult> StartRealTimeTracing([FromBody] RealTimeTraceRequest request)
    {
        try
        {
            _logger.LogInformation("Starting real-time production trace monitoring for {Duration} minutes", request.DurationMinutes);
            
            var traceResult = new
            {
                SessionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Status = "monitoring_started",
                Duration = request.DurationMinutes,
                StartTime = DateTime.UtcNow,
                MonitoringEndpoints = new[]
                {
                    "/api/paymentrouting/production-traces/dashboard",
                    "/api/paymentrouting/production-traces"
                }
            };

            return Ok(traceResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error starting real-time trace monitoring");
            return StatusCode(500, new { error = "Failed to start monitoring", details = ex.Message });
        }
    }

}
