using System.Collections.Concurrent;
using System.Text.Json;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreToggles.Core.Services;

public sealed class ToggleChangeService
{
    private readonly IToggleStore _store;
    private readonly ILogger<ToggleChangeService> _logger;
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _approvalLocks = new();

    public ToggleChangeService(IToggleStore store, ILogger<ToggleChangeService> logger)
    {
        _store = store;
        _logger = logger;
    }

    public async Task<ToggleChangeRecord> RequestChangeAsync(ToggleChangeRequest request, CancellationToken ct = default)
    {
        // LICK signature must be verified by the caller (API layer) before reaching here
        var change = new ToggleChangeRecord
        {
            ChangeId = Guid.NewGuid().ToString("N"),
            ToggleName = request.ToggleName,
            Scope = request.Scope,
            Status = "PendingApproval",
            RequestedBy = request.RequestedBy,
            RequestedEnabled = request.Enabled,
            RequestedStringValue = request.StringValue,
            RequestedNumericValue = request.NumericValue,
            ApprovalsRequired = 1
        };

        await _store.SaveChangeAsync(change, ct);
        _logger.LogInformation("Toggle change requested: {ChangeId} for {Toggle} at {Scope}",
            change.ChangeId, request.ToggleName, request.Scope);
        return change;
    }

    public async Task<ToggleChangeRecord> ApproveChangeAsync(ToggleApproveRequest request, CancellationToken ct = default)
    {
        var changeLock = _approvalLocks.GetOrAdd(request.ChangeId, _ => new SemaphoreSlim(1, 1));
        await changeLock.WaitAsync(ct);
        var isTerminal = false;
        try
        {
            var change = await _store.GetChangeAsync(request.ChangeId, ct)
                ?? throw new InvalidOperationException($"Change {request.ChangeId} not found");

            if (change.Status != "PendingApproval")
                throw new InvalidOperationException($"Change {request.ChangeId} is not pending approval");

            // Prevent self-approval: requester cannot approve their own change
            if (string.Equals(change.RequestedBy, request.ApprovedBy, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Self-approval is not permitted. A different user must approve the change.");

            // Prevent duplicate approval by same user
            if (change.Approvers.Contains(request.ApprovedBy, StringComparer.OrdinalIgnoreCase))
                throw new InvalidOperationException($"User {request.ApprovedBy} has already approved this change.");

            var isApproved = change.ApprovalsReceived + 1 >= change.ApprovalsRequired;
            var updated = change with
            {
                ApprovalsReceived = change.ApprovalsReceived + 1,
                Approvers = new List<string>(change.Approvers) { request.ApprovedBy },
                Status = isApproved ? "Approved" : "PendingApproval"
            };

            await _store.SaveChangeAsync(updated, ct);
            isTerminal = updated.Status is "Approved" or "Rejected";

            // Apply the toggle value when approval is complete
            if (isApproved)
            {
                var toggle = new Toggle
                {
                    Name = change.ToggleName,
                    Scope = change.Scope,
                    Enabled = change.RequestedEnabled ?? false,
                    StringValue = change.RequestedStringValue,
                    NumericValue = change.RequestedNumericValue,
                    ModifiedAt = DateTimeOffset.UtcNow,
                    ModifiedBy = request.ApprovedBy
                };
                await _store.SetAsync(toggle, ct);
                _logger.LogInformation("Toggle {Toggle} at {Scope} applied after approval of change {ChangeId}",
                    change.ToggleName, change.Scope, request.ChangeId);
            }

            _logger.LogInformation("Toggle change {ChangeId} approved by {Approver}. Status: {Status}",
                request.ChangeId, request.ApprovedBy, updated.Status);
            return updated;
        }
        finally
        {
            changeLock.Release();
            // Clean up lock for terminal states to prevent unbounded growth
            if (isTerminal && _approvalLocks.TryRemove(request.ChangeId, out var removed))
                removed.Dispose();
        }
    }
}
