namespace KoreNet.API.Services.Wise;

/// <summary>Resolves a Wise transfer id to the KoreNet transfer that dispatched it.</summary>
public interface IWiseTransferCorrelationResolver
{
    Task<string?> ResolveAsync(string wiseTransferId, CancellationToken ct = default);
}
