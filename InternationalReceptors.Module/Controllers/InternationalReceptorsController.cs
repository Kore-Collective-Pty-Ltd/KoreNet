using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using InternationalReceptors.Module.Models;
using InternationalReceptors.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Controllers;

[ApiController]
[Route("api/international-receptors")]
[Produces("application/json")]
public class InternationalReceptorsController : ControllerBase
{
    private readonly ILogger<InternationalReceptorsController> _logger;
    private readonly IInboundFundReceptorService _inboundService;
    private readonly IOutboundFundReceptorService _outboundService;
    private readonly IDebitedDeliveryService _debitDelivery;
    private readonly IReceptorPortManagerService _portManager;

    public InternationalReceptorsController(
        ILogger<InternationalReceptorsController> logger,
        IInboundFundReceptorService inboundService,
        IOutboundFundReceptorService outboundService,
        IDebitedDeliveryService debitDelivery,
        IReceptorPortManagerService portManager)
    {
        _logger = logger;
        _inboundService = inboundService;
        _outboundService = outboundService;
        _debitDelivery = debitDelivery;
        _portManager = portManager;
    }

    /// <summary>
    /// Get Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status")]
    [ProducesResponseType(typeof(ReceptorStatusResponse), 200)]
    public async Task<IActionResult> GetStatus()
    {
        var status = await _portManager.GetStatusAsync();
        return Ok(status);
    }

    /// <summary>
    /// Get Ports.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("ports")]
    [ProducesResponseType(typeof(List<ReceptorPortConfig>), 200)]
    public IActionResult GetPorts([FromQuery] string? direction = null)
    {
        List<ReceptorPortConfig> ports;
        if (string.Equals(direction, "inbound", StringComparison.OrdinalIgnoreCase))
            ports = _portManager.GetInboundPorts();
        else if (string.Equals(direction, "outbound", StringComparison.OrdinalIgnoreCase))
            ports = _portManager.GetOutboundPorts();
        else
            ports = _portManager.GetActivePorts();

        return Ok(ports);
    }

    /// <summary>
    /// Process Inbound Signal.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("inbound/signal")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessInboundSignal([FromBody] InternationalFundSignal signal)
    {
        if (signal == null)
            return BadRequest(new { error = "Signal cannot be null" });

        if (string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        signal.Direction = ReceptorDirection.INBOUND;

        _logger.LogInformation(
            "Inbound signal received: KoreId={KoreId}, Rail={Rail}, Amount={Amount} {Currency}",
            signal.KoreId, signal.Rail, signal.Amount, signal.Currency);

        var result = await _inboundService.ProcessInboundSignalAsync(signal);

        if (!result.Success)
            return BadRequest(result);

        return Ok(result);
    }

    /// <summary>
    /// Process Swift Inbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("inbound/swift")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessSwiftInbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _inboundService.ProcessMT103ReceivedAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Process Sepa Inbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("inbound/sepa")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessSepaInbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _inboundService.ProcessSepaInboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Process Fedwire Inbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("inbound/fedwire")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessFedwireInbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _inboundService.ProcessFedwireInboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Process Blockchain Inbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("inbound/blockchain")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessBlockchainInbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _inboundService.ProcessBlockchainInboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Process Outbound Signal.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("outbound/signal")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessOutboundSignal([FromBody] InternationalFundSignal signal)
    {
        if (signal == null)
            return BadRequest(new { error = "Signal cannot be null" });

        if (string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        signal.Direction = ReceptorDirection.OUTBOUND;

        _logger.LogInformation(
            "Outbound signal received: KoreId={KoreId}, Rail={Rail}, Amount={Amount} {Currency}",
            signal.KoreId, signal.Rail, signal.Amount, signal.Currency);

        var result = await _outboundService.ProcessOutboundSignalAsync(signal);

        if (!result.Success)
            return BadRequest(result);

        return Ok(result);
    }

    /// <summary>
    /// Dispatch Swift Outbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("outbound/swift")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> DispatchSwiftOutbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _outboundService.DispatchSwiftOutboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Dispatch Sepa Outbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("outbound/sepa")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> DispatchSepaOutbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _outboundService.DispatchSepaOutboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Dispatch Fedwire Outbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("outbound/fedwire")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> DispatchFedwireOutbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _outboundService.DispatchFedwireOutboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Dispatch Blockchain Outbound.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("outbound/blockchain")]
    [ProducesResponseType(typeof(ReceptorProcessingResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> DispatchBlockchainOutbound([FromBody] InternationalFundSignal signal)
    {
        if (signal == null || string.IsNullOrEmpty(signal.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        var result = await _outboundService.DispatchBlockchainOutboundAsync(signal);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Execute Debit Delivery.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("debit-delivery")]
    [ProducesResponseType(typeof(DebitDeliveryResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ExecuteDebitDelivery([FromBody] DebitDeliveryRequest request)
    {
        if (request == null)
            return BadRequest(new { error = "Request cannot be null" });

        if (string.IsNullOrEmpty(request.KoreId))
            return BadRequest(new { error = "KoreId is required" });

        if (string.IsNullOrEmpty(request.CreditAccount))
            return BadRequest(new { error = "CreditAccount is required" });

        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be greater than zero" });

        var result = await _debitDelivery.ExecuteDebitDeliveryAsync(request);
        return Ok(result);
    }

    /// <summary>
    /// Get Debit Delivery Status.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("debit-delivery/{koreId}/status")]
    [ProducesResponseType(typeof(DebitDeliveryResult), 200)]
    public async Task<IActionResult> GetDebitDeliveryStatus(string koreId)
    {
        var result = await _debitDelivery.GetDeliveryStatusAsync(koreId);
        return Ok(result);
    }

    /// <summary>
    /// Retry Debit Delivery.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <param name="debitReference">The debitReference parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("debit-delivery/{koreId}/retry")]
    [ProducesResponseType(typeof(DebitDeliveryResult), 200)]
    public async Task<IActionResult> RetryDebitDelivery(string koreId, [FromQuery] string debitReference)
    {
        var result = await _debitDelivery.RetryDebitDeliveryAsync(koreId, debitReference);
        return Ok(result);
    }

    /// <summary>
    /// Process Bulk Inbound.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("bulk/inbound")]
    [ProducesResponseType(typeof(BulkReceptorResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessBulkInbound([FromBody] BulkReceptorRequest request)
    {
        if (request == null || request.Signals.Count == 0)
            return BadRequest(new { error = "At least one signal is required" });

        var batchId = request.BatchId ?? Guid.NewGuid().ToString("N");
        var results = new List<ReceptorProcessingResult>();
        var successCount = 0;

        foreach (var signal in request.Signals)
        {
            signal.Direction = ReceptorDirection.INBOUND;
            var result = await _inboundService.ProcessInboundSignalAsync(signal);
            results.Add(result);
            if (result.Success) successCount++;
        }

        return Ok(new BulkReceptorResponse
        {
            Success = true,
            BatchId = batchId,
            TotalProcessed = results.Count,
            SuccessCount = successCount,
            FailureCount = results.Count - successCount,
            Results = results
        });
    }

    /// <summary>
    /// Process Bulk Outbound.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("bulk/outbound")]
    [ProducesResponseType(typeof(BulkReceptorResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ProcessBulkOutbound([FromBody] BulkReceptorRequest request)
    {
        if (request == null || request.Signals.Count == 0)
            return BadRequest(new { error = "At least one signal is required" });

        var batchId = request.BatchId ?? Guid.NewGuid().ToString("N");
        var results = new List<ReceptorProcessingResult>();
        var successCount = 0;

        foreach (var signal in request.Signals)
        {
            signal.Direction = ReceptorDirection.OUTBOUND;
            var result = await _outboundService.ProcessOutboundSignalAsync(signal);
            results.Add(result);
            if (result.Success) successCount++;
        }

        return Ok(new BulkReceptorResponse
        {
            Success = true,
            BatchId = batchId,
            TotalProcessed = results.Count,
            SuccessCount = successCount,
            FailureCount = results.Count - successCount,
            Results = results
        });
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    [ProducesResponseType(200)]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "international-receptors",
            version = "77.7.7",
            timestamp = DateTime.UtcNow
        });
    }
}
