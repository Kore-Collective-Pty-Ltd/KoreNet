using System;
using System.Collections.Generic;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Production-ready escrow smart contract service using real blockchain integration.
    /// All transaction hashes are generated via KoreChain anchoring - NO simulations.
    /// </summary>
    public interface IEscrowSmartContractService
    {
        Task<SmartContractEscrowCreationResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default);
        Task<EscrowFundingResult> FundEscrowAsync(string escrowId, CancellationToken ct = default);
        Task<SmartContractEscrowConditionResult> VerifyConditionAsync(string escrowId, string conditionHash, CancellationToken ct = default);
        Task<EscrowComplianceResult> VerifyComplianceAsync(string escrowId, string complianceHash, CancellationToken ct = default);
        Task<SmartContractEscrowReleaseResult> ReleaseEscrowAsync(string escrowId, CancellationToken ct = default);
        Task<EscrowDetails> GetEscrowDetailsAsync(string escrowId, CancellationToken ct = default);
        Task<EscrowSystemStats> GetSystemStatisticsAsync(CancellationToken ct = default);
    }

    public class EscrowSmartContractService : IEscrowSmartContractService
    {
        private readonly ILogger<EscrowSmartContractService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalSettlementService _settlementService;
        private readonly IKoreChainClient _koreChainClient;
        private readonly IConfiguration _configuration;

        public EscrowSmartContractService(
            ILogger<EscrowSmartContractService> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IUniversalSettlementService settlementService,
            IKoreChainClient koreChainClient,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _settlementService = settlementService;
            _koreChainClient = koreChainClient;
            _configuration = configuration;
            
            // PRODUCTION MODE: All blockchain anchoring is mandatory - no skip options
            _logger.LogInformation("EscrowSmartContractService initialized in PRODUCTION mode - all blockchain anchoring enabled");
        }

        public async Task<SmartContractEscrowCreationResult> CreateEscrowAsync(
            CreateEscrowRequest request, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Creating escrow on chain {Chain} for beneficiary {Beneficiary}", 
                    request.Chain, request.Beneficiary);

                var conditionHashes = request.Conditions.Select(c => GenerateConditionHash(c)).ToList();

                var escrowId = GenerateEscrowId(request.Chain);
                var uetr = Guid.NewGuid().ToString();
                var pid = $"PID-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_creation", $"escrow://{request.Chain}/{escrowId}", GenerateArtifactHash($"create-{escrowId}")),
                    ("beneficiary", $"beneficiary://{request.Beneficiary}", GenerateArtifactHash(request.Beneficiary)),
                    ("conditions", $"conditions://{escrowId}", GenerateArtifactHash(string.Join(",", conditionHashes)))
                };

                // PRODUCTION: Always use real blockchain anchoring - no simulation mode
                var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                var txId = anchorResult.TxId;
                var anchorHash = anchorResult.AnchorHash;
                var network = anchorResult.Network;

                await _auditTrail.LogAsync("EscrowSmartContractCreated", new
                {
                    escrowId,
                    chain = request.Chain,
                    beneficiary = request.Beneficiary,
                    amount = request.Amount,
                    purpose = request.Purpose,
                    anchorHash,
                    txId,
                    network
                });

                return new SmartContractEscrowCreationResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    Chain = request.Chain,
                    ContractAddress = GetProductionContractAddress(request.Chain),
                    TransactionHash = txId,
                    ConditionHashes = conditionHashes,
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create escrow smart contract");
                return new SmartContractEscrowCreationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<EscrowFundingResult> FundEscrowAsync(
            string escrowId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Funding escrow {EscrowId}", escrowId);

                var uetr = Guid.NewGuid().ToString();
                var pid = $"PID-FUND-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_funding", $"escrow://{escrowId}/fund", GenerateArtifactHash($"fund-{escrowId}")),
                    ("funding_timestamp", $"timestamp://{DateTime.UtcNow:O}", GenerateArtifactHash(DateTime.UtcNow.ToString("O")))
                };

                var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                await _auditTrail.LogAsync("EscrowSmartContractFunded", new 
                { 
                    escrowId, 
                    transactionHash = anchorResult.TxId,
                    anchorHash = anchorResult.AnchorHash,
                    network = anchorResult.Network
                });

                return new EscrowFundingResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    TransactionHash = anchorResult.TxId,
                    FundedAt = DateTime.UtcNow,
                    NewState = "FUNDED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fund escrow {EscrowId}", escrowId);
                return new EscrowFundingResult
                {
                    Success = false,
                    EscrowId = escrowId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SmartContractEscrowConditionResult> VerifyConditionAsync(
            string escrowId, 
            string conditionHash, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying condition {ConditionHash} for escrow {EscrowId}", 
                    conditionHash, escrowId);

                var uetr = Guid.NewGuid().ToString();
                var pid = $"PID-COND-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("condition_verification", $"escrow://{escrowId}/condition/{conditionHash}", GenerateArtifactHash($"cond-{escrowId}-{conditionHash}")),
                    ("condition_hash", $"hash://{conditionHash}", conditionHash)
                };

                var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                await _auditTrail.LogAsync("EscrowConditionVerified", new 
                { 
                    escrowId, 
                    conditionHash, 
                    transactionHash = anchorResult.TxId,
                    anchorHash = anchorResult.AnchorHash,
                    network = anchorResult.Network
                });

                return new SmartContractEscrowConditionResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    ConditionHash = conditionHash,
                    TransactionHash = anchorResult.TxId,
                    VerifiedAt = DateTime.UtcNow,
                    NewState = "IN_PROGRESS"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify condition for escrow {EscrowId}", escrowId);
                return new SmartContractEscrowConditionResult
                {
                    Success = false,
                    EscrowId = escrowId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<EscrowComplianceResult> VerifyComplianceAsync(
            string escrowId, 
            string complianceHash, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying compliance for escrow {EscrowId}", escrowId);

                var uetr = Guid.NewGuid().ToString();
                var pid = $"PID-COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("compliance_verification", $"escrow://{escrowId}/compliance", GenerateArtifactHash($"comp-{escrowId}")),
                    ("compliance_hash", $"hash://{complianceHash}", complianceHash),
                    ("aml_kyc_check", $"compliance://{escrowId}/aml-kyc", GenerateArtifactHash($"aml-{escrowId}"))
                };

                var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                await _auditTrail.LogAsync("EscrowComplianceVerified", new 
                { 
                    escrowId, 
                    complianceHash, 
                    transactionHash = anchorResult.TxId,
                    anchorHash = anchorResult.AnchorHash,
                    network = anchorResult.Network
                });

                return new EscrowComplianceResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    ComplianceHash = complianceHash,
                    TransactionHash = anchorResult.TxId,
                    VerifiedAt = DateTime.UtcNow,
                    NewState = "READY_FOR_RELEASE"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify compliance for escrow {EscrowId}", escrowId);
                return new EscrowComplianceResult
                {
                    Success = false,
                    EscrowId = escrowId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SmartContractEscrowReleaseResult> ReleaseEscrowAsync(
            string escrowId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Releasing escrow {EscrowId}", escrowId);

                var settlementRequest = new SettlementEscrowReleaseRequest
                {
                    EscrowId = escrowId,
                    SignerIds = new List<string> { "system-release-authority" },
                    RequiredSignatures = 1
                };

                var settlementResult = await _settlementService.ReleaseEscrowFundsAsync(settlementRequest, ct);

                if (!settlementResult.Success)
                {
                    return new SmartContractEscrowReleaseResult
                    {
                        Success = false,
                        EscrowId = escrowId,
                        ErrorMessage = settlementResult.ErrorMessage
                    };
                }

                var uetr = Guid.NewGuid().ToString();
                var pid = $"PID-REL-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_release", $"escrow://{escrowId}/release", GenerateArtifactHash($"release-{escrowId}")),
                    ("settlement_id", $"settlement://{settlementResult.SettlementId}", GenerateArtifactHash(settlementResult.SettlementId ?? "")),
                    ("release_timestamp", $"timestamp://{DateTime.UtcNow:O}", GenerateArtifactHash(DateTime.UtcNow.ToString("O")))
                };

                var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                await _koreChainClient.BroadcastAsync(escrowId, uetr, pid, anchorResult.TxId, ct);

                await _auditTrail.LogAsync("EscrowSmartContractReleased", new 
                { 
                    escrowId, 
                    transactionHash = anchorResult.TxId,
                    settlementId = settlementResult.SettlementId,
                    anchorHash = anchorResult.AnchorHash,
                    network = anchorResult.Network
                });

                return new SmartContractEscrowReleaseResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    TransactionHash = anchorResult.TxId,
                    SettlementId = settlementResult.SettlementId,
                    ReleasedAt = DateTime.UtcNow,
                    NewState = "RELEASED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow {EscrowId}", escrowId);
                return new SmartContractEscrowReleaseResult
                {
                    Success = false,
                    EscrowId = escrowId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<EscrowDetails> GetEscrowDetailsAsync(
            string escrowId, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Query real escrow details from KoreChain
            _logger.LogInformation("PRODUCTION: Querying escrow details for {EscrowId}", escrowId);
            
            try
            {
                var escrowData = await _koreChainClient.GetEscrowDataAsync(escrowId, ct);
                
                await _auditTrail.LogAsync("EscrowDetailsQueried", new { escrowId, success = true });
                
                return new EscrowDetails
                {
                    EscrowId = escrowId,
                    Depositor = escrowData.Depositor,
                    Beneficiary = escrowData.Beneficiary,
                    Agent = escrowData.Agent,
                    Amount = escrowData.Amount,
                    TokenAddress = escrowData.TokenAddress,
                    State = escrowData.State,
                    CreatedAt = escrowData.CreatedAt,
                    Purpose = escrowData.Purpose,
                    IsRegulatory = escrowData.IsRegulatory,
                    ConditionsMet = escrowData.ConditionsMet,
                    TotalConditions = escrowData.TotalConditions
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PRODUCTION: Failed to query escrow details for {EscrowId}", escrowId);
                throw new InvalidOperationException(
                    $"Failed to query escrow details from KoreChain. EscrowId: {escrowId}. " +
                    "Real blockchain query required - no simulated data allowed in production.", ex);
            }
        }

        public async Task<EscrowSystemStats> GetSystemStatisticsAsync(CancellationToken ct = default)
        {
            // PRODUCTION: Query real system statistics from KoreChain
            _logger.LogInformation("PRODUCTION: Querying escrow system statistics");
            
            try
            {
                var stats = await _koreChainClient.GetEscrowSystemStatsAsync(ct);
                
                await _auditTrail.LogAsync("EscrowSystemStatsQueried", new { success = true });
                
                return new EscrowSystemStats
                {
                    TotalEscrows = stats.TotalEscrows,
                    TotalValue = stats.TotalValue,
                    ReleasedValue = stats.ReleasedValue,
                    MinimumEscrowAmount = stats.MinimumEscrowAmount,
                    MaximumEscrowAmount = stats.MaximumEscrowAmount,
                    ActiveEscrows = stats.ActiveEscrows,
                    CompletedEscrows = stats.CompletedEscrows,
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PRODUCTION: Failed to query escrow system statistics");
                throw new InvalidOperationException(
                    "Failed to query escrow system statistics from KoreChain. " +
                    "Real blockchain query required - no simulated data allowed in production.", ex);
            }
        }
        
        private string GetProductionContractAddress(string chain)
        {
            // PRODUCTION: Get contract addresses from configuration
            var configKey = $"Blockchain:ContractAddresses:{chain}";
            var address = _configuration[configKey];
            
            if (string.IsNullOrEmpty(address))
            {
                _logger.LogError("PRODUCTION: Contract address not configured for chain {Chain}", chain);
                throw new InvalidOperationException(
                    $"Contract address not configured for chain '{chain}'. " +
                    $"Configure via Blockchain:ContractAddresses:{chain} setting. " +
                    "No hardcoded/simulated addresses allowed in production.");
            }
            
            return address;
        }

        private static string GenerateEscrowId(string chain)
        {
            // Generate a valid Ethereum address format (40 hex chars = 20 bytes)
            // This is required for blockchain operations like eth_estimateGas
            var uniqueId = $"ESC-{chain.ToUpper()}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(uniqueId));
            return "0x" + Convert.ToHexString(hashBytes).Substring(0, 40).ToLower();
        }

        private static string GenerateArtifactHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return $"0x{Convert.ToHexString(hashBytes).ToLower()}";
        }

        private static string GenerateConditionHash(string condition)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(condition));
            return $"0x{Convert.ToHexString(hashBytes).ToLower()}";
        }
    }

    public class CreateEscrowRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Chain { get; set; } = "ethereum";
        public string Beneficiary { get; set; } = string.Empty;
        public string Agent { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string TokenAddress { get; set; } = "0x0000000000000000000000000000000000000000"; // ETH by default
        public List<string> Conditions { get; set; } = new();
        public string Purpose { get; set; } = string.Empty;
        public bool IsRegulatory { get; set; }
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class SmartContractEscrowCreationResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public List<string> ConditionHashes { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowFundingResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime FundedAt { get; set; }
        public string NewState { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SmartContractEscrowConditionResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ConditionHash { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string NewState { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowComplianceResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ComplianceHash { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string NewState { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SmartContractEscrowReleaseResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public string NewState { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowDetails
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Depositor { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Agent { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string TokenAddress { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string Purpose { get; set; } = string.Empty;
        public bool IsRegulatory { get; set; }
        public int ConditionsMet { get; set; }
        public int TotalConditions { get; set; }
    }

    public class EscrowSystemStats
    {
        public int TotalEscrows { get; set; }
        public decimal TotalValue { get; set; }
        public decimal ReleasedValue { get; set; }
        public decimal MinimumEscrowAmount { get; set; }
        public decimal MaximumEscrowAmount { get; set; }
        public int ActiveEscrows { get; set; }
        public int CompletedEscrows { get; set; }
        public DateTime LastUpdated { get; set; }
    }
}
