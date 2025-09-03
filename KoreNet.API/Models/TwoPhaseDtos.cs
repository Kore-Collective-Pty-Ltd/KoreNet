using System;

namespace KoreNet.API.Models
{
    public record TwoPhasePrepareRequest(string Type, decimal Amount, string Currency, string? PreparedBy, string? ApprovalsJson, string? MetadataJson, DateTimeOffset? ExpiresAt);
    public record TwoPhaseStateRequest(byte[]? RowVersion);
}
