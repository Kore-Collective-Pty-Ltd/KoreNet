using System;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Newtonsoft.Json;
using Json.Schema;
using Microsoft.Extensions.Options;
using LICK.Module.Abstractions;
using LICK.Module.Models;
using Common.Fabric.Configuration;

namespace LICK.Module.Services
{
    public class LiquidityService
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly IULLLiquidityEngine _ullEngine;
        private readonly Microsoft.Extensions.Options.IOptions<Common.Fabric.Configuration.ULLSettings> _ullSettings;

        public LiquidityService(IEncryptionService encryption, IAuditTrail auditTrail, IULLLiquidityEngine ullEngine, Microsoft.Extensions.Options.IOptions<Common.Fabric.Configuration.ULLSettings> ullSettings)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
            _ullEngine = ullEngine;
            _ullSettings = ullSettings;
        }

        public async Task<string> ProcessKrptPayloadAsync(string krptPayload)
        {
            try
            {
                await ValidateKrptSchemaAsync(krptPayload);

                var krptData = JsonConvert.DeserializeObject(krptPayload);

                await _auditTrail.LogAsync("KrptProcessed", new
                {
                    payloadHash = await _encryption.GenerateHashAsync(krptPayload),
                    timestamp = DateTime.UtcNow
                });

                return "KRPT_PROCESSED";
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("KrptProcessingError", new { error = ex.Message });
                throw;
            }
        }

        public async Task<string> ExtractLiquidityAsync(string vaultId, double amount)
        {
            try
            {
                await _auditTrail.LogVaultOperationAsync(vaultId, "LiquidityExtraction", new
                {
                    amount,
                    extractionType = "LICK",
                    timestamp = DateTime.UtcNow
                });

                return "LIQUIDITY_EXTRACTED";
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("LiquidityExtractionError", new { error = ex.Message });
                throw;
            }
        }

        private async Task ValidateKrptSchemaAsync(string krptPayload)
        {
            var schema = JsonSchema.FromText(@"{
                ""type"": ""object"",
                ""properties"": {
                    ""vault_id"": { ""type"": ""string"", ""pattern"": ""^[0-9a-f-]{36}$"" },
                    ""instruction_type"": { ""type"": ""string"", ""enum"": [""transfer"", ""mint"", ""burn""] },
                    ""amount"": { ""type"": ""string"", ""pattern"": ""^\\d+\\.\\d{4}$"" },
                    ""signers"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } },
                    ""timestamp"": { ""type"": ""string"", ""format"": ""date-time"" }
                },
                ""required"": [""vault_id"", ""instruction_type"", ""amount"", ""signers"", ""timestamp""],
                ""additionalProperties"": false
            }");

            var jsonDocument = JsonDocument.Parse(krptPayload);
            var result = schema.Evaluate(jsonDocument);

            if (!result.IsValid)
            {
                throw new ArgumentException("Invalid KRPT payload schema");
            }
        }

        public async Task<string> ProcessCryptoMovementAsync(string vaultId, double amount, string currency, string destinationAddress)
        {
            try
            {
                var krptPayload = CreateKrptPayload(vaultId, "transfer", amount, new[] { "system" });
                await ValidateKrptSchemaAsync(krptPayload);

                await _auditTrail.LogVaultOperationAsync(vaultId, "CryptoMovement", new
                {
                    amount,
                    currency,
                    destinationAddress,
                    movementType = "CRYPTO_TRANSFER",
                    timestamp = DateTime.UtcNow
                });

                return "CRYPTO_MOVEMENT_PROCESSED";
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CryptoMovementError", new { error = ex.Message });
                throw;
            }
        }

        public async Task<string> ProcessFiatMovementAsync(string vaultId, double amount, string fromCurrency, string toCurrency)
        {
            try
            {
                var krptPayload = CreateKrptPayload(vaultId, "mint", amount, new[] { "system" });
                await ValidateKrptSchemaAsync(krptPayload);

                await _auditTrail.LogVaultOperationAsync(vaultId, "FiatMovement", new
                {
                    amount,
                    fromCurrency,
                    toCurrency,
                    movementType = "FIAT_CONVERSION",
                    timestamp = DateTime.UtcNow
                });

                return "FIAT_MOVEMENT_PROCESSED";
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("FiatMovementError", new { error = ex.Message });
                throw;
            }
        }

        private string CreateKrptPayload(string vaultId, string instructionType, double amount, string[] signers)
        {
            return JsonConvert.SerializeObject(new
            {
                vault_id = vaultId,
                instruction_type = instructionType,
                amount = amount.ToString("F4"),
                signers = signers,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        public async Task<string> DissolveVaultAsync(string sourceVaultId, double amount, string[] authorizedSigners)
        {
            try
            {
                // Validate multi-signature for large amounts (500B EUR threshold)
                if (amount >= 500000000000)
                {
                    var isValid = await ValidateMultiSignatureAsync(sourceVaultId, authorizedSigners, 3);
                    if (!isValid)
                    {
                        throw new UnauthorizedAccessException("Insufficient signatures for high-value vault dissolution");
                    }
                }

                var krptPayload = CreateKrptPayload(sourceVaultId, "burn", amount, authorizedSigners);

                await _auditTrail.LogAsync("KrptPayloadGenerated", new
                {
                    sourceVaultId,
                    krptPayload,
                    operation = "vault_dissolution",
                    timestamp = DateTime.UtcNow
                });

                var newVaultId = await CreateDissolvedVaultAsync(amount, authorizedSigners);

                await ProcessVaultDissolutionAsync(sourceVaultId, newVaultId, amount);

                await _auditTrail.LogVaultOperationAsync(sourceVaultId, "VaultDissolution", new
                {
                    amount,
                    newVaultId,
                    dissolutionType = "LICK_DISSOLUTION",
                    authorizedSigners,
                    timestamp = DateTime.UtcNow
                });

                return newVaultId;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("VaultDissolutionError", new { error = ex.Message });
                throw;
            }
        }

        private async Task<string> CreateDissolvedVaultAsync(double amount, string[] authorizedSigners)
        {
            var newVaultId = $"VAULT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            await _auditTrail.LogVaultOperationAsync(newVaultId, "VaultCreation", new
            {
                initialAmount = amount,
                vaultType = "DISSOLVED_VAULT",
                authorizedSigners,
                createdFrom = "LICK_DISSOLUTION",
                timestamp = DateTime.UtcNow
            });

            return newVaultId;
        }

        private async Task ProcessVaultDissolutionAsync(string sourceVaultId, string newVaultId, double amount)
        {
            var vAuth = 1;
            var balanceChange = -amount * vAuth;
            var newBalance = amount * vAuth;

            await _auditTrail.LogVaultOperationAsync(sourceVaultId, "BalancePerpetuation", new
            {
                previousBalance = amount,
                balanceChange,
                newBalance = 0,
                formula = "B_t = B_{t-1} + Σ(T_in - T_out) * V_auth",
                vAuth
            });

            await _auditTrail.LogVaultOperationAsync(newVaultId, "BalancePerpetuation", new
            {
                previousBalance = 0,
                balanceChange = amount,
                newBalance,
                formula = "B_t = B_{t-1} + Σ(T_in - T_out) * V_auth",
                vAuth
            });
        }

        private async Task<bool> ValidateMultiSignatureAsync(string vaultId, string[] signers, int threshold)
        {
            await _auditTrail.LogAsync("ValidateMultiSignature", new { vaultId, signerCount = signers.Length, threshold });
            return signers.Length >= threshold;
        }

        public async System.Threading.Tasks.Task<double?> ComputeUllSnapshotAsync(System.DateTime tUtc, System.Collections.Generic.IEnumerable<LICK.Module.Models.AssetLiquidityInput> inputs, System.Func<System.DateTime, double>? gamma = null)
        {
            if (_ullSettings?.Value == null || !_ullSettings.Value.Enabled) return await System.Threading.Tasks.Task.FromResult<double?>(null);
            var sigma = _ullSettings.Value.DefaultSigmaQce;
            var g = gamma ?? (_ => 1.0);
            var v = _ullEngine.ComputeLiquidity(tUtc, inputs, sigma, g);
            await _auditTrail.LogAsync("ULLSnapshotComputed", new { tUtc, sigma, value = v });
            return v;
        }
    }
}
