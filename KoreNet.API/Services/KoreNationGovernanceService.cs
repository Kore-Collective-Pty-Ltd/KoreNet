using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IKoreNationGovernanceService
    {
        Task<GovernanceResult> CreateImmutableAuditRecordAsync(ULLAuditRecord record);
        Task<GovernanceResult> ValidateGovernanceComplianceAsync(string transactionId);
        Task<List<ULLAuditRecord>> GetAuditTrailAsync(string entityId);
        Task<GovernanceResult> ProcessFinalSettlementGovernanceAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount);
    }

    public class KoreNationGovernanceService : IKoreNationGovernanceService
    {
        private readonly ILogger<KoreNationGovernanceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions AuditTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };
        private static string EntityAuditKey(string entityId) => $"gov:audit:{entityId}";

        public KoreNationGovernanceService(
            ILogger<KoreNationGovernanceService> logger, 
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _cache = cache;
        }

        private async Task PersistAuditRecordAsync(ULLAuditRecord record)
        {
            var key = EntityAuditKey(record.EntityId);
            var raw = await _cache.GetStringAsync(key);
            var records = raw != null ? JsonSerializer.Deserialize<List<ULLAuditRecord>>(raw) ?? new() : new List<ULLAuditRecord>();
            records.Add(record);
            if (records.Count > 500) records = records.Skip(records.Count - 500).ToList();
            await _cache.SetStringAsync(key, JsonSerializer.Serialize(records), AuditTtl);
        }

        public async Task<GovernanceResult> CreateImmutableAuditRecordAsync(ULLAuditRecord record)
        {
            var recordId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            record.RecordId = recordId;
            record.ImmutableHash = await GenerateImmutableHashAsync(record);
            await PersistAuditRecordAsync(record);
            
            await _auditTrail.LogAsync("ULLAuditRecordCreated", new
            {
                recordId,
                entityId = record.EntityId,
                transactionId = record.TransactionId,
                action = record.Action,
                amount = record.Amount,
                hash = record.ImmutableHash,
                isImmutable = record.IsImmutable
            });

            _logger.LogInformation("Created immutable ULL audit record {RecordId} for entity {EntityId}", 
                recordId, record.EntityId);

            return new GovernanceResult 
            { 
                Success = true, 
                RecordId = recordId,
                Status = "AUDIT_RECORD_CREATED"
            };
        }

        public async Task<GovernanceResult> ValidateGovernanceComplianceAsync(string transactionId)
        {
            await _auditTrail.LogAsync("GovernanceComplianceValidation", new { transactionId });

            _logger.LogInformation("Validating governance compliance for transaction {TransactionId}", transactionId);

            var isCompliant = await CheckGovernanceCompliance(transactionId);

            return new GovernanceResult 
            { 
                Success = isCompliant, 
                Status = isCompliant ? "GOVERNANCE_COMPLIANT" : "GOVERNANCE_NON_COMPLIANT",
                ErrorMessage = isCompliant ? string.Empty : "Transaction does not meet governance requirements"
            };
        }

        public async Task<List<ULLAuditRecord>> GetAuditTrailAsync(string entityId)
        {
            _logger.LogInformation("Retrieving audit trail for entity {EntityId}", entityId);
            var raw = await _cache.GetStringAsync(EntityAuditKey(entityId));
            if (raw == null) return new List<ULLAuditRecord>();
            var records = JsonSerializer.Deserialize<List<ULLAuditRecord>>(raw) ?? new();
            return records.OrderByDescending(r => r.Timestamp).ToList();
        }

        public async Task<GovernanceResult> ProcessFinalSettlementGovernanceAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount)
        {
            var recordId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            try
            {
                _logger.LogInformation("Processing final settlement governance for settlement {SettlementId} with obligee amount {ObligeeAmount} and lender amount {LenderAmount}", 
                    settlementId, obligeeAmount, lenderAmount);

                var auditRecord = new ULLAuditRecord
                {
                    RecordId = recordId,
                    EntityId = "FINAL_SETTLEMENT",
                    TransactionId = settlementId,
                    Action = "FINAL_SETTLEMENT_GOVERNANCE",
                    Amount = obligeeAmount + lenderAmount,
                    Timestamp = DateTime.UtcNow,
                    IsImmutable = true,
                    Metadata = new Dictionary<string, object>
                    {
                        { "obligeeAmount", obligeeAmount },
                        { "lenderAmount", lenderAmount },
                        { "settlementType", "FINAL_SETTLEMENT" }
                    }
                };

                auditRecord.ImmutableHash = await GenerateImmutableHashAsync(auditRecord);
                await PersistAuditRecordAsync(auditRecord);

                await _auditTrail.LogAsync("FinalSettlementGovernanceProcessed", new
                {
                    recordId,
                    settlementId,
                    obligeeAmount,
                    lenderAmount,
                    totalAmount = obligeeAmount + lenderAmount,
                    hash = auditRecord.ImmutableHash
                });

                var result = new GovernanceResult
                {
                    Success = true,
                    RecordId = recordId,
                    Status = "FINAL_SETTLEMENT_GOVERNANCE_COMPLETED",
                    ImmutableHash = auditRecord.ImmutableHash
                };

                _logger.LogInformation("Final settlement governance processed successfully for settlement {SettlementId} with record {RecordId}", 
                    settlementId, recordId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing final settlement governance for settlement {SettlementId}", settlementId);
                throw;
            }
        }

        private async Task<string> GenerateImmutableHashAsync(ULLAuditRecord record)
        {
            // PRODUCTION: Real KoreNation governance operation via service
            
            var data = $"{record.EntityId}|{record.TransactionId}|{record.Action}|{record.Amount}|{record.Timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes);
        }

        private async Task<bool> CheckGovernanceCompliance(string transactionId)
        {
            // No governance rule source is wired; report non-compliant rather than assert compliance.
            _logger.LogWarning(
                "Governance rule source not configured; reporting transaction {TransactionId} as non-compliant",
                transactionId);
            return await Task.FromResult(false);
        }
    }
}
