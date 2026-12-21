using System.Net.Http.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services;

/// <summary>
/// Submits a payment instruction to an authorised bank rail and returns the
/// reference the bank issued.
/// </summary>
/// <remarks>
/// Implementations must never invent a payment reference, a settlement status or an
/// MT103. A reference is evidence that a bank accepted an instruction, so it may only
/// originate from the bank. When no rail is configured the submission is refused.
/// </remarks>
public interface IBankRailClient
{
    /// <summary>True when an authorised rail endpoint is configured.</summary>
    bool IsConfigured { get; }

    Task<BankPaymentResult> SubmitPaymentAsync(
        BankPaymentInstruction instruction,
        CancellationToken cancellationToken = default);
}

/// <summary>Instruction submitted to a bank rail. <paramref name="IdempotencyKey"/> must be stable per logical payment.</summary>
public sealed record BankPaymentInstruction(
    string VaultId,
    string BeneficiaryAccount,
    decimal Amount,
    string Currency,
    string Reference,
    string IdempotencyKey,
    string? BankName = null,
    string? BranchCode = null,
    string? BeneficiaryName = null);

/// <summary>
/// Outcome of a submission. <paramref name="MovementExecuted"/> is only ever true when
/// the bank confirmed it; an acknowledgement alone is not settlement.
/// </summary>
public sealed record BankPaymentResult(
    bool Accepted,
    bool MovementExecuted,
    string Status,
    string? BankReference,
    string? Mt103,
    string? Error)
{
    public static BankPaymentResult NotConfigured(string configKey) => new(
        Accepted: false,
        MovementExecuted: false,
        Status: "BANK_RAIL_NOT_CONFIGURED",
        BankReference: null,
        Mt103: null,
        Error: $"No authorised bank rail is configured ({configKey}). No payment was " +
               "submitted and no payment evidence was produced.");

    public static BankPaymentResult Failed(string status, string error) => new(
        Accepted: false,
        MovementExecuted: false,
        Status: status,
        BankReference: null,
        Mt103: null,
        Error: error);
}

public sealed class BankRailClient : IBankRailClient
{
    /// <summary>Configuration key holding the authorised bank rail endpoint.</summary>
    public const string EndpointConfigKey = "KoreVault:BankRailEndpoint";

    private readonly ILogger<BankRailClient> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly HttpClient _httpClient;
    private readonly string? _endpoint;

    public BankRailClient(
        ILogger<BankRailClient> logger,
        IAuditLogService auditLogService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _httpClient = httpClientFactory.CreateClient("BankRail");
        _endpoint = configuration[EndpointConfigKey];
    }

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_endpoint);

    public async Task<BankPaymentResult> SubmitPaymentAsync(
        BankPaymentInstruction instruction,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(instruction);

        if (instruction.Amount <= 0)
        {
            return BankPaymentResult.Failed("INVALID_AMOUNT", "Amount must be greater than zero.");
        }

        if (string.IsNullOrWhiteSpace(instruction.IdempotencyKey))
        {
            return BankPaymentResult.Failed(
                "INVALID_IDEMPOTENCY_KEY",
                "An idempotency key is required so a retry cannot duplicate a payment.");
        }

        if (!IsConfigured)
        {
            _logger.LogWarning(
                "Bank payment refused for vault {VaultId}: {ConfigKey} is not configured",
                instruction.VaultId,
                EndpointConfigKey);

            await _auditLogService.LogAsync(
                "BANK_PAYMENT_REFUSED_NOT_CONFIGURED",
                $"Refused {instruction.Amount} {instruction.Currency} from vault {instruction.VaultId}: no bank rail configured",
                "system");

            return BankPaymentResult.NotConfigured(EndpointConfigKey);
        }

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, $"{_endpoint!.TrimEnd('/')}/api/v1/payments")
            {
                Content = JsonContent.Create(instruction)
            };
            // Bank-side dedupe: a retry of the same logical payment must not double-pay.
            request.Headers.Add("X-Idempotency-Key", instruction.IdempotencyKey);

            var response = await _httpClient.SendAsync(request, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "Bank rail rejected payment for vault {VaultId}: {StatusCode} {Body}",
                    instruction.VaultId,
                    response.StatusCode,
                    body);

                await _auditLogService.LogAsync(
                    "BANK_PAYMENT_REJECTED",
                    $"Bank rail rejected {instruction.Amount} {instruction.Currency} from vault {instruction.VaultId}: HTTP {(int)response.StatusCode}",
                    "system");

                return BankPaymentResult.Failed(
                    "BANK_REJECTED",
                    $"HTTP {(int)response.StatusCode}: {body}");
            }

            var payload = System.Text.Json.JsonSerializer.Deserialize<BankRailResponse>(
                body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

            if (payload is null || string.IsNullOrWhiteSpace(payload.BankReference))
            {
                // No bank-issued reference means no evidence, so nothing is asserted.
                return BankPaymentResult.Failed(
                    "BANK_RESPONSE_INCOMPLETE",
                    "The bank rail did not return a payment reference; the outcome is unknown and must be reconciled manually.");
            }

            await _auditLogService.LogAsync(
                "BANK_PAYMENT_SUBMITTED",
                $"Submitted {instruction.Amount} {instruction.Currency} from vault {instruction.VaultId}; bank reference {payload.BankReference}",
                "system");

            return new BankPaymentResult(
                Accepted: true,
                MovementExecuted: payload.MovementExecuted,
                Status: string.IsNullOrWhiteSpace(payload.Status) ? "SUBMITTED" : payload.Status,
                BankReference: payload.BankReference,
                Mt103: payload.Mt103,
                Error: null);
        }
        catch (Exception ex)
        {
            // An ambiguous submission is never retried automatically: it could double-pay.
            _logger.LogError(ex, "Bank rail submission failed for vault {VaultId}", instruction.VaultId);

            await _auditLogService.LogAsync(
                "BANK_PAYMENT_SUBMISSION_ERROR",
                $"Submission error for vault {instruction.VaultId}: {ex.Message}",
                "system");

            return BankPaymentResult.Failed(
                "SUBMISSION_ERROR",
                $"{ex.Message}. The payment outcome is unknown and must be reconciled before any retry.");
        }
    }

    private sealed record BankRailResponse(
        string? BankReference,
        string? Status,
        string? Mt103,
        bool MovementExecuted);
}
