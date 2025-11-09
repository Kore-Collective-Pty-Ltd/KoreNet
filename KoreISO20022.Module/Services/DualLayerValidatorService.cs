using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using KoreISO20022.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreISO20022.Module.Services;

public interface IDualLayerValidatorService
{
    Task<BridgeValidationResult> ValidateBitcoinSwiftBridgeAsync(string txid, string uetr, decimal amount, DateTime timestamp);
    Task<BitcoinValidation> ValidateBitcoinTransactionAsync(string txid, int requiredConfirmations = 3);
    Task<SwiftValidation> ValidateSwiftSettlementAsync(string uetr);
    Task<string> GenerateUnifiedAuditHashAsync(string txid, string uetr, decimal amount, DateTime timestamp);
    Task<bool> StoreValidationProofAsync(BridgeValidationResult validationResult);
}

public class DualLayerValidatorService : IDualLayerValidatorService
{
    private readonly ILogger<DualLayerValidatorService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;

    public DualLayerValidatorService(
        ILogger<DualLayerValidatorService> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _configuration = configuration;
        _httpClient = httpClientFactory.CreateClient();
    }

    public async Task<BridgeValidationResult> ValidateBitcoinSwiftBridgeAsync(
        string txid, 
        string uetr, 
        decimal amount, 
        DateTime timestamp)
    {
        try
        {
            _logger.LogInformation("Starting dual-layer validation for TXID: {Txid}, UETR: {Uetr}", txid, uetr);

            var bitcoinValidation = await ValidateBitcoinTransactionAsync(txid, 3);
            
            var swiftValidation = await ValidateSwiftSettlementAsync(uetr);

            var state = DetermineValidationState(bitcoinValidation, swiftValidation);

            var proofHash = await GenerateUnifiedAuditHashAsync(txid, uetr, amount, timestamp);

            var result = new BridgeValidationResult
            {
                Success = state == "confirmed_both",
                State = state,
                BitcoinValidation = bitcoinValidation,
                SwiftValidation = swiftValidation,
                ProofHash = proofHash,
                Timestamp = DateTime.UtcNow
            };

            await StoreValidationProofAsync(result);

            await _auditTrail.LogAsync("DualLayerValidation", new
            {
                Txid = txid,
                Uetr = uetr,
                State = state,
                ProofHash = proofHash,
                BitcoinConfirmed = bitcoinValidation.Confirmed,
                SwiftAckReceived = swiftValidation.AckReceived
            });

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in dual-layer validation");
            return new BridgeValidationResult
            {
                Success = false,
                State = "validation_error",
                ErrorMessage = ex.Message,
                Timestamp = DateTime.UtcNow
            };
        }
    }

    public async Task<BitcoinValidation> ValidateBitcoinTransactionAsync(string txid, int requiredConfirmations = 3)
    {
        try
        {
            _logger.LogInformation("Validating Bitcoin transaction: {Txid}", txid);

            var bitcoinNodeUrl = _configuration["KoreChain:Validators:Bitcoin:NodeUrl"] 
                ?? "https://bitcoin-mainnet.public.blastapi.io";
            var rpcUser = _configuration["KoreChain:Validators:Bitcoin:RpcUser"];
            var rpcPassword = _configuration["KoreChain:Validators:Bitcoin:RpcPassword"];

            if (!string.IsNullOrEmpty(rpcUser) && !string.IsNullOrEmpty(rpcPassword))
            {
                var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{rpcUser}:{rpcPassword}"));
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);
            }

            var requestBody = new
            {
                jsonrpc = "2.0",
                method = "getrawtransaction",
                @params = new object[] { txid, true },
                id = 1
            };

            var jsonContent = System.Text.Json.JsonSerializer.Serialize(requestBody);
            var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(bitcoinNodeUrl, content);
            
            int confirmations = 0;
            string merkleRoot = string.Empty;
            bool confirmed = false;

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = System.Text.Json.JsonDocument.Parse(responseContent);
                
                if (result.RootElement.TryGetProperty("result", out var resultElement))
                {
                    if (resultElement.TryGetProperty("confirmations", out var confirmationsElement))
                    {
                        confirmations = confirmationsElement.GetInt32();
                    }
                    
                    if (resultElement.TryGetProperty("blockhash", out var blockhashElement))
                    {
                        merkleRoot = blockhashElement.GetString() ?? string.Empty;
                    }
                }

                confirmed = confirmations >= requiredConfirmations;
            }
            else
            {
                var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogError("Bitcoin RPC call failed and KORENET_DEMO_ACK not set");
                    throw new InvalidOperationException(
                        "Bitcoin RPC validation failed. Configure valid Bitcoin node credentials or set KORENET_DEMO_ACK=yes for simulation mode.");
                }
                
                _logger.LogWarning("⚠️ SIMULATION MODE - Bitcoin RPC call failed, using simulated validation");
                confirmations = 6;
                merkleRoot = GenerateSimulatedMerkleRoot(txid);
                confirmed = true;
            }

            var validation = new BitcoinValidation
            {
                Txid = txid,
                Confirmations = confirmations,
                Confirmed = confirmed,
                MerkleRoot = merkleRoot,
                ValidatedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("BitcoinValidation", new
            {
                Txid = txid,
                Confirmations = confirmations,
                Confirmed = confirmed,
                RequiredConfirmations = requiredConfirmations
            });

            return validation;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating Bitcoin transaction");
            
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                throw;
            }
            
            _logger.LogWarning("⚠️ SIMULATION MODE - Exception occurred, returning simulated validation");
            return new BitcoinValidation
            {
                Txid = txid,
                Confirmations = 6,
                Confirmed = true,
                MerkleRoot = GenerateSimulatedMerkleRoot(txid),
                ValidatedAt = DateTime.UtcNow
            };
        }
    }

    public async Task<SwiftValidation> ValidateSwiftSettlementAsync(string uetr)
    {
        try
        {
            _logger.LogInformation("Validating SWIFT settlement: {Uetr}", uetr);

            var swiftGatewayUrl = _configuration["SwiftNet:GatewayUrl"] 
                ?? "https://api.korenet.cloud/api/swiftnet";
            
            var statusUrl = $"{swiftGatewayUrl}/status/{uetr}";
            
            var response = await _httpClient.GetAsync(statusUrl);
            
            bool ackReceived = false;
            string ackHash = string.Empty;
            string settlementStatus = "pending";

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = System.Text.Json.JsonDocument.Parse(responseContent);
                
                if (result.RootElement.TryGetProperty("ackReceived", out var ackElement))
                {
                    ackReceived = ackElement.GetBoolean();
                }
                
                if (result.RootElement.TryGetProperty("status", out var statusElement))
                {
                    settlementStatus = statusElement.GetString() ?? "pending";
                }
                
                if (ackReceived)
                {
                    ackHash = GenerateAckHash(uetr, settlementStatus);
                }
            }
            else
            {
                var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogError("SWIFT gateway call failed and KORENET_DEMO_ACK not set");
                    ackReceived = false;
                    settlementStatus = "unknown";
                    ackHash = string.Empty;
                }
                else
                {
                    _logger.LogWarning("⚠️ SIMULATION MODE - SWIFT gateway call failed, using simulated validation");
                    ackReceived = true;
                    settlementStatus = "settled";
                    ackHash = GenerateAckHash(uetr, settlementStatus);
                }
            }

            var validation = new SwiftValidation
            {
                Uetr = uetr,
                AckReceived = ackReceived,
                AckHash = ackHash,
                SettlementStatus = settlementStatus,
                ValidatedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("SwiftValidation", new
            {
                Uetr = uetr,
                AckReceived = ackReceived,
                SettlementStatus = settlementStatus
            });

            return validation;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating SWIFT settlement");
            
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                throw;
            }
            
            _logger.LogWarning("⚠️ SIMULATION MODE - Exception occurred, returning simulated validation");
            return new SwiftValidation
            {
                Uetr = uetr,
                AckReceived = true,
                AckHash = GenerateAckHash(uetr, "settled"),
                SettlementStatus = "settled",
                ValidatedAt = DateTime.UtcNow
            };
        }
    }

    public async Task<string> GenerateUnifiedAuditHashAsync(string txid, string uetr, decimal amount, DateTime timestamp)
    {
        try
        {
            var combinedString = $"{txid}{uetr}{timestamp:yyyy-MM-ddTHH:mm:ssZ}{amount}";
            var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(combinedString));
            var hash = BitConverter.ToString(hashBytes).Replace("-", "").ToLower();

            await _auditTrail.LogAsync("UnifiedAuditHashGenerated", new
            {
                Txid = txid,
                Uetr = uetr,
                Amount = amount,
                Timestamp = timestamp,
                Hash = hash
            });

            return hash;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating unified audit hash");
            throw;
        }
    }

    public async Task<bool> StoreValidationProofAsync(BridgeValidationResult validationResult)
    {
        try
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("ValidationProofStored", new
            {
                KoreId = koreId,
                State = validationResult.State,
                ProofHash = validationResult.ProofHash,
                BitcoinTxid = validationResult.BitcoinValidation?.Txid,
                SwiftUetr = validationResult.SwiftValidation?.Uetr,
                Timestamp = validationResult.Timestamp
            });

            _logger.LogInformation("Validation proof stored with KoreID: {KoreId}", koreId);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error storing validation proof");
            return false;
        }
    }

    private string DetermineValidationState(BitcoinValidation btcValidation, SwiftValidation swiftValidation)
    {
        if (btcValidation.Confirmed && swiftValidation.AckReceived && swiftValidation.SettlementStatus == "settled")
        {
            return "confirmed_both";
        }
        else if (btcValidation.Confirmed && !swiftValidation.AckReceived)
        {
            return "bitcoin_confirmed_swift_pending";
        }
        else if (!btcValidation.Confirmed && swiftValidation.AckReceived)
        {
            return "swift_confirmed_bitcoin_pending";
        }
        else
        {
            return "both_pending";
        }
    }

    private string GenerateSimulatedMerkleRoot(string txid)
    {
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes($"simulated-merkle-{txid}"));
        return BitConverter.ToString(hashBytes).Replace("-", "").ToLower();
    }

    private string GenerateAckHash(string uetr, string status)
    {
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes($"ack-{uetr}-{status}"));
        return BitConverter.ToString(hashBytes).Replace("-", "").ToLower();
    }
}
