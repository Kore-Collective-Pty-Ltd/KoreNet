namespace KoreNet.Correspondent.Domain.Models;

public sealed class DeltaLedger
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string GliId { get; set; } = string.Empty;
    public decimal InternalBalanceEstimate { get; set; }
    public decimal ClosingBalance { get; set; }
    public decimal Delta { get; set; }
    public bool Breached { get; set; }
    public decimal BreachThreshold { get; set; }
    public DateTimeOffset CalculatedUtc { get; set; } = DateTimeOffset.UtcNow;
}
