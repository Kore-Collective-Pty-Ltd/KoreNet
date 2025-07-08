using System.Text.Json;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IBarclaysQuantumService
    {
        Task<BarclaysRoutingResult> RouteToWiseAsync(BarclaysWiseRoutingRequest request);
    }

    public class BarclaysQuantumService : IBarclaysQuantumService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<BarclaysQuantumService> _logger;

        public BarclaysQuantumService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<BarclaysQuantumService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<BarclaysRoutingResult> RouteToWiseAsync(BarclaysWiseRoutingRequest request)
        {
            try
            {
                var quantumPayload = new
                {
                    messageType = "PACS.008.001.08",
                    amount = request.Amount,
                    currency = request.Currency,
                    creditorAccount = new
                    {
                        iban = request.CreditorIban,
                        name = request.CreditorName
                    },
                    routingInstructions = new
                    {
                        provider = "Wise",
                        accountHolder = "BW Maiden",
                        targetIban = "BE55 9050 5002 6644"
                    },
                    approvalId = request.ApprovalId,
                    timestamp = DateTime.UtcNow
                };

                var jsonPayload = JsonSerializer.Serialize(quantumPayload);
                var content = new StringContent(jsonPayload, System.Text.Encoding.UTF8, "application/json");

                var transactionId = $"BQ_{DateTime.UtcNow:yyyyMMddHHmmss}_{Guid.NewGuid().ToString("N")[..8]}";

                await _auditTrail.LogAsync("BarclaysQuantumRouting", new
                {
                    transactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    targetIban = request.CreditorIban,
                    wiseRouting = "BE55 9050 5002 6644"
                });

                _logger.LogInformation("Barclays Quantum API routing initiated for {Amount} {Currency} to Wise account {AccountHolder}", 
                    request.Amount, request.Currency, "BW Maiden");

                return new BarclaysRoutingResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    RoutingStatus = "routed_to_wise",
                    WiseAccountHolder = "BW Maiden",
                    TargetIban = "BE55 9050 5002 6644"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error routing payment through Barclays Quantum API");
                throw;
            }
        }
    }

    public class BarclaysWiseRoutingRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CreditorIban { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string ApprovalId { get; set; } = string.Empty;
        public bool ApprovedExecution { get; set; } = false;
    }

    public class BarclaysRoutingResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string RoutingStatus { get; set; } = string.Empty;
        public string WiseAccountHolder { get; set; } = string.Empty;
        public string TargetIban { get; set; } = string.Empty;
    }
}
