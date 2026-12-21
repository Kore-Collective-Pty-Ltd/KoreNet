using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using System.Text.Json;
using System.Net.Http.Json;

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
        private readonly global::Common.Fabric.Services.IUniversalSettlementService _universalSettlementService;
        private readonly ILickKeyService _lickKeyService;
        private readonly HttpClient _httpClient;

        public ForcedCreditService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<ForcedCreditService> logger,
            ISettlementTransactionRepository settlementRepo,
            IVaultForcedCreditRepository forcedCreditRepo,
            IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalSettlementService universalSettlementService,
            ILickKeyService lickKeyService,
            IHttpClientFactory httpClientFactory)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
            _settlementRepo = settlementRepo;
            _forcedCreditRepo = forcedCreditRepo;
            _configuration = configuration;
            _universalSettlementService = universalSettlementService;
            _lickKeyService = lickKeyService;
            _httpClient = httpClientFactory.CreateClient("BankCoreLedger");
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

            // Apply LICK signatures for emergency override
            var lickSignature = await _lickKeyService.SignAsync(
                $"{request.OverrideId}|{request.Amount}|{request.Currency}|{request.RegulatoryAuthorizationCode}",
                "emergency-override-signer");

            var result = new EmergencyOverrideResult
            {
                // The quorum check and the LICK signature above are the authorisation.
                // No settlement call is made here, so nothing has moved and no execution
                // reference exists to report - inventing one would assert a payment that
                // never happened.
                Success = true,
                MovementExecuted = false,
                OverrideId = request.OverrideId,
                ExecutedAmount = 0m,
                Currency = request.Currency,
                Reason = request.Reason,
                RegulatoryAuthCode = request.RegulatoryAuthorizationCode,
                AuthorizationReference = lickSignature,
                ExecutionReference = string.Empty,
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            await _auditTrail.LogAsync("EmergencyOverrideCompleted", new
            {
                overrideId = request.OverrideId,
                executionReference = result.ExecutionReference,
                regulatoryAuth = request.RegulatoryAuthorizationCode,
                lickSignature
            });

            return result;
        }

        public async Task<ForcedCreditSystemStatus> GetSystemStatusAsync()
        {
            var status = new ForcedCreditSystemStatus
            {
                Status = "operational",
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            // Check real connectivity to RBZ/FIC compliance services
            try
            {
                var rbzEndpoint = _configuration["Compliance:RbzEndpoint"] ?? "https://compliance.korenet.cloud/api/v1/rbz/health";
                var rbzResponse = await _httpClient.GetAsync(rbzEndpoint);
                status.RbzConnected = rbzResponse.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to check RBZ connectivity");
                status.RbzConnected = false;
            }

            try
            {
                var ficEndpoint = _configuration["Compliance:FicEndpoint"] ?? "https://compliance.korenet.cloud/api/v1/fic/health";
                var ficResponse = await _httpClient.GetAsync(ficEndpoint);
                status.FicConnected = ficResponse.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to check FIC connectivity");
                status.FicConnected = false;
            }

            try
            {
                var sniffSniffEndpoint = _configuration["SniffSniff:Endpoint"] ?? "https://sniffsniff.korenet.cloud/api/v1/health";
                var sniffResponse = await _httpClient.GetAsync(sniffSniffEndpoint);
                status.SniffSniffActive = sniffResponse.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to check SniffSniff connectivity");
                status.SniffSniffActive = false;
            }

            status.EmergencyOverrideEnabled = _configuration.GetValue<bool>("ForcedCredit:EmergencyOverrideEnabled", true);

            // Get risk limits from configuration
            status.RiskLimits = new Dictionary<string, object>
            {
                ["daily_limit_zar"] = _configuration.GetValue<long>("ForcedCredit:DailyLimitZar", 10000000000),
                ["daily_limit_usd"] = _configuration.GetValue<long>("ForcedCredit:DailyLimitUsd", 2000000000),
                ["max_transaction_zar"] = _configuration.GetValue<long>("ForcedCredit:MaxTransactionZar", 5000000000),
                ["max_transaction_usd"] = _configuration.GetValue<long>("ForcedCredit:MaxTransactionUsd", 500000000),
                ["auto_freeze_threshold_zar"] = _configuration.GetValue<long>("ForcedCredit:AutoFreezeThresholdZar", 15000000000),
                ["auto_freeze_threshold_usd"] = _configuration.GetValue<long>("ForcedCredit:AutoFreezeThresholdUsd", 3000000000)
            };

            return status;
        }

        private async Task<(bool IsValid, string ErrorMessage)> ValidateRiskLimitsAsync(ForcedCreditRequest request)
        {
            var minimumAmount = request.Currency switch
            {
                "USD" => _configuration.GetValue<decimal>("ForcedCredit:MinAmountUsd", 5m),
                "ZAR" => _configuration.GetValue<decimal>("ForcedCredit:MinAmountZar", 100m),
                "EUR" => _configuration.GetValue<decimal>("ForcedCredit:MinAmountEur", 5m),
                "GBP" => _configuration.GetValue<decimal>("ForcedCredit:MinAmountGbp", 5m),
                _ => 5m
            };

            if (request.TotalAmount < minimumAmount)
            {
                return (false, $"Transaction amount must be at least {minimumAmount} {request.Currency} for flash settlements");
            }

            var maxTransactionZar = _configuration.GetValue<decimal>("ForcedCredit:MaxTransactionZar", 5000000000);
            var maxTransactionUsd = _configuration.GetValue<decimal>("ForcedCredit:MaxTransactionUsd", 500000000);

            if (request.Currency == "ZAR" && request.TotalAmount > maxTransactionZar)
            {
                return (false, $"Transaction exceeds maximum ZAR limit of {maxTransactionZar:N0} per transaction");
            }

            if (request.Currency == "USD" && request.TotalAmount > maxTransactionUsd)
            {
                return (false, $"Transaction exceeds maximum USD limit of {maxTransactionUsd:N0} per transaction");
            }

            var dailyTotal = await GetDailyForcedCreditTotalAsync(request.Currency);
            var dailyLimitZar = _configuration.GetValue<decimal>("ForcedCredit:DailyLimitZar", 10000000000);
            var dailyLimitUsd = _configuration.GetValue<decimal>("ForcedCredit:DailyLimitUsd", 2000000000);
            var dailyLimit = request.Currency == "ZAR" ? dailyLimitZar : dailyLimitUsd;

            if ((decimal)dailyTotal + request.TotalAmount > dailyLimit)
            {
                return (false, $"Transaction would exceed daily {request.Currency} limit of {dailyLimit:N0}");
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
                // Apply LICK signature for settlement authorization
                var lickSignature = await _lickKeyService.SignAsync(
                    $"{request.RequestId}|{request.TotalAmount}|{request.Currency}|{DateTime.UtcNow:O}",
                    "settlement-executor");

                _logger.LogInformation("LICK signature generated for forced credit {RequestId}", request.RequestId);

                // Create settlement via Universal Settlement Service
                var settlementRequest = new global::Common.Fabric.Services.SettlementRequest
                {
                    SettlementId = request.RequestId,
                    Amount = request.TotalAmount,
                    Currency = request.Currency,
                    SourceAccount = request.InitiatorKoreId ?? "forced-credit-source",
                    DestinationAccount = "forced-credit-destination",
                    Metadata = new Dictionary<string, object>
                    {
                        ["priority"] = request.Priority,
                        ["settlementMode"] = request.SettlementMode,
                        ["lickSignature"] = lickSignature
                    }
                };

                var settlementResult = await _universalSettlementService.InitiateSettlementAsync(settlementRequest, CancellationToken.None);

                if (!settlementResult.Success)
                {
                    throw new InvalidOperationException($"Universal Settlement failed: {settlementResult.ErrorMessage}");
                }

                // Record in settlement transaction repository
                // The reference must come from the settlement service. If it returned
                // neither a transaction hash nor a settlement id there is no evidence to
                // record, so the settlement is not marked SETTLED.
                var settlementReference = !string.IsNullOrEmpty(settlementResult.TransactionHash)
                    ? settlementResult.TransactionHash
                    : settlementResult.SettlementId;

                if (string.IsNullOrEmpty(settlementReference))
                {
                    throw new InvalidOperationException(
                        "Universal Settlement reported success but returned no transaction hash or settlement id; " +
                        "the outcome cannot be evidenced and must be reconciled before it is recorded as settled.");
                }

                // Internal KoreNet/ULL settlement only — no bank-originated credit
                // evidence exists at this point, so the record must not claim SETTLED.
                var settlementEntity = new SettlementTransactionEntity
                {
                    PaymentId = request.RequestId,
                    Status = "INTERNAL_SETTLED",
                    GlPosted = false,
                    Amount = request.TotalAmount,
                    Currency = request.Currency,
                    Description = $"FORCED_CREDIT - Priority: {request.Priority} - Mode: {request.SettlementMode}",
                    SettlementReference = settlementReference,
                    SettledAt = null,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        priority = request.Priority,
                        settlementMode = request.SettlementMode,
                        requestId = request.RequestId,
                        forcedCreditType = "IMMEDIATE_SETTLEMENT",
                        lickSignature,
                        universalSettlementId = settlementResult.SettlementId
                    })
                };
                
                await _settlementRepo.CreateAsync(settlementEntity);
                
                _logger.LogInformation("Forced credit settlement executed via Universal Settlement: {Reference}", settlementEntity.SettlementReference);
                
                return new ExecutionResult
                {
                    Reference = settlementEntity.SettlementReference ?? "",
                    Status = "INTERNAL_SETTLED",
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
            var hasCurrencyFilter = !string.IsNullOrWhiteSpace(currency);
            var hasBankFilter = !string.IsNullOrWhiteSpace(bankName);
            _logger.LogInformation("Fetching forced credits with lookback {LookbackHours}h, hasCurrencyFilter={HasCurrencyFilter}, hasBankFilter={HasBankFilter}", 
                lookbackHours, hasCurrencyFilter, hasBankFilter);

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

        // Fix/Repair Methods - Production Operations

        public async Task<ForcedCreditFixResult> FixForcedCreditAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            try
            {
                // Determine fix based on classification
                switch (entity.Classification)
                {
                    case "IN_VAULT_ONLY":
                        return await PushToUniversalSettlementAsync(id);

                    case "IN_UNIVERSAL_SETTLEMENT_PENDING_BANK":
                        return await PushToUniversalSettlementAsync(id); // Retry

                    case "IN_BANK_COMMON_OR_SUSPENSE":
                        return await ReleaseFromSuspenseAsync(id);

                    case "ON_CUSTOMER_LEDGER_NOT_VISIBLE":
                        var postingResult = await TriggerPostingAuthorityAsync(id);
                        if (postingResult.Success)
                        {
                            return await SyncVisibilityAsync(id);
                        }
                        return postingResult;

                    case ComplianceBlockedClassification:
                        return ComplianceBlockedResult(id, "AUTO_FIX", entity.Classification);

                    default:
                        return new ForcedCreditFixResult
                        {
                            Success = false,
                            Error = $"Unknown classification: {entity.Classification}. Manual review required.",
                            ForcedCreditId = id,
                            Operation = "AUTO_FIX",
                            PreviousClassification = entity.Classification ?? "UNKNOWN",
                            ExecutedAt = DateTime.UtcNow
                        };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fix forced credit {Id}", id);
                throw;
            }
        }

        private const string ComplianceBlockedClassification = "BLOCKED_BY_COMPLIANCE_OR_AML";

        private static bool IsComplianceBlocked(string? classification) =>
            string.Equals(classification, ComplianceBlockedClassification, StringComparison.Ordinal);

        /// <summary>
        /// Compliance-blocked credits must never be advanced by any route, not just the auto-fix path.
        /// </summary>
        private ForcedCreditFixResult ComplianceBlockedResult(Guid id, string operation, string? classification)
        {
            _logger.LogWarning(
                "Forced credit {Id} is compliance-blocked; {Operation} refused", id, operation);

            return new ForcedCreditFixResult
            {
                Success = false,
                Error = "Cannot advance compliance-blocked credits. Manual review required.",
                ForcedCreditId = id,
                Operation = operation,
                PreviousClassification = classification ?? "UNKNOWN",
                ExecutedAt = DateTime.UtcNow
            };
        }

        public async Task<ForcedCreditFixResult> PushToUniversalSettlementAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var result = new ForcedCreditFixResult
            {
                ForcedCreditId = id,
                Operation = "PUSH_TO_UNIVERSAL_SETTLEMENT",
                PreviousClassification = entity.Classification ?? "UNKNOWN",
                Steps = new List<FixStep>(),
                ExecutedAt = DateTime.UtcNow
            };

            if (IsComplianceBlocked(entity.Classification))
            {
                return ComplianceBlockedResult(id, "PUSH_TO_UNIVERSAL_SETTLEMENT", entity.Classification);
            }

            try
            {
                // Step 1: Apply LICK signature
                result.Steps.Add(new FixStep
                {
                    StepNumber = 1,
                    StepName = "Apply LICK Signature",
                    Status = "IN_PROGRESS",
                    ExecutedAt = DateTime.UtcNow
                });

                var lickSignature = await _lickKeyService.SignAsync(
                    $"{entity.Id}|{entity.Amount}|{entity.Currency}|{DateTime.UtcNow:O}",
                    "universal-settlement-signer");

                result.Steps[0].Status = "COMPLETED";
                result.Steps[0].Details = "LICK signature generated";
                result.LickSignature = lickSignature;

                // Step 2: Push to Universal Settlement
                result.Steps.Add(new FixStep
                {
                    StepNumber = 2,
                    StepName = "Push to Universal Settlement",
                    Status = "IN_PROGRESS",
                    ApiEndpoint = "universal-settlement/initiate",
                    ExecutedAt = DateTime.UtcNow
                });

                var settlementRequest = new global::Common.Fabric.Services.SettlementRequest
                {
                    SettlementId = entity.CorrelationId,
                    Amount = entity.Amount,
                    Currency = entity.Currency,
                    SourceAccount = entity.VaultId ?? "forced-credit-source",
                    DestinationAccount = entity.BeneficiaryAccountNumber ?? entity.BeneficiaryIban ?? "forced-credit-destination",
                    Metadata = new Dictionary<string, object>
                    {
                        ["priority"] = entity.Priority ?? "NORMAL",
                        ["settlementMode"] = "T+0",
                        ["initiatorKoreId"] = entity.InitiatorKoreId ?? "forced-credit-fix",
                        ["lickSignature"] = lickSignature
                    }
                };

                var settlementResult = await _universalSettlementService.InitiateSettlementAsync(settlementRequest, CancellationToken.None);

                if (!settlementResult.Success)
                {
                    result.Steps[1].Status = "FAILED";
                    result.Steps[1].ErrorMessage = settlementResult.ErrorMessage;
                    result.Success = false;
                    result.Error = $"Universal Settlement failed: {settlementResult.ErrorMessage}";
                    return result;
                }

                var settlementRef = !string.IsNullOrEmpty(settlementResult.TransactionHash) 
                    ? settlementResult.TransactionHash 
                    : settlementResult.SettlementId;

                result.Steps[1].Status = "COMPLETED";
                result.Steps[1].Details = $"Settlement initiated: {settlementRef}";
                result.Steps[1].HttpStatusCode = 200;
                result.SettlementReference = settlementRef;

                // Update entity
                entity.SettlementReference = settlementRef;
                entity.UsiId = settlementResult.SettlementId;
                entity.Classification = "IN_UNIVERSAL_SETTLEMENT_PENDING_BANK";
                entity.UniversalLickSignature = lickSignature;
                entity.UpdatedAt = DateTime.UtcNow;
                entity.RetryCount++;

                await _forcedCreditRepo.UpdateAsync(entity);

                result.Success = true;
                result.NewClassification = entity.Classification;

                await _auditTrail.LogAsync("ForcedCreditPushedToSettlement", new
                {
                    forcedCreditId = id,
                    settlementReference = settlementRef,
                    lickSignature
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to push forced credit {Id} to Universal Settlement", id);
                throw;
            }
        }

        public async Task<ForcedCreditFixResult> ReleaseFromSuspenseAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var result = new ForcedCreditFixResult
            {
                ForcedCreditId = id,
                Operation = "RELEASE_FROM_SUSPENSE",
                PreviousClassification = entity.Classification ?? "UNKNOWN",
                Steps = new List<FixStep>(),
                ExecutedAt = DateTime.UtcNow
            };

            if (IsComplianceBlocked(entity.Classification))
            {
                return ComplianceBlockedResult(id, "RELEASE_FROM_SUSPENSE", entity.Classification);
            }

            try
            {
                // Step 1: Apply Standard LICK signature for customer ledger action
                result.Steps.Add(new FixStep
                {
                    StepNumber = 1,
                    StepName = "Apply Standard LICK Signature",
                    Status = "IN_PROGRESS",
                    ExecutedAt = DateTime.UtcNow
                });

                var lickSignature = await _lickKeyService.SignAsync(
                    $"{entity.Id}|{entity.BeneficiaryAccountNumber}|{entity.Amount}|{DateTime.UtcNow:O}",
                    "standard-lick-signer");

                result.Steps[0].Status = "COMPLETED";
                result.Steps[0].Details = "Standard LICK signature generated";
                result.LickSignature = lickSignature;

                // Step 2: Call bank coreledger suspense release API
                result.Steps.Add(new FixStep
                {
                    StepNumber = 2,
                    StepName = "Release from Bank Suspense",
                    Status = "IN_PROGRESS",
                    ApiEndpoint = "/coreledger/suspense/release-to-customer",
                    ExecutedAt = DateTime.UtcNow
                });

                var bankApiBaseUrl = _configuration[$"BankApis:{entity.TargetBankName}:BaseUrl"] 
                    ?? _configuration["BankApis:Default:BaseUrl"]
                    ?? "https://bank-bridge.korenet.cloud/api/v1";

                var releaseRequest = new
                {
                    transactionId = entity.CorrelationId,
                    accountNumber = entity.BeneficiaryAccountNumber,
                    iban = entity.BeneficiaryIban,
                    amount = entity.Amount,
                    currency = entity.Currency,
                    lickSignature,
                    uetr = entity.Uetr
                };

                var response = await _httpClient.PostAsJsonAsync(
                    $"{bankApiBaseUrl}/coreledger/suspense/release-to-customer",
                    releaseRequest);

                result.Steps[1].HttpStatusCode = (int)response.StatusCode;

                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    result.Steps[1].Status = "FAILED";
                    result.Steps[1].ErrorMessage = errorContent;
                    result.Success = false;
                    result.Error = $"Bank suspense release failed: {errorContent}";
                    return result;
                }

                var bankResponse = await response.Content.ReadAsStringAsync();
                result.Steps[1].Status = "COMPLETED";
                result.Steps[1].Details = "Funds released from suspense to customer ledger";
                result.BankReference = bankResponse;
                result.ApiResponse = bankResponse;

                // Update entity
                entity.BankSuspenseStatus = "RELEASED";
                entity.CustomerLedgerStatus = "PENDING_POST";
                entity.Classification = "ON_CUSTOMER_LEDGER_NOT_VISIBLE";
                entity.StandardLickSignature = lickSignature;
                entity.UpdatedAt = DateTime.UtcNow;
                entity.RetryCount++;

                await _forcedCreditRepo.UpdateAsync(entity);

                result.Success = true;
                result.NewClassification = entity.Classification;

                await _auditTrail.LogAsync("ForcedCreditReleasedFromSuspense", new
                {
                    forcedCreditId = id,
                    bankReference = bankResponse,
                    lickSignature
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release forced credit {Id} from suspense", id);
                throw;
            }
        }

        public async Task<ForcedCreditFixResult> TriggerPostingAuthorityAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var result = new ForcedCreditFixResult
            {
                ForcedCreditId = id,
                Operation = "TRIGGER_POSTING_AUTHORITY",
                PreviousClassification = entity.Classification ?? "UNKNOWN",
                Steps = new List<FixStep>(),
                ExecutedAt = DateTime.UtcNow
            };

            if (IsComplianceBlocked(entity.Classification))
            {
                return ComplianceBlockedResult(id, "TRIGGER_POSTING_AUTHORITY", entity.Classification);
            }

            try
            {
                // Step 1: Apply Standard + Universal LICK signatures
                result.Steps.Add(new FixStep
                {
                    StepNumber = 1,
                    StepName = "Apply LICK Signatures",
                    Status = "IN_PROGRESS",
                    ExecutedAt = DateTime.UtcNow
                });

                var standardLick = await _lickKeyService.SignAsync(
                    $"{entity.Id}|posting-authority|{DateTime.UtcNow:O}",
                    "standard-lick-signer");

                var universalLick = await _lickKeyService.SignAsync(
                    $"{entity.Id}|{entity.SettlementReference}|{DateTime.UtcNow:O}",
                    "universal-lick-signer");

                result.Steps[0].Status = "COMPLETED";
                result.Steps[0].Details = "Standard and Universal LICK signatures generated";
                result.LickSignature = $"Standard: {standardLick}, Universal: {universalLick}";

                // Step 2: Call bank posting authority API
                result.Steps.Add(new FixStep
                {
                    StepNumber = 2,
                    StepName = "Trigger Posting Authority",
                    Status = "IN_PROGRESS",
                    ApiEndpoint = "/coreledger/posting-authority",
                    ExecutedAt = DateTime.UtcNow
                });

                var bankApiBaseUrl = _configuration[$"BankApis:{entity.TargetBankName}:BaseUrl"] 
                    ?? _configuration["BankApis:Default:BaseUrl"]
                    ?? "https://bank-bridge.korenet.cloud/api/v1";

                var postingRequest = new
                {
                    transactionId = entity.CorrelationId,
                    accountNumber = entity.BeneficiaryAccountNumber,
                    iban = entity.BeneficiaryIban,
                    amount = entity.Amount,
                    currency = entity.Currency,
                    standardLickSignature = standardLick,
                    universalLickSignature = universalLick,
                    uetr = entity.Uetr,
                    settlementReference = entity.SettlementReference
                };

                var response = await _httpClient.PostAsJsonAsync(
                    $"{bankApiBaseUrl}/coreledger/posting-authority",
                    postingRequest);

                result.Steps[1].HttpStatusCode = (int)response.StatusCode;

                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    result.Steps[1].Status = "FAILED";
                    result.Steps[1].ErrorMessage = errorContent;
                    result.Success = false;
                    result.Error = $"Posting authority failed: {errorContent}";
                    return result;
                }

                var bankResponse = await response.Content.ReadAsStringAsync();
                result.Steps[1].Status = "COMPLETED";
                result.Steps[1].Details = "Posting authority triggered successfully";
                result.BankReference = bankResponse;
                result.ApiResponse = bankResponse;

                // Update entity
                entity.CustomerLedgerStatus = "POSTED";
                entity.PostedAt = DateTime.UtcNow;
                entity.StandardLickSignature = standardLick;
                entity.UniversalLickSignature = universalLick;
                entity.UpdatedAt = DateTime.UtcNow;
                entity.RetryCount++;

                await _forcedCreditRepo.UpdateAsync(entity);

                result.Success = true;
                result.NewClassification = entity.Classification ?? "ON_CUSTOMER_LEDGER_NOT_VISIBLE";

                await _auditTrail.LogAsync("ForcedCreditPostingAuthorityTriggered", new
                {
                    forcedCreditId = id,
                    bankReference = bankResponse,
                    standardLick,
                    universalLick
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trigger posting authority for forced credit {Id}", id);
                throw;
            }
        }

        public async Task<ForcedCreditFixResult> SyncVisibilityAsync(Guid id)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var result = new ForcedCreditFixResult
            {
                ForcedCreditId = id,
                Operation = "SYNC_VISIBILITY",
                PreviousClassification = entity.Classification ?? "UNKNOWN",
                Steps = new List<FixStep>(),
                ExecutedAt = DateTime.UtcNow
            };

            if (IsComplianceBlocked(entity.Classification))
            {
                return ComplianceBlockedResult(id, "SYNC_VISIBILITY", entity.Classification);
            }

            try
            {
                // Step 1: Call bank visibility sync API
                result.Steps.Add(new FixStep
                {
                    StepNumber = 1,
                    StepName = "Sync Visibility",
                    Status = "IN_PROGRESS",
                    ApiEndpoint = "/coreledger/visibility-sync",
                    ExecutedAt = DateTime.UtcNow
                });

                var bankApiBaseUrl = _configuration[$"BankApis:{entity.TargetBankName}:BaseUrl"] 
                    ?? _configuration["BankApis:Default:BaseUrl"]
                    ?? "https://bank-bridge.korenet.cloud/api/v1";

                var visibilityRequest = new
                {
                    transactionId = entity.CorrelationId,
                    accountNumber = entity.BeneficiaryAccountNumber,
                    iban = entity.BeneficiaryIban,
                    uetr = entity.Uetr
                };

                var response = await _httpClient.PostAsJsonAsync(
                    $"{bankApiBaseUrl}/coreledger/visibility-sync",
                    visibilityRequest);

                result.Steps[0].HttpStatusCode = (int)response.StatusCode;

                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    result.Steps[0].Status = "FAILED";
                    result.Steps[0].ErrorMessage = errorContent;
                    result.Success = false;
                    result.Error = $"Visibility sync failed: {errorContent}";
                    return result;
                }

                result.Steps[0].Status = "COMPLETED";
                result.Steps[0].Details = "Visibility sync initiated";

                // Step 2: Verify via OpenBanking balance check
                result.Steps.Add(new FixStep
                {
                    StepNumber = 2,
                    StepName = "Verify OpenBanking Balance",
                    Status = "IN_PROGRESS",
                    ApiEndpoint = "/accounts/available-balance",
                    ExecutedAt = DateTime.UtcNow
                });

                var openBankingUrl = _configuration["OpenBanking:BaseUrl"] ?? "https://openbanking.korenet.cloud/api/v1";
                var balanceResponse = await _httpClient.GetAsync(
                    $"{openBankingUrl}/accounts/{entity.BeneficiaryAccountNumber}/available-balance");

                result.Steps[1].HttpStatusCode = (int)balanceResponse.StatusCode;

                if (balanceResponse.IsSuccessStatusCode)
                {
                    var balanceContent = await balanceResponse.Content.ReadAsStringAsync();
                    result.Steps[1].Status = "COMPLETED";
                    result.Steps[1].Details = $"Balance verified: {balanceContent}";
                    result.ApiResponse = balanceContent;

                    // Update entity to visible and spendable
                    entity.VisibilityStatus = "VISIBLE";
                    entity.IsSpendable = true;
                    entity.VisibleAt = DateTime.UtcNow;
                    entity.Classification = "VISIBLE_AND_SPENDABLE";
                    entity.UpdatedAt = DateTime.UtcNow;

                    await _forcedCreditRepo.UpdateAsync(entity);

                    result.Success = true;
                    result.NewClassification = "VISIBLE_AND_SPENDABLE";
                }
                else
                {
                    result.Steps[1].Status = "WARNING";
                    result.Steps[1].Details = "Balance verification pending - visibility sync may take time to propagate";
                    
                    entity.VisibilityStatus = "PENDING_VERIFICATION";
                    entity.UpdatedAt = DateTime.UtcNow;
                    await _forcedCreditRepo.UpdateAsync(entity);

                    result.Success = true;
                    result.NewClassification = entity.Classification ?? "ON_CUSTOMER_LEDGER_NOT_VISIBLE";
                }

                await _auditTrail.LogAsync("ForcedCreditVisibilitySynced", new
                {
                    forcedCreditId = id,
                    visibilityStatus = entity.VisibilityStatus,
                    isSpendable = entity.IsSpendable
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync visibility for forced credit {Id}", id);
                throw;
            }
        }

        public async Task<ForcedCreditFixResult> ApplyLickSignaturesAsync(Guid id, string vaultType)
        {
            var entity = await _forcedCreditRepo.GetAsync(id);
            if (entity == null)
            {
                return new ForcedCreditFixResult
                {
                    Success = false,
                    Error = $"Forced credit with ID {id} not found",
                    ForcedCreditId = id,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var result = new ForcedCreditFixResult
            {
                ForcedCreditId = id,
                Operation = "APPLY_LICK_SIGNATURES",
                PreviousClassification = entity.Classification ?? "UNKNOWN",
                Steps = new List<FixStep>(),
                ExecutedAt = DateTime.UtcNow
            };

            try
            {
                var signatures = new List<string>();
                var stepNumber = 1;

                // Apply Sovereign LICK for sovereign/reserve/callable vaults
                if (vaultType.ToLower() is "sovereign" or "reserve" or "callable")
                {
                    result.Steps.Add(new FixStep
                    {
                        StepNumber = stepNumber++,
                        StepName = "Apply Sovereign LICK",
                        Status = "IN_PROGRESS",
                        ExecutedAt = DateTime.UtcNow
                    });

                    var sovereignLick = await _lickKeyService.SignAsync(
                        $"{entity.Id}|sovereign|{entity.Amount}|{DateTime.UtcNow:O}",
                        "sovereign-lick-signer");

                    entity.SovereignLickSignature = sovereignLick;
                    signatures.Add($"Sovereign: {sovereignLick}");
                    result.Steps[^1].Status = "COMPLETED";
                    result.Steps[^1].Details = "Sovereign LICK signature applied";
                }

                // Apply Standard LICK for customer ledger actions
                result.Steps.Add(new FixStep
                {
                    StepNumber = stepNumber++,
                    StepName = "Apply Standard LICK",
                    Status = "IN_PROGRESS",
                    ExecutedAt = DateTime.UtcNow
                });

                var standardLick = await _lickKeyService.SignAsync(
                    $"{entity.Id}|standard|{entity.BeneficiaryAccountNumber}|{DateTime.UtcNow:O}",
                    "standard-lick-signer");

                entity.StandardLickSignature = standardLick;
                signatures.Add($"Standard: {standardLick}");
                result.Steps[^1].Status = "COMPLETED";
                result.Steps[^1].Details = "Standard LICK signature applied";

                // Apply Universal LICK for settlement binding
                result.Steps.Add(new FixStep
                {
                    StepNumber = stepNumber,
                    StepName = "Apply Universal LICK",
                    Status = "IN_PROGRESS",
                    ExecutedAt = DateTime.UtcNow
                });

                var universalLick = await _lickKeyService.SignAsync(
                    $"{entity.Id}|universal|{entity.SettlementReference}|{DateTime.UtcNow:O}",
                    "universal-lick-signer");

                entity.UniversalLickSignature = universalLick;
                signatures.Add($"Universal: {universalLick}");
                result.Steps[^1].Status = "COMPLETED";
                result.Steps[^1].Details = "Universal LICK signature applied";

                entity.UpdatedAt = DateTime.UtcNow;
                await _forcedCreditRepo.UpdateAsync(entity);

                result.Success = true;
                result.NewClassification = entity.Classification ?? "UNKNOWN";
                result.LickSignature = string.Join(", ", signatures);

                await _auditTrail.LogAsync("ForcedCreditLickSignaturesApplied", new
                {
                    forcedCreditId = id,
                    vaultType,
                    signatures
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to apply LICK signatures for forced credit {Id}", id);
                throw;
            }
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
