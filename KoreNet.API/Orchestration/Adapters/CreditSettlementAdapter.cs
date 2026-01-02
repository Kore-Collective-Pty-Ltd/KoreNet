using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface ICreditSettlementAdapter
    {
        Task<OrchestrationResult> ValidateAsync(CreditSettlementValidationRequest request);
        Task<OrchestrationResult> ExecuteAsync(CreditSettlementExecutionRequest request);
        Task<OrchestrationResult> AutoApproveAsync(string settlementId);
    }
    
    public class CreditSettlementAdapter : ICreditSettlementAdapter
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<CreditSettlementAdapter> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        
        public CreditSettlementAdapter(
            IHttpClientFactory httpClientFactory,
            ILogger<CreditSettlementAdapter> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
        }
        
        public async Task<OrchestrationResult> ValidateAsync(CreditSettlementValidationRequest request)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                _logger.LogInformation("Validating credit settlement for amount {Amount} {Currency}", 
                    request.Amount, request.Currency);
                
                await _auditTrail.LogAsync("CreditSettlementValidationInitiated", new
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    FromAccount = request.FromAccount,
                    ToAccount = request.ToAccount,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                var client = _httpClientFactory.CreateClient("CreditSettlement");
                var settlementUrl = _configuration["CreditSettlement:BaseUrl"] ?? "https://settlement.korenet.cloud";
                
                var response = await client.PostAsJsonAsync($"{settlementUrl}/api/settlement/validate", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    fromAccount = request.FromAccount,
                    toAccount = request.ToAccount,
                    settlementType = request.SettlementType,
                    correlationId = correlationId
                });
                
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<CreditSettlementValidationResponse>();
                
                await _auditTrail.LogAsync("CreditSettlementValidationCompleted", new
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ValidationResult = result?.IsValid,
                    ValidationErrors = result?.ValidationErrors,
                    Success = true,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = result?.IsValid ?? false,
                    OrchestrationId = correlationId,
                    Message = result?.IsValid == true 
                        ? "Credit settlement validation passed" 
                        : $"Credit settlement validation failed: {string.Join(", ", result?.ValidationErrors ?? new List<string>())}",
                    CorrelationId = correlationId,
                    Result = new Dictionary<string, object>
                    {
                        ["isValid"] = result?.IsValid ?? false,
                        ["validationErrors"] = result?.ValidationErrors ?? new List<string>(),
                        ["settlementId"] = result?.SettlementId ?? string.Empty,
                        ["estimatedSettlementTime"] = result?.EstimatedSettlementTime ?? DateTime.UtcNow
                    },
                    ExecutedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, object>
                    {
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["settlementType"] = request.SettlementType
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating credit settlement");
                
                await _auditTrail.LogAsync("CreditSettlementValidationFailed", new
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Error = ex.Message,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = false,
                    OrchestrationId = correlationId,
                    Message = $"Failed to validate credit settlement: {ex.Message}",
                    CorrelationId = correlationId,
                    ExecutedAt = DateTime.UtcNow
                };
            }
        }
        
        public async Task<OrchestrationResult> ExecuteAsync(CreditSettlementExecutionRequest request)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                _logger.LogInformation("Executing credit settlement {SettlementId}", request.SettlementId);
                
                await _auditTrail.LogAsync("CreditSettlementExecutionInitiated", new
                {
                    SettlementId = request.SettlementId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                var client = _httpClientFactory.CreateClient("CreditSettlement");
                var settlementUrl = _configuration["CreditSettlement:BaseUrl"] ?? "https://settlement.korenet.cloud";
                
                var response = await client.PostAsJsonAsync($"{settlementUrl}/api/settlement/execute", new
                {
                    settlementId = request.SettlementId,
                    amount = request.Amount,
                    currency = request.Currency,
                    fromAccount = request.FromAccount,
                    toAccount = request.ToAccount,
                    autoApprove = request.AutoApprove,
                    correlationId = correlationId
                });
                
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<CreditSettlementExecutionResponse>();
                
                await _auditTrail.LogAsync("CreditSettlementExecutionCompleted", new
                {
                    SettlementId = request.SettlementId,
                    TransactionId = result?.TransactionId,
                    Status = result?.Status,
                    Success = true,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = true,
                    OrchestrationId = correlationId,
                    Message = $"Credit settlement {request.SettlementId} executed successfully",
                    CorrelationId = correlationId,
                    Result = new Dictionary<string, object>
                    {
                        ["settlementId"] = request.SettlementId,
                        ["transactionId"] = result?.TransactionId ?? string.Empty,
                        ["status"] = result?.Status ?? "completed",
                        ["settledAmount"] = result?.SettledAmount ?? request.Amount,
                        ["settledCurrency"] = result?.SettledCurrency ?? request.Currency,
                        ["settlementTime"] = result?.SettlementTime ?? DateTime.UtcNow
                    },
                    ExecutedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, object>
                    {
                        ["autoApprove"] = request.AutoApprove,
                        ["confirmationNumber"] = result?.ConfirmationNumber ?? string.Empty
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing credit settlement {SettlementId}", request.SettlementId);
                
                await _auditTrail.LogAsync("CreditSettlementExecutionFailed", new
                {
                    SettlementId = request.SettlementId,
                    Error = ex.Message,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = false,
                    OrchestrationId = correlationId,
                    Message = $"Failed to execute credit settlement: {ex.Message}",
                    CorrelationId = correlationId,
                    ExecutedAt = DateTime.UtcNow
                };
            }
        }
        
        public async Task<OrchestrationResult> AutoApproveAsync(string settlementId)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                _logger.LogInformation("Auto-approving credit settlement {SettlementId}", settlementId);
                
                await _auditTrail.LogAsync("CreditSettlementAutoApproveInitiated", new
                {
                    SettlementId = settlementId,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                var client = _httpClientFactory.CreateClient("CreditSettlement");
                var settlementUrl = _configuration["CreditSettlement:BaseUrl"] ?? "https://settlement.korenet.cloud";
                
                var response = await client.PostAsJsonAsync($"{settlementUrl}/api/settlement/auto-approve", new
                {
                    settlementId = settlementId,
                    correlationId = correlationId
                });
                
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<CreditSettlementAutoApproveResponse>();
                
                await _auditTrail.LogAsync("CreditSettlementAutoApproveCompleted", new
                {
                    SettlementId = settlementId,
                    ApprovalStatus = result?.ApprovalStatus,
                    Success = true,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = true,
                    OrchestrationId = correlationId,
                    Message = $"Credit settlement {settlementId} auto-approved successfully",
                    CorrelationId = correlationId,
                    Result = new Dictionary<string, object>
                    {
                        ["settlementId"] = settlementId,
                        ["approvalStatus"] = result?.ApprovalStatus ?? "approved",
                        ["approvedBy"] = "system-auto-approval",
                        ["approvalTime"] = DateTime.UtcNow
                    },
                    ExecutedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error auto-approving credit settlement {SettlementId}", settlementId);
                
                await _auditTrail.LogAsync("CreditSettlementAutoApproveFailed", new
                {
                    SettlementId = settlementId,
                    Error = ex.Message,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow
                });
                
                return new OrchestrationResult
                {
                    Success = false,
                    OrchestrationId = correlationId,
                    Message = $"Failed to auto-approve credit settlement: {ex.Message}",
                    CorrelationId = correlationId,
                    ExecutedAt = DateTime.UtcNow
                };
            }
        }
    }
    
    public class CreditSettlementValidationRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public string SettlementType { get; set; } = "T+0";
    }
    
    public class CreditSettlementValidationResponse
    {
        public bool IsValid { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public string SettlementId { get; set; } = string.Empty;
        public DateTime EstimatedSettlementTime { get; set; }
    }
    
    public class CreditSettlementExecutionRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public bool AutoApprove { get; set; }
    }
    
    public class CreditSettlementExecutionResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal SettledAmount { get; set; }
        public string SettledCurrency { get; set; } = string.Empty;
        public DateTime SettlementTime { get; set; }
        public string ConfirmationNumber { get; set; } = string.Empty;
    }
    
    public class CreditSettlementAutoApproveResponse
    {
        public string ApprovalStatus { get; set; } = string.Empty;
    }
}
