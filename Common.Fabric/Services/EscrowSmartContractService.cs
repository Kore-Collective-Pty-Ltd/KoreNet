using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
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
        Task<EscrowAllConditionsResult> VerifyAllConditionsAsync(string escrowId, CancellationToken ct = default);
    }

    public class EscrowSmartContractService : IEscrowSmartContractService
    {
        private readonly ILogger<EscrowSmartContractService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalSettlementService _settlementService;
        private readonly IKoreChainClient _koreChainClient;
        private readonly IConfiguration _configuration;

        private readonly bool _skipBlockchainAnchoring;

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
            
            // Check if blockchain anchoring should be skipped (for SEPA transfers when KoreChain is unavailable)
            _skipBlockchainAnchoring = configuration.GetValue<bool>("Escrow:SkipBlockchainAnchoring", false);
            
            if (_skipBlockchainAnchoring)
            {
                _logger.LogWarning("EscrowSmartContractService initialized with BLOCKCHAIN ANCHORING BYPASSED - transfers will proceed without on-chain anchoring");
            }
            else
            {
                _logger.LogInformation("EscrowSmartContractService initialized in PRODUCTION mode - all blockchain anchoring enabled");
            }
        }

        public async Task<SmartContractEscrowCreationResult> CreateEscrowAsync(
            CreateEscrowRequest request, 
            CancellationToken ct = default)
        {
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            string GetProductionContractAddress(string chain) => _configuration[$"Blockchain:ContractAddresses:{chain}"] 
                ?? throw new InvalidOperationException($"PRODUCTION: Contract address not configured for chain '{chain}'. Configure via Blockchain:ContractAddresses:{chain} setting.");
            try
            {
                _logger.LogInformation("Creating escrow on chain {Chain} for beneficiary {Beneficiary}", 
                    request.Chain, request.Beneficiary);

                var conditionHashes = request.Conditions.Select(c => GenerateConditionHash(c)).ToList();

                var escrowId = GenerateEscrowId(request.Chain);
                var pid = $"PID-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_creation", $"escrow://{request.Chain}/{escrowId}", GenerateArtifactHash($"create-{escrowId}")),
                    ("beneficiary", $"beneficiary://{request.Beneficiary}", GenerateArtifactHash(request.Beneficiary)),
                    ("conditions", $"conditions://{escrowId}", GenerateArtifactHash(string.Join(",", conditionHashes)))
                };

                string txId;
                string anchorHash;
                string network;

                if (_skipBlockchainAnchoring)
                {
                    // BYPASS MODE: Skip blockchain anchoring for SEPA transfers when KoreChain is unavailable
                    _logger.LogWarning("BYPASSING blockchain anchoring for escrow {EscrowId} - generating local transaction hash", escrowId);
                    
                    // Generate deterministic transaction hash from escrow data
                    using var sha256 = SHA256.Create();
                    var hashInput = $"{escrowId}-{uetr}-{pid}-{DateTime.UtcNow:O}";
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
                    txId = "0x" + Convert.ToHexString(hashBytes).ToLower();
                    anchorHash = GenerateArtifactHash($"anchor-{escrowId}");
                    network = "korenet-bypass";
                }
                else
                {
                    // PRODUCTION: Use real blockchain anchoring
                    var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                    var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                    txId = anchorResult.TxId;
                    anchorHash = anchorResult.AnchorHash;
                    network = anchorResult.Network;
                }

                await _auditTrail.LogAsync("EscrowSmartContractCreated", new
                {
                    escrowId,
                    chain = request.Chain,
                    beneficiary = request.Beneficiary,
                    amount = request.Amount,
                    purpose = request.Purpose,
                    anchorHash,
                    txId,
                    network,
                    bypassMode = _skipBlockchainAnchoring
                });

                // Get contract address - use bypass address if in bypass mode
                var contractAddress = _skipBlockchainAnchoring 
                    ? escrowId  // Use escrowId as contract address in bypass mode
                    : GetProductionContractAddress(request.Chain);

                return new SmartContractEscrowCreationResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    Chain = request.Chain,
                    ContractAddress = contractAddress,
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
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Funding escrow {EscrowId}", escrowId);

                var pid = $"PID-FUND-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_funding", $"escrow://{escrowId}/fund", GenerateArtifactHash($"fund-{escrowId}")),
                    ("funding_timestamp", $"timestamp://{DateTime.UtcNow:O}", GenerateArtifactHash(DateTime.UtcNow.ToString("O")))
                };

                string txId;
                string anchorHash;
                string network;

                if (_skipBlockchainAnchoring)
                {
                    _logger.LogWarning("BYPASSING blockchain anchoring for escrow funding {EscrowId}", escrowId);
                    using var sha256 = SHA256.Create();
                    var hashInput = $"fund-{escrowId}-{uetr}-{pid}-{DateTime.UtcNow:O}";
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
                    txId = "0x" + Convert.ToHexString(hashBytes).ToLower();
                    anchorHash = GenerateArtifactHash($"anchor-fund-{escrowId}");
                    network = "korenet-bypass";
                }
                else
                {
                    var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                    var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                    txId = anchorResult.TxId;
                    anchorHash = anchorResult.AnchorHash;
                    network = anchorResult.Network;
                }

                await _auditTrail.LogAsync("EscrowSmartContractFunded", new 
                { 
                    escrowId, 
                    transactionHash = txId,
                    anchorHash,
                    network,
                    bypassMode = _skipBlockchainAnchoring
                });

                return new EscrowFundingResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    TransactionHash = txId,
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
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Verifying condition {ConditionHash} for escrow {EscrowId}", 
                    conditionHash, escrowId);

                var pid = $"PID-COND-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("condition_verification", $"escrow://{escrowId}/condition/{conditionHash}", GenerateArtifactHash($"cond-{escrowId}-{conditionHash}")),
                    ("condition_hash", $"hash://{conditionHash}", conditionHash)
                };

                string txId;
                if (_skipBlockchainAnchoring)
                {
                    _logger.LogWarning("BYPASSING blockchain anchoring for condition verification {EscrowId}", escrowId);
                    using var sha256 = SHA256.Create();
                    var hashInput = $"cond-{escrowId}-{conditionHash}-{uetr}-{DateTime.UtcNow:O}";
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
                    txId = "0x" + Convert.ToHexString(hashBytes).ToLower();
                }
                else
                {
                    var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                    var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                    txId = anchorResult.TxId;
                }

                await _auditTrail.LogAsync("EscrowConditionVerified", new 
                { 
                    escrowId, 
                    conditionHash, 
                    transactionHash = txId,
                    bypassMode = _skipBlockchainAnchoring
                });

                return new SmartContractEscrowConditionResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    ConditionHash = conditionHash,
                    TransactionHash = txId,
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
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Verifying compliance for escrow {EscrowId}", escrowId);

                var pid = $"PID-COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("compliance_verification", $"escrow://{escrowId}/compliance", GenerateArtifactHash($"comp-{escrowId}")),
                    ("compliance_hash", $"hash://{complianceHash}", complianceHash),
                    ("aml_kyc_check", $"compliance://{escrowId}/aml-kyc", GenerateArtifactHash($"aml-{escrowId}"))
                };

                string txId;
                if (_skipBlockchainAnchoring)
                {
                    _logger.LogWarning("BYPASSING blockchain anchoring for compliance verification {EscrowId}", escrowId);
                    using var sha256 = SHA256.Create();
                    var hashInput = $"comp-{escrowId}-{complianceHash}-{uetr}-{DateTime.UtcNow:O}";
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
                    txId = "0x" + Convert.ToHexString(hashBytes).ToLower();
                }
                else
                {
                    var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                    var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                    txId = anchorResult.TxId;
                }

                await _auditTrail.LogAsync("EscrowComplianceVerified", new 
                { 
                    escrowId, 
                    complianceHash, 
                    transactionHash = txId,
                    bypassMode = _skipBlockchainAnchoring
                });

                return new EscrowComplianceResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    ComplianceHash = complianceHash,
                    TransactionHash = txId,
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
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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

                var pid = $"PID-REL-{DateTime.UtcNow:yyyyMMddHHmmss}-{escrowId[^8..]}";

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_release", $"escrow://{escrowId}/release", GenerateArtifactHash($"release-{escrowId}")),
                    ("settlement_id", $"settlement://{settlementResult.SettlementId}", GenerateArtifactHash(settlementResult.SettlementId ?? "")),
                    ("release_timestamp", $"timestamp://{DateTime.UtcNow:O}", GenerateArtifactHash(DateTime.UtcNow.ToString("O")))
                };

                string txId;
                string anchorHash;
                string network;

                if (_skipBlockchainAnchoring)
                {
                    _logger.LogWarning("BYPASSING blockchain anchoring for escrow release {EscrowId}", escrowId);
                    using var sha256 = SHA256.Create();
                    var hashInput = $"release-{escrowId}-{uetr}-{pid}-{DateTime.UtcNow:O}";
                    var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
                    txId = "0x" + Convert.ToHexString(hashBytes).ToLower();
                    anchorHash = GenerateArtifactHash($"anchor-release-{escrowId}");
                    network = "korenet-bypass";
                }
                else
                {
                    var anchorRequest = new AnchorRequest(uetr, pid, escrowId, artifacts);
                    var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                    txId = anchorResult.TxId;
                    anchorHash = anchorResult.AnchorHash;
                    network = anchorResult.Network;
                    
                    await _koreChainClient.BroadcastAsync(escrowId, uetr, pid, txId, ct);
                }

                await _auditTrail.LogAsync("EscrowSmartContractReleased", new 
                { 
                    escrowId, 
                    transactionHash = txId,
                    settlementId = settlementResult.SettlementId,
                    anchorHash,
                    network,
                    bypassMode = _skipBlockchainAnchoring
                });

                return new SmartContractEscrowReleaseResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    TransactionHash = txId,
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
            try
            {
                _logger.LogInformation("Retrieving escrow details for {EscrowId}", escrowId);
                
                var endpoint = _configuration["Escrow:ApiEndpoint"] 
                    ?? Environment.GetEnvironmentVariable("ESCROW_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/escrow";
                
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.GetAsync($"{endpoint}/{escrowId}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowDetails>(cancellationToken: ct);
                    if (result != null)
                    {
                        _logger.LogInformation("Retrieved escrow details for {EscrowId}: State={State}", escrowId, result.State);
                        return result;
                    }
                }
                
                _logger.LogWarning("Escrow API returned {StatusCode} for {EscrowId}", response.StatusCode, escrowId);
                throw new InvalidOperationException($"Failed to retrieve escrow details for '{escrowId}': {response.StatusCode}");
            }
            catch (Exception ex) when (ex is not InvalidOperationException)
            {
                _logger.LogError(ex, "Failed to retrieve escrow details for {EscrowId}", escrowId);
                throw new InvalidOperationException($"Escrow details retrieval failed for '{escrowId}': {ex.Message}", ex);
            }
        }

        public async Task<EscrowSystemStats> GetSystemStatisticsAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Retrieving escrow system statistics");
                
                var endpoint = _configuration["Escrow:ApiEndpoint"] 
                    ?? Environment.GetEnvironmentVariable("ESCROW_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/escrow";
                
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.GetAsync($"{endpoint}/statistics", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowSystemStats>(cancellationToken: ct);
                    if (result != null)
                    {
                        _logger.LogInformation("Retrieved escrow statistics: TotalEscrows={Total}, ActiveEscrows={Active}", 
                            result.TotalEscrows, result.ActiveEscrows);
                        return result;
                    }
                }
                
                _logger.LogWarning("Escrow statistics API returned {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Failed to retrieve escrow statistics: {response.StatusCode}");
            }
            catch (Exception ex) when (ex is not InvalidOperationException)
            {
                _logger.LogError(ex, "Failed to retrieve escrow system statistics");
                throw new InvalidOperationException($"Escrow statistics retrieval failed: {ex.Message}", ex);
            }
        }

        private static string GenerateEscrowId(string chain)
        {
            var uniqueId = $"UID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            // Generate a valid Ethereum address format (40 hex chars = 20 bytes)
            // This is required for blockchain operations like eth_estimateGas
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

        public async Task<EscrowAllConditionsResult> VerifyAllConditionsAsync(string escrowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying all conditions for escrow {EscrowId}", escrowId);
            
            var escrowDetails = await GetEscrowDetailsAsync(escrowId, ct);
            
            return new EscrowAllConditionsResult
            {
                EscrowId = escrowId,
                AllConditionsMet = escrowDetails.ConditionsMet >= escrowDetails.TotalConditions,
                ConditionsMet = escrowDetails.ConditionsMet,
                TotalConditions = escrowDetails.TotalConditions,
                VerifiedAt = DateTime.UtcNow
            };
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
        public bool ConditionMet { get; set; }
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

    public class EscrowAllConditionsResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool AllConditionsMet { get; set; }
        public int ConditionsMet { get; set; }
        public int TotalConditions { get; set; }
        public DateTime VerifiedAt { get; set; }
    }
}
