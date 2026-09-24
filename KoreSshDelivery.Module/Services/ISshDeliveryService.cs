using KoreSshDelivery.Module.Models;

namespace KoreSshDelivery.Module.Services;

public interface ISshDeliveryService
{
    Task<(bool IsHealthy, int ActiveConnections, int TotalDeliveries)> GetHealthAsync();

    Task<(bool Success, string Message, string? ServerFingerprint, string? ServerVersion, double LatencyMs)> TestConnectionAsync(SshConnectionConfig connection);

    Task<FileUploadResult> UploadFileAsync(SshConnectionConfig connection, FileUploadRequest request);

    Task<FileDownloadResult> DownloadFileAsync(SshConnectionConfig connection, FileDownloadRequest request);

    Task<BatchTransferResult> BatchUploadAsync(SshConnectionConfig connection, BatchTransferRequest request);

    Task<BatchTransferResult> BatchDownloadAsync(SshConnectionConfig connection, BatchTransferRequest request);

    Task<(bool Success, List<RemoteDirectoryEntry> Entries, string? ErrorMessage)> ListRemoteDirectoryAsync(SshConnectionConfig connection, string remotePath, bool recursive, string? pattern);

    Task<CommandExecutionResult> ExecuteCommandAsync(SshConnectionConfig connection, CommandExecutionRequest request);

    Task<DirectorySyncResult> SyncDirectoryAsync(SshConnectionConfig connection, DirectorySyncRequest request);

    Task<SshDeliveryRecord?> GetDeliveryStatusAsync(string deliveryId);

    Task<SshHostProfile> CreateHostProfileAsync(string name, string host, int port, string username, string authMethod, string? keyVaultSecretName, string description, Dictionary<string, string> tags);

    Task<SshHostProfile?> GetHostProfileAsync(string profileId);

    Task<(List<SshHostProfile> Profiles, int TotalCount)> ListHostProfilesAsync(int pageSize, string? pageToken);

    Task<bool> DeleteHostProfileAsync(string profileId);
}
