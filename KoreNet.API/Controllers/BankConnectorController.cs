using KoreNet.API.Helpers;
using KoreNet.API.Services;
using KoreNet.API.Services.BankConnector;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Bank connector document retrieval (FastAPI-compatible paths under /api/bankconnector).
/// </summary>
[ApiController]
[Route("api/bankconnector")]
public sealed class BankConnectorController : ControllerBase
{
    private readonly IBankDocumentationService _bankDocService;
    private readonly ILogger<BankConnectorController> _logger;

    public BankConnectorController(
        IBankDocumentationService bankDocService,
        ILogger<BankConnectorController> logger)
    {
        _bankDocService = bankDocService;
        _logger = logger;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health(CancellationToken ct)
    {
        var doc = await _bankDocService.GetHealthAsync(ct);
        var success = doc is System.Collections.IDictionary map && map.Contains("success")
            ? Convert.ToBoolean(map["success"])
            : true;

        return Ok(new
        {
            success,
            service = "bankconnector",
            status = success ? "OPERATIONAL" : "DEGRADED",
            bankDocumentation = doc,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("readiness")]
    [AllowAnonymous]
    public async Task<IActionResult> Readiness(CancellationToken ct)
    {
        var health = await Health(ct);
        if (health is ObjectResult obj && obj.StatusCode is int code && code >= 400)
            return StatusCode(503, obj.Value);

        var value = health is OkObjectResult ok ? ok.Value : null;
        return Ok(new { ready = true, value });
    }

    [HttpPost("{bankCode}/documents/{docType}/raw")]
    [Authorize]
    public Task<IActionResult> DocumentRaw(string bankCode, string docType, [FromBody] BankConnectorDocumentRequest request, CancellationToken ct) =>
        GenerateDocument(bankCode, docType, request, ct);

    [HttpPost("{bankCode}/documents/{docType}/branded-pdf")]
    [Authorize]
    public Task<IActionResult> DocumentBrandedPdf(string bankCode, string docType, [FromBody] BankConnectorDocumentRequest request, CancellationToken ct) =>
        GenerateDocument(bankCode, docType, request, ct);

    [HttpGet("payments/v1/{reference}/proof-of-payment")]
    [AllowAnonymous]
    public Task<IActionResult> GetPopByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "pop", ct);

    [HttpGet("payments/v1/{reference}/deposit-slip")]
    [AllowAnonymous]
    public Task<IActionResult> GetDepositByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "deposit-slip", ct);

    [HttpGet("payments/v1/{reference}/wire-confirmation")]
    [AllowAnonymous]
    public Task<IActionResult> GetWireByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "wire-confirmation", ct);

    [HttpGet("swift/v1/messages/{reference}/mt103-confirmation")]
    [AllowAnonymous]
    public Task<IActionResult> GetMt103ByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "mt103-confirmation", ct);

    [HttpGet("swift/v1/messages/{reference}/swift-screen")]
    [AllowAnonymous]
    public Task<IActionResult> GetSwiftScreenByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "blackscreen", ct);

    [HttpGet("swift/v1/messages/{reference}/mt910")]
    [AllowAnonymous]
    public Task<IActionResult> GetMt910ByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "wire-confirmation", ct);

    [HttpGet("accounts/v1/{reference}/statement-extract")]
    [AllowAnonymous]
    public Task<IActionResult> GetStatementByReference(string reference, CancellationToken ct) =>
        GetByReference(reference, "release-notes", ct);

    private async Task<IActionResult> GetByReference(string reference, string operation, CancellationToken ct)
    {
        try
        {
            var parameters = BankConnectorDocumentResolver.ResolveReferenceParams(
                reference,
                Request.Query["bankBrand"].FirstOrDefault(),
                Request.Query["transactionId"].FirstOrDefault(),
                Request.Query.TryGetValue("amount", out var amountStr) && decimal.TryParse(amountStr, out var amount) ? amount : null,
                Request.Query["currency"].FirstOrDefault(),
                Request.Query["uetr"].FirstOrDefault());

            return await ExecuteAndReturn(operation, parameters, ct);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { success = false, error = ex.Message });
        }
    }

    private async Task<IActionResult> GenerateDocument(
        string bankCode,
        string docType,
        BankConnectorDocumentRequest request,
        CancellationToken ct)
    {
        var operation = BankConnectorDocumentResolver.ResolveOperation(docType);
        if (operation == null)
            return BadRequest(new { success = false, error = $"Unsupported document type: {docType}" });

        var parameters = request.ToParameters();
        parameters["bankBrand"] = parameters.TryGetValue("bankBrand", out var bb) && bb != null
            ? bb
            : bankCode;

        return await ExecuteAndReturn(operation, parameters, ct);
    }

    private async Task<IActionResult> ExecuteAndReturn(
        string operation,
        Dictionary<string, object> parameters,
        CancellationToken ct)
    {
        _logger.LogInformation("[BankConnector] operation={Operation}", operation);
        var result = await _bankDocService.ExecuteAsync(operation, parameters, ct);
        if (result is System.Collections.IDictionary map)
        {
            map["retrievalSource"] = "BANK_CONNECTOR";
            map["retrievedAt"] = DateTime.UtcNow.ToString("O");
        }

        return Ok(result);
    }
}
