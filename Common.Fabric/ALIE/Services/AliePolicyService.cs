using System.Collections.Concurrent;
using System.Text.Json;
using Google.Protobuf;
using Google.Protobuf.WellKnownTypes;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.Persistence;
using KoreNet.Common.Persistence;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Policy versions under dual-control:
/// PENDING_APPROVAL -> FIRST_APPROVAL -> APPROVED -> ACTIVE, with REJECTED and SUPERSEDED terminal.
/// Activating a policy supersedes the previously active one.
/// </summary>
public sealed class AliePolicyService : IAliePolicyService
{
    private const string StateKey = "alie.policies.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private readonly IAlieAuditService _audit;
    private readonly IAlieEventService _events;
    private readonly PostgresJsonStateStore? _stateStore;
    private readonly ConcurrentDictionary<string, Policy> _policies = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _byIdempotencyKey = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _loaded;

    public AliePolicyService(IAlieAuditService audit, IAlieEventService events, IConfiguration configuration)
    {
        _audit = audit ?? throw new ArgumentNullException(nameof(audit));
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    public async Task<Policy> CreatePolicyAsync(CreatePolicyRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        await EnsureLoadedAsync(ct);

        if (_byIdempotencyKey.TryGetValue(request.IdempotencyKey, out var existingId) &&
            _policies.TryGetValue(existingId, out var existing))
            return existing.Clone();

        var version = _policies.Values.Select(p => p.Version).DefaultIfEmpty(0).Max() + 1;
        var policy = new Policy
        {
            PolicyId = $"POL-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
            Version = version,
            Status = PolicyStatus.PendingApproval,
            Body = request.Body,
            CreatedAt = Timestamp.FromDateTime(DateTime.UtcNow)
        };

        _policies[policy.PolicyId] = policy;
        _byIdempotencyKey[request.IdempotencyKey] = policy.PolicyId;
        await PersistAsync(ct);
        await RecordAsync(policy, "created", ct);
        return policy.Clone();
    }

    public async Task<Policy?> GetPolicyAsync(GetPolicyRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);
        return _policies.TryGetValue(request.PolicyId, out var policy) ? policy.Clone() : null;
    }

    public async Task<Policy> ActivatePolicyAsync(ActivatePolicyRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        await EnsureLoadedAsync(ct);

        if (!_policies.TryGetValue(request.PolicyId, out var policy))
            throw AlieGuard.Rpc(StatusCode.NotFound, AlieErrorCodes.NotFound, $"Policy '{request.PolicyId}' not found.");

        if (policy.Status == PolicyStatus.Active) return policy.Clone();

        // Dual approval is the whole point of the policy lifecycle; activation cannot skip it.
        if (policy.Status != PolicyStatus.Approved)
            throw AlieGuard.Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.IllegalStateTransition,
                $"Policy is {policy.Status}; only an APPROVED policy can be activated.");

        foreach (var active in _policies.Values.Where(p => p.Status == PolicyStatus.Active))
        {
            active.Status = PolicyStatus.Superseded;
            await RecordAsync(active, "superseded", ct);
        }

        policy.Status = PolicyStatus.Active;
        await PersistAsync(ct);
        await RecordAsync(policy, "activated", ct);
        return policy.Clone();
    }

    public async Task<PolicyListResponse> ListPoliciesAsync(ListPoliciesRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);

        var ordered = _policies.Values.OrderBy(p => p.Version).ThenBy(p => p.PolicyId, StringComparer.Ordinal).ToList();
        var (page, next) = AlieGuard.Page(ordered, request.PageToken, request.PageSize);

        var response = new PolicyListResponse();
        response.Items.AddRange(page.Select(p => p.Clone()));
        if (next is not null) response.NextPageToken = next;
        return response;
    }

    /// <summary>Applies an approval record, advancing PENDING -> FIRST_APPROVAL -> APPROVED.</summary>
    internal async Task<Policy> ApplyApprovalAsync(string policyId, ApprovalRecord record, CancellationToken ct)
    {
        await EnsureLoadedAsync(ct);
        if (!_policies.TryGetValue(policyId, out var policy))
            throw AlieGuard.Rpc(StatusCode.NotFound, AlieErrorCodes.NotFound, $"Policy '{policyId}' not found.");

        if (record.Decision == ApprovalDecision.Reject)
        {
            policy.Status = PolicyStatus.Rejected;
        }
        else
        {
            AlieApprovalRules.EnsureDistinctApprover(policy.Approvals, record);
            policy.Status = policy.Approvals.Count == 0 ? PolicyStatus.FirstApproval : PolicyStatus.Approved;
        }

        policy.Approvals.Add(record);
        await PersistAsync(ct);
        await RecordAsync(policy, record.Decision == ApprovalDecision.Reject ? "rejected" : "approved", ct);
        return policy.Clone();
    }

    private async Task RecordAsync(Policy policy, string action, CancellationToken ct)
    {
        await _audit.RecordAsync("policy", policy.PolicyId, action, "alie", new Dictionary<string, string>
        {
            ["version"] = policy.Version.ToString(),
            ["status"] = policy.Status.ToString()
        }, ct);

        var data = new Struct();
        data.Fields["policy_id"] = Value.ForString(policy.PolicyId);
        data.Fields["version"] = Value.ForNumber(policy.Version);
        data.Fields["status"] = Value.ForString(policy.Status.ToString());

        await _events.PublishAsync(new CloudEventEnvelope
        {
            Specversion = "1.0",
            Id = Guid.NewGuid().ToString(),
            Type = $"alie.policy.{action}.v1",
            Source = "https://alie.korenet.cloud",
            Subject = policy.PolicyId,
            Time = Timestamp.FromDateTime(DateTime.UtcNow),
            Datacontenttype = "application/json",
            Data = data,
            CorrelationId = policy.PolicyId,
            Partitionkey = policy.PolicyId
        }, ct);
    }

    private async Task EnsureLoadedAsync(CancellationToken ct)
    {
        if (_loaded || _stateStore is null) return;
        await _gate.WaitAsync(ct);
        try
        {
            if (_loaded) return;
            var snapshot = await _stateStore.LoadAsync<AliePolicySnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
                foreach (var stored in snapshot.Policies)
                {
                    var policy = Policy.Parser.ParseJson(stored.PolicyJson);
                    _policies[policy.PolicyId] = policy;
                    if (!string.IsNullOrWhiteSpace(stored.IdempotencyKey))
                        _byIdempotencyKey[stored.IdempotencyKey] = policy.PolicyId;
                }
            _loaded = true;
        }
        finally { _gate.Release(); }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        var keys = _byIdempotencyKey.ToDictionary(kv => kv.Value, kv => kv.Key, StringComparer.Ordinal);
        await _stateStore.SaveAsync(StateKey, new AliePolicySnapshot
        {
            Policies = _policies.Values.Select(p => new AlieStoredPolicy
            {
                IdempotencyKey = keys.TryGetValue(p.PolicyId, out var k) ? k : string.Empty,
                PolicyJson = JsonFormatter.Default.Format(p)
            }).ToList()
        }, StateJsonOptions, ct);
    }
}

public sealed class AliePolicySnapshot
{
    public List<AlieStoredPolicy> Policies { get; set; } = new();
}

public sealed class AlieStoredPolicy
{
    public string IdempotencyKey { get; set; } = string.Empty;
    public string PolicyJson { get; set; } = string.Empty;
}

/// <summary>Dual-control rules, shared by policy approval and the approval service.</summary>
internal static class AlieApprovalRules
{
    public static void EnsureDistinctApprover(IEnumerable<ApprovalRecord> existing, ApprovalRecord incoming)
    {
        foreach (var prior in existing.Where(r => r.Decision == ApprovalDecision.Approve))
        {
            if (string.Equals(prior.Approver, incoming.Approver, StringComparison.OrdinalIgnoreCase))
                throw AlieGuard.Rpc(StatusCode.PermissionDenied, AlieErrorCodes.DualControlViolation,
                    "The same approver cannot approve twice.");

            if (!string.IsNullOrWhiteSpace(prior.Role) &&
                string.Equals(prior.Role, incoming.Role, StringComparison.OrdinalIgnoreCase))
                throw AlieGuard.Rpc(StatusCode.PermissionDenied, AlieErrorCodes.SameRoleApproval,
                    "Both approvers have the same role; same-role approval is prohibited.");
        }
    }
}
