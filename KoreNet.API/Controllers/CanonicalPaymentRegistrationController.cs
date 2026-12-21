using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Registration-only creation endpoint for railsync.canonical_payment.
/// Finality is fixed at INSTRUCTION_RECORDED and every posting flag remains false.
/// </summary>
[ApiController]
[Route("api/v1/railsync/canonical-payments")]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public sealed class CanonicalPaymentRegistrationController : ControllerBase
{
    private readonly ICanonicalPaymentRegistrationService _registrationService;
    private readonly ILogger<CanonicalPaymentRegistrationController> _logger;

    public CanonicalPaymentRegistrationController(
        ICanonicalPaymentRegistrationService registrationService,
        ILogger<CanonicalPaymentRegistrationController> logger)
    {
        _registrationService = registrationService;
        _logger = logger;
    }

    /// <summary>
    /// Idempotently create the canonical payment row for an instruction that
    /// was already dispatched elsewhere. Existing UETR rows are returned with
    /// alreadyExisted=true and are never mutated into a posted/settled state.
    /// </summary>
    [HttpPost]
    [ProducesResponseType(typeof(CanonicalPaymentRegistrationResult), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(CanonicalPaymentRegistrationResult), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> Register(
        [FromBody] RegisterCanonicalPaymentRequest? request,
        CancellationToken cancellationToken)
    {
        if (request is null)
        {
            return ValidationError("A JSON request body is required.");
        }

        var validationError = ValidateRequest(request);
        if (validationError is not null)
        {
            return ValidationError(validationError);
        }

        try
        {
            var result = await _registrationService.RegisterAsync(
                request,
                User?.Identity?.Name,
                cancellationToken);

            if (!result.Succeeded && result.ErrorCode == "DB_NOT_CONFIGURED")
            {
                return Problem(
                    statusCode: StatusCodes.Status503ServiceUnavailable,
                    title: "Canonical payment store is not configured.",
                    detail: result.ErrorMessage);
            }

            return result.AlreadyExisted
                ? Ok(result)
                : StatusCode(StatusCodes.Status201Created, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Canonical payment registration failed. Uetr={Uetr} KoreId={KoreId} ReconciliationSource={ReconciliationSource}",
                request.Uetr, request.KoreId, request.ReconciliationSource);
            return Problem(
                statusCode: StatusCodes.Status500InternalServerError,
                title: "Canonical payment registration failed.",
                detail: "The canonical payment was not registered. See logs for the correlated failure.");
        }
    }

    private static string? ValidateRequest(RegisterCanonicalPaymentRequest request)
    {
        if (!request.AlreadyDispatched)
        {
            return "alreadyDispatched must be true. This endpoint is registration-only and cannot be used for an instruction that has not already been dispatched.";
        }
        if (string.IsNullOrWhiteSpace(request.Uetr))
        {
            return "uetr is required and is the idempotency key.";
        }
        if (!IsValidUetr(request.Uetr))
        {
            return "uetr must be a 36-character UUID or the 32-character lowercase/uppercase hex form used by governed registration runbooks.";
        }
        if (string.IsNullOrWhiteSpace(request.KoreId))
        {
            return "koreId is required.";
        }
        if (string.IsNullOrWhiteSpace(request.ReconciliationSource))
        {
            return "reconciliationSource is required so the row is traceable as a reconciliation registration.";
        }
        if (request.ExpectedGrossAmount <= 0)
        {
            return "expectedGrossAmount must be greater than zero.";
        }
        if (!request.ExpectedNetAmount.HasValue)
        {
            return "expectedNetAmount is required; it is never inferred from the gross amount.";
        }
        if (request.ExpectedNetAmount.Value <= 0)
        {
            return "expectedNetAmount must be greater than zero.";
        }
        if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Trim().Length != 3
            || !request.Currency.Trim().All(char.IsLetter))
        {
            return "currency must be a three-letter ISO currency code.";
        }
        if (string.IsNullOrWhiteSpace(request.Corridor))
        {
            return "corridor is required.";
        }
        if (string.IsNullOrWhiteSpace(request.PayerName))
        {
            return "payerName is required.";
        }
        if (string.IsNullOrWhiteSpace(request.PayerAccount))
        {
            return "payerAccount is required.";
        }
        if (string.IsNullOrWhiteSpace(request.PayeeName))
        {
            return "payeeName is required.";
        }
        if (string.IsNullOrWhiteSpace(request.PayeeAccount))
        {
            return "payeeAccount is required.";
        }
        if (string.IsNullOrWhiteSpace(request.SourceRail))
        {
            return "sourceRail is required; registration must name the rail that already carried the instruction.";
        }

        if (string.IsNullOrWhiteSpace(request.Direction))
        {
            return "direction is required and must be outbound or inbound.";
        }
        var direction = request.Direction.Trim();
        if (!direction.Equals("outbound", StringComparison.OrdinalIgnoreCase)
            && !direction.Equals("inbound", StringComparison.OrdinalIgnoreCase))
        {
            return "direction must be outbound or inbound.";
        }

        if (!string.IsNullOrWhiteSpace(request.ValueDateExpected)
            && !DateOnly.TryParseExact(request.ValueDateExpected.Trim(), "yyyy-MM-dd", out _))
        {
            return "valueDateExpected must use yyyy-MM-dd.";
        }

        if (request.DispatchedAtUtc.HasValue && request.DispatchedAtUtc.Value > DateTime.UtcNow.AddMinutes(5))
        {
            return "dispatchedAtUtc cannot be in the future.";
        }

        if (request.RiskFlags is not null)
        {
            foreach (var flag in request.RiskFlags)
            {
                if (string.IsNullOrWhiteSpace(flag) || flag.Length > 96 || flag.Contains(',')
                    || flag.Contains('{') || flag.Contains('}'))
                {
                    return "riskFlags entries must be non-empty, at most 96 characters, and must not contain commas or braces.";
                }
            }

            var storedLength = request.RiskFlags.Sum(flag => flag.Trim().Length) + Math.Max(0, request.RiskFlags.Count - 1) + 2;
            if (storedLength > 500)
            {
                return "riskFlags must fit within 500 characters when stored.";
            }
        }

        return ValidateLengths(request);
    }

    private static bool IsValidUetr(string value)
    {
        var uetr = value.Trim();
        if (uetr.Length == 32)
        {
            return uetr.All(Uri.IsHexDigit);
        }
        return uetr.Length == 36 && Guid.TryParse(uetr, out _);
    }

    private static string? ValidateLengths(RegisterCanonicalPaymentRequest request)
    {
        var checks = new (string? Value, string Name, int Max)[]
        {
            (request.Uetr, "uetr", 36),
            (request.KoreId, "koreId", 100),
            (request.ReconciliationSource, "reconciliationSource", 128),
            (request.OriginService, "originService", 128),
            (request.DispatchEvidenceRef, "dispatchEvidenceRef", 256),
            (request.Direction, "direction", 16),
            (request.Corridor, "corridor", 20),
            (request.Currency, "currency", 3),
            (request.PayerIdentifier, "payerIdentifier", 200),
            (request.PayerName, "payerName", 200),
            (request.PayerAccount, "payerAccount", 100),
            (request.PayerBic, "payerBic", 11),
            (request.PayeeIdentifier, "payeeIdentifier", 200),
            (request.PayeeName, "payeeName", 200),
            (request.PayeeAccount, "payeeAccount", 100),
            (request.PayeeBic, "payeeBic", 11),
            (request.SendingAccount, "sendingAccount", 100),
            (request.ReceivingAccount, "receivingAccount", 100),
            (request.Classification, "classification", 50),
            (request.SourceRail, "sourceRail", 50),
            (request.NostroAccountId, "nostroAccountId", 100),
            (request.RecordedBy, "recordedBy", 128),
        };

        foreach (var (value, name, max) in checks)
        {
            if (!string.IsNullOrWhiteSpace(value) && value.Trim().Length > max)
            {
                return $"{name} must be at most {max} characters.";
            }
        }
        return null;
    }

    private IActionResult ValidationError(string detail) => BadRequest(new ProblemDetails
    {
        Status = StatusCodes.Status400BadRequest,
        Title = "Invalid canonical payment registration request.",
        Detail = detail,
        Instance = HttpContext.Request.Path,
    });
}
