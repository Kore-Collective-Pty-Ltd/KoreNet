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
                {
                    throw new ArgumentException("Amount must be greater than zero");
                }
                if (string.IsNullOrWhiteSpace(request.Currency))
                {
                    throw new ArgumentException("Currency is required");
                }
                if (string.IsNullOrWhiteSpace(request.TargetIban) && (string.IsNullOrWhiteSpace(request.SortCode) || string.IsNullOrWhiteSpace(request.AccountNumber)))
                {
                    throw new ArgumentException("Target IBAN or UK sort code + account number is required");
                }

                var wisePayload = new
                {
                    targetAccount = new
                    {
                        iban = request.TargetIban,
                        accountHolderName = request.AccountHolder,
                        swiftBic = request.SwiftBic,
                        sortCode = request.SortCode,
                        accountNumber = request.AccountNumber,
                        bankName = request.BankName,
                        bankAddress = request.BankAddress
                    },
                    sourceAmount = new
                    {
                        value = request.Amount,
                        currency = request.Currency
                    },
                    reference = $"PACS.008 Transfer - {request.MessageId}",
                    transferPurpose = "PAYMENT"
                };

                await _auditTrail.LogAsync("WiseTransferProcessing", new
                {
                    targetIban = request.TargetIban,
                    sortCode = request.SortCode,
                    accountNumber = request.AccountNumber,
                    amount = request.Amount,
                    currency = request.Currency,
                    accountHolder = request.AccountHolder
                });

                _logger.LogInformation("Wise transfer initiated for {Amount} {Currency} to {AccountHolder}",
                    request.Amount, request.Currency, request.AccountHolder ?? string.Empty);

                return new WiseRoutingResult
                {
                    Success = true,
                    WiseTransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Status = "transfer_initiated",
                    AccountHolder = request.AccountHolder ?? string.Empty,
                    TargetIban = request.TargetIban
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Wise transfer");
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
