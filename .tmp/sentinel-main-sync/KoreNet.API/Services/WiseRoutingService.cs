using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services.Routing
{
    public interface IWiseRoutingService
    {
        Task<WiseRoutingResult> ProcessTransferAsync(WiseTransferRequest request);
    }

    public class WiseRoutingService : IWiseRoutingService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<WiseRoutingService> _logger;

        public WiseRoutingService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<WiseRoutingService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<WiseRoutingResult> ProcessTransferAsync(WiseTransferRequest request)
        {
            try
            {
                if (request.Amount <= 0)
                    throw new ArgumentException("Amount must be greater than zero");
                if (string.IsNullOrWhiteSpace(request.Currency))
                    throw new ArgumentException("Currency is required");
                if (string.IsNullOrWhiteSpace(request.TargetIban) && (string.IsNullOrWhiteSpace(request.SortCode) || string.IsNullOrWhiteSpace(request.AccountNumber)))
                    throw new ArgumentException("Target IBAN or UK sort code + account number is required");

                var apiToken = _configuration["WiseBusiness:ApiToken"] ?? Environment.GetEnvironmentVariable("WISE_API_TOKEN");
                var profileId = _configuration["WiseBusiness:ProfileId"] ?? Environment.GetEnvironmentVariable("WISE_PROFILE_ID");
                var baseUrl = _configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";

                if (string.IsNullOrWhiteSpace(apiToken) || string.IsNullOrWhiteSpace(profileId))
                {
                    _logger.LogError("[WISE_ROUTING_CREDENTIALS_MISSING] WiseBusiness:ApiToken or WiseBusiness:ProfileId not configured");
                    throw new InvalidOperationException("[WISE_ROUTING_CREDENTIALS_MISSING] Wise routing credentials are not configured.");
                }

                _httpClient.DefaultRequestHeaders.Remove("Authorization");
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiToken}");

                var operationId = $"ROUTE-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

                await _auditTrail.LogAsync("WiseRoutingTransferProcessing", new
                {
                    operationId,
                    targetIban = request.TargetIban,
                    sortCode = request.SortCode,
                    accountNumber = request.AccountNumber,
                    amount = request.Amount,
                    currency = request.Currency,
                    accountHolder = request.AccountHolder
                });

                // Step 1: Create quote
                var quotePayload = JsonSerializer.Serialize(new
                {
                    profile = profileId,
                    sourceCurrency = request.Currency,
                    targetCurrency = request.Currency,
                    sourceAmount = request.Amount
                });
                var quoteRes = await _httpClient.PostAsync(
                    $"{baseUrl}/v3/quotes",
                    new StringContent(quotePayload, Encoding.UTF8, "application/json"));
                if (!quoteRes.IsSuccessStatusCode)
                {
                    var quoteErr = await quoteRes.Content.ReadAsStringAsync();
                    _logger.LogError("Wise routing quote failed: {Status} {Error}", quoteRes.StatusCode, quoteErr);
                    throw new HttpRequestException($"Wise quote failed: {quoteRes.StatusCode} - {quoteErr}");
                }
                var quoteJson = await quoteRes.Content.ReadAsStringAsync();
                using var qDoc = JsonDocument.Parse(quoteJson);
                var quoteId = qDoc.RootElement.GetProperty("id").GetString() ?? "";

                // Step 2: Create recipient account
                var hasIban = !string.IsNullOrWhiteSpace(request.TargetIban);
                object recipientPayload = hasIban
                    ? (object)new
                    {
                        profile = profileId,
                        accountHolderName = request.AccountHolder ?? "Unknown",
                        currency = request.Currency,
                        type = "iban",
                        legalType = "BUSINESS",
                        details = new { iban = request.TargetIban.Replace(" ", ""), bic = request.SwiftBic }
                    }
                    : new
                    {
                        profile = profileId,
                        accountHolderName = request.AccountHolder ?? "Unknown",
                        currency = request.Currency,
                        type = "sort_code",
                        legalType = "BUSINESS",
                        details = new { sortCode = request.SortCode, accountNumber = request.AccountNumber }
                    };

                var recRes = await _httpClient.PostAsync(
                    $"{baseUrl}/v1/accounts",
                    new StringContent(JsonSerializer.Serialize(recipientPayload), Encoding.UTF8, "application/json"));
                if (!recRes.IsSuccessStatusCode)
                {
                    var recErr = await recRes.Content.ReadAsStringAsync();
                    _logger.LogError("Wise routing recipient creation failed: {Status} {Error}", recRes.StatusCode, recErr);
                    throw new HttpRequestException($"Wise recipient creation failed: {recRes.StatusCode} - {recErr}");
                }
                var recJson = await recRes.Content.ReadAsStringAsync();
                using var rDoc = JsonDocument.Parse(recJson);
                var recipientId = rDoc.RootElement.GetProperty("id").GetInt64();

                // Step 3: Create transfer
                var transferPayload = JsonSerializer.Serialize(new
                {
                    targetAccount = recipientId,
                    quoteUuid = quoteId,
                    customerTransactionId = operationId,
                    details = new
                    {
                        reference = $"PACS.008 Transfer - {request.MessageId} | Route {operationId}",
                        transferPurpose = "verification.transfers.purpose.pay.bills",
                        sourceOfFunds = "verification.source.of.funds.other"
                    }
                });
                var trRes = await _httpClient.PostAsync(
                    $"{baseUrl}/v1/transfers",
                    new StringContent(transferPayload, Encoding.UTF8, "application/json"));
                if (!trRes.IsSuccessStatusCode)
                {
                    var trErr = await trRes.Content.ReadAsStringAsync();
                    _logger.LogError("Wise routing transfer creation failed: {Status} {Error}", trRes.StatusCode, trErr);
                    throw new HttpRequestException($"Wise transfer creation failed: {trRes.StatusCode} - {trErr}");
                }
                var trJson = await trRes.Content.ReadAsStringAsync();
                using var tDoc = JsonDocument.Parse(trJson);
                var transferId = tDoc.RootElement.GetProperty("id").GetInt64();

                // Step 4: Fund transfer from balance
                var fundRes = await _httpClient.PostAsync(
                    $"{baseUrl}/v3/profiles/{profileId}/transfers/{transferId}/payments",
                    new StringContent(JsonSerializer.Serialize(new { type = "BALANCE" }), Encoding.UTF8, "application/json"));
                if (!fundRes.IsSuccessStatusCode)
                {
                    var fundErr = await fundRes.Content.ReadAsStringAsync();
                    _logger.LogError("Wise routing funding failed: {Status} {Error}", fundRes.StatusCode, fundErr);
                    throw new HttpRequestException($"Wise funding failed: {fundRes.StatusCode} - {fundErr}");
                }

                _logger.LogInformation("Wise routing transfer completed: OperationId={OperationId} TransferId={TransferId} Amount={Amount} {Currency} to {AccountHolder}",
                    operationId, transferId, request.Amount, request.Currency, request.AccountHolder ?? string.Empty);

                await _auditTrail.LogAsync("WiseRoutingTransferCompleted", new
                {
                    operationId,
                    transferId,
                    quoteId,
                    recipientId,
                    amount = request.Amount,
                    currency = request.Currency
                });

                return new WiseRoutingResult
                {
                    Success = true,
                    WiseTransferId = transferId.ToString(),
                    Status = "transfer_initiated",
                    AccountHolder = request.AccountHolder ?? string.Empty,
                    TargetIban = request.TargetIban
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Wise routing transfer");
                throw;
            }
        }
    }

    public class WiseTransferRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TargetIban { get; set; } = string.Empty;
        public string? AccountHolder { get; set; }
        public string? SwiftBic { get; set; }
        public string? SortCode { get; set; }
        public string? AccountNumber { get; set; }
        public string? BankName { get; set; }
        public string? BankAddress { get; set; }
        public string MessageId { get; set; } = string.Empty;
    }

    public class WiseRoutingResult
    {
        public bool Success { get; set; }
        public string WiseTransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string TargetIban { get; set; } = string.Empty;
    }
}
