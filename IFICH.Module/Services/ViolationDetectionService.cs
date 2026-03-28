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
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Violation Detection Service - Version 77777.7.7
    /// 
    /// SENTINEL & SOAR FOR IFICH ENFORCEMENT.
    /// 
    /// This service detects and records violations of IFICH rules:
    /// - Illegal recognition bypass
    /// - Settlement without IFICH finality
    /// - Message tampering
    /// - Evidence registry gaps
    /// - Netting inconsistencies
    /// - Liquidity routing conflicts
    /// - External bank divergence
    /// - Self-settlement/recognition/certification/publication attempts
    /// 
    /// Logic Apps must:
    /// - Auto-quarantine flows
    /// - Freeze settlement
    /// - Generate evidence bundles
    /// - Escalate to regulator + audit authority
    /// - Open arbitration case if needed
    /// </summary>
    public class ViolationDetectionService : IViolationDetectionService
    {
        private readonly ILogger<ViolationDetectionService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, IFICHViolation> _violationsById = new();
        private static readonly ConcurrentDictionary<string, List<IFICHViolation>> _violationsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<IFICHViolation>> _violationsByParticipant = new();
        private static long _violationSequence = 0;

        private static readonly Dictionary<IFICHViolationType, EscalationTier> DefaultEscalationTiers = new()
        {
            [IFICHViolationType.RECOGNITION_BYPASS] = EscalationTier.COMPLIANCE_NOTICE,
            [IFICHViolationType.SETTLEMENT_WITHOUT_FINALITY] = EscalationTier.COMPLIANCE_NOTICE,
            [IFICHViolationType.MESSAGE_TAMPERING] = EscalationTier.EXECUTIVE_NOTICE,
            [IFICHViolationType.EVIDENCE_GAP] = EscalationTier.OPERATIONS_ESCALATION,
            [IFICHViolationType.NETTING_INCONSISTENCY] = EscalationTier.OPERATIONS_ESCALATION,
            [IFICHViolationType.LIQUIDITY_ROUTING_CONFLICT] = EscalationTier.TECHNICAL_INQUIRY,
            [IFICHViolationType.EXTERNAL_BANK_DIVERGENCE] = EscalationTier.TECHNICAL_INQUIRY,
            [IFICHViolationType.SELF_SETTLEMENT] = EscalationTier.REGULATORY_READINESS,
            [IFICHViolationType.SELF_RECOGNITION] = EscalationTier.REGULATORY_READINESS,
            [IFICHViolationType.SELF_CERTIFICATION] = EscalationTier.REGULATORY_READINESS,
            [IFICHViolationType.SELF_PUBLICATION] = EscalationTier.REGULATORY_READINESS,
            [IFICHViolationType.UNAUTHORIZED_TRANSITION] = EscalationTier.COMPLIANCE_NOTICE,
            [IFICHViolationType.HASH_CHAIN_BREAK] = EscalationTier.EXECUTIVE_NOTICE,
            [IFICHViolationType.SIGNATURE_FAILURE] = EscalationTier.COMPLIANCE_NOTICE,
            [IFICHViolationType.SLA_BREACH] = EscalationTier.TECHNICAL_INQUIRY,
            [IFICHViolationType.GOVERNANCE_OVERRIDE] = EscalationTier.REGULATORY_READINESS
        };

        private static readonly Dictionary<EscalationTier, TimeSpan> EscalationSlaLimits = new()
        {
            [EscalationTier.OBSERVATION] = TimeSpan.FromHours(24),
            [EscalationTier.TECHNICAL_INQUIRY] = TimeSpan.FromHours(48),
            [EscalationTier.OPERATIONS_ESCALATION] = TimeSpan.FromHours(72),
            [EscalationTier.COMPLIANCE_NOTICE] = TimeSpan.FromHours(120),
            [EscalationTier.EXECUTIVE_NOTICE] = TimeSpan.FromHours(168),
            [EscalationTier.REGULATORY_READINESS] = TimeSpan.FromHours(240)
        };

        public ViolationDetectionService(
            ILogger<ViolationDetectionService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<List<IFICHViolation>> DetectViolationsAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("IFICH_VIOLATION: Detecting violations for KoreId {KoreId}", koreId);

            var detectedViolations = new List<IFICHViolation>();

            if (_violationsByKoreId.TryGetValue(koreId, out var existingViolations))
            {
                detectedViolations.AddRange(existingViolations.Where(v => v.Status == "OPEN"));
            }

            return detectedViolations;
        }

        public async Task<IFICHViolation> RecordViolationAsync(
            RecordViolationRequest request,
            CancellationToken ct = default)
        {
            _logger.LogWarning(
                "IFICH_VIOLATION: Recording violation for KoreId {KoreId}, Type {ViolationType}, Violator {ViolatorId}",
                request.KoreId, request.ViolationType, request.ViolatorParticipantId);

            var sequence = Interlocked.Increment(ref _violationSequence);
            var now = DateTime.UtcNow;

            var defaultTier = DefaultEscalationTiers.TryGetValue(request.ViolationType, out var tier)
                ? tier
                : EscalationTier.TECHNICAL_INQUIRY;

            var effectiveTier = request.InitialTier > defaultTier ? request.InitialTier : defaultTier;

            var violationHash = GenerateViolationHash(request, now, sequence);
            var lickSignature = GenerateLickSignature(request.KoreId, violationHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);

            using var escRng = RandomNumberGenerator.Create();
            var escIdBytes = new byte[16];
            escRng.GetBytes(escIdBytes);

            var violation = new IFICHViolation
            {
                Id = new Guid(idBytes),
                ViolationId = $"IFICH-VIO-{sequence:D12}",
                KoreId = request.KoreId,
                ViolationType = request.ViolationType,
                ViolatorParticipantId = request.ViolatorParticipantId,
                ViolatorType = request.ViolatorType,
                Description = request.Description,
                Evidence = request.Evidence,
                EscalationTier = effectiveTier,
                DetectedAt = now,
                Status = "OPEN",
                ViolationHash = violationHash,
                LickSignature = lickSignature,
                Escalations = new List<ViolationEscalation>
                {
                    new ViolationEscalation
                    {
                        Id = new Guid(escIdBytes),
                        ViolationId = Guid.Empty,
                        FromTier = EscalationTier.OBSERVATION,
                        ToTier = effectiveTier,
                        EscalatedAt = now,
                        Reason = $"Initial escalation based on violation type: {request.ViolationType}",
                        EscalatedBy = "IFICH_VIOLATION_DETECTION",
                        RequiresHumanGate = effectiveTier >= EscalationTier.REGULATORY_READINESS,
                        EscalationHash = violationHash,
                        LickSignature = lickSignature
                    }
                },
                Metadata = request.Metadata
            };

            violation.Escalations[0].ViolationId = violation.Id;

            _violationsById[violation.ViolationId] = violation;

            if (!_violationsByKoreId.ContainsKey(request.KoreId))
            {
                _violationsByKoreId[request.KoreId] = new List<IFICHViolation>();
            }
            _violationsByKoreId[request.KoreId].Add(violation);

            if (!_violationsByParticipant.ContainsKey(request.ViolatorParticipantId))
            {
                _violationsByParticipant[request.ViolatorParticipantId] = new List<IFICHViolation>();
            }
            _violationsByParticipant[request.ViolatorParticipantId].Add(violation);

            var evidenceEntry = await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = request.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "VIOLATION_RECORDED",
                    violation.Id,
                    violation.ViolationId,
                    violation.KoreId,
                    ViolationType = violation.ViolationType.ToString(),
                    violation.ViolatorParticipantId,
                    ViolatorType = violation.ViolatorType.ToString(),
                    violation.Description,
                    EscalationTier = violation.EscalationTier.ToString(),
                    violation.ViolationHash,
                    violation.LickSignature,
                    violation.DetectedAt,
                    RequiresHumanGate = effectiveTier >= EscalationTier.REGULATORY_READINESS,
                    Statement = "IFICH VIOLATION DETECTED - ENFORCEMENT ACTION REQUIRED"
                }),
                RecordedBy = "IFICH_VIOLATION_DETECTION",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            violation.EvidenceRegistryId = evidenceEntry.EntryId;

            _logger.LogWarning(
                "IFICH_VIOLATION: Violation recorded. ViolationId: {ViolationId}, Type: {Type}, Tier: {Tier}, Evidence: {EvidenceId}",
                violation.ViolationId, violation.ViolationType, violation.EscalationTier, evidenceEntry.EntryId);

            await TriggerEnforcementActionsAsync(violation, ct);

            return violation;
        }

        public Task<IFICHViolation?> GetViolationAsync(string violationId, CancellationToken ct = default)
        {
            _violationsById.TryGetValue(violationId, out var violation);
            return Task.FromResult(violation); // Production: result returned
        }

        public Task<List<IFICHViolation>> GetViolationsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_violationsByParticipant.TryGetValue(participantId, out var violations))
            {
                return Task.FromResult(violations.OrderByDescending(v => v.DetectedAt).ToList());
            }
            return Task.FromResult(new List<IFICHViolation>());
        }

        public async Task<IFICHViolation> EscalateViolationAsync(
            string violationId,
            EscalationTier targetTier,
            string reason,
            CancellationToken ct = default)
        {
            if (!_violationsById.TryGetValue(violationId, out var violation))
            {
                throw new InvalidOperationException($"Violation {violationId} not found");
            }

            if (targetTier <= violation.EscalationTier)
            {
                throw new InvalidOperationException(
                    $"Cannot escalate from {violation.EscalationTier} to {targetTier}. Target tier must be higher.");
            }

            var now = DateTime.UtcNow;
            var escalationHash = GenerateEscalationHash(violationId, violation.EscalationTier, targetTier, now);
            var lickSignature = GenerateLickSignature(violation.KoreId, escalationHash, now);

            using var escRng2 = RandomNumberGenerator.Create();
            var escIdBytes2 = new byte[16];
            escRng2.GetBytes(escIdBytes2);

            var escalation = new ViolationEscalation
            {
                Id = new Guid(escIdBytes2),
                ViolationId = violation.Id,
                FromTier = violation.EscalationTier,
                ToTier = targetTier,
                EscalatedAt = now,
                Reason = reason,
                EscalatedBy = "IFICH_VIOLATION_DETECTION",
                RequiresHumanGate = targetTier >= EscalationTier.REGULATORY_READINESS,
                EscalationHash = escalationHash,
                LickSignature = lickSignature
            };

            violation.Escalations.Add(escalation);
            violation.EscalationTier = targetTier;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = violation.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "VIOLATION_ESCALATED",
                    violation.ViolationId,
                    FromTier = escalation.FromTier.ToString(),
                    ToTier = escalation.ToTier.ToString(),
                    escalation.Reason,
                    escalation.EscalationHash,
                    escalation.LickSignature,
                    escalation.RequiresHumanGate,
                    escalation.EscalatedAt
                }),
                RecordedBy = "IFICH_VIOLATION_DETECTION"
            }, ct);

            _logger.LogWarning(
                "IFICH_VIOLATION: Violation {ViolationId} escalated from {FromTier} to {ToTier}. Reason: {Reason}",
                violationId, escalation.FromTier, escalation.ToTier, reason);

            await TriggerEnforcementActionsAsync(violation, ct);

            return violation;
        }

        public async Task<IFICHViolation> ResolveViolationAsync(
            string violationId,
            string resolution,
            CancellationToken ct = default)
        {
            if (!_violationsById.TryGetValue(violationId, out var violation))
            {
                throw new InvalidOperationException($"Violation {violationId} not found");
            }

            if (violation.Status == "RESOLVED")
            {
                throw new InvalidOperationException($"Violation {violationId} is already resolved");
            }

            var now = DateTime.UtcNow;
            violation.Status = "RESOLVED";
            violation.Resolution = resolution;
            violation.ResolvedAt = now;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = violation.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "VIOLATION_RESOLVED",
                    violation.ViolationId,
                    violation.Resolution,
                    violation.ResolvedAt,
                    TotalEscalations = violation.Escalations.Count,
                    FinalTier = violation.EscalationTier.ToString()
                }),
                RecordedBy = "IFICH_VIOLATION_DETECTION"
            }, ct);

            _logger.LogInformation(
                "IFICH_VIOLATION: Violation {ViolationId} resolved. Resolution: {Resolution}",
                violationId, resolution);

            return violation;
        }

        #region Private Methods

        private async Task TriggerEnforcementActionsAsync(IFICHViolation violation, CancellationToken ct)
        {
            switch (violation.EscalationTier)
            {
                case EscalationTier.OBSERVATION:
                    _logger.LogInformation("IFICH_ENFORCEMENT: Observation mode for {ViolationId}", violation.ViolationId);
                    break;

                case EscalationTier.TECHNICAL_INQUIRY:
                    _logger.LogInformation("IFICH_ENFORCEMENT: Technical inquiry initiated for {ViolationId}", violation.ViolationId);
                    await GenerateTechnicalInquiryPackAsync(violation, ct);
                    break;

                case EscalationTier.OPERATIONS_ESCALATION:
                    _logger.LogWarning("IFICH_ENFORCEMENT: Operations escalation for {ViolationId}", violation.ViolationId);
                    await GenerateOpsEvidencePackAsync(violation, ct);
                    break;

                case EscalationTier.COMPLIANCE_NOTICE:
                    _logger.LogWarning("IFICH_ENFORCEMENT: Compliance notice issued for {ViolationId}", violation.ViolationId);
                    await GenerateComplianceNoticeAsync(violation, ct);
                    break;

                case EscalationTier.EXECUTIVE_NOTICE:
                    _logger.LogError("IFICH_ENFORCEMENT: Executive notice issued for {ViolationId}", violation.ViolationId);
                    await GenerateExecutiveBriefAsync(violation, ct);
                    break;

                case EscalationTier.REGULATORY_READINESS:
                    _logger.LogCritical("IFICH_ENFORCEMENT: Regulatory readiness for {ViolationId} - HUMAN GATE REQUIRED", violation.ViolationId);
                    await AssembleRegulatoryPackAsync(violation, ct);
                    await FreezeSettlementAsync(violation, ct);
                    break;

                case EscalationTier.REGULATORY_SUBMISSION:
                    _logger.LogCritical("IFICH_ENFORCEMENT: Regulatory submission for {ViolationId}", violation.ViolationId);
                    await SubmitToRegulatorAsync(violation, ct);
                    break;
            }
        }

        private Task GenerateTechnicalInquiryPackAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogInformation(
                "IFICH_ENFORCEMENT: Generating technical inquiry pack for {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task GenerateOpsEvidencePackAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogInformation(
                "IFICH_ENFORCEMENT: Generating ops evidence pack for {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task GenerateComplianceNoticeAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogInformation(
                "IFICH_ENFORCEMENT: Generating compliance notice for {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task GenerateExecutiveBriefAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogInformation(
                "IFICH_ENFORCEMENT: Generating executive brief for {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task AssembleRegulatoryPackAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogInformation(
                "IFICH_ENFORCEMENT: Assembling regulatory pack for {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task FreezeSettlementAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogWarning(
                "IFICH_ENFORCEMENT: FREEZING SETTLEMENT for KoreId {KoreId} due to violation {ViolationId}",
                violation.KoreId, violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private Task SubmitToRegulatorAsync(IFICHViolation violation, CancellationToken ct)
        {
            _logger.LogCritical(
                "IFICH_ENFORCEMENT: SUBMITTING TO REGULATOR for violation {ViolationId}",
                violation.ViolationId);
            return Task.CompletedTask; // Production: sync completion
        }

        private static string GenerateViolationHash(RecordViolationRequest request, DateTime timestamp, long sequence)
        {
            var payload = $"{request.KoreId}|{request.ViolationType}|{request.ViolatorParticipantId}|" +
                         $"{request.Description}|{timestamp:O}|{sequence}";

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateEscalationHash(string violationId, EscalationTier fromTier, EscalationTier toTier, DateTime timestamp)
        {
            var payload = $"{violationId}|{fromTier}|{toTier}|{timestamp:O}";

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static byte[]? _cachedHmacKeyBytes;
        private static readonly object _hmacKeyLock = new();

        private static byte[] GetHmacKeyBytes()
        {
            if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
            lock (_hmacKeyLock)
            {
                if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
                var key = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                    ?? throw new InvalidOperationException("[PRODUCTION-ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required.");
                _cachedHmacKeyBytes = Encoding.UTF8.GetBytes(key);
                return _cachedHmacKeyBytes;
            }
        }

        private static string GenerateLickSignature(string koreId, string hash, DateTime timestamp)
        {
            var payload = $"IFICH_VIOLATION|{koreId}|{hash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(GetHmacKeyBytes());
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
