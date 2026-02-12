using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Escalation Service - Version 7.7.7
    /// Handles 6-tier escalation for Sentinel Live-Fire triggers.
    /// Part of the Omega Prompt Sentinel Live-Fire system.
    /// 
    /// Tiers:
    /// 0 - OBSERVATION
    /// 1 - TECHNICAL_NUDGE
    /// 2 - OPERATIONS_ESCALATION
    /// 3 - COMPLIANCE_NOTICE
    /// 4 - EXECUTIVE_NOTICE
    /// 5 - REGULATORY_READINESS
    /// </summary>
    public class EscalationService : IEscalationService
    {
        private readonly ILogger<EscalationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, EscalationServiceResult> _escalations;

        private static readonly string[] TierNames = new[]
        {
            "OBSERVATION",
            "TECHNICAL_NUDGE",
            "OPERATIONS_ESCALATION",
            "COMPLIANCE_NOTICE",
            "EXECUTIVE_NOTICE",
            "REGULATORY_READINESS"
        };

        public EscalationService(
            ILogger<EscalationService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _escalations = new Dictionary<string, EscalationServiceResult>();
        }

        public async Task<EscalationServiceResult> EscalateAsync(
            EscalationServiceRequest request,
            CancellationToken ct = default)
        {
            var result = new EscalationServiceResult
            {
                EscalationId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                TriggerId = request.TriggerId,
                KoreId = request.KoreId,
                TriggerType = request.TriggerType,
                CurrentTier = request.InitialTier,
                TierName = TierNames[Math.Min(request.InitialTier, TierNames.Length - 1)],
                Status = "ACTIVE",
                EscalatedAt = DateTime.UtcNow,
                Success = true
            };

            try
            {
                _logger.LogWarning("ESCALATION: Initiating escalation for {KoreId}, Tier: {Tier} ({TierName})",
                    request.KoreId, result.CurrentTier, result.TierName);

                // Send notifications based on tier
                result.NotificationsSent = await SendTierNotificationsAsync(result.CurrentTier, request, ct);

                // Store escalation
                _escalations[result.EscalationId] = result;

                await _auditTrail.LogAsync("EscalationInitiated", new
                {
                    result.EscalationId,
                    result.TriggerId,
                    result.KoreId,
                    result.TriggerType,
                    result.CurrentTier,
                    result.TierName,
                    result.NotificationsSent
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION: Failed to escalate for {KoreId}", request.KoreId);
                result.Success = false;
                return result;
            }
        }

        public async Task<EscalationServiceResult> GetEscalationStatusAsync(
            string escalationId,
            CancellationToken ct = default)
        {
            if (_escalations.TryGetValue(escalationId, out var result))
            {
                return await Task.FromResult(result);
            }

            return new EscalationServiceResult
            {
                EscalationId = escalationId,
                Status = "NOT_FOUND",
                Success = false
            };
        }

        public async Task<List<EscalationServiceResult>> GetEscalationsByKoreIdAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var results = _escalations.Values
                .Where(e => e.KoreId == koreId)
                .OrderByDescending(e => e.EscalatedAt)
                .ToList();

            return await Task.FromResult(results);
        }

        public async Task<bool> AcknowledgeEscalationAsync(
            string escalationId,
            string acknowledgedBy,
            CancellationToken ct = default)
        {
            if (!_escalations.TryGetValue(escalationId, out var escalation))
            {
                return false;
            }

            escalation.AcknowledgedAt = DateTime.UtcNow;
            escalation.AcknowledgedBy = acknowledgedBy;
            escalation.Status = "ACKNOWLEDGED";

            await _auditTrail.LogAsync("EscalationAcknowledged", new
            {
                escalation.EscalationId,
                escalation.AcknowledgedAt,
                escalation.AcknowledgedBy
            });

            return true;
        }

        public async Task<bool> ResolveEscalationAsync(
            string escalationId,
            string resolvedBy,
            string resolutionNotes,
            CancellationToken ct = default)
        {
            if (!_escalations.TryGetValue(escalationId, out var escalation))
            {
                return false;
            }

            escalation.ResolvedAt = DateTime.UtcNow;
            escalation.ResolvedBy = resolvedBy;
            escalation.ResolutionNotes = resolutionNotes;
            escalation.Status = "RESOLVED";

            await _auditTrail.LogAsync("EscalationResolved", new
            {
                escalation.EscalationId,
                escalation.ResolvedAt,
                escalation.ResolvedBy,
                escalation.ResolutionNotes
            });

            return true;
        }

        private async Task<List<string>> SendTierNotificationsAsync(
            int tier,
            EscalationServiceRequest request,
            CancellationToken ct)
        {
            var notifications = new List<string>();

            switch (tier)
            {
                case 0: // OBSERVATION
                    notifications.Add("ops-monitoring@korenet.cloud");
                    break;
                case 1: // TECHNICAL_NUDGE
                    notifications.Add("ops-monitoring@korenet.cloud");
                    notifications.Add("technical-support@korenet.cloud");
                    break;
                case 2: // OPERATIONS_ESCALATION
                    notifications.Add("ops@korenet.cloud");
                    notifications.Add("treasury-ops@korenet.cloud");
                    break;
                case 3: // COMPLIANCE_NOTICE
                    notifications.Add("compliance@korenet.cloud");
                    notifications.Add("legal@korenet.cloud");
                    break;
                case 4: // EXECUTIVE_NOTICE
                    notifications.Add("executive@korenet.cloud");
                    notifications.Add("ceo@korenet.cloud");
                    break;
                case 5: // REGULATORY_READINESS
                    notifications.Add("regulatory@korenet.cloud");
                    notifications.Add("bryan@korenet.cloud"); // Human gate required
                    break;
            }

            await _auditTrail.LogAsync("EscalationNotificationsSent", new
            {
                request.TriggerId,
                Tier = tier,
                TierName = TierNames[Math.Min(tier, TierNames.Length - 1)],
                Notifications = notifications
            });

            return notifications;
        }
    }
}
