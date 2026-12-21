namespace KoreOrchestrator.Module.Services;

/// <summary>
/// </summary>
public interface ISwiftComIntegrationService
{
    /// <summary>
    /// </summary>
    Task<bool> AuthenticateAsync(CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> QueryTransactionStatusAsync(string uetr, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> DownloadMessageAsync(string messageId, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> GetApiHealthAsync(CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> QueryGPIDirectoryAsync(string bic, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<bool> ValidateBICAsync(string bic, CancellationToken ct = default);
    
    /// <summary>
    /// </summary>
    Task<string> GetCorrespondentBankAsync(string bic, CancellationToken ct = default);
}
