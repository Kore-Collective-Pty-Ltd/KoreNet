using KoreCardGateway.Module.Models;

namespace KoreCardGateway.Module.Services;

public interface ICardNetworkService
{
    string NetworkName { get; }
    Task<CardNetworkResponse> ProcessTransactionAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<CardValidationResponse> ValidateCardAsync(CardValidationRequest request, CancellationToken cancellationToken = default);
    Task<bool> CheckHealthAsync(CancellationToken cancellationToken = default);
    Task<CardNetworkResponse> AuthorizeAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<CardNetworkResponse> CaptureAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<CardNetworkResponse> RefundAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<CardNetworkResponse> VoidAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
}
