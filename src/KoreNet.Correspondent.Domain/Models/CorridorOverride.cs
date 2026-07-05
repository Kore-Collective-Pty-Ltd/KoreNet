namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class CorridorOverride
{
    public Guid CorridorId { get; set; }
    public double? MinTrustScore { get; set; }
    public Dictionary<AmountBand, double> BandMinimums { get; set; } = new();
}
