using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Visibility Repair Engine v2:
/// - builds a structured repair plan for gaps
/// - categorises severity
/// </summary>
public sealed class VisibilityRepairEngine : IVisibilityRepairEngine
{
    private readonly IVisibilityService _visibilityService;

    public VisibilityRepairEngine(IVisibilityService visibilityService)
    {
        _visibilityService = visibilityService;
    }

    public async Task<IReadOnlyList<VisibilityRepairAction>> BuildRepairPlanAsync(CancellationToken ct = default)
    {
        var gaps = await _visibilityService.FindGapsAsync(ct);
        var actions = new List<VisibilityRepairAction>();

        foreach (var gap in gaps)
        {
            var sev = gap.Amount switch
            {
                >= 10_000_000m => "critical",
                >= 1_000_000m => "warn",
                _ => "info"
            };

            var desc = $"Investigate missing visibility for {gap.Amount} {gap.Currency} " +
                       $"from {gap.SourceSystem} → {gap.BankName} ({gap.BankAccountNumber}).";

            actions.Add(new VisibilityRepairAction
            {
                VisibilityRecordId = gap.Id,
                ActionType = "Reconcile",
                Description = desc,
                Severity = sev
            });

            actions.Add(new VisibilityRepairAction
            {
                VisibilityRecordId = gap.Id,
                ActionType = "AnchorToKoreChain",
                Description = "Ensure KoreChain anchor exists for this transaction and broadcast updated state.",
                Severity = sev
            });
        }

        return actions.AsReadOnly();
    }
}
