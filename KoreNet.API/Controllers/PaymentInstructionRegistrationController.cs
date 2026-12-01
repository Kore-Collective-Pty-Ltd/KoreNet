using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Registration-only endpoint for payment instructions already dispatched by
/// an external/manual rail path. It never publishes to a bus and never invokes
/// a rail dispatch provider.
/// </summary>
[ApiController]
[Route("api/v1/payments/instructions")]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public sealed class PaymentInstructionRegistrationController : ControllerBase
{
    private static readonly HashSet<string> AllowedStatuses = new(StringComparer.OrdinalIgnoreCase)
    {
        "DISPATCHED",
        "INSTRUCTION_ACCEPTED",
    };

    private static readonly HashSet<string> AllowedChargeBearers = new(StringComparer.OrdinalIgnoreCase)
    {
        "SHA",
        "OUR",
        "BEN",
    };

    private readonly IPaymentInstructionRegistrationService _registrationService;
    private readonly ILogger<PaymentInstructionRegistrationController> _logger;

    public PaymentInstructionRegistrationController(
        IPaymentInstructionRegistrationService registrationService,
        ILogger<PaymentInstructionRegistrationController> logger)
    {
        _registrationService = registrationService;
        _logger = logger;
    }

    /// <summary>
    /// Idempotently register an already-dispatched instruction in
    /// payments.payment_instructions. UETR is the primary key; KoreID is the fallback.
    /// </summary>
    [HttpPost("register")]
    [ProducesResponseType(typeof(PaymentInstructionRegistrationResult), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(PaymentInstructionRegistrationResult), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ProblemDetails), StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> Register(
        [FromBody] RegisterPaymentInstructionRequest? request,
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
                    title: "Payment registration store is not configured.",
                    detail: result.ErrorMessage);
            }

            return result.AlreadyExisted
                ? Ok(result)
                : StatusCode(StatusCodes.Status201Created, result);
        }
        catch (PaymentInstructionIdempotencyConflictException ex)
        {
            _logger.LogWarning(ex,
                "Payment instruction registration idempotency conflict. Uetr={Uetr} KoreId={KoreId} IdempotencyKey={IdempotencyKey}",
                request.Uetr, request.KoreId, ex.IdempotencyKey);
            return Conflict(new ProblemDetails
            {
                Status = StatusCodes.Status409Conflict,
                Title = "Payment instruction idempotency conflict.",
                Detail = "The supplied idempotency key already belongs to a different payment instruction. No row was written.",
                Instance = HttpContext.Request.Path,
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Payment instruction registration failed. Uetr={Uetr} KoreId={KoreId} ReconciliationSource={ReconciliationSource}",
                request.Uetr, request.KoreId, request.ReconciliationSource);
            return Problem(
                statusCode: StatusCodes.Status500InternalServerError,
                title: "Payment instruction registration failed.",
                detail: "The instruction was not registered. See logs for the correlated failure.");
        }
    }

    private static string? ValidateRequest(RegisterPaymentInstructionRequest request)
    {
        if (!request.AlreadyDispatched)
        {
            return "alreadyDispatched must be true. This endpoint is registration-only and cannot be used for an instruction that has not already been dispatched.";
        }
        if (string.IsNullOrWhiteSpace(request.Uetr) && string.IsNullOrWhiteSpace(request.KoreId))
        {
            return "Either uetr or koreId is required; uetr is the primary idempotency key and koreId is the fallback.";
        }
        if (!string.IsNullOrWhiteSpace(request.Uetr) && !IsValidUetr(request.Uetr))
        {
            return "uetr must be a 36-character UUID or the 32-character lowercase/uppercase hex form used by governed registration runbooks.";
        }
        if (string.IsNullOrWhiteSpace(request.ReconciliationSource))
        {
            return "reconciliationSource is required so the row is traceable as a reconciliation registration.";
        }
        if (string.IsNullOrWhiteSpace(request.InstructionId))
        {
            return "instructionId is required because registration records an instruction that already exists outside this endpoint.";
        }
        if (request.Amount <= 0)
        {
            return "amount must be greater than zero.";
        }
        if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Trim().Length != 3
            || !request.Currency.Trim().All(char.IsLetter))
        {
            return "currency must be a three-letter ISO currency code.";
        }
        if (string.IsNullOrWhiteSpace(request.DebtorAccount))
        {
            return "debtorAccount is required.";
        }
        if (string.IsNullOrWhiteSpace(request.CreditorAccount))
        {
            return "creditorAccount is required.";
        }
        if (string.IsNullOrWhiteSpace(request.CreditorName))
        {
            return "creditorName is required.";
        }
        if (string.IsNullOrWhiteSpace(request.ClearingRail))
        {
            return "clearingRail is required; registration must name the rail that already carried the instruction.";
        }

        var status = string.IsNullOrWhiteSpace(request.Status) ? "DISPATCHED" : request.Status.Trim();
        if (!AllowedStatuses.Contains(status))
        {
            return "status must be DISPATCHED or INSTRUCTION_ACCEPTED. Settlement, posting, or finality statuses are not accepted by this registration endpoint.";
        }

        var chargeBearer = string.IsNullOrWhiteSpace(request.ChargeBearer) ? "SHA" : request.ChargeBearer.Trim();
        if (!AllowedChargeBearers.Contains(chargeBearer))
        {
            return "chargeBearer must be SHA, OUR, or BEN.";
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

    private static string? ValidateLengths(RegisterPaymentInstructionRequest request)
    {
        var checks = new (string? Value, string Name, int Max)[]
        {
            (request.Uetr, "uetr", 36),
            (request.KoreId, "koreId", 64),
            (request.IdempotencyKey, "idempotencyKey", 128),
            (request.InstructionType, "instructionType", 32),
            (request.Status, "status", 32),
            (request.Tier, "tier", 16),
            (request.ChargeBearer, "chargeBearer", 3),
            (request.DebtorAccount, "debtorAccount", 64),
            (request.CreditorAccount, "creditorAccount", 64),
            (request.CreditorName, "creditorName", 256),
            (request.CreditorBic, "creditorBic", 11),
            (request.ClearingRail, "clearingRail", 32),
            (request.CorrelationId, "correlationId", 64),
            (request.EndToEndId, "endToEndId", 64),
            (request.InstructionId, "instructionId", 64),
            (request.ReconciliationSource, "reconciliationSource", 128),
            (request.OriginService, "originService", 128),
            (request.DispatchEvidenceRef, "dispatchEvidenceRef", 256),
            (request.ProviderReference, "providerReference", 256),
            (request.RemittanceInformation, "remittanceInformation", 512),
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
        Title = "Invalid payment instruction registration request.",
        Detail = detail,
        Instance = HttpContext.Request.Path,
    });
}
