using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class DirectiveDispatcherService : IDirectiveDispatcherService
{
    private readonly GSSCDbContext _db;
    private readonly IEvidencePacketService _evidence;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<DirectiveDispatcherService> _logger;

    private static readonly Dictionary<string, DirectiveTarget> ActionToTargetMap = new()
    {
        ["recommend_injection"] = DirectiveTarget.ALIE,
        ["reroute_flows"] = DirectiveTarget.ALIE,
        ["throttle_drains"] = DirectiveTarget.ALIE,
        ["trigger_treasury_review"] = DirectiveTarget.ALIE,
        ["reroute"] = DirectiveTarget.RailsRouter,
        ["shift_routes"] = DirectiveTarget.RailsRouter,
        ["enable_fallback"] = DirectiveTarget.RailsRouter,
        ["failover"] = DirectiveTarget.RailsRouter,
        ["throttle"] = DirectiveTarget.RailsRouter,
        ["throttle_non_critical"] = DirectiveTarget.RailsRouter,
        ["freeze_transfers"] = DirectiveTarget.AssetEngine,
        ["pause_transfers"] = DirectiveTarget.AssetEngine,
        ["freeze_operations"] = DirectiveTarget.AssetEngine,
        ["demand_attestation"] = DirectiveTarget.AssetEngine,
        ["force_audit"] = DirectiveTarget.AssetEngine,
        ["trigger_audit_review"] = DirectiveTarget.AssetEngine,
        ["pause_go_live"] = DirectiveTarget.OnboardingOrchestrator,
        ["require_additional_approvals"] = DirectiveTarget.OnboardingOrchestrator,
        ["reduce_capability_grants"] = DirectiveTarget.OnboardingOrchestrator,
        ["step_up_auth"] = DirectiveTarget.IAMPolicyEngine,
        ["lock_privileged_ops"] = DirectiveTarget.IAMPolicyEngine,
        ["temporary_downgrade"] = DirectiveTarget.IAMPolicyEngine,
        ["warn"] = DirectiveTarget.MonitoringAlerting,
        ["recommend"] = DirectiveTarget.MonitoringAlerting,
        ["deny"] = DirectiveTarget.IAMPolicyEngine,
        ["report"] = DirectiveTarget.MonitoringAlerting,
        ["escalate"] = DirectiveTarget.MonitoringAlerting,
        ["block_via_policy"] = DirectiveTarget.IAMPolicyEngine,
        ["alert_sovereign_governance"] = DirectiveTarget.MonitoringAlerting,
        ["generate_evidence"] = DirectiveTarget.MonitoringAlerting
    };

    private static readonly HashSet<string> ReversibleActions = new()
    {
        "reroute", "reroute_flows", "shift_routes", "throttle", "throttle_drains",
        "throttle_non_critical", "step_up_auth", "temporary_downgrade",
        "pause_go_live", "reduce_capability_grants", "warn", "recommend"
    };

    public DirectiveDispatcherService(GSSCDbContext db, IEvidencePacketService evidence, ISimulationContext simCtx, ILogger<DirectiveDispatcherService> logger)
    {
        _db = db;
        _evidence = evidence;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<List<DirectiveRecord>> ExecuteDecisionAsync(string decisionId)
    {
        var decision = await _db.SystemicDecisions.FirstOrDefaultAsync(d => d.DecisionId == decisionId);
        if (decision is null)
            throw new InvalidOperationException($"Decision {decisionId} not found");

        if (decision.Status is not ("APPROVED" or "POLICY_CHECK"))
            throw new InvalidOperationException($"Decision {decisionId} is not in an executable state: {decision.Status}");

        var actions = JsonSerializer.Deserialize<List<string>>(decision.RecommendedActions) ?? new();
        var directives = new List<DirectiveRecord>();

        foreach (var action in actions)
        {
            var target = ActionToTargetMap.GetValueOrDefault(action, DirectiveTarget.MonitoringAlerting);
            var isReversible = ReversibleActions.Contains(action);
            var idempotencyKey = $"{decisionId}:{action}:{DateTime.UtcNow:yyyyMMddHHmm}";

            var existingDirective = await _db.SystemicDirectives
                .FirstOrDefaultAsync(d => d.IdempotencyKey == idempotencyKey);
            if (existingDirective is not null)
            {
                directives.Add(MapToRecord(existingDirective));
                continue;
            }

            var prefix = _simCtx.IsSimulation ? "SIM-DIR" : "GSSC-DIR";
            var directiveId = $"{prefix}-{Guid.NewGuid():N}"[..30];
            var payload = new Dictionary<string, object>
            {
                ["action"] = action,
                ["decision_id"] = decisionId,
                ["control_loop"] = decision.ControlLoop,
                ["condition"] = decision.Condition,
                ["target_subsystem"] = target.ToString(),
                ["mode"] = decision.CurrentMode,
                ["sri"] = decision.SriAtDecision,
                ["timestamp"] = DateTime.UtcNow.ToString("O")
            };

            var rollbackPayload = isReversible ? new Dictionary<string, object>
            {
                ["action"] = $"rollback_{action}",
                ["original_directive_id"] = directiveId,
                ["target_subsystem"] = target.ToString()
            } : new Dictionary<string, object>();

            var status = _simCtx.IsSimulation ? "SIMULATED" : "DISPATCHED";

            var directive = new SystemicDirective
            {
                DirectiveId = directiveId,
                DecisionId = decisionId,
                TargetSubsystem = target.ToString(),
                DirectiveType = action,
                PayloadJson = JsonSerializer.Serialize(payload),
                IdempotencyKey = idempotencyKey,
                Status = status,
                IsReversible = isReversible,
                RollbackPayloadJson = JsonSerializer.Serialize(rollbackPayload),
                IsSimulation = _simCtx.IsSimulation,
                Signature = ComputeSignature(directiveId, action),
                IssuedAt = DateTime.UtcNow,
                AcknowledgedAt = _simCtx.IsSimulation ? null : DateTime.UtcNow
            };

            _db.SystemicDirectives.Add(directive);
            directives.Add(MapToRecord(directive));

            if (_simCtx.IsSimulation)
                _logger.LogInformation("GSSC SIMULATION directive (NOT dispatched): {DirectiveId} -> {Target} action={Action}",
                    directiveId, target, action);
            else
                _logger.LogWarning("GSSC Directive dispatched: {DirectiveId} -> {Target} action={Action}",
                    directiveId, target, action);
        }

        decision.Status = "EXECUTING";
        decision.ExecutedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();

        await _evidence.GeneratePacketAsync("DIRECTIVE_EXECUTION",
            $"Executed {directives.Count} directives for decision {decisionId}",
            new Dictionary<string, object>
            {
                ["decision_id"] = decisionId,
                ["directive_count"] = directives.Count,
                ["directives"] = directives.Select(d => d.DirectiveId).ToList()
            });

        return directives;
    }

    public async Task<DirectiveRecord?> GetDirectiveAsync(string directiveId)
    {
        var directive = await _db.SystemicDirectives
            .FirstOrDefaultAsync(d => d.DirectiveId == directiveId);
        return directive is null ? null : MapToRecord(directive);
    }

    public async Task<List<DirectiveRecord>> GetActiveDirectivesAsync()
    {
        var directives = await _db.SystemicDirectives
            .Where(d => (d.Status == "DISPATCHED" || d.Status == "ACKNOWLEDGED") && !d.IsSimulation)
            .OrderByDescending(d => d.IssuedAt)
            .ToListAsync();
        return directives.Select(MapToRecord).ToList();
    }

    public async Task<DirectiveRecord> RollbackDirectiveAsync(string directiveId, string reason)
    {
        var directive = await _db.SystemicDirectives.FirstAsync(d => d.DirectiveId == directiveId);

        if (!directive.IsReversible)
            throw new InvalidOperationException($"Directive {directiveId} is not reversible");

        directive.Status = "ROLLED_BACK";
        directive.RolledBackAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();

        await _evidence.GeneratePacketAsync("DIRECTIVE_ROLLBACK",
            $"Rolled back directive {directiveId}: {reason}",
            new Dictionary<string, object>
            {
                ["directive_id"] = directiveId,
                ["reason"] = reason,
                ["rolled_back_at"] = DateTime.UtcNow.ToString("O")
            });

        _logger.LogWarning("GSSC Directive rolled back: {DirectiveId} reason={Reason}", directiveId, reason);
        return MapToRecord(directive);
    }

    public async Task<List<DirectiveRecord>> GetDirectivesByDecisionAsync(string decisionId)
    {
        var directives = await _db.SystemicDirectives
            .Where(d => d.DecisionId == decisionId)
            .OrderByDescending(d => d.IssuedAt)
            .ToListAsync();
        return directives.Select(MapToRecord).ToList();
    }

    private static DirectiveRecord MapToRecord(SystemicDirective d) => new(
        d.DirectiveId, d.DecisionId, d.TargetSubsystem, d.DirectiveType,
        d.Status, d.IsReversible, d.IssuedAt, d.CompletedAt);

    private static string ComputeSignature(string directiveId, string action)
    {
        var data = $"{directiveId}:{action}:{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
