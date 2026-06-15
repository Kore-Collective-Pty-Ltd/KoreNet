namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class AlieRouteRequest
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string SourceCountry { get; set; } = string.Empty;
    public string DestinationCountry { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public AmountBand Band { get; set; }
    public DateTimeOffset RequestedUtc { get; set; } = DateTimeOffset.UtcNow;
}
