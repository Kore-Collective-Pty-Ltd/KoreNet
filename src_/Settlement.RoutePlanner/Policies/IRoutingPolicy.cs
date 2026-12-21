using KoreNet.Settlement.RoutePlanner.Models;

namespace KoreNet.Settlement.RoutePlanner.Policies;

public interface IRoutingPolicy
{
    string Name    { get; }
    int    Order   { get; }

    /// <summary>
    /// Filters and optionally scores the candidate routes.
    /// Returns the same or reduced set; throws <see cref="RoutingPolicyException"/> on hard violations.
    /// </summary>
    Task<IReadOnlyList<RouteCandidate>> ApplyAsync(
        TxIntent intent,
        IReadOnlyList<RouteCandidate> candidates,
        CancellationToken ct = default);
}

public sealed record RouteCandidate
{
    public required RouteStep[] Steps      { get; init; }
    public decimal TotalCost               { get; init; }
    public DateTimeOffset EstimatedSettlementUtc { get; init; }
    public double Score                    { get; set; }
    public List<string> ReasonTrace        { get; init; } = [];
}

public sealed class RoutingPolicyException : Exception
{
    public string ErrorCode { get; }
    public RoutingPolicyException(string errorCode, string message) : base(message)
        => ErrorCode = errorCode;
}
