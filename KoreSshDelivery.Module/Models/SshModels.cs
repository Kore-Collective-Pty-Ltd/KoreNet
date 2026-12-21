namespace KoreSshDelivery.Module.Models;

public record SshConnectionConfig(
    string Host,
    int Port,
    string Username,
    string AuthMethod,
    string? Password,
    string? PrivateKey,
    string? Passphrase,
    string? KeyVaultSecretName,
    string? HostProfileId,
    int TimeoutSeconds,
    Dictionary<string, string> Metadata
);

public record SshHostProfile(
    string ProfileId,
    string Name,
    string Host,
    int Port,
    string Username,
    string AuthMethod,
    string? KeyVaultSecretName,
    string Description,
    Dictionary<string, string> Tags,
    DateTime CreatedAt,
    bool IsActive
);

public record SshDeliveryRecord(
    string DeliveryId,
    string DeliveryType,
    string Host,
    string RemotePath,
    string Status,
    long BytesTransferred,
    string? Checksum,
    string? KoreId,
    DateTime StartedAt,
    DateTime? CompletedAt,
    string? ErrorMessage
);

public record FileUploadRequest(
    string LocalPath,
    string RemotePath,
    bool Overwrite,
    bool CreateDirectories,
    int FilePermissions,
    string? KoreId,
    byte[]? FileContent
);

public record FileUploadResult(
    bool Success,
    string DeliveryId,
    string RemotePath,
    long BytesTransferred,
    double TransferDurationMs,
    string? Checksum,
    DateTime DeliveredAt,
    string? ErrorMessage
);

public record FileDownloadRequest(
    string RemotePath,
    string? LocalPath,
    bool Overwrite,
    string? KoreId
);

public record FileDownloadResult(
    bool Success,
    string DeliveryId,
    string? LocalPath,
    long BytesTransferred,
    double TransferDurationMs,
    string? Checksum,
    DateTime DownloadedAt,
    byte[]? FileContent,
    string? ErrorMessage
);

public record BatchTransferRequest(
    List<BatchFileItem> Files,
    bool StopOnError,
    string? KoreId,
    int MaxConcurrency
);

public record BatchFileItem(
    string LocalPath,
    string RemotePath,
    bool Overwrite,
    int FilePermissions
);

public record BatchTransferResult(
    bool Success,
    string BatchId,
    int TotalFiles,
    int Successful,
    int Failed,
    long TotalBytes,
    double TotalDurationMs,
    List<SingleFileResult> Results,
    DateTime CompletedAt,
    string? ErrorMessage
);

public record SingleFileResult(
    string FilePath,
    bool Success,
    long BytesTransferred,
    string? Checksum,
    string? ErrorMessage
);

public record RemoteDirectoryEntry(
    string Name,
    string FullPath,
    long Size,
    bool IsDirectory,
    string Permissions,
    string Owner,
    string Group,
    DateTime LastModified
);

public record CommandExecutionRequest(
    string Command,
    int TimeoutSeconds,
    string? KoreId,
    Dictionary<string, string>? Environment
);

public record CommandExecutionResult(
    bool Success,
    string ExecutionId,
    int ExitCode,
    string Stdout,
    string Stderr,
    double DurationMs,
    DateTime ExecutedAt,
    string? ErrorMessage
);

public record DirectorySyncRequest(
    string LocalPath,
    string RemotePath,
    string Direction,
    bool DeleteExtra,
    string? ExcludePattern,
    string? KoreId
);

public record DirectorySyncResult(
    bool Success,
    string SyncId,
    int FilesUploaded,
    int FilesDownloaded,
    int FilesDeleted,
    int FilesSkipped,
    long TotalBytes,
    double DurationMs,
    DateTime SyncedAt,
    string? ErrorMessage
);
