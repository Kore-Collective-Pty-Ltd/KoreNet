using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// International payment rail integration endpoints for Wise (TransferWise),
    /// Revolut Business, and ABN AMRO.
    /// Fail-closed when provider API credentials are not configured — no simulated settlement.
    /// </summary>
    [ApiController]
    [Authorize]
    public class InternationalRailsController : ControllerBase
    {
        private readonly ILogger<InternationalRailsController> _logger;
        private readonly IConfiguration _configuration;

        public InternationalRailsController(
            ILogger<InternationalRailsController> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        private bool IsProviderConfigured(string configKey, string? envVar = null)
        {
            var fromConfig = _configuration[configKey];
            if (!string.IsNullOrWhiteSpace(fromConfig))
                return true;
            if (!string.IsNullOrWhiteSpace(envVar))
            {
                var fromEnv = Environment.GetEnvironmentVariable(envVar);
                if (!string.IsNullOrWhiteSpace(fromEnv))
                    return true;
            }
            return false;
        }

        private IActionResult NotConfigured(string provider, string operation)
        {
            _logger.LogWarning(
                "[{Provider}] {Operation} rejected: API credentials not configured (NOT_CONFIGURED)",
                provider, operation);
            return StatusCode(503, new
            {
                success = false,
                status = "NOT_CONFIGURED",
                isSimulated = false,
                provider,
                operation,
                error = $"{provider} API credentials not configured. Simulated success responses are disabled.",
                timestamp = DateTime.UtcNow
            });
        }

        #region Wise (TransferWise)

        [HttpPost("api/v1/wise/transfer/submit")]
        public Task<IActionResult> WiseTransferSubmit([FromBody] IntlRailsWiseTransferRequest request)
        {
            if (!IsProviderConfigured("Wise:ApiKey", "WISE_API_KEY"))
                return Task.FromResult(NotConfigured("Wise", "transfer/submit"));

            _logger.LogInformation(
                "[Wise] Transfer Submit: KoreId={KoreId} Amount={Amount} {SourceCurrency}->{TargetCurrency}",
                request.KoreId, request.Amount, request.SourceCurrency, request.TargetCurrency);

            return Task.FromResult(NotConfigured("Wise", "transfer/submit"));
        }

        [HttpPost("api/v1/wise/quote")]
        public Task<IActionResult> WiseQuote([FromBody] IntlRailsWiseQuoteRequest request)
        {
            if (!IsProviderConfigured("Wise:ApiKey", "WISE_API_KEY"))
                return Task.FromResult(NotConfigured("Wise", "quote"));

            return Task.FromResult(NotConfigured("Wise", "quote"));
        }

        [HttpPost("api/v1/wise/transfer/status")]
        public Task<IActionResult> WiseTransferStatus([FromBody] TransferStatusRequest request)
        {
            if (!IsProviderConfigured("Wise:ApiKey", "WISE_API_KEY"))
                return Task.FromResult(NotConfigured("Wise", "transfer/status"));

            _logger.LogInformation("[Wise] Status Check: TransferId={TransferId}", request.TransferId);
            return Task.FromResult(NotConfigured("Wise", "transfer/status"));
        }

        #endregion

        #region Revolut Business

        [HttpPost("api/v1/revolut/payment/submit")]
        public Task<IActionResult> RevolutPaymentSubmit([FromBody] RevolutBusinessPaymentRequest request)
        {
            if (!IsProviderConfigured("Revolut:ApiKey", "REVOLUT_API_KEY"))
                return Task.FromResult(NotConfigured("Revolut", "payment/submit"));

            return Task.FromResult(NotConfigured("Revolut", "payment/submit"));
        }

        [HttpPost("api/v1/revolut/payment/status")]
        public Task<IActionResult> RevolutPaymentStatus([FromBody] TransferStatusRequest request)
        {
            if (!IsProviderConfigured("Revolut:ApiKey", "REVOLUT_API_KEY"))
                return Task.FromResult(NotConfigured("Revolut", "payment/status"));

            _logger.LogInformation("[Revolut] Status Check: TransferId={TransferId}", request.TransferId);
            return Task.FromResult(NotConfigured("Revolut", "payment/status"));
        }

        [HttpPost("api/v1/revolut/exchange/rate")]
        public Task<IActionResult> RevolutExchangeRate([FromBody] ExchangeRateRequest request)
        {
            if (!IsProviderConfigured("Revolut:ApiKey", "REVOLUT_API_KEY"))
                return Task.FromResult(NotConfigured("Revolut", "exchange/rate"));

            return Task.FromResult(NotConfigured("Revolut", "exchange/rate"));
        }

        #endregion

        #region ABN AMRO

        [HttpPost("api/v1/abnamro/payment/submit")]
        public Task<IActionResult> AbnAmroPaymentSubmit([FromBody] AbnAmroSepaPaymentRequest request)
        {
            if (!IsProviderConfigured("AbnAmro:ApiKey", "ABNAMRO_API_KEY"))
                return Task.FromResult(NotConfigured("ABN AMRO", "payment/submit"));

            return Task.FromResult(NotConfigured("ABN AMRO", "payment/submit"));
        }

        [HttpPost("api/v1/abnamro/payment/status")]
        public Task<IActionResult> AbnAmroPaymentStatus([FromBody] TransferStatusRequest request)
        {
            if (!IsProviderConfigured("AbnAmro:ApiKey", "ABNAMRO_API_KEY"))
                return Task.FromResult(NotConfigured("ABN AMRO", "payment/status"));

            _logger.LogInformation("[ABN AMRO] Status Check: TransferId={TransferId}", request.TransferId);
            return Task.FromResult(NotConfigured("ABN AMRO", "payment/status"));
        }

        [HttpPost("api/v1/abnamro/account/balance")]
        public Task<IActionResult> AbnAmroAccountBalance([FromBody] AccountBalanceRequest request)
        {
            if (!IsProviderConfigured("AbnAmro:ApiKey", "ABNAMRO_API_KEY"))
                return Task.FromResult(NotConfigured("ABN AMRO", "account/balance"));

            return Task.FromResult(NotConfigured("ABN AMRO", "account/balance"));
        }

        [HttpPost("api/v1/abnamro/sepa/initiate")]
        public Task<IActionResult> AbnAmroSepaInitiate([FromBody] AbnAmroSepaPaymentRequest request)
        {
            if (!IsProviderConfigured("AbnAmro:ApiKey", "ABNAMRO_API_KEY"))
                return Task.FromResult(NotConfigured("ABN AMRO", "sepa/initiate"));

            return Task.FromResult(NotConfigured("ABN AMRO", "sepa/initiate"));
        }

        #endregion

        #region Health Endpoints

        [HttpGet("api/v1/wise/health")]
        [AllowAnonymous]
        public IActionResult WiseHealth() => StatusCode(503, new { success = false, status = "NOT_CONFIGURED", isSimulated = false, error = "Live Wise health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

        [HttpGet("api/v1/revolut/health")]
        [AllowAnonymous]
        public IActionResult RevolutHealth() => StatusCode(503, new { success = false, status = "NOT_CONFIGURED", isSimulated = false, error = "Live Revolut health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

        [HttpGet("api/v1/abnamro/health")]
        [AllowAnonymous]
        public IActionResult AbnAmroHealth() => StatusCode(503, new { success = false, status = "NOT_CONFIGURED", isSimulated = false, error = "Live ABN AMRO health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

        #endregion
    }

    #region Request Models — International Rails

    public class IntlRailsWiseTransferRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string SourceCurrency { get; set; } = "ZAR";
        public string TargetCurrency { get; set; } = "EUR";
        public string RecipientName { get; set; } = string.Empty;
        public string RecipientIban { get; set; } = string.Empty;
        public string RecipientBic { get; set; } = string.Empty;
        public string RecipientEmail { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class IntlRailsWiseQuoteRequest
    {
        public decimal Amount { get; set; }
        public string SourceCurrency { get; set; } = "ZAR";
        public string TargetCurrency { get; set; } = "EUR";
    }

    public class RevolutBusinessPaymentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string RecipientName { get; set; } = string.Empty;
        public string RecipientIban { get; set; } = string.Empty;
        public string RecipientBic { get; set; } = string.Empty;
        public string PaymentType { get; set; } = "SWIFT";
        public string Reference { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class AbnAmroSepaPaymentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string DebtorIban { get; set; } = string.Empty;
        public string CreditorIban { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string CreditorBic { get; set; } = string.Empty;
        public string PaymentProduct { get; set; } = "SEPA_CREDIT_TRANSFER";
        public string Reference { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class TransferStatusRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
    }

    public class ExchangeRateRequest
    {
        public string SourceCurrency { get; set; } = "ZAR";
        public string TargetCurrency { get; set; } = "EUR";
    }

    public class AccountBalanceRequest
    {
        public string Iban { get; set; } = string.Empty;
    }

    #endregion
}
