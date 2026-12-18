using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Guards
{
    public interface IReplayGuard
    {
        Task<ReplayGuardResult> ValidateReplayRequestAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default);
        
        bool IsHistoricalReplay(DateTime fromDate, int safeWindowDays);
        bool RequiresExplicitOverride(DateTime fromDate, int safeWindowDays);
    }

    public interface IAccessControl
    {
        Task<AccessControlResult> ValidateOperatorAsync(
            string operatorId,
            string requiredRole,
            CancellationToken cancellationToken = default);
        
        Task<AccessControlResult> ValidateTwoPersonRuleAsync(
            string operatorId,
            string approverId,
            string configHash,
            CancellationToken cancellationToken = default);
        
        Task<string> ArmRunAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default);
        
        Task<bool> ExecuteArmedRunAsync(
            string runId,
            string approverId,
            string configHash,
            CancellationToken cancellationToken = default);
    }

    public class ReplayGuardResult
    {
        public bool Allowed { get; set; }
        public string? DenialReason { get; set; }
        public bool RequiresOverride { get; set; }
        public bool RequiresTwoPersonRule { get; set; }
        public string? RequiredRole { get; set; }
    }

    public class AccessControlResult
    {
        public bool Authorized { get; set; }
        public string? DenialReason { get; set; }
        public string? OperatorId { get; set; }
        public string? Role { get; set; }
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }
}
