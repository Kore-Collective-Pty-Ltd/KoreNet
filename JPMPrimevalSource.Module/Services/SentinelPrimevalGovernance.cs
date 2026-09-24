using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface ISentinelPrimevalGovernance
    {
        Task<PrimevalGovernanceDecision> RequestApprovalAsync(string flowInstanceId, int stepIndex, string decisionType, CancellationToken ct = default);
        Task<bool> ApproveDecisionAsync(string decisionId, string approverId, string reason, CancellationToken ct = default);
        Task<bool> DenyDecisionAsync(string decisionId, string approverId, string reason, CancellationToken ct = default);
        Task<PrimevalGovernanceDecision> GetDecisionAsync(string decisionId, CancellationToken ct = default);
        Task<List<PrimevalGovernanceDecision>> GetPendingDecisionsAsync(CancellationToken ct = default);
        Task<bool> ExecuteGovernanceActionAsync(string decisionId, CancellationToken ct = default);
        Task<Dictionary<string, object>> GetGovernanceMetricsAsync(CancellationToken ct = default);
    }

    public class SentinelPrimevalGovernance : ISentinelPrimevalGovernance
    {
        private readonly ILogger<SentinelPrimevalGovernance> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUVLickPrimevalAuthority _lickAuthority;
        private readonly IKRPTPrimevalEvents _krptEvents;

        private readonly ConcurrentDictionary<string, PrimevalGovernanceDecision> _decisions = new();

        private static readonly Dictionary<string, (int Threshold, List<string> RequiredRoles)> DecisionRequirements = new()
        {
            ["FLOW_PAUSE"] = (1, new List<string> { "SOVEREIGN_ADMIN", "COMPLIANCE_OFFICER" }),
            ["FLOW_RESUME"] = (1, new List<string> { "SOVEREIGN_ADMIN" }),
            ["FLOW_TERMINATE"] = (2, new List<string> { "SOVEREIGN_ADMIN" }),
            ["ESCROW_RELEASE"] = (2, new List<string> { "SOVEREIGN_ADMIN", "ESCROW_AGENT" }),
            ["SETTLEMENT_EXECUTE"] = (2, new List<string> { "SOVEREIGN_ADMIN", "SETTLEMENT_AGENT" }),
            ["COMPLIANCE_OVERRIDE"] = (2, new List<string> { "SOVEREIGN_ADMIN", "COMPLIANCE_OFFICER" }),
            ["GOVERNANCE_EXECUTE"] = (3, new List<string> { "SOVEREIGN_ADMIN", "DAO_COOPERATIVE" }),
            ["PRIMEVAL_COMPLETE"] = (4, new List<string> { "SOVEREIGN_ADMIN", "DAO_COOPERATIVE", "NOTARY" }),
            ["REGULATOR_SUBMISSION"] = (2, new List<string> { "SOVEREIGN_ADMIN", "COMPLIANCE_OFFICER" }),
            ["AUDIT_RELEASE"] = (2, new List<string> { "SOVEREIGN_ADMIN", "AUDITOR" })
        };

        public SentinelPrimevalGovernance(
            ILogger<SentinelPrimevalGovernance> logger,
            IAuditTrail auditTrail,
            IUVLickPrimevalAuthority lickAuthority,
            IKRPTPrimevalEvents krptEvents)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickAuthority = lickAuthority;
            _krptEvents = krptEvents;
        }

        public async Task<PrimevalGovernanceDecision> RequestApprovalAsync(
            string flowInstanceId,
            int stepIndex,
            string decisionType,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Requesting governance approval for flow {FlowInstanceId} at step {StepIndex}: {DecisionType}",
                flowInstanceId, stepIndex, decisionType);

            var requirements = DecisionRequirements.TryGetValue(decisionType, out var req)
                ? req
                : (Threshold: 2, RequiredRoles: new List<string> { "SOVEREIGN_ADMIN" });

            var decision = new PrimevalGovernanceDecision
            {
                DecisionId = Guid.Empty.ToString("N").ToUpper(),
                FlowInstanceId = flowInstanceId,
                StepIndex = stepIndex,
                DecisionType = decisionType,
                Decision = "PENDING",
                RequiredApprovers = requirements.RequiredRoles,
                ReceivedApprovals = new List<string>()
            };

            _decisions[decision.DecisionId] = decision;

            await _krptEvents.EmitEventAsync(
                "GOVERNANCE_REQUESTED",
                flowInstanceId,
                stepIndex,
                new
                {
                    decision.DecisionId,
                    decision.DecisionType,
                    requiredThreshold = requirements.Threshold,
                    requiredRoles = requirements.RequiredRoles
                },
                ct);

            await _auditTrail.LogAsync("PrimevalGovernanceRequested", new
            {
                decision.DecisionId,
                decision.FlowInstanceId,
                decision.StepIndex,
                decision.DecisionType,
                requiredThreshold = requirements.Threshold,
                timestamp = DateTime.UtcNow
            });

            return decision;
        }

        public async Task<bool> ApproveDecisionAsync(
            string decisionId,
            string approverId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Approving decision {DecisionId} by {ApproverId}", decisionId, approverId);

            if (!_decisions.TryGetValue(decisionId, out var decision))
            {
                return false;
            }

            if (decision.Decision != "PENDING")
            {
                return false;
            }

            var authorizedSigners = await _lickAuthority.GetAuthorizedSignersAsync(ct);
            if (!authorizedSigners.Contains(approverId))
            {
                await _auditTrail.LogAsync("PrimevalGovernanceApprovalRejected", new
                {
                    decisionId,
                    approverId,
                    reason = "Approver not authorized",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            if (!decision.ReceivedApprovals.Contains(approverId))
            {
                decision.ReceivedApprovals.Add(approverId);
            }

            var requirements = DecisionRequirements.TryGetValue(decision.DecisionType, out var req2)
                ? req2
                : (Threshold: 2, RequiredRoles: new List<string> { "SOVEREIGN_ADMIN" });

            if (decision.ReceivedApprovals.Count >= requirements.Threshold)
            {
                decision.Decision = "APPROVED";
                decision.DecidedAt = DateTime.UtcNow;
                decision.DecidedBy = string.Join(", ", decision.ReceivedApprovals);
                decision.Reason = reason;

                await _krptEvents.EmitEventAsync(
                    "GOVERNANCE_APPROVED",
                    decision.FlowInstanceId,
                    decision.StepIndex,
                    new
                    {
                        decision.DecisionId,
                        decision.DecisionType,
                        approvers = decision.ReceivedApprovals,
                        reason
                    },
                    ct);
            }

            await _auditTrail.LogAsync("PrimevalGovernanceApprovalReceived", new
            {
                decisionId,
                approverId,
                reason,
                currentApprovals = decision.ReceivedApprovals.Count,
                requiredThreshold = requirements.Threshold,
                finalDecision = decision.Decision,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<bool> DenyDecisionAsync(
            string decisionId,
            string approverId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Denying decision {DecisionId} by {ApproverId}", decisionId, approverId);

            if (!_decisions.TryGetValue(decisionId, out var decision))
            {
                return false;
            }

            if (decision.Decision != "PENDING")
            {
                return false;
            }

            var authorizedSigners = await _lickAuthority.GetAuthorizedSignersAsync(ct);
            if (!authorizedSigners.Contains(approverId))
            {
                return false;
            }

            decision.Decision = "DENIED";
            decision.DecidedAt = DateTime.UtcNow;
            decision.DecidedBy = approverId;
            decision.Reason = reason;

            await _krptEvents.EmitEventAsync(
                "GOVERNANCE_DENIED",
                decision.FlowInstanceId,
                decision.StepIndex,
                new
                {
                    decision.DecisionId,
                    decision.DecisionType,
                    deniedBy = approverId,
                    reason
                },
                ct);

            await _auditTrail.LogAsync("PrimevalGovernanceDenied", new
            {
                decisionId,
                approverId,
                reason,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<PrimevalGovernanceDecision> GetDecisionAsync(
            string decisionId,
            CancellationToken ct = default)
        {
            _decisions.TryGetValue(decisionId, out var decision);
            return decision ?? throw new InvalidOperationException($"Decision {decisionId} not found");
        }

        public async Task<List<PrimevalGovernanceDecision>> GetPendingDecisionsAsync(CancellationToken ct = default)
        {
            return _decisions.Values
                .Where(d => d.Decision == "PENDING")
                .OrderBy(d => d.FlowInstanceId)
                .ThenBy(d => d.StepIndex)
                .ToList();
        }

        public async Task<bool> ExecuteGovernanceActionAsync(
            string decisionId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing governance action for decision {DecisionId}", decisionId);

            if (!_decisions.TryGetValue(decisionId, out var decision))
            {
                return false;
            }

            if (decision.Decision != "APPROVED")
            {
                await _auditTrail.LogAsync("PrimevalGovernanceExecutionRejected", new
                {
                    decisionId,
                    reason = $"Decision status is {decision.Decision}, not APPROVED",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            await _krptEvents.EmitEventAsync(
                "SENTINEL_EXECUTED",
                decision.FlowInstanceId,
                decision.StepIndex,
                new
                {
                    decision.DecisionId,
                    decision.DecisionType,
                    executedAt = DateTime.UtcNow
                },
                ct);

            await _auditTrail.LogAsync("PrimevalGovernanceExecuted", new
            {
                decisionId,
                decision.DecisionType,
                decision.FlowInstanceId,
                decision.StepIndex,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<Dictionary<string, object>> GetGovernanceMetricsAsync(CancellationToken ct = default)
        {
            var allDecisions = _decisions.Values.ToList();

            return new Dictionary<string, object>
            {
                ["totalDecisions"] = allDecisions.Count,
                ["pendingDecisions"] = allDecisions.Count(d => d.Decision == "PENDING"),
                ["approvedDecisions"] = allDecisions.Count(d => d.Decision == "APPROVED"),
                ["deniedDecisions"] = allDecisions.Count(d => d.Decision == "DENIED"),
                ["decisionsByType"] = allDecisions
                    .GroupBy(d => d.DecisionType)
                    .ToDictionary(g => g.Key, g => g.Count()),
                ["averageApprovalTime"] = allDecisions
                    .Where(d => d.Decision == "APPROVED" && d.DecidedAt.HasValue)
                    .Select(d => (d.DecidedAt!.Value - DateTime.UtcNow.AddHours(-1)).TotalMinutes)
                    .DefaultIfEmpty(0)
                    .Average(),
                ["topApprovers"] = allDecisions
                    .SelectMany(d => d.ReceivedApprovals)
                    .GroupBy(a => a)
                    .OrderByDescending(g => g.Count())
                    .Take(5)
                    .ToDictionary(g => g.Key, g => g.Count()),
                ["timestamp"] = DateTime.UtcNow
            };
        }
    }
}
