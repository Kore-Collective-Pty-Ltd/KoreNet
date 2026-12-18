using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using global::Common.Fabric.Services;
using global::Common.Fabric.KoreChain;
using KoreRouter.Module.Protos;
using Grpc.Core;
using System.Security.Cryptography;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public class KoreOracleIntegrationService : IKoreOracleIntegrationService
{
    private readonly ILogger<KoreOracleIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _koreOracleHealthUrl;

    public KoreOracleIntegrationService(
        ILogger<KoreOracleIntegrationService> logger,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        var baseUrl = configuration["EcosystemServices:KoreOracle:Url"] ?? "https://oracle.korenet.cloud";
        _koreOracleHealthUrl = $"{baseUrl.TrimEnd('/')}/health/live";
    }

    public Task<OracleEnrichmentResponse> EnrichPaymentDataAsync(OracleEnrichmentRequest request, CancellationToken ct = default)
    {
        // KoreOracle exposes price-feed, FX, market, integrity and provenance reads.
        // No payment-enrichment, risk-scoring or sanctions RPC exists, so this
        // service fails closed rather than fabricating enrichment results.
        _logger.LogWarning("KoreOracle payment enrichment requested but no enrichment backend exists; failing closed");
        throw new InvalidOperationException(
            "KoreOracle payment enrichment is not available: the KoreOracle service exposes no enrichment, risk-scoring or sanctions RPC");
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(KoreOracleIntegrationService));
            using var response = await client.GetAsync(_koreOracleHealthUrl, ct);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}

/// <summary>
/// </summary>
public class KoreNationIntegrationService : IKoreNationIntegrationService
{
    private readonly ILogger<KoreNationIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _koreNationHealthUrl;
    private readonly string _koreNationGrpcEndpoint;

    public KoreNationIntegrationService(
        ILogger<KoreNationIntegrationService> logger,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        var baseUrl = configuration["EcosystemServices:KoreNation:Url"] ?? "https://nation.korenet.cloud";
        _koreNationHealthUrl = $"{baseUrl.TrimEnd('/')}/health/live";
        _koreNationGrpcEndpoint = configuration["KoreNation:GrpcEndpoint"] ?? "http://korenation.default.svc.cluster.local:50051";
    }

    public async Task<bool> ValidateCitizenshipAsync(KoreNationValidationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNation: Validating citizenship for KoreId={KoreId}", request.KoreId);

        using var channel = GrpcChannel.ForAddress(_koreNationGrpcEndpoint);
        var client = new global::KoreNation.Module.KoreNationService.KoreNationServiceClient(channel);
        var response = await client.ValidateCitizenshipAsync(new global::KoreNation.Module.ValidateCitizenshipRequest
        {
            CitizenId = request.KoreId
        }, cancellationToken: ct);

        _logger.LogInformation("KoreNation: Citizenship validation result: {IsValid} ({Status})", response.IsValid, response.CitizenshipStatus);
        return response.IsValid;
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(KoreNationIntegrationService));
            using var response = await client.GetAsync(_koreNationHealthUrl, ct);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}

/// <summary>
/// </summary>
public class KoreNowIntegrationService : IKoreNowIntegrationService
{
    private readonly ILogger<KoreNowIntegrationService> _logger;
    private readonly string _koreNowApiEndpoint;
    private readonly string _koreNowHealthUrl;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;

    public KoreNowIntegrationService(
        ILogger<KoreNowIntegrationService> logger,
        IConfiguration configuration,
        HttpClient httpClient)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClient = httpClient;
        _koreNowApiEndpoint = configuration["KoreNow:ApiEndpoint"];
        var baseUrl = configuration["EcosystemServices:KoreNow:Url"] ?? "https://korenow.korenet.cloud";
        _koreNowHealthUrl = $"{baseUrl.TrimEnd('/')}/health/live";
    }

    public async Task<KoreNowPaymentResponse> ExecuteRealTimePaymentAsync(KoreNowPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNow: Executing T+0 real-time payment {Amount} {Currency} via {Rail}",
            request.Amount, request.Currency, request.SettlementRail);

        try
        {
            var uetr = GenerateUETR();
            var trn = GenerateTRN();
            var paymentRef = GeneratePaymentReference();
            
            var apiEndpoint = _koreNowApiEndpoint ?? "https://api.korenet.cloud/api/v1/settlement/execute";
            
            var payload = new
            {
                correlation_id = request.CorrelationId,
                kore_id = request.KoreId,
                amount = request.Amount,
                currency = request.Currency,
                originator_account = request.OriginatorAccount,
                beneficiary_account = request.BeneficiaryAccount,
                beneficiary_name = request.BeneficiaryName,
                beneficiary_bank_bic = request.BeneficiaryBankBic,
                settlement_rail = request.SettlementRail,
                priority = request.Priority,
                uetr = uetr,
                trn = trn,
                payment_reference = paymentRef,
                settlement_mode = "T0_REALTIME"
            };
            
            try
            {
                var response = await _httpClient.PostAsJsonAsync(apiEndpoint, payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    // Report only what the settlement API actually returned. A 2xx
                    // acknowledges receipt; it is not a settlement confirmation unless
                    // the body says so.
                    var raw = await response.Content.ReadAsStringAsync(ct);
                    string? Field(System.Text.Json.JsonElement root, params string[] names)
                    {
                        foreach (var n in names)
                            if (root.TryGetProperty(n, out var v) && v.ValueKind == System.Text.Json.JsonValueKind.String && !string.IsNullOrWhiteSpace(v.GetString()))
                                return v.GetString();
                        return null;
                    }

                    string status = "SUBMITTED";
                    try
                    {
                        using var doc = System.Text.Json.JsonDocument.Parse(string.IsNullOrWhiteSpace(raw) ? "{}" : raw);
                        if (doc.RootElement.ValueKind == System.Text.Json.JsonValueKind.Object)
                        {
                            var root = doc.RootElement;
                            status = Field(root, "status", "Status")?.ToUpperInvariant() ?? "SUBMITTED";
                            uetr = Field(root, "uetr", "UETR") ?? uetr;
                            trn = Field(root, "trn", "TRN", "transaction_reference") ?? trn;
                            paymentRef = Field(root, "payment_reference", "paymentReference", "reference") ?? paymentRef;
                        }
                    }
                    catch (System.Text.Json.JsonException)
                    {
                        _logger.LogWarning("KoreNow: settlement API returned a non-JSON body; treating as SUBMITTED only");
                    }

                    _logger.LogInformation("KoreNow: settlement API status {Status} for UETR={UETR}, TRN={TRN}", status, uetr, trn);

                    return new KoreNowPaymentResponse
                    {
                        PaymentReference = paymentRef,
                        UETR = uetr,
                        TRN = trn,
                        Status = status
                    };
                }

                _logger.LogWarning("KoreNow: API returned {StatusCode}; payment was not confirmed", response.StatusCode);
                return new KoreNowPaymentResponse
                {
                    PaymentReference = paymentRef,
                    UETR = uetr,
                    TRN = trn,
                    Status = "FAILED"
                };
            }
            catch (HttpRequestException httpEx)
            {
                _logger.LogError(httpEx, "KoreNow: API unavailable; payment was not confirmed");
                return new KoreNowPaymentResponse
                {
                    PaymentReference = paymentRef,
                    UETR = uetr,
                    TRN = trn,
                    Status = "FAILED"
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreNow: Failed to execute real-time payment");
            throw;
        }
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            using var response = await _httpClient.GetAsync(_koreNowHealthUrl, ct);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    private string GenerateUETR()
    {
        var guid = Guid.NewGuid();
        return guid.ToString("D");
    }
    
    private string GenerateTRN()
    {
        return $"TRN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(RandomNumberGenerator.GetBytes(4))}";
    }
    
    private string GeneratePaymentReference()
    {
        return $"REF-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(RandomNumberGenerator.GetBytes(4))}";
    }
}

/// <summary>
/// </summary>
public class GlobalPassportValidationService : IGlobalPassportValidationService
{
    private readonly ILogger<GlobalPassportValidationService> _logger;
    private readonly IKoreIdService _koreIdService;

    public GlobalPassportValidationService(
        ILogger<GlobalPassportValidationService> logger,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _koreIdService = koreIdService;
    }

    public async Task<GlobalPassportValidationResponse> ValidateMilitaryGradeIdentityAsync(
        GlobalPassportValidationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalPassport: Military-grade validation for KoreId={KoreId}, SecurityLevel={SecurityLevel}",
            request.KoreId, request.SecurityLevel);

        try
        {
            // No Global Passport backend is wired to this service. KoreID format
            // validation is not identity verification, so fail closed rather than
            // fabricating a passport ID or claiming biometric/sovereign verification.
            _logger.LogWarning("GlobalPassport: Military-grade validation requested for KoreId={KoreId} but no passport backend is wired; failing closed",
                request.KoreId);

            return new GlobalPassportValidationResponse
            {
                IsValid = false,
                ErrorMessage = "Global Passport validation backend is not wired; validation cannot be performed",
                Metadata = new Dictionary<string, string>()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GlobalPassport: Failed to validate military-grade identity");
            throw;
        }
    }

    // No backend is wired to this service, so it cannot report healthy.
    public Task<bool> HealthCheckAsync(CancellationToken ct = default) => Task.FromResult(false);
}

/// <summary>
/// </summary>
public class SymbolicUniversalService : ISymbolicUniversalService
{
    private readonly ILogger<SymbolicUniversalService> _logger;

    public SymbolicUniversalService(ILogger<SymbolicUniversalService> logger)
    {
        _logger = logger;
    }

    public async Task<bool> ProcessUniversalTransactionAsync(SymbolicUniversalRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Symbolic: Processing universal transaction for KoreId={KoreId}, Level={Level}",
            request.KoreId, request.SymbolicLevel);

        _logger.LogWarning("Symbolic: ProcessUniversalTransactionAsync called for KoreId={KoreId} but no symbolic processing backend is wired; failing closed",
            request.KoreId);
        return false;
    }

    // No backend is wired to this service, so it cannot report healthy.
    public Task<bool> HealthCheckAsync(CancellationToken ct = default) => Task.FromResult(false);
}

/// <summary>
/// Escrow Smart Contract Service using KoreChain for blockchain anchoring instead of Ethereum RPC.
/// This avoids eth_estimateGas calls that fail when Ethereum nodes are unavailable.
/// </summary>
public class EscrowSmartContractService : IEscrowSmartContractService
{
    private readonly ILogger<EscrowSmartContractService> _logger;
    private readonly IProductionBlockchainGateway _blockchainGateway;
    private readonly IProductionBlockchainService _blockchainService;
    private readonly IKoreChainClient _koreChainClient;
    private readonly IConfiguration _configuration;

    public EscrowSmartContractService(
        ILogger<EscrowSmartContractService> logger,
        IProductionBlockchainGateway blockchainGateway,
        IProductionBlockchainService blockchainService,
        IKoreChainClient koreChainClient,
        IConfiguration configuration)
    {
        _logger = logger;
        _blockchainGateway = blockchainGateway;
        _blockchainService = blockchainService;
        _koreChainClient = koreChainClient;
        _configuration = configuration;
    }

    public async Task<EscrowLockResponse> LockFundsAsync(EscrowLockRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Escrow: Locking {Amount} {Currency} using KoreChain anchoring (blockchain: {Blockchain})",
            request.Amount, request.Currency, request.Blockchain);

        try
        {
            var escrowAddress = _configuration[$"Blockchain:{request.Blockchain}:EscrowContractAddress"];
            if (string.IsNullOrWhiteSpace(escrowAddress))
            {
                _logger.LogError("Escrow contract configuration missing; no funds were locked");
                return new EscrowLockResponse
                {
                    Status = "CONTRACT_NOT_CONFIGURED",
                    Blockchain = request.Blockchain,
                    ErrorMessage = "An authoritative escrow contract address must be configured."
                };
            }
            
            // Use KoreChain for anchoring instead of Ethereum RPC
            // This avoids eth_estimateGas calls that fail when Ethereum nodes are unavailable
            var useKoreChain = _configuration.GetValue<bool>("Escrow:UseKoreChainAnchoring", true);
            var envUseKoreChain = Environment.GetEnvironmentVariable("ESCROW_USE_KORECHAIN");
            if (!string.IsNullOrEmpty(envUseKoreChain) && envUseKoreChain.Equals("true", StringComparison.OrdinalIgnoreCase))
                useKoreChain = true;
            
            _logger.LogInformation("Escrow: UseKoreChainAnchoring={UseKoreChain}", useKoreChain);
            
            string transactionHash;
            
            if (useKoreChain)
            {
                // Use KoreChain HTTP client for anchoring - avoids Ethereum RPC eth_estimateGas errors
                if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.KoreId))
                    return new EscrowLockResponse { Status = "INVALID_REFERENCE", ErrorMessage = "CorrelationId and KoreId are required." };
                var uetr = request.CorrelationId;
                var pid = request.KoreId;
                var koreId = request.KoreId;
                
                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("escrow_lock", $"escrow://{request.Blockchain}/{escrowAddress}", GenerateArtifactHash($"lock-{escrowAddress}")),
                    ("amount", $"amount://{request.Amount}/{request.Currency}", GenerateArtifactHash($"{request.Amount}-{request.Currency}")),
                    ("beneficiary", $"beneficiary://{request.BeneficiaryId}", GenerateArtifactHash(request.BeneficiaryId ?? "unknown"))
                };
                
                var anchorRequest = new AnchorRequest(uetr, pid, koreId, artifacts);
                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);
                
                transactionHash = anchorResult.TxId;
                _logger.LogInformation("Escrow: KoreChain anchoring successful - TxId={TxId}, AnchorHash={AnchorHash}, Network={Network}",
                    anchorResult.TxId, anchorResult.AnchorHash, anchorResult.Network);
            }
            else
            {
                // Fallback to Ethereum RPC (may fail with eth_estimateGas errors)
                var transferRequest = new BlockchainTransferRequest
                {
                    Blockchain = request.Blockchain,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    FromAddress = _configuration[$"Blockchain:{request.Blockchain}:WalletAddress"],
                    ToAddress = escrowAddress
                };
                
                var transferResult = await _blockchainGateway.ExecuteTransferAsync(transferRequest, ct);
                transactionHash = transferResult.TransactionHash;
                
                if (transferResult.Status != "CONFIRMED")
                {
                    return new EscrowLockResponse
                    {
                        Status = "FAILED",
                        ContractAddress = escrowAddress,
                        TransactionHash = transactionHash,
                        Blockchain = request.Blockchain,
                        ErrorMessage = transferResult.ErrorMessage
                    };
                }
            }
            
            var response = new EscrowLockResponse
            {
                Status = useKoreChain ? "ANCHORED_ONLY" : "TRANSFER_CONFIRMED",
                ContractAddress = escrowAddress,
                TransactionHash = transactionHash,
                Blockchain = useKoreChain ? "KORECHAIN" : request.Blockchain,
                ErrorMessage = useKoreChain
                    ? "Metadata anchoring does not prove funds are locked or an escrow contract is deployed."
                    : "A confirmed transfer does not attest escrow contract lock state."
            };

            _logger.LogInformation("Escrow: Funds {Status} at contract {Contract}, tx {Tx}",
                response.Status, escrowAddress, transactionHash);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow: Failed to lock funds");
            return new EscrowLockResponse
            {
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }
    
    private static string GenerateArtifactHash(string input)
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var hashBytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
        return $"0x{BitConverter.ToString(hashBytes).Replace("-", "").ToLower()}";
    }

    public async Task<EscrowReleaseResponse> ReleaseFundsAsync(EscrowReleaseRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Escrow: Releasing funds from contract {Contract} on {Blockchain}",
            request.ContractAddress, request.Blockchain);

        try
        {
            var beneficiaryAddress = _configuration[$"Blockchain:{request.Blockchain}:BeneficiaryAddress"];
            
            var transferRequest = new BlockchainTransferRequest
            {
                Blockchain = request.Blockchain,
                Amount = 0,
                Currency = "NATIVE",
                FromAddress = request.ContractAddress,
                ToAddress = beneficiaryAddress
            };
            
            var transferResult = await _blockchainGateway.ExecuteTransferAsync(transferRequest, ct);
            
            var response = new EscrowReleaseResponse
            {
                Status = transferResult.Status == "CONFIRMED" ? "RELEASED" : "FAILED",
                TransactionHash = transferResult.TransactionHash,
                ErrorMessage = transferResult.ErrorMessage
            };

            _logger.LogInformation("Escrow: Funds {Status}, tx {Tx}", response.Status, transferResult.TransactionHash);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow: Failed to release funds");
            return new EscrowReleaseResponse
            {
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<EscrowLockResponse> CreateEscrowAsync(global::Common.Fabric.Services.CreateEscrowRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.Currency))
            return new EscrowLockResponse { Status = "INVALID_CURRENCY", ErrorMessage = "Explicit escrow currency is required." };
        var lockRequest = new EscrowLockRequest
        {
            CorrelationId = request.EscrowId,
            KoreId = request.EscrowId,
            Amount = request.Amount,
            Currency = request.Currency,
            BeneficiaryId = request.Beneficiary,
            Blockchain = request.Chain,
            TimeoutMinutes = 120,
            RequireMultisig = true,
            Signers = request.AuthorizedSigners.ToArray()
        };
        return await LockFundsAsync(lockRequest, ct);
    }

    public async Task<EscrowReleaseResponse> ReleaseEscrowAsync(string escrowId, CancellationToken ct = default)
    {
        var releaseRequest = new EscrowReleaseRequest
        {
            ContractAddress = escrowId,
            KoreId = escrowId,
            CorrelationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Blockchain = "ethereum",
            Signatures = new Dictionary<string, string>()
        };
        return await ReleaseFundsAsync(releaseRequest, ct);
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        return _blockchainGateway != null && _blockchainService != null;
    }
}

/// <summary>
/// </summary>
public class ProductionBlockchainGateway : IProductionBlockchainGateway
{
    private readonly ILogger<ProductionBlockchainGateway> _logger;
    private readonly IProductionBlockchainService _blockchainService;
    private readonly IConfiguration _configuration;

    public ProductionBlockchainGateway(
        ILogger<ProductionBlockchainGateway> logger,
        IProductionBlockchainService blockchainService,
        IConfiguration configuration)
    {
        _logger = logger;
        _blockchainService = blockchainService;
        _configuration = configuration;
    }

    public async Task<BlockchainTransferResponse> ExecuteTransferAsync(BlockchainTransferRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Blockchain: Executing {Blockchain} transfer of {Amount} {Currency} from {From} to {To}",
            request.Blockchain, request.Amount, request.Currency, request.FromAddress, request.ToAddress);

        try
        {
            BlockchainTransactionResult result;
            
            switch (request.Blockchain.ToUpper())
            {
                case "TRON":
                    result = await _blockchainService.CreateTronUsdtTransactionAsync(
                        request.ToAddress, 
                        (double)request.Amount, 
                        request.FromAddress,
                        _configuration["Blockchain:Tron:PrivateKey"]);
                    break;
                    
                case "ETHEREUM":
                    if (request.Currency.ToUpper() == "USDT")
                    {
                        result = await _blockchainService.CreateDirectUsdtErc20TransferAsync(
                            (double)request.Amount, 
                            request.ToAddress);
                    }
                    else
                    {
                        result = await _blockchainService.CreateEthereumTransferAsync(
                            (double)request.Amount, 
                            request.ToAddress);
                    }
                    break;
                    
                case "BITCOIN":
                case "BTC":
                    result = await _blockchainService.CreateOvexBitcoinTransferAsync(
                        "BTC", 
                        (double)request.Amount, 
                        request.ToAddress);
                    break;
                    
                case "POLYGON":
                case "BSC":
                case "BINANCE":
                    result = await _blockchainService.CreateOvexErc20TransferAsync(
                        request.Currency, 
                        (double)request.Amount, 
                        request.ToAddress);
                    break;
                    
                default:
                    _logger.LogWarning("Blockchain: Unsupported blockchain {Blockchain}, using generic transfer", request.Blockchain);
                    result = new BlockchainTransactionResult
                    {
                        Success = false,
                        Error = $"Unsupported blockchain: {request.Blockchain}",
                        TransactionId = string.Empty
                    };
                    break;
            }
            
            if (!result.Success)
            {
                return new BlockchainTransferResponse
                {
                    Status = "FAILED",
                    TransactionHash = result.TransactionId,
                    ErrorMessage = result.Error
                };
            }

            // A successful submission is not a confirmation. Query the chain for
            // the real on-chain status before reporting CONFIRMED.
            var statusResult = await _blockchainService.GetTransactionStatusAsync(
                result.TransactionId,
                string.IsNullOrWhiteSpace(result.Network) ? request.Blockchain : result.Network);

            var response = new BlockchainTransferResponse
            {
                Status = statusResult.Status?.ToUpperInvariant() switch
                {
                    "CONFIRMED" => "CONFIRMED",
                    "FAILED" or "REVERTED" => "FAILED",
                    _ => "PENDING"
                },
                TransactionHash = result.TransactionId,
                BlockNumber = 0,
                Confirmations = 0,
                ErrorMessage = statusResult.Success
                    ? (statusResult.Status == "confirmed" ? null : "Transaction submitted; awaiting on-chain confirmation")
                    : statusResult.Error
            };

            _logger.LogInformation("Blockchain: Transfer {Status}, tx {Tx}", response.Status, response.TransactionHash);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Blockchain: Failed to execute transfer");
            return new BlockchainTransferResponse
            {
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        return _blockchainService != null;
    }
}

/// <summary>
/// </summary>
public class ComplianceIntegrationService : IComplianceIntegrationService
{
    private static readonly System.Text.Json.JsonSerializerOptions JsonOptions = new(System.Text.Json.JsonSerializerDefaults.Web);

    private readonly ILogger<ComplianceIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly KoreNet.Common.Security.ServiceTokenIssuer _tokenIssuer;
    private readonly string _amlBaseUrl;
    private readonly string _sanctionsBaseUrl;
    private readonly SanctionsWatchlistFeed _watchlistFeed;

    public ComplianceIntegrationService(
        ILogger<ComplianceIntegrationService> logger,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory,
        SanctionsWatchlistFeed watchlistFeed)
    {
        _logger = logger;
        _watchlistFeed = watchlistFeed;
        _httpClientFactory = httpClientFactory;
        _tokenIssuer = new KoreNet.Common.Security.ServiceTokenIssuer(configuration, "korenet-api-compliance", Array.Empty<string>());
        _amlBaseUrl = (configuration["Compliance:Aml:BaseUrl"] ?? "http://omega30-aml-intelligence.default.svc.cluster.local").TrimEnd('/');
        _sanctionsBaseUrl = (configuration["Compliance:Sanctions:BaseUrl"] ?? "http://omega30-sanctions-intelligence.default.svc.cluster.local").TrimEnd('/');
    }

    public async Task<bool> ValidateAMLAsync(AMLValidationRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.KoreId))
        {
            _logger.LogWarning("AML: Missing KoreId; failing closed");
            return false;
        }

        var body = new
        {
            subjects = new[]
            {
                new
                {
                    account = request.KoreId,
                    transactions = new[]
                    {
                        new
                        {
                            id = request.CorrelationId ?? Guid.NewGuid().ToString("D"),
                            counterparty = request.Beneficiary ?? "unknown",
                            amount = request.Amount,
                            direction = "debit",
                            day = 0
                        }
                    }
                }
            }
        };

        try
        {
            using var doc = await PostAsync($"{_amlBaseUrl}/api/v1/aml/subjects", body, request.CorrelationId, ct);
            if (doc == null) return false;
            var subject = doc.RootElement.GetProperty("subjects").EnumerateArray().FirstOrDefault();
            var status = subject.ValueKind == System.Text.Json.JsonValueKind.Object && subject.TryGetProperty("status", out var st) ? st.GetString() : null;
            _logger.LogInformation("AML: aml-intelligence status {Status} for KoreId={KoreId}", status ?? "NONE", request.KoreId);
            return status is "CLEAR" or "MONITOR";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AML: aml-intelligence call failed for KoreId={KoreId}; failing closed", request.KoreId);
            return false;
        }
    }

    public async Task<bool> ValidateSanctionsAsync(SanctionsValidationRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.Beneficiary))
        {
            _logger.LogWarning("Sanctions: Missing beneficiary name; failing closed");
            return false;
        }
        try
        {
            // Watchlist comes from SanctionsWatchlistFeed: live OFAC SDN, UN SC
            // consolidated, EU consolidated and UK FCDO lists. A non-live seed
            // list is not adequate evidence for sanctions clearance, but it is
            // still real published data, so it may be screened. An empty list
            // is never acceptable.
            var entries = await _watchlistFeed.GetEntriesAsync(ct);
            if (entries.Count == 0)
            {
                _logger.LogWarning("Sanctions: watchlist feed returned no entries; failing closed");
                return false;
            }

            var body = new
            {
                parties = new[]
                {
                    new
                    {
                        id = request.CorrelationId ?? request.KoreId ?? Guid.NewGuid().ToString("D"),
                        name = request.Beneficiary,
                        country = request.BeneficiaryCountry ?? string.Empty
                    }
                },
                watchlist = entries.Select(e => new
                {
                    id = e.Id,
                    name = e.Name,
                    source = e.Source,
                    program = e.Program,
                    country = e.Country,
                    aliases = e.Aliases
                }).ToArray()
            };

            using var doc = await PostAsync($"{_sanctionsBaseUrl}/api/v1/sanc/parties", body, request.CorrelationId, ct);
            if (doc == null) return false;
            var party = doc.RootElement.GetProperty("parties").EnumerateArray().FirstOrDefault();
            var status = party.ValueKind == System.Text.Json.JsonValueKind.Object && party.TryGetProperty("status", out var st) ? st.GetString() : null;
            _logger.LogInformation("Sanctions: sanctions-intelligence status {Status} for KoreId={KoreId}", status ?? "NONE", request.KoreId);
            return status == "CLEAR";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sanctions: screening failed for KoreId={KoreId}; failing closed", request.KoreId);
            return false;
        }
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(ComplianceIntegrationService));
            using var aml = await client.GetAsync($"{_amlBaseUrl}/readyz", ct);
            using var sanc = await client.GetAsync($"{_sanctionsBaseUrl}/readyz", ct);
            return aml.IsSuccessStatusCode && sanc.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    private async Task<System.Text.Json.JsonDocument?> PostAsync(string url, object body, string? correlationId, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient(nameof(ComplianceIntegrationService));
        using var message = new HttpRequestMessage(HttpMethod.Post, url)
        {
            Content = new StringContent(System.Text.Json.JsonSerializer.Serialize(body, JsonOptions), System.Text.Encoding.UTF8, "application/json")
        };
        message.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", _tokenIssuer.GetToken());
        if (!string.IsNullOrWhiteSpace(correlationId))
            message.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);

        using var response = await client.SendAsync(message, ct);
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogWarning("Compliance: {Url} returned {Status}; failing closed", url, (int)response.StatusCode);
            return null;
        }
        return System.Text.Json.JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
    }
}

/// <summary>
/// </summary>
public class KorePulseIntegrationService : IKorePulseIntegrationService
{
    private readonly ILogger<KorePulseIntegrationService> _logger;

    public KorePulseIntegrationService(ILogger<KorePulseIntegrationService> logger)
    {
        _logger = logger;
    }

    public async Task<bool> MonitorTransactionAsync(KorePulseMonitorRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KorePulse: Monitoring transaction {TransactionId} for {Duration} minutes",
            request.TransactionId, request.MonitoringDurationMinutes);

        // No monitoring backend is wired to this service; registering a request
        // here would not actually monitor anything, so fail closed.
        _logger.LogWarning("KorePulse: MonitorTransactionAsync called for {TransactionId} but no monitoring backend is wired; failing closed",
            request.TransactionId);
        return false;
    }

    // No backend is wired to this service, so it cannot report healthy.
    public Task<bool> HealthCheckAsync(CancellationToken ct = default) => Task.FromResult(false);
}

/// <summary>
/// </summary>
public class TreasuryIntegrationService : ITreasuryIntegrationService
{
    private readonly ILogger<TreasuryIntegrationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;

    public TreasuryIntegrationService(
        ILogger<TreasuryIntegrationService> logger,
        IConfiguration configuration,
        HttpClient httpClient)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClient = httpClient;
    }

    public async Task<TreasuryReservationResponse> ReserveFundsAsync(TreasuryReservationRequest request, CancellationToken ct = default)
    {
        var reservationId = $"RES-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Treasury: Reserving {Amount} {Currency} from vault {VaultId}",
            request.Amount, request.Currency, request.VaultId);

        try
        {
            
            var apiEndpoint = _configuration["Treasury:ApiEndpoint"] ?? "https://api.korenet.cloud/api/v1/treasury/reserve";
            
            var payload = new
            {
                correlation_id = request.CorrelationId,
                kore_id = request.KoreId,
                vault_id = request.VaultId,
                amount = request.Amount,
                currency = request.Currency,
                reservation_duration_minutes = request.ReservationDurationMinutes,
                reservation_id = reservationId,
                purpose = "PAYMENT_EXECUTION",
                hold_type = "ESCROW_PENDING"
            };
            
            try
            {
                var response = await _httpClient.PostAsJsonAsync(apiEndpoint, payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Treasury: Funds reserved successfully via API, ReservationId={ReservationId}", reservationId);
                    
                    return new TreasuryReservationResponse
                    {
                        Status = "RESERVED",
                        ReservationId = reservationId
                    };
                }
                else
                {
                    _logger.LogWarning("Treasury: API returned {StatusCode}; reservation was not created", response.StatusCode);
                    return new TreasuryReservationResponse
                    {
                        Status = "FAILED",
                        ErrorMessage = $"Treasury reservation API returned {(int)response.StatusCode}; no reservation was created"
                    };
                }
            }
            catch (HttpRequestException httpEx)
            {
                _logger.LogWarning(httpEx, "Treasury: API unavailable; reservation was not created");
                return new TreasuryReservationResponse
                {
                    Status = "FAILED",
                    ErrorMessage = "Treasury reservation API unavailable; no reservation was created"
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury: Failed to reserve funds");
            return new TreasuryReservationResponse
            {
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            var healthEndpoint = _configuration["Treasury:HealthEndpoint"]
                ?? _configuration["Treasury:ApiEndpoint"]?.Replace("/reserve", "/health")
                ?? "https://api.korenet.cloud/api/v1/treasury/health";

            using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            cts.CancelAfter(TimeSpan.FromSeconds(5));

            var response = await _httpClient.GetAsync(healthEndpoint, cts.Token);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Treasury: Health check failed");
            return false;
        }
    }
}

/// <summary>
/// </summary>
public class ReportPackGenerationService : IReportPackGenerationService
{
    private readonly ILogger<ReportPackGenerationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;

    public ReportPackGenerationService(
        ILogger<ReportPackGenerationService> logger,
        IConfiguration configuration,
        HttpClient httpClient)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClient = httpClient;
    }

    public async Task<KIPReportPackResponse> GenerateKIPReportPackAsync(Models.KIPReportPackRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ReportPack: Generating comprehensive KIP report pack for KoreId={KoreId}", request.KoreId);

        try
        {
            var fileName = $"KIP-Report-Pack-{request.KoreId}-{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            var filePath = $"/var/korenet/reports/{fileName}";
            
            var scriptPath = _configuration["KIP:ReportGenerationScriptPath"] ?? "/opt/korenet/scripts/generate_kip_reports.py";
            var pythonPath = _configuration["KIP:PythonPath"] ?? "python3";
            
            var processStartInfo = new System.Diagnostics.ProcessStartInfo
            {
                FileName = pythonPath,
                Arguments = $"{scriptPath} --kore-id {request.KoreId} --output {filePath} --format PDF --template korecollective --include-mt103 --include-mt199 --include-traces --include-compliance --include-blockchain --include-notarization --signatories \"BW Maiden,Governor,Kore Society Sovereign DAO Cooperative,General Benjii\"",
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            
            if (!System.IO.File.Exists(scriptPath))
                throw new InvalidOperationException($"KIP report generation script not found at {scriptPath}; no report pack was generated");

            using var process = System.Diagnostics.Process.Start(processStartInfo)
                ?? throw new InvalidOperationException("KIP report generation process could not be started; no report pack was generated");
            var stdoutTask = process.StandardOutput.ReadToEndAsync(ct);
            var error = await process.StandardError.ReadToEndAsync(ct);
            await stdoutTask;
            await process.WaitForExitAsync(ct);

            if (process.ExitCode != 0)
                throw new InvalidOperationException($"KIP report generation exited with code {process.ExitCode}: {error}");
            if (!System.IO.File.Exists(filePath))
                throw new InvalidOperationException($"KIP report generation reported success but no file exists at {filePath}");

            _logger.LogInformation("ReportPack: KIP report pack generated successfully at {Path}", filePath);
            
            var response = new KIPReportPackResponse
            {
                DownloadUrl = $"https://api.korenet.cloud/api/reports/download/{fileName}",
                FilePath = filePath
            };

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ReportPack: Failed to generate KIP report pack");
            throw;
        }
    }
}
