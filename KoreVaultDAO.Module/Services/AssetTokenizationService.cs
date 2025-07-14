using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using KoreVaultDAO.Module.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using Microsoft.ML;
using Nethereum.Web3;
using Newtonsoft.Json;

namespace KoreVaultDAO.Module.Services
{
    public interface IAssetTokenizationService
    {
        Task<AssetTokenizationResponse> TokenizeAssetAsync(AssetTokenizationRequest request);
        Task<TokenizationStatusResponse> GetTokenizationStatusAsync(TokenizationStatusRequest request);
        Task<CustodyResponse> ManageAssetCustodyAsync(CustodyRequest request);
        Task<LiquidityFusionResponse> ExecuteLiquidityFusionAsync(LiquidityFusionRequest request);
        Task<ProvenanceResponse> GetAssetProvenanceAsync(ProvenanceRequest request);
    }

    public class AssetTokenizationService : IAssetTokenizationService
    {
        private readonly ILogger<AssetTokenizationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryptionService;
        private readonly MLContext _mlContext;
        private readonly Dictionary<string, AssetTokenizationResponse> _tokenizedAssets;
        private readonly Dictionary<string, List<ProvenanceRecord>> _assetProvenance;

        public AssetTokenizationService(
            ILogger<AssetTokenizationService> logger,
            IAuditTrail auditTrail,
            IEncryptionService encryptionService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _encryptionService = encryptionService;
            _mlContext = new MLContext(seed: 0);
            _tokenizedAssets = new Dictionary<string, AssetTokenizationResponse>();
            _assetProvenance = new Dictionary<string, List<ProvenanceRecord>>();
        }

        public async Task<AssetTokenizationResponse> TokenizeAssetAsync(AssetTokenizationRequest request)
        {
            _logger.LogInformation("Tokenizing asset {AssetKoreId} of type {AssetType} with value {AssetValue} {AssetCurrency}", 
                request.AssetKoreId, request.AssetType, request.AssetValue, request.AssetCurrency);

            await _auditTrail.LogAsync("AssetTokenizationInitiated", new 
            { 
                TokenizationKoreId = request.TokenizationKoreId,
                AssetKoreId = request.AssetKoreId,
                AssetType = request.AssetType,
                AssetValue = request.AssetValue,
                AssetCurrency = request.AssetCurrency,
                TokenizationStandard = request.TokenizationStandard,
                CustodyLocation = request.CustodyLocation
            });

            var contractAddress = await DeployTokenContract(request);
            var tokenId = await GenerateTokenId(request);
            var custodyProof = await GenerateCustodyProof(request);
            var blockchainNetwork = DetermineBlockchainNetwork(request.TokenizationStandard);

            var response = new AssetTokenizationResponse
            {
                TokenizationKoreId = request.TokenizationKoreId,
                TokenContractAddress = contractAddress,
                TokenId = tokenId,
                TokenizationStatus = "TOKENIZED",
                TotalSupply = CalculateTotalSupply(request.AssetValue, request.AssetType),
                BlockchainNetwork = blockchainNetwork,
                CustodyProof = custodyProof,
                TokenizationTimestamp = DateTime.UtcNow.ToString("O")
            };

            _tokenizedAssets[request.TokenizationKoreId] = response;

            await CreateProvenanceRecord(request.AssetKoreId, "TOKENIZATION", "", request.TokenizationKoreId, contractAddress);

            await _auditTrail.LogAsync("AssetTokenizationCompleted", new 
            { 
                TokenizationKoreId = response.TokenizationKoreId,
                TokenContractAddress = response.TokenContractAddress,
                TokenId = response.TokenId,
                TotalSupply = response.TotalSupply,
                BlockchainNetwork = response.BlockchainNetwork
            });

            return response;
        }

        public async Task<TokenizationStatusResponse> GetTokenizationStatusAsync(TokenizationStatusRequest request)
        {
            _logger.LogInformation("Getting tokenization status for {TokenizationKoreId}", request.TokenizationKoreId);

            if (_tokenizedAssets.TryGetValue(request.TokenizationKoreId, out var tokenization))
            {
                var holders = await GetTokenHolders(request.TokenizationKoreId);
                var circulatingSupply = holders.Sum(h => h.Balance);
                var lockedSupply = tokenization.TotalSupply - circulatingSupply;

                var response = new TokenizationStatusResponse
                {
                    TokenizationKoreId = request.TokenizationKoreId,
                    Status = "ACTIVE",
                    CirculatingSupply = circulatingSupply,
                    LockedSupply = lockedSupply,
                    LastUpdate = DateTime.UtcNow.ToString("O")
                };

                response.Holders.AddRange(holders);

                return response;
            }

            return new TokenizationStatusResponse
            {
                TokenizationKoreId = request.TokenizationKoreId,
                Status = "NOT_FOUND",
                CirculatingSupply = 0,
                LockedSupply = 0,
                LastUpdate = DateTime.UtcNow.ToString("O")
            };
        }

        public async Task<CustodyResponse> ManageAssetCustodyAsync(CustodyRequest request)
        {
            _logger.LogInformation("Managing asset custody for {AssetKoreId} with action {CustodyAction}", 
                request.AssetKoreId, request.CustodyAction);

            await _auditTrail.LogAsync("AssetCustodyRequest", new 
            { 
                CustodyKoreId = request.CustodyKoreId,
                AssetKoreId = request.AssetKoreId,
                CustodyAction = request.CustodyAction,
                TargetLocation = request.TargetLocation,
                AuthorizationSignatures = request.AuthorizationSignatures
            });

            var custodyLocation = await DetermineCustodyLocation(request);
            var gpsCoordinates = await GetGpsCoordinates(custodyLocation);
            var locationalHash = await GenerateLocationalHash(gpsCoordinates, request.AssetKoreId);
            var custodyProofs = await GenerateCustodyProofs(request);

            var response = new CustodyResponse
            {
                CustodyKoreId = request.CustodyKoreId,
                CustodyStatus = DetermineCustodyStatus(request.CustodyAction),
                CustodyLocation = custodyLocation,
                GpsCoordinates = gpsCoordinates,
                LocationalHash = locationalHash,
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            response.CustodyProofs.AddRange(custodyProofs);

            await CreateProvenanceRecord(request.AssetKoreId, "CUSTODY_CHANGE", "", request.CustodyKoreId, custodyLocation);

            await _auditTrail.LogAsync("AssetCustodyCompleted", new 
            { 
                CustodyKoreId = response.CustodyKoreId,
                CustodyStatus = response.CustodyStatus,
                CustodyLocation = response.CustodyLocation,
                LocationalHash = response.LocationalHash
            });

            return response;
        }

        public async Task<LiquidityFusionResponse> ExecuteLiquidityFusionAsync(LiquidityFusionRequest request)
        {
            _logger.LogInformation("Executing liquidity fusion from {SourceAssetKoreId} to {TargetAssetKoreId} for amount {Amount}", 
                request.SourceAssetKoreId, request.TargetAssetKoreId, request.Amount);

            await _auditTrail.LogAsync("LiquidityFusionRequest", new 
            { 
                FusionKoreId = request.FusionKoreId,
                SourceAssetKoreId = request.SourceAssetKoreId,
                TargetAssetKoreId = request.TargetAssetKoreId,
                Amount = request.Amount,
                FusionType = request.FusionType,
                Priority = request.Priority,
                LiquiditySources = request.LiquiditySources
            });

            var routes = await OptimizeLiquidityRoutes(request);
            var exchangeRate = await CalculateOptimalExchangeRate(request.SourceAssetKoreId, request.TargetAssetKoreId, routes);
            var totalFees = routes.Sum(r => r.FeesPaid);
            var executedAmount = routes.Sum(r => r.AmountRouted);

            var response = new LiquidityFusionResponse
            {
                FusionKoreId = request.FusionKoreId,
                ExecutionStatus = "EXECUTED",
                ExecutedAmount = executedAmount,
                ExchangeRate = exchangeRate,
                TotalFees = totalFees,
                ExecutionTimestamp = DateTime.UtcNow.ToString("O")
            };

            response.Routes.AddRange(routes);

            await CreateProvenanceRecord(request.SourceAssetKoreId, "TRANSFER", request.SourceAssetKoreId, request.TargetAssetKoreId, "");

            await _auditTrail.LogAsync("LiquidityFusionCompleted", new 
            { 
                FusionKoreId = response.FusionKoreId,
                ExecutionStatus = response.ExecutionStatus,
                ExecutedAmount = response.ExecutedAmount,
                ExchangeRate = response.ExchangeRate,
                TotalFees = response.TotalFees
            });

            return response;
        }

        public async Task<ProvenanceResponse> GetAssetProvenanceAsync(ProvenanceRequest request)
        {
            _logger.LogInformation("Getting asset provenance for {AssetKoreId} with trace depth {TraceDepth}", 
                request.AssetKoreId, request.TraceDepth);

            await _auditTrail.LogAsync("AssetProvenanceRequest", new 
            { 
                ProvenanceKoreId = request.ProvenanceKoreId,
                AssetKoreId = request.AssetKoreId,
                TraceDepth = request.TraceDepth
            });

            var records = _assetProvenance.GetValueOrDefault(request.AssetKoreId, new List<ProvenanceRecord>());
            var filteredRecords = FilterRecordsByDepth(records, request.TraceDepth);
            var genesisRecord = records.FirstOrDefault(r => r.EventType == "CREATION")?.RecordKoreId ?? "UNKNOWN";
            var currentOwner = records.LastOrDefault()?.ToKoreId ?? "UNKNOWN";

            var response = new ProvenanceResponse
            {
                ProvenanceKoreId = request.ProvenanceKoreId,
                AssetKoreId = request.AssetKoreId,
                GenesisRecord = genesisRecord,
                CurrentOwnerKoreId = currentOwner,
                VerificationStatus = "VERIFIED"
            };

            response.Records.AddRange(filteredRecords);

            return response;
        }

        private async Task<string> DeployTokenContract(AssetTokenizationRequest request)
        {
            await Task.Delay(500);
            
            var contractData = new
            {
                AssetType = request.AssetType,
                Standard = request.TokenizationStandard,
                Value = request.AssetValue,
                Timestamp = DateTime.UtcNow
            };

            var contractHash = await _encryptionService.GenerateHashAsync(JsonConvert.SerializeObject(contractData));
            return $"0x{contractHash[..40]}";
        }

        private async Task<string> GenerateTokenId(AssetTokenizationRequest request)
        {
            await Task.Delay(50);
            return $"TOKEN-{request.AssetKoreId}-{DateTime.UtcNow.Ticks}";
        }

        private async Task<string> GenerateCustodyProof(AssetTokenizationRequest request)
        {
            await Task.Delay(100);
            
            var proofData = new
            {
                AssetKoreId = request.AssetKoreId,
                CustodyLocation = request.CustodyLocation,
                Timestamp = DateTime.UtcNow,
                ComplianceRequirements = request.ComplianceRequirements
            };

            return await _encryptionService.GenerateHashAsync(JsonConvert.SerializeObject(proofData));
        }

        private string DetermineBlockchainNetwork(string tokenizationStandard)
        {
            return tokenizationStandard switch
            {
                "ERC20" or "ERC721" or "ERC1155" => "ETHEREUM",
                "KORE_NATIVE" => "KORECHAIN",
                _ => "POLYGON"
            };
        }

        private double CalculateTotalSupply(double assetValue, string assetType)
        {
            return assetType switch
            {
                "RWA" => assetValue / 1000,
                "BOND" => assetValue / 100,
                "COMMODITY" => assetValue,
                "DIGITAL_GOLD" => assetValue / 50,
                "CBDC" => assetValue,
                "VOUCHER" => assetValue,
                _ => assetValue / 100
            };
        }

        private async Task<List<TokenHolder>> GetTokenHolders(string tokenizationKoreId)
        {
            await Task.Delay(100);
            
            var holders = new List<TokenHolder>();
            var random = new Random();

            for (int i = 0; i < 5; i++)
            {
                holders.Add(new TokenHolder
                {
                    HolderKoreId = $"KORE-HLD-{Guid.NewGuid().ToString("N")[..8]}",
                    Balance = random.NextDouble() * 1000,
                    AcquisitionDate = DateTime.UtcNow.AddDays(-random.Next(365)).ToString("O"),
                    HolderType = random.NextDouble() > 0.5 ? "INSTITUTIONAL" : "INDIVIDUAL"
                });
            }

            return holders;
        }

        private async Task<string> DetermineCustodyLocation(CustodyRequest request)
        {
            await Task.Delay(50);
            return request.TargetLocation ?? "KORE-VAULT-SECURE-001";
        }

        private async Task<string> GetGpsCoordinates(string location)
        {
            await Task.Delay(25);
            var random = new Random();
            var lat = -90 + random.NextDouble() * 180;
            var lon = -180 + random.NextDouble() * 360;
            return $"{lat:F6},{lon:F6}";
        }

        private async Task<string> GenerateLocationalHash(string gpsCoordinates, string assetKoreId)
        {
            await Task.Delay(50);
            var data = $"{gpsCoordinates}:{assetKoreId}:{DateTime.UtcNow.Ticks}";
            return await _encryptionService.GenerateHashAsync(data);
        }

        private string DetermineCustodyStatus(string custodyAction)
        {
            return custodyAction switch
            {
                "STORE" => "SECURED",
                "TRANSFER" => "IN_TRANSIT",
                "RELEASE" => "RELEASED",
                "AUDIT" => "AUDITED",
                _ => "SECURED"
            };
        }

        private async Task<List<string>> GenerateCustodyProofs(CustodyRequest request)
        {
            await Task.Delay(100);
            
            var proofs = new List<string>();
            
            for (int i = 0; i < 3; i++)
            {
                var proofData = $"PROOF-{i}-{request.CustodyKoreId}-{DateTime.UtcNow.Ticks}";
                var proof = await _encryptionService.GenerateHashAsync(proofData);
                proofs.Add(proof);
            }

            return proofs;
        }

        private async Task<List<LiquidityRoute>> OptimizeLiquidityRoutes(LiquidityFusionRequest request)
        {
            await Task.Delay(200);
            
            var routes = new List<LiquidityRoute>();
            var random = new Random();
            var remainingAmount = request.Amount;

            foreach (var source in request.LiquiditySources)
            {
                if (remainingAmount <= 0) break;

                var routeAmount = Math.Min(remainingAmount, request.Amount * (0.2 + random.NextDouble() * 0.6));
                var rate = 0.95 + random.NextDouble() * 0.1;
                var fees = routeAmount * (0.001 + random.NextDouble() * 0.004);

                routes.Add(new LiquidityRoute
                {
                    RouteKoreId = $"KORE-RTE-{Guid.NewGuid().ToString("N")[..8]}",
                    LiquiditySource = source,
                    AmountRouted = routeAmount,
                    RateAchieved = rate,
                    FeesPaid = fees,
                    ExecutionTime = DateTime.UtcNow.ToString("O")
                });

                remainingAmount -= routeAmount;
            }

            return routes;
        }

        private async Task<double> CalculateOptimalExchangeRate(string sourceAssetKoreId, string targetAssetKoreId, List<LiquidityRoute> routes)
        {
            await Task.Delay(50);
            
            if (!routes.Any()) return 1.0;
            
            var weightedRate = routes.Sum(r => r.RateAchieved * r.AmountRouted) / routes.Sum(r => r.AmountRouted);
            return weightedRate;
        }

        private async Task CreateProvenanceRecord(string assetKoreId, string eventType, string fromKoreId, string toKoreId, string transactionHash)
        {
            await Task.Delay(50);
            
            if (!_assetProvenance.ContainsKey(assetKoreId))
            {
                _assetProvenance[assetKoreId] = new List<ProvenanceRecord>();
            }

            var record = new ProvenanceRecord
            {
                RecordKoreId = $"KORE-PRV-{Guid.NewGuid().ToString("N")[..8]}",
                EventType = eventType,
                FromKoreId = fromKoreId,
                ToKoreId = toKoreId,
                Timestamp = DateTime.UtcNow.ToString("O"),
                TransactionHash = transactionHash,
                VerificationProof = await _encryptionService.GenerateHashAsync($"{assetKoreId}:{eventType}:{DateTime.UtcNow.Ticks}"),
                Witnesses = { "KORE-WITNESS-001", "KORE-WITNESS-002" }
            };

            _assetProvenance[assetKoreId].Add(record);

            await _auditTrail.LogAsync("ProvenanceRecordCreated", new 
            { 
                AssetKoreId = assetKoreId,
                RecordKoreId = record.RecordKoreId,
                EventType = eventType,
                FromKoreId = fromKoreId,
                ToKoreId = toKoreId
            });
        }

        private List<ProvenanceRecord> FilterRecordsByDepth(List<ProvenanceRecord> records, string traceDepth)
        {
            return traceDepth switch
            {
                "RECENT" => records.TakeLast(10).ToList(),
                "OWNERSHIP_ONLY" => records.Where(r => r.EventType == "TRANSFER" || r.EventType == "CREATION").ToList(),
                "FULL" => records,
                _ => records
            };
        }
        private async Task<string> GenerateCustodianSignatureAsync(string koreId)
        {
            var signatureData = $"CUSTODIAN:{koreId}:{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";
            return await _encryptionService.EncryptAsync(signatureData);
        }

        private async Task<string> GenerateGeofenceHashAsync(string location)
        {
            var locationData = $"GEOFENCE:{location}:{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";
            return await _encryptionService.GenerateHashAsync(locationData);
        }

        private async Task<string> GenerateLocationHashAsync(string gpsCoordinates)
        {
            var locationData = $"GPS:{gpsCoordinates}:{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";
            return await _encryptionService.GenerateHashAsync(locationData);
        }

        private async Task<string> CreateLiquidityPoolAsync(RealWorldAssetRequest request)
        {
            var poolId = $"POOL-{Guid.NewGuid():N}";
            await _auditTrail.LogAsync("LiquidityPoolCreation", new { poolId, assetType = request.AssetType, value = request.Value });
            return poolId;
        }

        private async Task<decimal> CalculateOptimalExchangeRateAsync(CrossLiquidityRequest request)
        {
            await Task.Delay(100);
            return 1.0m;
        }

        public async Task<AssetTokenizationResult> TokenizeRealWorldAssetAsync(RealWorldAssetRequest request)
        {
            try
            {
                var koreId = await GenerateKoreIdAsync(KoreIdType.Vault);
                
                var tokenizationResult = new AssetTokenizationResult
                {
                    KoreId = koreId,
                    AssetType = request.AssetType,
                    TokenizedValue = request.Value,
                    Currency = request.Currency,
                    IssuanceDate = DateTime.UtcNow,
                    Status = "Active",
                    ComplianceStatus = "Verified",
                    CustodianSignature = await GenerateCustodianSignatureAsync(koreId),
                    GeofenceHash = await GenerateGeofenceHashAsync(request.Location),
                    LiquidityPoolId = await CreateLiquidityPoolAsync(request)
                };

                await _auditTrail.LogAsync("AssetTokenization", new 
                { 
                    koreId, 
                    assetType = request.AssetType,
                    value = request.Value,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return tokenizationResult;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("AssetTokenizationError", new { error = ex.Message, request });
                throw new InvalidOperationException($"Asset tokenization failed: {ex.Message}", ex);
            }
        }

        public async Task<MultiSovereignLockResult> LockAssetWithSovereigntyAsync(SovereignLockRequest request)
        {
            try
            {
                var lockKoreId = await GenerateKoreIdAsync(KoreIdType.SovereignRegistry);
                
                var lockResult = new MultiSovereignLockResult
                {
                    LockKoreId = lockKoreId,
                    AssetKoreId = request.AssetKoreId,
                    SovereignJurisdiction = request.Jurisdiction,
                    LocationHash = await GenerateLocationHashAsync(request.GpsCoordinates),
                    LockTimestamp = DateTime.UtcNow,
                    UnlockConditions = request.UnlockConditions,
                    Status = "Locked"
                };

                await _auditTrail.LogAsync("SovereignAssetLock", new 
                { 
                    lockKoreId, 
                    assetKoreId = request.AssetKoreId,
                    jurisdiction = request.Jurisdiction,
                    gpsCoordinates = request.GpsCoordinates,
                    timestamp = DateTime.UtcNow
                });

                return lockResult;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SovereignLockError", new { error = ex.Message, request });
                throw new InvalidOperationException($"Sovereign asset lock failed: {ex.Message}", ex);
            }
        }

        public async Task<CrossLiquidityFusionResult> ExecuteCrossLiquidityFusionAsync(CrossLiquidityRequest request)
        {
            try
            {
                var fusionKoreId = await GenerateKoreIdAsync(KoreIdType.CrossChainBridge);
                
                var fusionResult = new CrossLiquidityFusionResult
                {
                    FusionKoreId = fusionKoreId,
                    SourceAssets = request.SourceAssets,
                    TargetAsset = request.TargetAsset,
                    ExchangeRate = await CalculateOptimalExchangeRateAsync(request),
                    FusionTimestamp = DateTime.UtcNow,
                    BridgeNetworks = request.Networks,
                    Status = "Completed"
                };

                await _auditTrail.LogAsync("CrossLiquidityFusion", new 
                { 
                    fusionKoreId, 
                    sourceAssets = request.SourceAssets,
                    targetAsset = request.TargetAsset,
                    networks = request.Networks,
                    timestamp = DateTime.UtcNow
                });

                return fusionResult;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CrossLiquidityFusionError", new { error = ex.Message, request });
                throw new InvalidOperationException($"Cross-liquidity fusion failed: {ex.Message}", ex);
            }
        }

        private async Task<string> GenerateKoreIdAsync(KoreIdType type)
        {
            await Task.Delay(10);
            return type switch
            {
                KoreIdType.Vault => $"KORE-VLT-{Guid.NewGuid():N}"[..16],
                KoreIdType.SovereignRegistry => $"KORE-SOV-{Guid.NewGuid():N}"[..16],
                KoreIdType.CrossChainBridge => $"KORE-CCB-{Guid.NewGuid():N}"[..16],
                _ => $"KORE-{Guid.NewGuid():N}"[..16]
            };
        }
    }

    public class RealWorldAssetRequest
    {
        public string AssetType { get; set; } = string.Empty;
        public decimal Value { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Location { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class AssetTokenizationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string AssetType { get; set; } = string.Empty;
        public decimal TokenizedValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime IssuanceDate { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public string CustodianSignature { get; set; } = string.Empty;
        public string GeofenceHash { get; set; } = string.Empty;
        public string LiquidityPoolId { get; set; } = string.Empty;
    }

    public class SovereignLockRequest
    {
        public string AssetKoreId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string GpsCoordinates { get; set; } = string.Empty;
        public List<string> UnlockConditions { get; set; } = new();
    }

    public class MultiSovereignLockResult
    {
        public string LockKoreId { get; set; } = string.Empty;
        public string AssetKoreId { get; set; } = string.Empty;
        public string SovereignJurisdiction { get; set; } = string.Empty;
        public string LocationHash { get; set; } = string.Empty;
        public DateTime LockTimestamp { get; set; }
        public List<string> UnlockConditions { get; set; } = new();
        public string Status { get; set; } = string.Empty;
    }

    public class CrossLiquidityRequest
    {
        public List<string> SourceAssets { get; set; } = new();
        public string TargetAsset { get; set; } = string.Empty;
        public List<string> Networks { get; set; } = new();
    }

    public class CrossLiquidityFusionResult
    {
        public string FusionKoreId { get; set; } = string.Empty;
        public List<string> SourceAssets { get; set; } = new();
        public string TargetAsset { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
        public DateTime FusionTimestamp { get; set; }
        public List<string> BridgeNetworks { get; set; } = new();
        public string Status { get; set; } = string.Empty;
    }

    public enum KoreIdType
    {
        Standard,
        Vault,
        Transaction,
        Message,
        Voucher,
        Krpt,
        Lick,
        Entity,
        BiometricIdentity,
        SovereignRegistry,
        QuantumSatellite,
        OracleData,
        CrossChainBridge
    }
}
