using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for KRPT (Kore Repair Protocol) publisher service.
/// Responsible for raising visibility repair triggers and publishing them to downstream systems.
/// </summary>
public interface IKrptPublisher
{
    /// <summary>
    /// Raises a visibility repair trigger based on current gaps and repair plan.
    /// </summary>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>List of KRPT triggers that were raised.</returns>
    Task<IReadOnlyList<KrptTrigger>> RaiseVisibilityRepairAsync(CancellationToken ct = default);
}
