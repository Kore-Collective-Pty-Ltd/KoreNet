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
        private readonly IVaultForcedCreditRepository _forcedCreditRepo;
        private readonly IConfiguration _configuration;

        public ForcedCreditService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<ForcedCreditService> logger,
            ISettlementTransactionRepository settlementRepo,
            IVaultForcedCreditRepository forcedCreditRepo,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
            _settlementRepo = settlementRepo;
            _forcedCreditRepo = forcedCreditRepo;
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

        public async Task<List<ForcedCreditListItem>> GetForcedCreditsByLookbackAsync(int lookbackHours, string? currency = null, string? bankName = null)
        {
            var sanitizedCurrency = SanitizeLogInput(currency);
            var sanitizedBankName = SanitizeLogInput(bankName);
            _logger.LogInformation("Fetching forced credits with lookback {LookbackHours}h, currency={Currency}, bank={Bank}", 
                lookbackHours, sanitizedCurrency, sanitizedBankName);

            List<VaultForcedCreditEntity> entities;
            
            if (!string.IsNullOrEmpty(currency))
            {
                entities = await _forcedCreditRepo.GetByLookbackAndCurrencyAsync(lookbackHours, currency);
            }
            else if (!string.IsNullOrEmpty(bankName))
            {
                entities = await _forcedCreditRepo.GetByLookbackAndBankAsync(lookbackHours, bankName);
            }
            else
            {
                entities = await _forcedCreditRepo.GetByLookbackAsync(lookbackHours);
            }

            return entities.Select(MapToListItem).ToList();
        }

        public async Task<ForcedCreditDetailResponse?> GetForcedCreditByIdAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
                return null;

            return MapToDetailResponse(entity);
        }

        public async Task<ForcedCreditDetailResponse?> GetForcedCreditByCorrelationIdAsync(string correlationId)
        {
            var entity = await _forcedCreditRepo.GetByCorrelationIdAsync(correlationId);
            if (entity == null)
                return null;

            return MapToDetailResponse(entity);
        }

        public async Task<List<ForcedCreditListItem>> GetForcedCreditsByStatusAsync(string status)
        {
            var entities = await _forcedCreditRepo.GetByStatusAsync(status);
            return entities.Select(MapToListItem).ToList();
        }

        public async Task<List<ForcedCreditListItem>> GetForcedCreditsByClassificationAsync(string classification)
        {
            var entities = await _forcedCreditRepo.GetByClassificationAsync(classification);
            return entities.Select(MapToListItem).ToList();
        }

        public async Task<ForcedCreditSummaryResponse> GetForcedCreditSummaryAsync(int lookbackHours)
        {
            var entities = await _forcedCreditRepo.GetByLookbackAsync(lookbackHours);
            var fromDate = DateTime.UtcNow.AddHours(-lookbackHours);

            var summary = new ForcedCreditSummaryResponse
            {
                TotalCount = entities.Count,
                LookbackHours = lookbackHours,
                FromDate = fromDate,
                ToDate = DateTime.UtcNow,
                CountByStatus = entities.GroupBy(e => e.Status).ToDictionary(g => g.Key, g => g.Count()),
                CountByClassification = entities.Where(e => e.Classification != null).GroupBy(e => e.Classification!).ToDictionary(g => g.Key, g => g.Count()),
                TotalAmountByCurrency = entities.GroupBy(e => e.Currency).ToDictionary(g => g.Key, g => g.Sum(e => e.Amount)),
                CountByBank = entities.Where(e => e.TargetBankName != null).GroupBy(e => e.TargetBankName!).ToDictionary(g => g.Key, g => g.Count()),
                FixedCount = entities.Count(e => e.Classification == "VISIBLE_AND_SPENDABLE"),
                PendingCount = entities.Count(e => e.Status == "PENDING" || e.Status == "IN_PROGRESS"),
                BlockedCount = entities.Count(e => e.Classification == "BLOCKED_BY_COMPLIANCE_OR_AML")
            };

            return summary;
        }

        public async Task<ForcedCreditTraceResponse?> TraceForcedCreditAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
                return null;

            var trace = new ForcedCreditTraceResponse
            {
                Id = entity.Id,
                CorrelationId = entity.CorrelationId,
                Uetr = entity.Uetr,
                CurrentState = entity.Classification ?? entity.Status,
                IsComplete = entity.Classification == "VISIBLE_AND_SPENDABLE",
                TraceSteps = new List<TraceStep>()
            };

            trace.TraceSteps.Add(new TraceStep
            {
                StepNumber = 1,
                StepName = "Vault Creation",
                Status = "COMPLETED",
                CompletedAt = entity.CreatedAt,
                Details = $"Forced credit created in vault {entity.VaultId}"
            });

            if (entity.SovereignLickSignature != null || entity.StandardLickSignature != null || entity.UniversalLickSignature != null)
            {
                trace.TraceSteps.Add(new TraceStep
                {
                    StepNumber = 2,
                    StepName = "LICK Signing",
                    Status = "COMPLETED",
                    CompletedAt = entity.UpdatedAt ?? entity.CreatedAt,
                    Details = $"Sovereign: {(entity.SovereignLickSignature != null ? "Yes" : "No")}, Standard: {(entity.StandardLickSignature != null ? "Yes" : "No")}, Universal: {(entity.UniversalLickSignature != null ? "Yes" : "No")}"
                });
            }

            if (entity.SettlementReference != null)
            {
                trace.TraceSteps.Add(new TraceStep
                {
                    StepNumber = 3,
                    StepName = "Universal Settlement",
                    Status = entity.SettledAt != null ? "COMPLETED" : "PENDING",
                    CompletedAt = entity.SettledAt,
                    Details = $"Settlement Reference: {entity.SettlementReference}"
                });
            }

            if (entity.BankCommonAccountStatus != null || entity.BankSuspenseStatus != null)
            {
                trace.TraceSteps.Add(new TraceStep
                {
                    StepNumber = 4,
                    StepName = "Bank Processing",
                    Status = entity.CustomerLedgerStatus == "POSTED" ? "COMPLETED" : "IN_PROGRESS",
                    CompletedAt = entity.PostedAt,
                    Details = $"Common: {entity.BankCommonAccountStatus ?? "N/A"}, Suspense: {entity.BankSuspenseStatus ?? "N/A"}, Ledger: {entity.CustomerLedgerStatus ?? "N/A"}"
                });
            }

            if (entity.VisibilityStatus != null)
            {
                trace.TraceSteps.Add(new TraceStep
                {
                    StepNumber = 5,
                    StepName = "Visibility Sync",
                    Status = entity.IsSpendable ? "COMPLETED" : "PENDING",
                    CompletedAt = entity.VisibleAt,
                    Details = $"Visibility: {entity.VisibilityStatus}, Spendable: {entity.IsSpendable}"
                });
            }

            if (!trace.IsComplete)
            {
                trace.NextAction = DetermineNextAction(entity);
            }

            return trace;
        }

        private string DetermineNextAction(VaultForcedCreditEntity entity)
        {
            return entity.Classification switch
            {
                "IN_VAULT_ONLY" => "Push to Universal Settlement",
                "IN_UNIVERSAL_SETTLEMENT_PENDING_BANK" => "Retry bank push or regenerate settlement confirmation",
                "IN_BANK_COMMON_OR_SUSPENSE" => "Call bank /coreledger/suspense/release-to-customer",
                "ON_CUSTOMER_LEDGER_NOT_VISIBLE" => "Trigger posting authority and visibility sync",
                "BLOCKED_BY_COMPLIANCE_OR_AML" => "Manual review required - compliance block",
                _ => "Review status and determine appropriate action"
            };
        }

        private ForcedCreditListItem MapToListItem(VaultForcedCreditEntity entity)
        {
            return new ForcedCreditListItem
            {
                Id = entity.Id,
                VaultId = entity.VaultId,
                CorrelationId = entity.CorrelationId,
                Uetr = entity.Uetr,
                Amount = entity.Amount,
                Currency = entity.Currency,
                Status = entity.Status,
                Classification = entity.Classification,
                BeneficiaryName = entity.BeneficiaryName,
                BeneficiaryAccountNumber = entity.BeneficiaryAccountNumber,
                BeneficiaryIban = entity.BeneficiaryIban,
                TargetBankName = entity.TargetBankName,
                TargetBankSwift = entity.TargetBankSwift,
                CreatedAt = entity.CreatedAt,
                SettledAt = entity.SettledAt,
                IsSpendable = entity.IsSpendable
            };
        }

        private static string? SanitizeLogInput(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return input;
            
            return input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ");
        }

        private ForcedCreditDetailResponse MapToDetailResponse(VaultForcedCreditEntity entity)
        {
            return new ForcedCreditDetailResponse
            {
                Id = entity.Id,
                VaultId = entity.VaultId,
                CorrelationId = entity.CorrelationId,
                Uetr = entity.Uetr,
                Amount = entity.Amount,
                Currency = entity.Currency,
                Status = entity.Status,
                Classification = entity.Classification,
                Beneficiary = new ForcedCreditBeneficiaryInfo
                {
                    Name = entity.BeneficiaryName,
                    AccountNumber = entity.BeneficiaryAccountNumber,
                    Iban = entity.BeneficiaryIban,
                    BankName = entity.TargetBankName,
                    BankSwift = entity.TargetBankSwift,
                    BankBranch = entity.TargetBankBranch
                },
                Settlement = new SettlementInfo
                {
                    Reference = entity.SettlementReference,
                    UsiId = entity.UsiId,
                    InitiatorKoreId = entity.InitiatorKoreId,
                    Priority = entity.Priority
                },
                LickSignatures = new LickSignatureInfo
                {
                    SovereignLick = entity.SovereignLickSignature,
                    StandardLick = entity.StandardLickSignature,
                    UniversalLick = entity.UniversalLickSignature
                },
                BankStatus = new BankStatusInfo
                {
                    CommonAccountStatus = entity.BankCommonAccountStatus,
                    SuspenseStatus = entity.BankSuspenseStatus,
                    CustomerLedgerStatus = entity.CustomerLedgerStatus,
                    VisibilityStatus = entity.VisibilityStatus,
                    IsSpendable = entity.IsSpendable
                },
                Timestamps = new TimestampInfo
                {
                    CreatedAt = entity.CreatedAt,
                    UpdatedAt = entity.UpdatedAt,
                    SettledAt = entity.SettledAt,
                    PostedAt = entity.PostedAt,
                    VisibleAt = entity.VisibleAt
                },
                LastError = entity.LastError,
                RetryCount = entity.RetryCount,
                Metadata = entity.Metadata
            };
        }
    }

    public class ExecutionResult
    {
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }
}
