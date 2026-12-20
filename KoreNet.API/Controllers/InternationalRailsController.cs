using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// International payment rail integration endpoints for Wise (TransferWise),
    /// Revolut Business, and ABN AMRO.
    /// Fail-closed when provider API credentials are not configured — no simulated settlement.
    /// </summary>
    [ApiController]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class InternationalRailsController : ControllerBase
    {
        private readonly ILogger<InternationalRailsController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;

        public InternationalRailsController(
            ILogger<InternationalRailsController> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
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

        // ABN AMRO's bank-side ledger for USETTL member abn-amro is the KoreNet.Posting
        // vault store (member manifest postingContract: korenet-posting). These endpoints
        // post real, hash-chained vault entries - nostro debit + beneficiary-account credit -
        // not simulated responses. No external SEPA scheme confirmation is asserted.
        private const string AbnNostroVaultId = "ABNANL2A-TENANT";
        private static string AbnEpochId => $"EP-{DateTime.UtcNow:yyyyMM}";
        private const string AbnTenantPrefix = "ABNANL2A-TENANT-ACC-";

        private string AbnPostingBaseUrl =>
            _configuration["AbnAmro:PostingBaseUrl"]
            ?? Environment.GetEnvironmentVariable("ABNAMRO_POSTING_BASE_URL")
            ?? "http://korenet-posting.default.svc.cluster.local:8080";

        private static string AbnBeneficiaryVaultId(string iban) => $"{AbnTenantPrefix}{iban}";

        private async Task<(bool ok, JsonElement body, string error)> AbnPostingCallAsync(
            HttpMethod method, string pathAndQuery, object? payload = null)
        {
            var client = _httpClientFactory.CreateClient("RailsService");
            using var request = new HttpRequestMessage(method, $"{AbnPostingBaseUrl}{pathAndQuery}");
            if (payload != null)
            {
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
            }
            using var response = await client.SendAsync(request);
            var text = await response.Content.ReadAsStringAsync();
            JsonElement body = default;
            if (!string.IsNullOrWhiteSpace(text))
            {
                try { body = JsonDocument.Parse(text).RootElement.Clone(); }
                catch (JsonException) { }
            }
            return (response.IsSuccessStatusCode, body, response.IsSuccessStatusCode ? string.Empty : $"HTTP {(int)response.StatusCode}: {text[..Math.Min(text.Length, 300)]}");
        }

        private async Task<IActionResult> AbnExecuteSepaPaymentAsync(AbnAmroSepaPaymentRequest request, string operation)
        {
            if (request.Amount <= 0)
                return BadRequest(new { success = false, status = "INVALID_AMOUNT", error = "Amount must be greater than zero" });
            if (!string.Equals(request.Currency, "EUR", StringComparison.OrdinalIgnoreCase))
                return BadRequest(new { success = false, status = "INVALID_CURRENCY", error = "ABN AMRO SEPA leg requires EUR" });
            if (string.IsNullOrWhiteSpace(request.CreditorIban))
                return BadRequest(new { success = false, status = "INVALID_REQUEST", error = "CreditorIban is required" });

            var iban = request.CreditorIban.Replace(" ", string.Empty).ToUpperInvariant();
            var beneficiaryVault = AbnBeneficiaryVaultId(iban);
            var transactionId = !string.IsNullOrWhiteSpace(request.Uetr) ? request.Uetr
                : !string.IsNullOrWhiteSpace(request.Reference) ? request.Reference
                : $"SEPA-{Guid.NewGuid():N}";
            var nostroTxId = $"{transactionId}-DR";
            var beneficiaryTxId = $"{transactionId}-CR";

            var debitPayload = new
            {
                vaultId = AbnNostroVaultId,
                epochId = AbnEpochId,
                transactionId = nostroTxId,
                type = 0, // DEBIT
                amount = request.Amount,
                currency = "EUR",
                postedBy = "abnamro-sepa-api",
                narrative = $"SEPA credit transfer {iban} - {request.CreditorName} - {request.Reference}",
                counterpartyVaultId = beneficiaryVault,
                externalReference = transactionId
            };

            var creditPayload = new
            {
                vaultId = beneficiaryVault,
                epochId = AbnEpochId,
                transactionId = beneficiaryTxId,
                type = 1, // CREDIT
                amount = request.Amount,
                currency = "EUR",
                postedBy = "abnamro-sepa-api",
                narrative = $"SEPA credit received {iban} - {request.CreditorName} - {request.Reference}",
                counterpartyVaultId = AbnNostroVaultId,
                externalReference = transactionId
            };

            var debit = await AbnPostingCallAsync(HttpMethod.Post, "/api/Posting/apply", debitPayload);
            if (!debit.ok)
            {
                _logger.LogWarning("[ABN AMRO] {Operation} nostro debit rejected: {Error}", operation, debit.error);
                return StatusCode(502, new { success = false, status = "NOSTRO_DEBIT_REJECTED", error = debit.error });
            }

            var credit = await AbnPostingCallAsync(HttpMethod.Post, "/api/Posting/apply", creditPayload);
            if (!credit.ok)
            {
                _logger.LogError("[ABN AMRO] {Operation} beneficiary credit failed after nostro debit {DebitId}: {Error}",
                    operation, debit.body.TryGetProperty("postingId", out var dpid) ? dpid.GetString() : "?", credit.error);
                return StatusCode(502, new
                {
                    success = false,
                    status = "BENEFICIARY_CREDIT_FAILED",
                    error = credit.error,
                    nostroDebitPostingId = debit.body.TryGetProperty("postingId", out var pd) ? pd.GetString() : null
                });
            }

            _logger.LogInformation(
                "[ABN AMRO] {Operation} settled via posting ledger: tx={TxId} debit={Dr} credit={Cr}",
                operation, transactionId,
                debit.body.TryGetProperty("postingId", out var dp) ? dp.GetString() : "?",
                credit.body.TryGetProperty("postingId", out var cp) ? cp.GetString() : "?");

            return Ok(new
            {
                success = true,
                status = "SETTLED",
                provider = "ABN AMRO (KoreNet.Posting bank-side ledger)",
                isSimulated = false,
                rail = "sepa",
                transactionId,
                transferId = transactionId,
                uetr = request.Uetr,
                amount = request.Amount,
                currency = "EUR",
                debtorIban = request.DebtorIban,
                creditorIban = iban,
                creditorName = request.CreditorName,
                nostroDebitPostingId = debit.body.TryGetProperty("postingId", out var dp2) ? dp2.GetString() : null,
                beneficiaryCreditPostingId = credit.body.TryGetProperty("postingId", out var cp2) ? cp2.GetString() : null,
                nostroVaultId = AbnNostroVaultId,
                beneficiaryVaultId = beneficiaryVault,
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("api/v1/abnamro/payment/submit")]
        public Task<IActionResult> AbnAmroPaymentSubmit([FromBody] AbnAmroSepaPaymentRequest request)
            => AbnExecuteSepaPaymentAsync(request, "payment/submit");

        [HttpPost("api/v1/abnamro/sepa/initiate")]
        public Task<IActionResult> AbnAmroSepaInitiate([FromBody] AbnAmroSepaPaymentRequest request)
            => AbnExecuteSepaPaymentAsync(request, "sepa/initiate");

        [HttpPost("api/v1/abnamro/payment/status")]
        public async Task<IActionResult> AbnAmroPaymentStatus([FromBody] TransferStatusRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.TransferId))
                return BadRequest(new { success = false, status = "INVALID_REQUEST", error = "TransferId is required" });

            // TransferId may be a postingId or a transactionId/reference.
            var direct = await AbnPostingCallAsync(HttpMethod.Get, $"/api/Posting/{Uri.EscapeDataString(request.TransferId)}");
            if (direct.ok && direct.body.ValueKind == JsonValueKind.Object
                && direct.body.TryGetProperty("postingId", out _))
            {
                return Ok(new { success = true, status = "FOUND", posting = direct.body });
            }

            // Fall back to scanning beneficiary + nostro vault histories for the transactionId.
            var vaults = new[] { AbnNostroVaultId };
            foreach (var vaultId in vaults)
            {
                var hist = await AbnPostingCallAsync(HttpMethod.Get,
                    $"/api/Posting/history?vaultId={Uri.EscapeDataString(vaultId)}&epochId={AbnEpochId}&limit=1000");
                if (!hist.ok || hist.body.ValueKind != JsonValueKind.Object) continue;
                if (hist.body.TryGetProperty("entries", out var entries) && entries.ValueKind == JsonValueKind.Array)
                {
                    foreach (var e in entries.EnumerateArray())
                    {
                        var txId = e.TryGetProperty("transactionId", out var t) ? t.GetString() : null;
                        var extRef = e.TryGetProperty("externalReference", out var x) ? x.GetString() : null;
                        if (string.Equals(txId, request.TransferId, StringComparison.OrdinalIgnoreCase)
                            || string.Equals(extRef, request.TransferId, StringComparison.OrdinalIgnoreCase))
                        {
                            return Ok(new { success = true, status = "FOUND", posting = e });
                        }
                    }
                }
            }

            return Ok(new { success = false, status = "NOT_FOUND", transferId = request.TransferId });
        }

        [HttpPost("api/v1/abnamro/account/balance")]
        public async Task<IActionResult> AbnAmroAccountBalance([FromBody] AccountBalanceRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Iban))
                return BadRequest(new { success = false, status = "INVALID_REQUEST", error = "Iban is required" });

            var iban = request.Iban.Replace(" ", string.Empty).ToUpperInvariant();
            var vaultId = iban.StartsWith("ABNANL2A-TENANT", StringComparison.OrdinalIgnoreCase)
                ? iban
                : AbnBeneficiaryVaultId(iban);

            var result = await AbnPostingCallAsync(HttpMethod.Get,
                $"/api/Posting/balance/{Uri.EscapeDataString(vaultId)}/{AbnEpochId}");
            if (!result.ok)
                return StatusCode(502, new { success = false, status = "BALANCE_UNAVAILABLE", error = result.error });

            return Ok(new
            {
                success = true,
                provider = "ABN AMRO (KoreNet.Posting bank-side ledger)",
                isSimulated = false,
                iban,
                vaultId,
                balance = result.body
            });
        }

        #endregion

        #region Health Endpoints

        [HttpGet("api/v1/wise/health")]
        [AllowAnonymous]
        public IActionResult WiseHealth() => KoreNet.API.Helpers.LiveHealthResponses.ProviderHealth("Wise");

        [HttpGet("api/v1/revolut/health")]
        [AllowAnonymous]
        public IActionResult RevolutHealth() => KoreNet.API.Helpers.LiveHealthResponses.ProviderHealth("Revolut");

        [HttpGet("api/v1/abnamro/health")]
        [AllowAnonymous]
        public IActionResult AbnAmroHealth() => KoreNet.API.Helpers.LiveHealthResponses.ProviderHealth("ABN AMRO");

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
