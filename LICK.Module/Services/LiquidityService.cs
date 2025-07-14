using System;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Newtonsoft.Json;
using Json.Schema;

namespace LICK.Module.Services
{
    public class LiquidityService
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public LiquidityService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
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
    }
}
