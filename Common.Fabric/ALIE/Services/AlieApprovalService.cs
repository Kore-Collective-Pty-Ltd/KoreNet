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
/// Human approvals raised by a PEP require_human_approval obligation, and the dual-control gate
/// over them: PENDING -> FIRST_APPROVAL -> APPROVED, or REJECTED. A single reject is terminal.
/// </summary>
public sealed class AlieApprovalService : IAlieApprovalService
{
    private const string StateKey = "alie.approvals.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private readonly IAlieAuditService _audit;
    private readonly IAlieEventService _events;
    private readonly PostgresJsonStateStore? _stateStore;
    private readonly ConcurrentDictionary<string, Approval> _approvals = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _byIdempotencyKey = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _loaded;

    public AlieApprovalService(IAlieAuditService audit, IAlieEventService events, IConfiguration configuration)
    {
        _audit = audit ?? throw new ArgumentNullException(nameof(audit));
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    public async Task<Approval> RequestApprovalAsync(string targetType, string targetId, CancellationToken ct = default)
    {
        AlieGuard.Required(targetType, "TargetType");
        AlieGuard.Required(targetId, "TargetId");
        await EnsureLoadedAsync(ct);

        // One open request per target, so a repeated obligation does not raise duplicates.
        var open = _approvals.Values.FirstOrDefault(a =>
            string.Equals(a.TargetType, targetType, StringComparison.Ordinal) &&
            string.Equals(a.TargetId, targetId, StringComparison.Ordinal) &&
            a.Status is ApprovalStatus.Pending or ApprovalStatus.FirstApproval);
        if (open is not null) return open.Clone();

        var approval = new Approval
        {
            ApprovalId = $"APR-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
            TargetType = targetType,
            TargetId = targetId,
            Status = ApprovalStatus.Pending
        };

        _approvals[approval.ApprovalId] = approval;
        await PersistAsync(ct);
        await RecordAsync(approval, "requested", ct);
        return approval.Clone();
    }

    public async Task<Approval> SubmitApprovalAsync(SubmitApprovalRequest request, string approver, string role, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        AlieGuard.Required(approver, "Approver");
        AlieGuard.Required(role, "Role");
        await EnsureLoadedAsync(ct);

        if (_byIdempotencyKey.TryGetValue(request.IdempotencyKey, out var replayedId) &&
            _approvals.TryGetValue(replayedId, out var replayed))
            return replayed.Clone();

        if (!_approvals.TryGetValue(request.ApprovalId, out var approval))
            throw AlieGuard.Rpc(StatusCode.NotFound, AlieErrorCodes.NotFound, $"Approval '{request.ApprovalId}' not found.");

        if (approval.Status is ApprovalStatus.Approved or ApprovalStatus.Rejected)
            throw AlieGuard.Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.IllegalStateTransition,
                $"Approval is {approval.Status} and cannot be changed.");

        if (request.Decision == ApprovalDecision.Unspecified)
            throw AlieGuard.Rpc(StatusCode.InvalidArgument, AlieErrorCodes.ForbiddenByPolicy, "Decision is required.");

        var record = new ApprovalRecord
        {
            Approver = approver,
            Role = role,
            Decision = request.Decision,
            Timestamp = Timestamp.FromDateTime(DateTime.UtcNow),
            Reason = request.Reason ?? string.Empty
        };

        if (request.Decision == ApprovalDecision.Reject)
        {
            approval.Status = ApprovalStatus.Rejected;
        }
        else
        {
            AlieApprovalRules.EnsureDistinctApprover(approval.Records, record);
            approval.Status = approval.Records.Any(r => r.Decision == ApprovalDecision.Approve)
                ? ApprovalStatus.Approved
                : ApprovalStatus.FirstApproval;
        }

        approval.Records.Add(record);
        _byIdempotencyKey[request.IdempotencyKey] = approval.ApprovalId;
        await PersistAsync(ct);
        await RecordAsync(approval, request.Decision == ApprovalDecision.Reject ? "rejected" : "approved", ct);
        return approval.Clone();
    }

    public async Task<ApprovalListResponse> ListPendingApprovalsAsync(ListPendingApprovalsRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);

        var ordered = _approvals.Values
            .Where(a => a.Status is ApprovalStatus.Pending or ApprovalStatus.FirstApproval)
            .OrderBy(a => a.ApprovalId, StringComparer.Ordinal)
            .ToList();
        var (page, next) = AlieGuard.Page(ordered, request.PageToken, request.PageSize);

        var response = new ApprovalListResponse();
        response.Items.AddRange(page.Select(a => a.Clone()));
        if (next is not null) response.NextPageToken = next;
        return response;
    }

    private async Task RecordAsync(Approval approval, string action, CancellationToken ct)
    {
        await _audit.RecordAsync("approval", approval.ApprovalId, action,
            approval.Records.LastOrDefault()?.Approver ?? "alie",
            new Dictionary<string, string>
            {
                ["target_type"] = approval.TargetType,
                ["target_id"] = approval.TargetId,
                ["status"] = approval.Status.ToString()
            }, ct);

        var data = new Struct();
        data.Fields["approval_id"] = Value.ForString(approval.ApprovalId);
        data.Fields["target_type"] = Value.ForString(approval.TargetType);
        data.Fields["target_id"] = Value.ForString(approval.TargetId);
        data.Fields["status"] = Value.ForString(approval.Status.ToString());

        await _events.PublishAsync(new CloudEventEnvelope
        {
            Specversion = "1.0",
            Id = Guid.NewGuid().ToString(),
            Type = $"alie.approval.{action}.v1",
            Source = "https://alie.korenet.cloud",
            Subject = approval.TargetId,
            Time = Timestamp.FromDateTime(DateTime.UtcNow),
            Datacontenttype = "application/json",
            Data = data,
            CorrelationId = approval.ApprovalId,
            Partitionkey = approval.TargetId
        }, ct);
    }

    private async Task EnsureLoadedAsync(CancellationToken ct)
    {
        if (_loaded || _stateStore is null) return;
        await _gate.WaitAsync(ct);
        try
        {
            if (_loaded) return;
            var snapshot = await _stateStore.LoadAsync<AlieApprovalSnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
                foreach (var stored in snapshot.Approvals)
                {
                    var approval = Approval.Parser.ParseJson(stored.ApprovalJson);
                    _approvals[approval.ApprovalId] = approval;
                    if (!string.IsNullOrWhiteSpace(stored.IdempotencyKey))
                        _byIdempotencyKey[stored.IdempotencyKey] = approval.ApprovalId;
                }
            _loaded = true;
        }
        finally { _gate.Release(); }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        var keys = _byIdempotencyKey.ToDictionary(kv => kv.Value, kv => kv.Key, StringComparer.Ordinal);
        await _stateStore.SaveAsync(StateKey, new AlieApprovalSnapshot
        {
            Approvals = _approvals.Values.Select(a => new AlieStoredApproval
            {
                IdempotencyKey = keys.TryGetValue(a.ApprovalId, out var k) ? k : string.Empty,
                ApprovalJson = JsonFormatter.Default.Format(a)
            }).ToList()
        }, StateJsonOptions, ct);
    }
}

public sealed class AlieApprovalSnapshot
{
    public List<AlieStoredApproval> Approvals { get; set; } = new();
}

public sealed class AlieStoredApproval
{
    public string IdempotencyKey { get; set; } = string.Empty;
    public string ApprovalJson { get; set; } = string.Empty;
}
