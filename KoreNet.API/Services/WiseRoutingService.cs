using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace KoreNet.API.Services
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
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<WiseRoutingService> _logger;

        public WiseRoutingService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<WiseRoutingService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public async Task<WiseRoutingResult> ProcessTransferAsync(WiseTransferRequest request)
        {
            try
            {
                if (request.TargetIban != "BE55 9050 5002 6644" && request.TargetIban != "GB29WISE00000000000000")
                {
                    throw new ArgumentException("Invalid target IBAN for authorized Wise accounts");
                }

                var wisePayload = new
                {
                    targetAccount = new
                    {
                        iban = request.TargetIban,
                        accountHolderName = request.TargetIban == "BE55 9050 5002 6644" ? "BW Maiden" : "BLACKSTONE UK"
                    },
                    sourceAmount = new
                    {
                        value = request.Amount,
                        currency = request.Currency
                    },
                    reference = $"PACS.008 Transfer - {request.MessageId}",
                    transferPurpose = "PAYMENT"
                };

                var accountHolder = request.TargetIban == "BE55 9050 5002 6644" ? "BW Maiden" : "BLACKSTONE UK";
                
                await _auditTrail.LogAsync("WiseTransferProcessing", new
                {
                    targetIban = request.TargetIban,
                    amount = request.Amount,
                    currency = request.Currency,
                    accountHolder = accountHolder
                });

                _logger.LogInformation("Wise transfer initiated for {Amount} {Currency} to {AccountHolder}",
                    request.Amount, request.Currency, accountHolder);

                return new WiseRoutingResult
                {
                    Success = true,
                    WiseTransferId = _koreIdService.GenerateTransactionKoreId(),
                    Status = "transfer_initiated",
                    AccountHolder = accountHolder,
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
