namespace KoreNet.Common.Krpt;

/// <summary>
/// Shared bound for KRPT audit delivery. An internal deadline expiring is a timeout, not the sink
/// failing: reporting it as a delivery failure lets host scheduling jitter forge an audit outage.
/// </summary>
public static class KrptAuditDelivery
{
    public static readonly TimeSpan Bound = TimeSpan.FromSeconds(45);

    /// <summary>
    /// True only when this cancellation came from our own <paramref name="deadline"/> expiring.
    /// A cancellation carrying a token we did not create is the sink failing, not a timeout, so
    /// the deadline must be observably cancelled before a timeout may be claimed.
    /// </summary>
    public static bool IsBoundExpiry(CancellationToken deadline, CancellationToken caller) =>
        deadline.IsCancellationRequested && !caller.IsCancellationRequested;

    public static TimeoutException Timeout(string operation) =>
        new($"{operation} exceeded the {Bound.TotalSeconds:0} second audit delivery bound.");
}
