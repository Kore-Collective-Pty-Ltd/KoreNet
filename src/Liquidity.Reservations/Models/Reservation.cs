namespace KoreNet.Liquidity.Reservations.Models;

public enum ReservationStatus { Active, Released, Expired }

public sealed record Reservation
{
    public required string Id            { get; init; }
    public required string Asset         { get; init; }
    public required string Net           { get; init; }
    public required decimal Amount       { get; init; }
    public required string TxId          { get; init; }
    public required string CorrelationId { get; init; }
    public ReservationStatus Status      { get; set; } = ReservationStatus.Active;
    public DateTimeOffset CreatedAt      { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset ExpiresAt      { get; init; }
}

// -------- Request / Response DTOs --------

public sealed record ReserveRequest
{
    public required string  Asset         { get; init; }
    public required string  Net           { get; init; }
    public required decimal Amount        { get; init; }
    public required int     TtlSeconds    { get; init; }
    public required string  TxId          { get; init; }
    public required string  CorrelationId { get; init; }
}

public sealed record ReleaseRequest
{
    public required string ReservationId  { get; init; }
    public required string CorrelationId  { get; init; }
}

public sealed record ExtendRequest
{
    public required string ReservationId  { get; init; }
    public required int    TtlSeconds     { get; init; }
}
