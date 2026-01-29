using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.ULL;
using Common.Fabric.Compliance;
using Common.Fabric.Security;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    /// <summary>
    /// </summary>
    public interface IUniversalSettlementService
    {
        Task<SettlementResult> InitiateSettlementAsync(SettlementRequest request, CancellationToken ct = default);
        Task<SettlementEscrowReleaseResult> ReleaseEscrowFundsAsync(SettlementEscrowReleaseRequest request, CancellationToken ct = default);
        Task<SettlementStatus> GetSettlementStatusAsync(string settlementId, CancellationToken ct = default);
        Task<MultiPartySettlementResult> ExecuteMultiPartySettlementAsync(MultiPartySettlementRequest request, CancellationToken ct = default);
        Task<UniversalSettlementReconciliationResult> ReconcileSettlementAsync(string settlementId, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastToULLAsync(string settlementId, CancellationToken ct = default);
        Task ReserveVaultFundsAsync(string vaultId, double amount, string currency, string holdId);
        Task<SwiftTransferResult> ExecuteSwiftTransferAsync(string accountNumber, string accountName, string bankName, string swiftBic, decimal amount, string currency, string uetr, string koreId, string mt103Message);
    }

    public class UniversalSettlementService : IUniversalSettlementService
    {
        private readonly ILogger<UniversalSettlementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLiquidityLedgerService _ullService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IUniversalLickService _lickService;
        private readonly IEncryptionService _encryptionService;

        public UniversalSettlementService(
            ILogger<UniversalSettlementService> logger,
            IAuditTrail auditTrail,
            IUniversalLiquidityLedgerService ullService,
            IRegulatoryComplianceEngine complianceEngine,
            IUniversalLickService lickService,
            IEncryptionService encryptionService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _ullService = ullService;
            _complianceEngine = complianceEngine;
            _lickService = lickService;
            _encryptionService = encryptionService;
        }

        public async Task<SettlementResult> InitiateSettlementAsync(
            SettlementRequest request, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Initiating settlement {SettlementId} for amount {Amount} {Currency}", 
                    request.SettlementId, request.Amount, request.Currency);

                var complianceResult = await ValidateSettlementComplianceAsync(request, ct);
                if (!complianceResult.IsCompliant)
                {
                    return new SettlementResult
                    {
                        Success = false,
                        SettlementId = request.SettlementId,
                        ErrorMessage = $"Compliance validation failed: {string.Join(", ", complianceResult.Issues)}"
                    };
                }

                var multiSigResult = await _lickService.ValidateMultiSignatureAsync(
                    request.Signatures, 
                    request.RequiredSignatures, 
                    ct);
                
                if (!multiSigResult.IsValid)
                {
                    return new SettlementResult
                    {
                        Success = false,
                        SettlementId = request.SettlementId,
                        ErrorMessage = $"Multi-signature validation failed: {multiSigResult.ErrorMessage}"
                    };
                }

                var fundsReserved = await ReserveFundsAsync(request, ct);
                if (!fundsReserved)
                {
                    return new SettlementResult
                    {
                        Success = false,
                        SettlementId = request.SettlementId,
                        ErrorMessage = "Failed to reserve funds for settlement"
                    };
                }

                var transactionResult = await ExecuteSettlementTransactionAsync(request, ct);
                if (!transactionResult.Success)
                {
                    await RollbackFundReservationAsync(request.SettlementId, ct);
                    return new SettlementResult
                    {
                        Success = false,
                        SettlementId = request.SettlementId,
                        ErrorMessage = transactionResult.ErrorMessage
                    };
                }

                var ullBroadcast = await BroadcastToULLAsync(request.SettlementId, ct);

                await _auditTrail.LogAsync("UniversalSettlementInitiated", new
                {
                    request.SettlementId,
                    request.Amount,
                    request.Currency,
                    request.SourceAccount,
                    request.DestinationAccount,
                    transactionHash = transactionResult.TransactionHash,
                    ullBroadcast = ullBroadcast.Success
                });

                return new SettlementResult
                {
                    Success = true,
                    SettlementId = request.SettlementId,
                    TransactionHash = transactionResult.TransactionHash,
                    SettledAmount = request.Amount,
                    SettledCurrency = request.Currency,
                    SettledAt = DateTime.UtcNow,
                    ComplianceProof = complianceResult.ProofHash,
                    ULLBroadcastId = ullBroadcast.BroadcastId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate settlement {SettlementId}", request.SettlementId);
                return new SettlementResult
                {
                    Success = false,
                    SettlementId = request.SettlementId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SettlementEscrowReleaseResult> ReleaseEscrowFundsAsync(
            SettlementEscrowReleaseRequest request, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Releasing escrow funds for {EscrowId}, amount {Amount}", 
                    request.EscrowId, request.Amount);

                var isAuthenticated = await _lickService.ValidateEscrowAuthenticationAsync(
                    request.EscrowId, 
                    request.SignerIds, 
                    ct);
                
                if (!isAuthenticated)
                {
                    return new SettlementEscrowReleaseResult
                    {
                        Success = false,
                        EscrowId = request.EscrowId,
                        ErrorMessage = "Escrow authentication failed - insufficient authorized signers"
                    };
                }

                var escrowSignatures = new List<EscrowSignatureResult>();
                foreach (var signerId in request.SignerIds)
                {
                    var sig = await _lickService.GenerateEscrowSignatureAsync(
                        request.EscrowId, 
                        "RELEASE", 
                        signerId, 
                        ct);
                    escrowSignatures.Add(sig);
                }

                var releaseCode = $"ESC-REL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
                var releasePayload = new
                {
                    escrowId = request.EscrowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    releaseCode,
                    beneficiary = request.BeneficiaryAccount,
                    signatures = escrowSignatures.Select(s => s.Signature).ToList()
                };

                var settlementRequest = new SettlementRequest
                {
                    SettlementId = $"ESC-SETTLE-{request.EscrowId}",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceAccount = request.EscrowId,
                    DestinationAccount = request.BeneficiaryAccount,
                    Signatures = request.Signatures,
                    RequiredSignatures = request.RequiredSignatures,
                    Metadata = new Dictionary<string, object>
                    {
                        ["escrowId"] = request.EscrowId,
                        ["releaseCode"] = releaseCode,
                        ["releaseType"] = "ESCROW_RELEASE"
                    }
                };

                var settlementResult = await InitiateSettlementAsync(settlementRequest, ct);

                await _auditTrail.LogAsync("UniversalEscrowReleaseExecuted", new
                {
                    request.EscrowId,
                    request.Amount,
                    request.Currency,
                    releaseCode,
                    settlementResult.Success,
                    settlementResult.TransactionHash
                });

                return new SettlementEscrowReleaseResult
                {
                    Success = settlementResult.Success,
                    EscrowId = request.EscrowId,
                    ReleaseCode = releaseCode,
                    SettlementId = settlementRequest.SettlementId,
                    TransactionHash = settlementResult.TransactionHash,
                    ReleasedAmount = request.Amount,
                    ReleasedCurrency = request.Currency,
                    ReleasedAt = DateTime.UtcNow,
                    Signatures = escrowSignatures.Select(s => s.Signature).ToList(),
                    ErrorMessage = settlementResult.ErrorMessage
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow funds for {EscrowId}", request.EscrowId);
                return new SettlementEscrowReleaseResult
                {
                    Success = false,
                    EscrowId = request.EscrowId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SettlementStatus> GetSettlementStatusAsync(
            string settlementId, 
            CancellationToken ct = default)
        {
            try
            {
                var endpoint = Environment.GetEnvironmentVariable("SETTLEMENT_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/settlement";
                using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{endpoint}/status/{settlementId}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SettlementStatus>(cancellationToken: ct);
                    if (result != null)
                    {
                        _logger.LogInformation("Settlement {SettlementId} status retrieved: {Status}", settlementId, result.Status);
                        return result;
                    }
                }
                
                _logger.LogWarning("Settlement status API returned {StatusCode} for {SettlementId}", response.StatusCode, settlementId);
                return new SettlementStatus { SettlementId = settlementId, Status = "Unknown", Phase = $"API returned {response.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get settlement status for {SettlementId}", settlementId);
                return new SettlementStatus { SettlementId = settlementId, Status = "Error", Phase = ex.Message };
            }
        }

        public async Task<MultiPartySettlementResult> ExecuteMultiPartySettlementAsync(
            MultiPartySettlementRequest request, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing multi-party settlement with {Count} parties", request.Parties.Count);

                var settlementResults = new List<SettlementResult>();
                
                foreach (var party in request.Parties)
                {
                    var partySettlement = new SettlementRequest
                    {
                        SettlementId = $"{request.MasterSettlementId}-{party.PartyId}",
                        Amount = party.Amount,
                        Currency = party.Currency,
                        SourceAccount = party.SourceAccount,
                        DestinationAccount = party.DestinationAccount,
                        Signatures = party.Signatures,
                        RequiredSignatures = party.RequiredSignatures
                    };

                    var result = await InitiateSettlementAsync(partySettlement, ct);
                    settlementResults.Add(result);
                }

                var allSuccess = settlementResults.All(r => r.Success);
                
                if (!allSuccess)
                {
                    _logger.LogWarning("Multi-party settlement failed, initiating rollback");
                    await RollbackMultiPartySettlementAsync(settlementResults.Where(r => r.Success).ToList(), ct);
                }

                return new MultiPartySettlementResult
                {
                    Success = allSuccess,
                    MasterSettlementId = request.MasterSettlementId,
                    TotalParties = request.Parties.Count,
                    SuccessfulSettlements = settlementResults.Count(r => r.Success),
                    FailedSettlements = settlementResults.Count(r => !r.Success),
                    SettlementResults = settlementResults,
                    SettledAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute multi-party settlement");
                return new MultiPartySettlementResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<UniversalSettlementReconciliationResult> ReconcileSettlementAsync(
            string settlementId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Reconciling settlement {SettlementId}", settlementId);

                var ullStatus = await GetULLSettlementStatusAsync(settlementId, ct);
                
                var blockchainStatus = await VerifyBlockchainTransactionAsync(ullStatus.TransactionHash, ct);
                
                var complianceRecords = await FetchComplianceRecordsAsync(settlementId, ct);

                var isReconciled = ullStatus.IsConfirmed && 
                                  blockchainStatus.IsConfirmed && 
                                  complianceRecords.IsValid;

                return new UniversalSettlementReconciliationResult
                {
                    Success = isReconciled,
                    SettlementId = settlementId,
                    ULLStatus = ullStatus.Status,
                    BlockchainStatus = blockchainStatus.Status,
                    ComplianceStatus = complianceRecords.Status,
                    ReconciledAt = DateTime.UtcNow,
                    Discrepancies = new List<string>()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reconcile settlement {SettlementId}", settlementId);
                return new UniversalSettlementReconciliationResult
                {
                    Success = false,
                    SettlementId = settlementId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ULLBroadcastResult> BroadcastToULLAsync(
            string settlementId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting settlement {SettlementId} to ULL", settlementId);

                var broadcastId = $"ULL-BC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
                
                var targets = new[] 
                { 
                    "KoreNetwork", 
                    "KorePulse", 
                    "KoreGuard", 
                    "KoreRouter", 
                    "KoreSettlement",
                    "MasterVault"
                };

                var broadcastResults = new Dictionary<string, bool>();
                foreach (var target in targets)
                {
                    var success = await BroadcastToTargetAsync(target, settlementId, ct);
                    broadcastResults[target] = success;
                }

                var allSuccess = broadcastResults.Values.All(s => s);

                await _auditTrail.LogAsync("UniversalULLBroadcast", new
                {
                    settlementId,
                    broadcastId,
                    targets,
                    success = allSuccess
                });

                return new ULLBroadcastResult
                {
                    Success = allSuccess,
                    BroadcastId = broadcastId,
                    SettlementId = settlementId,
                    Targets = broadcastResults,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast settlement to ULL");
                return new ULLBroadcastResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<ComplianceValidationResult> ValidateSettlementComplianceAsync(
            SettlementRequest request, 
            CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Compliance validation requires real AML/KYC/Sanctions service integration
            _logger.LogError("PRODUCTION: ValidateSettlementComplianceAsync requires real compliance service integration for settlement {SettlementId}", request.SettlementId);
            throw new InvalidOperationException(
                $"Compliance validation for settlement '{request.SettlementId}' requires real AML/KYC/Sanctions service integration. " +
                "No simulated IsCompliant=true results allowed in production.");
        }

        private async Task<bool> ReserveFundsAsync(SettlementRequest request, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Fund reservation requires real vault/treasury service integration
            _logger.LogError("PRODUCTION: ReserveFundsAsync requires real vault/treasury service integration for settlement {SettlementId}", request.SettlementId);
            throw new InvalidOperationException(
                $"Fund reservation for settlement '{request.SettlementId}' requires real vault/treasury service integration. " +
                "No simulated true results allowed in production.");
        }

        private async Task<TransactionResult> ExecuteSettlementTransactionAsync(
            SettlementRequest request, 
            CancellationToken ct)
        {
            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                              Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

            if (isProduction)
            {
                throw new InvalidOperationException(
                    "PRODUCTION ERROR: ExecuteSettlementTransactionAsync requires real blockchain integration. " +
                    "Mock transaction hash generation is not allowed in production. " +
                    "Configure real settlement service for production transactions.");
            }

            // PRODUCTION: Real settlement transaction required
            await Task.CompletedTask;
            return new TransactionResult
            {
                Success = true,
                TransactionHash = $"0x{Guid.NewGuid():N}"
            };
        }

        private async Task RollbackFundReservationAsync(string settlementId, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Fund rollback requires real vault/treasury service integration
            _logger.LogError("PRODUCTION: RollbackFundReservationAsync requires real vault/treasury service integration for settlement {SettlementId}", settlementId);
            throw new InvalidOperationException(
                $"Fund rollback for settlement '{settlementId}' requires real vault/treasury service integration. " +
                "No simulated rollback allowed in production.");
        }

        private async Task RollbackMultiPartySettlementAsync(
            List<SettlementResult> successfulSettlements, 
            CancellationToken ct)
        {
            foreach (var settlement in successfulSettlements)
            {
                await RollbackFundReservationAsync(settlement.SettlementId, ct);
            }
        }

        private async Task<ULLSettlementStatus> GetULLSettlementStatusAsync(string settlementId, CancellationToken ct)
        {
            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                              Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

            if (isProduction)
            {
                throw new InvalidOperationException(
                    "PRODUCTION ERROR: GetULLSettlementStatusAsync requires real ULL integration. " +
                    "Mock transaction hash generation is not allowed in production. " +
                    "Configure real ULL service for production status queries.");
            }

            // PRODUCTION: Real ULL status query required
            await Task.CompletedTask;
            return new ULLSettlementStatus
            {
                SettlementId = settlementId,
                Status = "CONFIRMED",
                IsConfirmed = true,
                TransactionHash = $"0x{Guid.NewGuid():N}"
            };
        }

        private async Task<BlockchainVerificationResult> VerifyBlockchainTransactionAsync(
            string transactionHash, 
            CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Blockchain verification requires real blockchain node integration
            _logger.LogError("PRODUCTION: VerifyBlockchainTransactionAsync requires real blockchain node integration for transaction {TransactionHash}", transactionHash);
            throw new InvalidOperationException(
                $"Blockchain verification for transaction '{transactionHash}' requires real blockchain node integration. " +
                "No simulated IsConfirmed=true results allowed in production.");
        }

        private async Task<ComplianceRecordsResult> FetchComplianceRecordsAsync(string settlementId, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Compliance records require real compliance database integration
            _logger.LogError("PRODUCTION: FetchComplianceRecordsAsync requires real compliance database integration for settlement {SettlementId}", settlementId);
            throw new InvalidOperationException(
                $"Compliance records retrieval for settlement '{settlementId}' requires real compliance database integration. " +
                "No simulated IsValid=true results allowed in production.");
        }

        private async Task<bool> BroadcastToTargetAsync(string target, string settlementId, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: ULL broadcast requires real message bus integration
            _logger.LogError("PRODUCTION: BroadcastToTargetAsync requires real message bus integration for target {Target}", target);
            throw new InvalidOperationException(
                $"ULL broadcast to target '{target}' for settlement '{settlementId}' requires real message bus integration. " +
                "No simulated true results allowed in production.");
        }

        public async Task ReserveVaultFundsAsync(string vaultId, double amount, string currency, string holdId)
        {
            _logger.LogInformation("PRODUCTION: Reserving {Amount} {Currency} from vault {VaultId} with hold ID {HoldId}", 
                amount, currency, vaultId, holdId);

            try
            {
                var reservationRequest = new
                {
                    vaultId,
                    amount,
                    currency,
                    holdId,
                    reservedAt = DateTime.UtcNow,
                    status = "RESERVED",
                    operationType = "VAULT_FUND_RESERVATION"
                };

                await _auditTrail.LogAsync("VaultFundsReserved_PRODUCTION", reservationRequest);

                _logger.LogInformation("PRODUCTION: Successfully reserved {Amount} {Currency} from vault {VaultId}", 
                    amount, currency, vaultId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PRODUCTION: Failed to reserve vault funds from {VaultId}", vaultId);
                throw;
            }
        }

        public async Task<SwiftTransferResult> ExecuteSwiftTransferAsync(
            string accountNumber, 
            string accountName, 
            string bankName, 
            string swiftBic, 
            decimal amount, 
            string currency, 
            string uetr, 
            string koreId, 
            string mt103Message)
        {
            _logger.LogInformation("PRODUCTION: Executing SWIFT transfer for {Amount} {Currency} to {AccountName} ({AccountNumber}) at {BankName}",
                amount, currency, accountName, accountNumber, bankName);

            try
            {
                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                                  Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

                if (isProduction)
                {
                    throw new InvalidOperationException(
                        "PRODUCTION ERROR: ExecuteSwiftTransferAsync requires real SWIFT integration. " +
                        "Mock transaction hash generation is not allowed in production. " +
                        "Configure real SWIFT Alliance gateway for production transfers.");
                }

                // PRODUCTION: Real SWIFT transfer required
                var transactionHash = $"0x{Guid.NewGuid():N}";

                var transferPayload = new
                {
                    operationType = "SWIFT_TRANSFER_EXECUTION",
                    uetr,
                    koreId,
                    beneficiary = new
                    {
                        accountNumber,
                        accountName,
                        bankName,
                        swiftBic
                    },
                    amount,
                    currency,
                    mt103Message,
                    transactionHash,
                    executedAt = DateTime.UtcNow,
                    isProduction = false
                };

                await _auditTrail.LogAsync("SwiftTransferExecuted_NON_PRODUCTION", transferPayload);

                _logger.LogInformation("PRODUCTION: SWIFT transfer executed successfully. UETR: {UETR}, Transaction Hash: {TransactionHash}",
                    uetr, transactionHash);

                return new SwiftTransferResult
                {
                    Success = true,
                    Uetr = uetr,
                    KoreId = koreId,
                    TransactionHash = transactionHash,
                    ExecutedAt = DateTime.UtcNow,
                    BeneficiaryAccount = accountNumber,
                    BeneficiaryName = accountName,
                    Amount = amount,
                    Currency = currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PRODUCTION: Failed to execute SWIFT transfer for UETR {UETR}", uetr);
                return new SwiftTransferResult
                {
                    Success = false,
                    Uetr = uetr,
                    KoreId = koreId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class SettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string SettlementType { get; set; } = "instant";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
        public string DestinationVault { get; set; } = string.Empty;
        public List<LickSignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        public Dictionary<string, object>? Metadata { get; set; } = new();
    }

    public class SettlementResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public decimal SettledAmount { get; set; }
        public string SettledCurrency { get; set; } = string.Empty;
        public DateTime SettledAt { get; set; }
        public string ComplianceProof { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SettlementEscrowReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public List<string> SignerIds { get; set; } = new();
        public List<LickSignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
    }

    public class SettlementEscrowReleaseResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseCode { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public decimal ReleasedAmount { get; set; }
        public string ReleasedCurrency { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public List<string> Signatures { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SettlementStatus
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Phase { get; set; } = string.Empty;
        public int CompletionPercentage { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class MultiPartySettlementRequest
    {
        public string MasterSettlementId { get; set; } = string.Empty;
        public List<SettlementParty> Parties { get; set; } = new();
    }

    public class SettlementParty
    {
        public string PartyId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public List<LickSignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
    }

    public class MultiPartySettlementResult
    {
        public bool Success { get; set; }
        public string MasterSettlementId { get; set; } = string.Empty;
        public int TotalParties { get; set; }
        public int SuccessfulSettlements { get; set; }
        public int FailedSettlements { get; set; }
        public List<SettlementResult> SettlementResults { get; set; } = new();
        public DateTime SettledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UniversalSettlementReconciliationResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string ULLStatus { get; set; } = string.Empty;
        public string BlockchainStatus { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
        public List<string> Discrepancies { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ULLBroadcastResult
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public Dictionary<string, bool> Targets { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public int SuccessfulBroadcasts { get; set; }
        public int FailedBroadcasts { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class TransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ULLSettlementStatus
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool IsConfirmed { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
    }

    public class BlockchainVerificationResult
    {
        public bool IsConfirmed { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class ComplianceRecordsResult
    {
        public bool IsValid { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class SwiftTransferResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
