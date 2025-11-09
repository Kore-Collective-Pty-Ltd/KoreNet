using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public class ForcedCreditService : IForcedCreditService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<ForcedCreditService> _logger;
        private readonly ISettlementTransactionRepository _settlementRepo;
        private readonly IConfiguration _configuration;

        public ForcedCreditService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<ForcedCreditService> logger,
            ISettlementTransactionRepository settlementRepo,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
            _settlementRepo = settlementRepo;
            _configuration = configuration;
        }

        public async Task<ForcedCreditResult> ExecuteForcedCreditAsync(ForcedCreditRequest request)
        {
            await _auditTrail.LogAsync("ForcedCreditExecution", new
            {
                requestId = request.RequestId,
                totalAmount = request.TotalAmount,
                currency = request.Currency,
                priority = request.Priority,
                settlementMode = request.SettlementMode
            });

            var validationResult = await ValidateRiskLimitsAsync(request);
            if (!validationResult.IsValid)
            {
                return new ForcedCreditResult
                {
                    Success = false,
                    Error = validationResult.ErrorMessage,
                    RequestId = request.RequestId
                };
            }

            var executionResult = await ExecuteImmediateSettlementAsync(request);

            var result = new ForcedCreditResult
            {
                Success = true,
                RequestId = request.RequestId,
                ExecutedAmount = request.TotalAmount,
                Currency = request.Currency,
                SettlementMode = request.SettlementMode,
                ExecutionReference = executionResult.Reference,
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            await _auditTrail.LogAsync("ForcedCreditExecuted", new
            {
                requestId = request.RequestId,
                executedAmount = result.ExecutedAmount,
                executionReference = result.ExecutionReference
            });

            return result;
        }

        public async Task<EmergencyOverrideResult> ExecuteEmergencyOverrideAsync(EmergencyOverrideRequest request)
        {
            await _auditTrail.LogAsync("EmergencyOverrideExecution", new
            {
                overrideId = request.OverrideId,
                reason = request.Reason,
                amount = request.Amount,
                regulatoryAuth = request.RegulatoryAuthorizationCode
            });

            if (request.AuthorizedSigners.Count < 2)
            {
                return new EmergencyOverrideResult
                {
                    Success = false,
                    Error = "Emergency override requires minimum 2/3 authorized signers",
                    OverrideId = request.OverrideId
                };
            }

            var result = new EmergencyOverrideResult
            {
                Success = true,
                OverrideId = request.OverrideId,
                ExecutedAmount = request.Amount,
                Currency = request.Currency,
                Reason = request.Reason,
                RegulatoryAuthCode = request.RegulatoryAuthorizationCode,
                ExecutionReference = $"EMERGENCY_{DateTime.UtcNow:yyyyMMdd}_{Guid.NewGuid().ToString()[..8]}",
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            await _auditTrail.LogAsync("EmergencyOverrideCompleted", new
            {
                overrideId = request.OverrideId,
                executionReference = result.ExecutionReference,
                regulatoryAuth = request.RegulatoryAuthorizationCode
            });

            return result;
        }

        public async Task<ForcedCreditSystemStatus> GetSystemStatusAsync()
        {
            await Task.Delay(1);

            return new ForcedCreditSystemStatus
            {
                Status = "operational",
                RbzConnected = true,
                FicConnected = true,
                SniffSniffActive = true,
                EmergencyOverrideEnabled = true,
                RiskLimits = new Dictionary<string, object>
                {
                    ["daily_limit_zar"] = 10000000000,
                    ["daily_limit_usd"] = 2000000000,
                    ["max_transaction_zar"] = 5000000000,
                    ["max_transaction_usd"] = 500000000,
                    ["auto_freeze_threshold_zar"] = 15000000000,
                    ["auto_freeze_threshold_usd"] = 3000000000
                },
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }

        private async Task<(bool IsValid, string ErrorMessage)> ValidateRiskLimitsAsync(ForcedCreditRequest request)
        {
            await Task.Delay(1);

            var minimumAmount = request.Currency switch
            {
                "USD" => 5m,
                "ZAR" => 100m,
                "EUR" => 5m,
                "GBP" => 5m,
                _ => 5m
            };

            if (request.TotalAmount < minimumAmount)
            {
                return (false, $"Transaction amount must be at least {minimumAmount} {request.Currency} for flash settlements");
            }

            if (request.Currency == "ZAR" && request.TotalAmount > 5000000000)
            {
                return (false, "Transaction exceeds maximum ZAR limit of 5B per transaction");
            }

            if (request.Currency == "USD" && request.TotalAmount > 500000000)
            {
                return (false, "Transaction exceeds maximum USD limit of 500M per transaction");
            }

            var dailyTotal = await GetDailyForcedCreditTotalAsync(request.Currency);
            var dailyLimit = request.Currency == "ZAR" ? 10000000000 : 2000000000;

            if ((decimal)dailyTotal + request.TotalAmount > dailyLimit)
            {
                return (false, $"Transaction would exceed daily {request.Currency} limit");
            }

            return (true, string.Empty);
        }

        private async Task<double> GetDailyForcedCreditTotalAsync(string currency)
        {
            var today = DateTime.UtcNow.Date;
            var tomorrow = today.AddDays(1);
            
            var transactions = await _settlementRepo.GetPendingForPostAsync(1000);
            var dailyTotal = transactions
                .Where(t => t.CreatedAt >= today && t.CreatedAt < tomorrow)
                .Where(t => t.Currency == currency)
                .Where(t => t.Description?.Contains("FORCED_CREDIT", StringComparison.OrdinalIgnoreCase) == true)
                .Sum(t => (double)t.Amount);
            
            _logger.LogInformation("Daily forced credit total for {Currency}: {Total}", currency, dailyTotal);
            return dailyTotal;
        }

        private async Task<ExecutionResult> ExecuteImmediateSettlementAsync(ForcedCreditRequest request)
        {
            try
            {
                var requiresAck = _configuration.GetValue<bool>("ForcedCredit:RequiresAcknowledgement", true);
                var ackProvided = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK") == "yes";
                
                if (requiresAck && !ackProvided)
                {
                    _logger.LogError("Forced credit settlement requires explicit user acknowledgement. Set KORENET_DEMO_ACK=yes to proceed.");
                    throw new InvalidOperationException("Forced credit settlement requires explicit user acknowledgement. This operation cannot execute in production without confirmed approval.");
                }
                
                var settlementEntity = new SettlementTransactionEntity
                {
                    PaymentId = request.RequestId,
                    Status = "SETTLED",
                    GlPosted = false,
                    Amount = request.TotalAmount,
                    Currency = request.Currency,
                    Description = $"FORCED_CREDIT - Priority: {request.Priority} - Mode: {request.SettlementMode}",
                    SettlementReference = $"FC_{request.Priority}_{DateTime.UtcNow:yyyyMMdd}_{Guid.NewGuid().ToString()[..8]}",
                    SettledAt = DateTime.UtcNow,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        priority = request.Priority,
                        settlementMode = request.SettlementMode,
                        requestId = request.RequestId,
                        forcedCreditType = "IMMEDIATE_SETTLEMENT"
                    })
                };
                
                await _settlementRepo.CreateAsync(settlementEntity);
                
                _logger.LogInformation("Forced credit settlement executed: {Reference}", settlementEntity.SettlementReference);
                
                return new ExecutionResult
                {
                    Reference = settlementEntity.SettlementReference ?? "",
                    Status = "SETTLED",
                    Timestamp = DateTime.UtcNow.ToString("O")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute forced credit settlement for request {RequestId}", request.RequestId);
                throw new InvalidOperationException($"Forced credit settlement failed: {ex.Message}", ex);
            }
        }
    }

    public class ExecutionResult
    {
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }
}
