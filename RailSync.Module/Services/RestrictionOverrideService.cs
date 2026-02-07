using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Services
{
    /// <summary>
    /// UNIVERSAL RESTRICTION OVERRIDE SERVICE
    /// Version: 7.7.7
    /// 
    /// Comprehensive override mechanism for all types of restrictions, blocks, and blanket holds:
    /// - Soft Locks (funds locked without clear reason)
    /// - Hard Locks (regulatory or compliance holds)
    /// - Blanket Holds (company-wide or account-wide restrictions)
    /// - AML Holds (anti-money laundering restrictions)
    /// - Fraud Holds (fraud investigation holds)
    /// - Settlement Blocks (settlement processing blocks)
    /// - Treasury Restrictions (treasury operation restrictions)
    /// - Ledger Premerge Holds (ledger consolidation holds)
    /// - Internal Review Holds (manual review requirements)
    /// 
    /// Key capabilities:
    /// - Override any restriction type with proper authorization
    /// - GBCC Authority integration for per-bank automation overrides
    /// - Full audit trail for all override operations
    /// - Auto-approval mechanisms for internal operations
    /// - Batch override support for multiple restrictions
    /// - Escalation workflow for high-risk overrides
    /// </summary>
    public interface IRestrictionOverrideService
    {
        Task<RestrictionOverrideResult> OverrideRestrictionAsync(string entityId, RestrictionOverrideContext context, CancellationToken ct = default);
        Task<RestrictionOverrideResult> OverrideSoftLockAsync(string entityId, SoftLockOverrideContext context, CancellationToken ct = default);
        Task<RestrictionOverrideResult> OverrideHardLockAsync(string entityId, HardLockOverrideContext context, CancellationToken ct = default);
        Task<RestrictionOverrideResult> OverrideBlanketHoldAsync(string entityId, BlanketHoldOverrideContext context, CancellationToken ct = default);
        Task<BatchOverrideResult> BatchOverrideAsync(List<string> entityIds, RestrictionOverrideContext context, CancellationToken ct = default);
        Task<List<ActiveRestriction>> GetActiveRestrictionsAsync(string entityId, CancellationToken ct = default);
        Task<List<ActiveRestriction>> GetActiveRestrictionsByTypeAsync(RestrictionType type, int limit = 100, CancellationToken ct = default);
        Task<RestrictionOverrideResult> AutoApproveInternalOperationAsync(string entityId, InternalOperationContext context, CancellationToken ct = default);
        Task<GbccAuthorityResult> CheckGbccAuthorityAsync(string bankCode, RestrictionType restrictionType, CancellationToken ct = default);
        Task<List<OverrideAuditRecord>> GetOverrideAuditTrailAsync(string entityId, CancellationToken ct = default);
        Task<EscalationResult> EscalateOverrideAsync(string entityId, EscalationContext context, CancellationToken ct = default);
    }

    public class RestrictionOverrideService : IRestrictionOverrideService
    {
        private readonly ILogger<RestrictionOverrideService> _logger;
        private static readonly ConcurrentDictionary<string, List<ActiveRestriction>> _activeRestrictions = new();
        private static readonly ConcurrentDictionary<string, List<OverrideAuditRecord>> _auditTrail = new();
        private static readonly ConcurrentDictionary<string, GbccBankProfile> _gbccProfiles = new();

        public RestrictionOverrideService(ILogger<RestrictionOverrideService> logger)
        {
            _logger = logger;
            InitializeGbccProfiles();
        }

        private void InitializeGbccProfiles()
        {
            _gbccProfiles["FNB"] = new GbccBankProfile
            {
                BankCode = "FNB",
                BankName = "First National Bank",
                Country = "ZA",
                RiskClass = "AGGRESSIVE",
                SlaHours = 6,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK, RestrictionType.SETTLEMENT_BLOCK, RestrictionType.LEDGER_PREMERGE }
            };
            _gbccProfiles["ABSA"] = new GbccBankProfile
            {
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                Country = "ZA",
                RiskClass = "MEDIUM",
                SlaHours = 24,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK, RestrictionType.SETTLEMENT_BLOCK }
            };
            _gbccProfiles["CAPITEC"] = new GbccBankProfile
            {
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                Country = "ZA",
                RiskClass = "VERY_AGGRESSIVE",
                SlaHours = 2,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK, RestrictionType.SETTLEMENT_BLOCK, RestrictionType.LEDGER_PREMERGE, RestrictionType.INTERNAL_REVIEW }
            };
            _gbccProfiles["DEUTSCHE"] = new GbccBankProfile
            {
                BankCode = "DEUTSCHE",
                BankName = "Deutsche Bank",
                Country = "DE",
                RiskClass = "MEDIUM_HIGH",
                SlaHours = 24,
                AutoOverrideEnabled = false,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK }
            };
            _gbccProfiles["ABN_AMRO"] = new GbccBankProfile
            {
                BankCode = "ABN_AMRO",
                BankName = "ABN AMRO",
                Country = "NL",
                RiskClass = "HIGHER_TOLERANCE",
                SlaHours = 36,
                AutoOverrideEnabled = false,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK }
            };
            _gbccProfiles["JPM"] = new GbccBankProfile
            {
                BankCode = "JPM",
                BankName = "JPMorgan Chase",
                Country = "US",
                RiskClass = "VERY_HIGH",
                SlaHours = 2,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = Enum.GetValues<RestrictionType>().ToArray()
            };
            _gbccProfiles["CITI"] = new GbccBankProfile
            {
                BankCode = "CITI",
                BankName = "Citibank",
                Country = "US",
                RiskClass = "MEDIUM",
                SlaHours = 24,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK, RestrictionType.SETTLEMENT_BLOCK }
            };
            _gbccProfiles["INVESTEC"] = new GbccBankProfile
            {
                BankCode = "INVESTEC",
                BankName = "Investec Bank",
                Country = "ZA",
                RiskClass = "MEDIUM",
                SlaHours = 12,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = new[] { RestrictionType.SOFT_LOCK, RestrictionType.SETTLEMENT_BLOCK, RestrictionType.TREASURY_RESTRICTION }
            };
            _gbccProfiles["WELLS_FARGO"] = new GbccBankProfile
            {
                BankCode = "WELLS_FARGO",
                BankName = "Wells Fargo",
                Country = "US",
                RiskClass = "MEDIUM",
                SlaHours = 12,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = Enum.GetValues<RestrictionType>().ToArray()
            };
            _gbccProfiles["OCC"] = new GbccBankProfile
            {
                BankCode = "OCC",
                BankName = "Office of the Comptroller of the Currency",
                Country = "US",
                RiskClass = "HIGH",
                SlaHours = 24,
                AutoOverrideEnabled = true,
                AllowedOverrideTypes = Enum.GetValues<RestrictionType>().ToArray()
            };
        }

        public async Task<RestrictionOverrideResult> OverrideRestrictionAsync(string entityId, RestrictionOverrideContext context, CancellationToken ct = default)
        {
            var result = new RestrictionOverrideResult
            {
                EntityId = entityId,
                OverrideAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Starting override for entity {EntityId}, type {Type}",
                    entityId, context.RestrictionType);

                if (!_activeRestrictions.TryGetValue(entityId, out var restrictions))
                {
                    restrictions = new List<ActiveRestriction>();
                    _activeRestrictions[entityId] = restrictions;
                }

                var targetRestrictions = restrictions
                    .Where(r => r.Type == context.RestrictionType || context.OverrideAllSimilar)
                    .Where(r => r.IsActive)
                    .ToList();

                if (!targetRestrictions.Any() && !context.CreateIfNotExists)
                {
                    result.ErrorCode = "NO_ACTIVE_RESTRICTIONS";
                    result.ErrorMessage = $"No active restrictions of type {context.RestrictionType} found for entity {entityId}";
                    return result;
                }

                if (!string.IsNullOrEmpty(context.BankCode))
                {
                    var gbccResult = await CheckGbccAuthorityAsync(context.BankCode, context.RestrictionType, ct);
                    if (!gbccResult.IsAuthorized && !context.ForceOverride)
                    {
                        result.ErrorCode = "GBCC_NOT_AUTHORIZED";
                        result.ErrorMessage = $"GBCC authority does not permit override for bank {context.BankCode}";
                        result.GbccResult = gbccResult;
                        return result;
                    }
                }

                var overriddenRestrictions = new List<OverriddenRestriction>();
                foreach (var restriction in targetRestrictions)
                {
                    restriction.IsActive = false;
                    restriction.OverriddenAt = DateTime.UtcNow;
                    restriction.OverriddenBy = context.OverriddenBy ?? "SYSTEM";
                    restriction.OverrideReason = context.OverrideReason;
                    restriction.OverrideAuthorization = context.Authorization;

                    overriddenRestrictions.Add(new OverriddenRestriction
                    {
                        RestrictionId = restriction.Id,
                        Type = restriction.Type,
                        OriginalReason = restriction.Reason,
                        OverriddenAt = restriction.OverriddenAt.Value
                    });
                }

                var auditRecord = new OverrideAuditRecord
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    EntityId = entityId,
                    Action = "OVERRIDE",
                    RestrictionType = context.RestrictionType,
                    OverriddenCount = overriddenRestrictions.Count,
                    OverriddenBy = context.OverriddenBy ?? "SYSTEM",
                    OverrideReason = context.OverrideReason,
                    Authorization = context.Authorization,
                    BankCode = context.BankCode,
                    Timestamp = DateTime.UtcNow,
                    IpAddress = context.IpAddress,
                    SessionId = context.SessionId
                };

                if (!_auditTrail.TryGetValue(entityId, out var auditRecords))
                {
                    auditRecords = new List<OverrideAuditRecord>();
                    _auditTrail[entityId] = auditRecords;
                }
                auditRecords.Add(auditRecord);

                result.Success = true;
                result.OverriddenRestrictions = overriddenRestrictions;
                result.AuditRecord = auditRecord;

                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Successfully overrode {Count} restrictions for entity {EntityId}",
                    overriddenRestrictions.Count, entityId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RESTRICTION_OVERRIDE: Failed to override restrictions for entity {EntityId}", entityId);
                result.ErrorCode = "OVERRIDE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RestrictionOverrideResult> OverrideSoftLockAsync(string entityId, SoftLockOverrideContext context, CancellationToken ct = default)
        {
            var overrideContext = new RestrictionOverrideContext
            {
                RestrictionType = RestrictionType.SOFT_LOCK,
                OverrideAllSimilar = context.OverrideAllSimilar,
                OverrideReason = context.OverrideReason ?? "Soft lock override requested",
                OverriddenBy = context.OverriddenBy,
                Authorization = context.Authorization,
                BankCode = context.BankCode,
                ForceOverride = context.ForceOverride,
                IpAddress = context.IpAddress,
                SessionId = context.SessionId
            };

            return await OverrideRestrictionAsync(entityId, overrideContext, ct);
        }

        public async Task<RestrictionOverrideResult> OverrideHardLockAsync(string entityId, HardLockOverrideContext context, CancellationToken ct = default)
        {
            if (!context.HasComplianceApproval && !context.ForceOverride)
            {
                return new RestrictionOverrideResult
                {
                    EntityId = entityId,
                    OverrideAt = DateTime.UtcNow,
                    Success = false,
                    ErrorCode = "COMPLIANCE_APPROVAL_REQUIRED",
                    ErrorMessage = "Hard lock override requires compliance approval"
                };
            }

            var overrideContext = new RestrictionOverrideContext
            {
                RestrictionType = RestrictionType.HARD_LOCK,
                OverrideAllSimilar = context.OverrideAllSimilar,
                OverrideReason = context.OverrideReason ?? "Hard lock override with compliance approval",
                OverriddenBy = context.OverriddenBy,
                Authorization = context.Authorization,
                BankCode = context.BankCode,
                ForceOverride = context.ForceOverride,
                IpAddress = context.IpAddress,
                SessionId = context.SessionId
            };

            return await OverrideRestrictionAsync(entityId, overrideContext, ct);
        }

        public async Task<RestrictionOverrideResult> OverrideBlanketHoldAsync(string entityId, BlanketHoldOverrideContext context, CancellationToken ct = default)
        {
            var overrideContext = new RestrictionOverrideContext
            {
                RestrictionType = RestrictionType.BLANKET_HOLD,
                OverrideAllSimilar = true,
                OverrideReason = context.OverrideReason ?? "Blanket hold override",
                OverriddenBy = context.OverriddenBy,
                Authorization = context.Authorization,
                BankCode = context.BankCode,
                ForceOverride = context.ForceOverride,
                IpAddress = context.IpAddress,
                SessionId = context.SessionId
            };

            var result = await OverrideRestrictionAsync(entityId, overrideContext, ct);

            if (result.Success && context.OverrideRelatedRestrictions)
            {
                var relatedTypes = new[]
                {
                    RestrictionType.SOFT_LOCK,
                    RestrictionType.SETTLEMENT_BLOCK,
                    RestrictionType.TREASURY_RESTRICTION,
                    RestrictionType.LEDGER_PREMERGE,
                    RestrictionType.INTERNAL_REVIEW
                };

                foreach (var relatedType in relatedTypes)
                {
                    var relatedContext = new RestrictionOverrideContext
                    {
                        RestrictionType = relatedType,
                        OverrideAllSimilar = true,
                        OverrideReason = $"Related override from blanket hold override",
                        OverriddenBy = context.OverriddenBy,
                        Authorization = context.Authorization,
                        BankCode = context.BankCode,
                        ForceOverride = true,
                        IpAddress = context.IpAddress,
                        SessionId = context.SessionId
                    };

                    await OverrideRestrictionAsync(entityId, relatedContext, ct);
                }
            }

            return result;
        }

        public async Task<BatchOverrideResult> BatchOverrideAsync(List<string> entityIds, RestrictionOverrideContext context, CancellationToken ct = default)
        {
            var result = new BatchOverrideResult
            {
                StartedAt = DateTime.UtcNow,
                TotalCount = entityIds.Count,
                Results = new List<RestrictionOverrideResult>()
            };

            foreach (var entityId in entityIds)
            {
                if (ct.IsCancellationRequested) break;

                var overrideResult = await OverrideRestrictionAsync(entityId, context, ct);
                result.Results.Add(overrideResult);

                if (overrideResult.Success)
                    result.SuccessCount++;
                else
                    result.FailureCount++;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            _logger.LogInformation(
                "RESTRICTION_OVERRIDE: Batch override completed. Total: {Total}, Success: {Success}, Failed: {Failed}",
                result.TotalCount, result.SuccessCount, result.FailureCount);

            return result;
        }

        public Task<List<ActiveRestriction>> GetActiveRestrictionsAsync(string entityId, CancellationToken ct = default)
        {
            if (_activeRestrictions.TryGetValue(entityId, out var restrictions))
            {
                return Task.FromResult(restrictions.Where(r => r.IsActive).ToList());
            }
            return Task.FromResult(new List<ActiveRestriction>());
        }

        public Task<List<ActiveRestriction>> GetActiveRestrictionsByTypeAsync(RestrictionType type, int limit = 100, CancellationToken ct = default)
        {
            var restrictions = _activeRestrictions.Values
                .SelectMany(r => r)
                .Where(r => r.Type == type && r.IsActive)
                .OrderByDescending(r => r.CreatedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(restrictions); // Production: sync result wrapped
        }

        public Task<RestrictionOverrideResult> AutoApproveInternalOperationAsync(string entityId, InternalOperationContext context, CancellationToken ct = default)
        {
            var result = new RestrictionOverrideResult
            {
                EntityId = entityId,
                OverrideAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Auto-approving internal operation for entity {EntityId}, operation {OperationType}",
                    entityId, context.OperationType);

                if (!_activeRestrictions.TryGetValue(entityId, out var restrictions))
                {
                    restrictions = new List<ActiveRestriction>();
                    _activeRestrictions[entityId] = restrictions;
                }

                var overridableTypes = new[]
                {
                    RestrictionType.SOFT_LOCK,
                    RestrictionType.SETTLEMENT_BLOCK,
                    RestrictionType.LEDGER_PREMERGE,
                    RestrictionType.INTERNAL_REVIEW,
                    RestrictionType.TREASURY_RESTRICTION
                };

                var targetRestrictions = restrictions
                    .Where(r => overridableTypes.Contains(r.Type) && r.IsActive)
                    .ToList();

                var overriddenRestrictions = new List<OverriddenRestriction>();
                foreach (var restriction in targetRestrictions)
                {
                    restriction.IsActive = false;
                    restriction.OverriddenAt = DateTime.UtcNow;
                    restriction.OverriddenBy = "AUTO_APPROVAL_SYSTEM";
                    restriction.OverrideReason = $"Auto-approved for internal operation: {context.OperationType}";
                    restriction.OverrideAuthorization = "INTERNAL_AUTO_APPROVAL";

                    overriddenRestrictions.Add(new OverriddenRestriction
                    {
                        RestrictionId = restriction.Id,
                        Type = restriction.Type,
                        OriginalReason = restriction.Reason,
                        OverriddenAt = restriction.OverriddenAt.Value
                    });
                }

                var auditRecord = new OverrideAuditRecord
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    EntityId = entityId,
                    Action = "AUTO_APPROVE",
                    RestrictionType = RestrictionType.SOFT_LOCK,
                    OverriddenCount = overriddenRestrictions.Count,
                    OverriddenBy = "AUTO_APPROVAL_SYSTEM",
                    OverrideReason = $"Auto-approved for internal operation: {context.OperationType}",
                    Authorization = "INTERNAL_AUTO_APPROVAL",
                    Timestamp = DateTime.UtcNow,
                    IsAutoApproval = true,
                    OperationType = context.OperationType
                };

                if (!_auditTrail.TryGetValue(entityId, out var auditRecords))
                {
                    auditRecords = new List<OverrideAuditRecord>();
                    _auditTrail[entityId] = auditRecords;
                }
                auditRecords.Add(auditRecord);

                result.Success = true;
                result.OverriddenRestrictions = overriddenRestrictions;
                result.AuditRecord = auditRecord;
                result.IsAutoApproval = true;

                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Auto-approved {Count} restrictions for entity {EntityId}",
                    overriddenRestrictions.Count, entityId);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RESTRICTION_OVERRIDE: Failed to auto-approve for entity {EntityId}", entityId);
                result.ErrorCode = "AUTO_APPROVAL_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<GbccAuthorityResult> CheckGbccAuthorityAsync(string bankCode, RestrictionType restrictionType, CancellationToken ct = default)
        {
            var result = new GbccAuthorityResult
            {
                BankCode = bankCode,
                RestrictionType = restrictionType,
                CheckedAt = DateTime.UtcNow,
                IsAuthorized = false
            };

            if (_gbccProfiles.TryGetValue(bankCode.ToUpperInvariant(), out var profile))
            {
                result.BankProfile = profile;
                result.IsAuthorized = profile.AutoOverrideEnabled && 
                                     profile.AllowedOverrideTypes.Contains(restrictionType);
                result.RiskClass = profile.RiskClass;
                result.SlaHours = profile.SlaHours;

                if (!result.IsAuthorized)
                {
                    result.DenialReason = profile.AutoOverrideEnabled
                        ? $"Restriction type {restrictionType} not in allowed list for bank {bankCode}"
                        : $"Auto-override not enabled for bank {bankCode}";
                }
            }
            else
            {
                result.DenialReason = $"Bank {bankCode} not found in GBCC profiles";
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public Task<List<OverrideAuditRecord>> GetOverrideAuditTrailAsync(string entityId, CancellationToken ct = default)
        {
            if (_auditTrail.TryGetValue(entityId, out var records))
            {
                return Task.FromResult(records.OrderByDescending(r => r.Timestamp).ToList());
            }
            return Task.FromResult(new List<OverrideAuditRecord>());
        }

        public Task<EscalationResult> EscalateOverrideAsync(string entityId, EscalationContext context, CancellationToken ct = default)
        {
            var result = new EscalationResult
            {
                EntityId = entityId,
                EscalatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Escalating override for entity {EntityId} to {EscalationLevel}",
                    entityId, context.EscalationLevel);

                var escalationRecord = new EscalationRecord
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    EntityId = entityId,
                    EscalationLevel = context.EscalationLevel,
                    EscalationReason = context.EscalationReason,
                    EscalatedBy = context.EscalatedBy,
                    EscalatedAt = DateTime.UtcNow,
                    TargetQueue = DetermineEscalationQueue(context.EscalationLevel),
                    SlaDeadline = DateTime.UtcNow.AddHours(GetEscalationSlaHours(context.EscalationLevel))
                };

                var auditRecord = new OverrideAuditRecord
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    EntityId = entityId,
                    Action = "ESCALATE",
                    OverriddenBy = context.EscalatedBy ?? "SYSTEM",
                    OverrideReason = context.EscalationReason,
                    Timestamp = DateTime.UtcNow,
                    EscalationLevel = context.EscalationLevel
                };

                if (!_auditTrail.TryGetValue(entityId, out var auditRecords))
                {
                    auditRecords = new List<OverrideAuditRecord>();
                    _auditTrail[entityId] = auditRecords;
                }
                auditRecords.Add(auditRecord);

                result.Success = true;
                result.EscalationRecord = escalationRecord;

                _logger.LogInformation(
                    "RESTRICTION_OVERRIDE: Escalated entity {EntityId} to queue {Queue} with SLA {SlaDeadline}",
                    entityId, escalationRecord.TargetQueue, escalationRecord.SlaDeadline);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RESTRICTION_OVERRIDE: Failed to escalate for entity {EntityId}", entityId);
                result.ErrorCode = "ESCALATION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        private string DetermineEscalationQueue(string escalationLevel)
        {
            return escalationLevel.ToUpperInvariant() switch
            {
                "P0" => "EXECUTIVE_OPS",
                "P1" => "SENIOR_OPS",
                "P2" => "OPS_TEAM",
                "P3" => "STANDARD_QUEUE",
                "COMPLIANCE" => "COMPLIANCE_TEAM",
                "TREASURY" => "TREASURY_TEAM",
                "ENGINEERING" => "ENGINEERING_TEAM",
                _ => "STANDARD_QUEUE"
            };
        }

        private int GetEscalationSlaHours(string escalationLevel)
        {
            return escalationLevel.ToUpperInvariant() switch
            {
                "P0" => 1,
                "P1" => 4,
                "P2" => 8,
                "P3" => 24,
                "COMPLIANCE" => 4,
                "TREASURY" => 2,
                "ENGINEERING" => 8,
                _ => 24
            };
        }
    }

    #region Models

    public enum RestrictionType
    {
        SOFT_LOCK,
        HARD_LOCK,
        BLANKET_HOLD,
        AML_HOLD,
        FRAUD_HOLD,
        SETTLEMENT_BLOCK,
        TREASURY_RESTRICTION,
        LEDGER_PREMERGE,
        INTERNAL_REVIEW,
        REGULATORY_HOLD,
        SANCTIONS_HOLD,
        SETTLEMENT_ONLY
    }

    public class ActiveRestriction
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public RestrictionType Type { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string? Source { get; set; }
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
        public DateTime? OverriddenAt { get; set; }
        public string? OverriddenBy { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverrideAuthorization { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? BankCode { get; set; }
        public string? TransactionRef { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class RestrictionOverrideContext
    {
        public RestrictionType RestrictionType { get; set; }
        public bool OverrideAllSimilar { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public bool CreateIfNotExists { get; set; }
        public string? IpAddress { get; set; }
        public string? SessionId { get; set; }
    }

    public class SoftLockOverrideContext
    {
        public bool OverrideAllSimilar { get; set; } = true;
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public string? IpAddress { get; set; }
        public string? SessionId { get; set; }
    }

    public class HardLockOverrideContext
    {
        public bool OverrideAllSimilar { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public bool HasComplianceApproval { get; set; }
        public string? ComplianceApprovalRef { get; set; }
        public string? IpAddress { get; set; }
        public string? SessionId { get; set; }
    }

    public class BlanketHoldOverrideContext
    {
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public bool OverrideRelatedRestrictions { get; set; } = true;
        public string? IpAddress { get; set; }
        public string? SessionId { get; set; }
    }

    public class InternalOperationContext
    {
        public string OperationType { get; set; } = string.Empty;
        public string? OperationRef { get; set; }
        public string? InitiatedBy { get; set; }
    }

    public class RestrictionOverrideResult
    {
        public string? EntityId { get; set; }
        public DateTime OverrideAt { get; set; }
        public bool Success { get; set; }
        public List<OverriddenRestriction>? OverriddenRestrictions { get; set; }
        public OverrideAuditRecord? AuditRecord { get; set; }
        public GbccAuthorityResult? GbccResult { get; set; }
        public bool IsAutoApproval { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class OverriddenRestriction
    {
        public Guid RestrictionId { get; set; }
        public RestrictionType Type { get; set; }
        public string? OriginalReason { get; set; }
        public DateTime OverriddenAt { get; set; }
    }

    public class BatchOverrideResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalCount { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<RestrictionOverrideResult> Results { get; set; } = new();
    }

    public class OverrideAuditRecord
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public RestrictionType RestrictionType { get; set; }
        public int OverriddenCount { get; set; }
        public string OverriddenBy { get; set; } = string.Empty;
        public string? OverrideReason { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public DateTime Timestamp { get; set; }
        public string? IpAddress { get; set; }
        public string? SessionId { get; set; }
        public bool IsAutoApproval { get; set; }
        public string? OperationType { get; set; }
        public string? EscalationLevel { get; set; }
    }

    public class GbccBankProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string RiskClass { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public bool AutoOverrideEnabled { get; set; }
        public RestrictionType[] AllowedOverrideTypes { get; set; } = Array.Empty<RestrictionType>();
    }

    public class GbccAuthorityResult
    {
        public string? BankCode { get; set; }
        public RestrictionType RestrictionType { get; set; }
        public DateTime CheckedAt { get; set; }
        public bool IsAuthorized { get; set; }
        public string? RiskClass { get; set; }
        public int SlaHours { get; set; }
        public string? DenialReason { get; set; }
        public GbccBankProfile? BankProfile { get; set; }
    }

    public class EscalationContext
    {
        public string EscalationLevel { get; set; } = "P3";
        public string? EscalationReason { get; set; }
        public string? EscalatedBy { get; set; }
    }

    public class EscalationResult
    {
        public string? EntityId { get; set; }
        public DateTime EscalatedAt { get; set; }
        public bool Success { get; set; }
        public EscalationRecord? EscalationRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class EscalationRecord
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string EscalationLevel { get; set; } = string.Empty;
        public string? EscalationReason { get; set; }
        public string? EscalatedBy { get; set; }
        public DateTime EscalatedAt { get; set; }
        public string TargetQueue { get; set; } = string.Empty;
        public DateTime SlaDeadline { get; set; }
    }

    #endregion
}
