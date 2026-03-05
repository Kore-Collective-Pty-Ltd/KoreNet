using System.Text.Json;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreToggles.Core.Services;

public sealed class ToggleChangeService
{
    private readonly IToggleStore _store;
    private readonly ILogger<ToggleChangeService> _logger;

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
            ApprovalsRequired = 1
        };

        await _store.SaveChangeAsync(change, ct);
        _logger.LogInformation("Toggle change requested: {ChangeId} for {Toggle} at {Scope}",
            change.ChangeId, request.ToggleName, request.Scope);
        return change;
    }

    public async Task<ToggleChangeRecord> ApproveChangeAsync(ToggleApproveRequest request, CancellationToken ct = default)
    {
        var change = await _store.GetChangeAsync(request.ChangeId, ct)
            ?? throw new InvalidOperationException($"Change {request.ChangeId} not found");

        if (change.Status != "PendingApproval")
            throw new InvalidOperationException($"Change {request.ChangeId} is not pending approval");

        var updated = change with
        {
            ApprovalsReceived = change.ApprovalsReceived + 1,
            Approvers = new List<string>(change.Approvers) { request.ApprovedBy },
            Status = change.ApprovalsReceived + 1 >= change.ApprovalsRequired ? "Approved" : "PendingApproval"
        };

        await _store.SaveChangeAsync(updated, ct);
        _logger.LogInformation("Toggle change {ChangeId} approved by {Approver}. Status: {Status}",
            request.ChangeId, request.ApprovedBy, updated.Status);
        return updated;
    }
}
