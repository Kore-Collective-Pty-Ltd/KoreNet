namespace KoreOrchestrator.Module.Services;

/// <summary>
/// </summary>
public interface ISwiftIntegrationService
{
    /// <summary>
    /// </summary>
    Task<bool> SendMT103Async(string transactionId, decimal amount, string currency, string beneficiary, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> TrackPaymentAsync(string uetr, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<bool> ValidateMessageAsync(string messageType, string messageContent, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> GetNetworkStatusAsync(CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> GenerateUETRAsync(string transactionId, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<bool> SendMT199Async(string transactionId, string messageContent, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> QueryGPITrackerAsync(string uetr, CancellationToken ct = default);
}
