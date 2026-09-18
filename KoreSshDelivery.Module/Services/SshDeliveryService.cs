using System.Collections.Concurrent;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using KoreSshDelivery.Module.Models;
using Microsoft.Extensions.Logging;
using Renci.SshNet;
using Renci.SshNet.Sftp;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace KoreSshDelivery.Module.Services;

public class SshDeliveryService : ISshDeliveryService
{
    private readonly ILogger<SshDeliveryService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly ConcurrentDictionary<string, SshDeliveryRecord> _deliveryRecords = new();
    private readonly ConcurrentDictionary<string, SshHostProfile> _hostProfiles = new();
    private int _activeConnections;
    private int _totalDeliveries;

    public SshDeliveryService(
        ILogger<SshDeliveryService> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
    }

    public Task<(bool IsHealthy, int ActiveConnections, int TotalDeliveries)> GetHealthAsync()
    {
        return Task.FromResult((true, _activeConnections, _totalDeliveries));
    }

    public async Task<(bool Success, string Message, string? ServerFingerprint, string? ServerVersion, double LatencyMs)> TestConnectionAsync(SshConnectionConfig connection)
    {
        var sw = Stopwatch.StartNew();
        try
        {
            using var client = CreateSshClient(connection);
            client.Connect();
            sw.Stop();

            var fingerprint = client.ConnectionInfo.ServerVersion;
            var version = client.ConnectionInfo.ServerVersion;

            await _auditTrail.LogAsync("SshConnectionTest", new
            {
                host = connection.Host,
                port = connection.Port,
                username = connection.Username,
                success = true,
                latencyMs = sw.Elapsed.TotalMilliseconds
            });

            client.Disconnect();
            return (true, "Connection successful", fingerprint, version, sw.Elapsed.TotalMilliseconds);
        }
        catch (Exception ex)
        {
            sw.Stop();
            _logger.LogError(ex, "SSH connection test failed for {Host}:{Port}", connection.Host, connection.Port);

            await _auditTrail.LogAsync("SshConnectionTestFailed", new
            {
                host = connection.Host,
                port = connection.Port,
                username = connection.Username,
                error = ex.Message
            });

            return (false, $"Connection failed: {ex.Message}", null, null, sw.Elapsed.TotalMilliseconds);
        }
    }

    public async Task<FileUploadResult> UploadFileAsync(SshConnectionConfig connection, FileUploadRequest request)
    {
        var deliveryId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();
        var record = new SshDeliveryRecord(deliveryId, "UPLOAD", connection.Host, request.RemotePath, "IN_PROGRESS", 0, null, request.KoreId, DateTime.UtcNow, null, null);
        _deliveryRecords[deliveryId] = record;

        try
        {
            Interlocked.Increment(ref _activeConnections);

            using var sftpClient = CreateSftpClient(connection);
            sftpClient.Connect();

            if (request.CreateDirectories)
            {
                var directory = Path.GetDirectoryName(request.RemotePath)?.Replace('\\', '/');
                if (!string.IsNullOrEmpty(directory))
                {
                    CreateRemoteDirectoryRecursive(sftpClient, directory);
                }
            }

            long bytesTransferred;
            string? checksum;

            if (request.FileContent != null && request.FileContent.Length > 0)
            {
                using var stream = new MemoryStream(request.FileContent);
                sftpClient.UploadFile(stream, request.RemotePath, request.Overwrite);
                bytesTransferred = request.FileContent.Length;
                checksum = ComputeSha256(request.FileContent);
            }
            else
            {
                using var fileStream = File.OpenRead(request.LocalPath);
                sftpClient.UploadFile(fileStream, request.RemotePath, request.Overwrite);
                bytesTransferred = fileStream.Length;
                checksum = ComputeSha256File(request.LocalPath);
            }

            if (request.FilePermissions > 0)
            {
                sftpClient.ChangePermissions(request.RemotePath, (short)request.FilePermissions);
            }

            sw.Stop();
            sftpClient.Disconnect();

            Interlocked.Decrement(ref _activeConnections);
            Interlocked.Increment(ref _totalDeliveries);

            var result = new FileUploadResult(true, deliveryId, request.RemotePath, bytesTransferred, sw.Elapsed.TotalMilliseconds, checksum, DateTime.UtcNow, null);

            _deliveryRecords[deliveryId] = record with
            {
                Status = "COMPLETED",
                BytesTransferred = bytesTransferred,
                Checksum = checksum,
                CompletedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("SshFileUploaded", new
            {
                deliveryId,
                host = connection.Host,
                remotePath = request.RemotePath,
                bytesTransferred,
                checksum,
                koreId = request.KoreId,
                durationMs = sw.Elapsed.TotalMilliseconds
            });

            _logger.LogInformation("SSH file uploaded: {DeliveryId} to {Host}:{RemotePath} ({Bytes} bytes)", deliveryId, connection.Host, request.RemotePath, bytesTransferred);
            return result;
        }
        catch (Exception ex)
        {
            sw.Stop();
            Interlocked.Decrement(ref _activeConnections);

            _deliveryRecords[deliveryId] = record with
            {
                Status = "FAILED",
                CompletedAt = DateTime.UtcNow,
                ErrorMessage = ex.Message
            };

            _logger.LogError(ex, "SSH file upload failed: {DeliveryId}", deliveryId);

            await _auditTrail.LogAsync("SshFileUploadFailed", new
            {
                deliveryId,
                host = connection.Host,
                remotePath = request.RemotePath,
                error = ex.Message
            });

            return new FileUploadResult(false, deliveryId, request.RemotePath, 0, sw.Elapsed.TotalMilliseconds, null, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<FileDownloadResult> DownloadFileAsync(SshConnectionConfig connection, FileDownloadRequest request)
    {
        var deliveryId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();
        var record = new SshDeliveryRecord(deliveryId, "DOWNLOAD", connection.Host, request.RemotePath, "IN_PROGRESS", 0, null, request.KoreId, DateTime.UtcNow, null, null);
        _deliveryRecords[deliveryId] = record;

        try
        {
            Interlocked.Increment(ref _activeConnections);

            using var sftpClient = CreateSftpClient(connection);
            sftpClient.Connect();

            long bytesTransferred;
            string? checksum;
            byte[]? fileContent = null;

            if (!string.IsNullOrEmpty(request.LocalPath))
            {
                var localDir = Path.GetDirectoryName(request.LocalPath);
                if (!string.IsNullOrEmpty(localDir))
                {
                    Directory.CreateDirectory(localDir);
                }

                using var fileStream = File.Create(request.LocalPath);
                sftpClient.DownloadFile(request.RemotePath, fileStream);
                bytesTransferred = fileStream.Length;
                fileStream.Close();
                checksum = ComputeSha256File(request.LocalPath);
            }
            else
            {
                using var memStream = new MemoryStream();
                sftpClient.DownloadFile(request.RemotePath, memStream);
                fileContent = memStream.ToArray();
                bytesTransferred = fileContent.Length;
                checksum = ComputeSha256(fileContent);
            }

            sw.Stop();
            sftpClient.Disconnect();

            Interlocked.Decrement(ref _activeConnections);
            Interlocked.Increment(ref _totalDeliveries);

            _deliveryRecords[deliveryId] = record with
            {
                Status = "COMPLETED",
                BytesTransferred = bytesTransferred,
                Checksum = checksum,
                CompletedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("SshFileDownloaded", new
            {
                deliveryId,
                host = connection.Host,
                remotePath = request.RemotePath,
                bytesTransferred,
                checksum,
                koreId = request.KoreId,
                durationMs = sw.Elapsed.TotalMilliseconds
            });

            _logger.LogInformation("SSH file downloaded: {DeliveryId} from {Host}:{RemotePath} ({Bytes} bytes)", deliveryId, connection.Host, request.RemotePath, bytesTransferred);
            return new FileDownloadResult(true, deliveryId, request.LocalPath, bytesTransferred, sw.Elapsed.TotalMilliseconds, checksum, DateTime.UtcNow, fileContent, null);
        }
        catch (Exception ex)
        {
            sw.Stop();
            Interlocked.Decrement(ref _activeConnections);

            _deliveryRecords[deliveryId] = record with
            {
                Status = "FAILED",
                CompletedAt = DateTime.UtcNow,
                ErrorMessage = ex.Message
            };

            _logger.LogError(ex, "SSH file download failed: {DeliveryId}", deliveryId);

            await _auditTrail.LogAsync("SshFileDownloadFailed", new
            {
                deliveryId,
                host = connection.Host,
                remotePath = request.RemotePath,
                error = ex.Message
            });

            return new FileDownloadResult(false, deliveryId, request.LocalPath, 0, sw.Elapsed.TotalMilliseconds, null, DateTime.UtcNow, null, ex.Message);
        }
    }

    public async Task<BatchTransferResult> BatchUploadAsync(SshConnectionConfig connection, BatchTransferRequest request)
    {
        var batchId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();
        var results = new ConcurrentBag<SingleFileResult>();
        var concurrency = request.MaxConcurrency > 0 ? request.MaxConcurrency : 4;

        try
        {
            using var semaphore = new SemaphoreSlim(concurrency);
            var tasks = request.Files.Select(async file =>
            {
                await semaphore.WaitAsync();
                try
                {
                    var uploadRequest = new FileUploadRequest(file.LocalPath, file.RemotePath, file.Overwrite, true, file.FilePermissions, request.KoreId, null);
                    var result = await UploadFileAsync(connection, uploadRequest);
                    results.Add(new SingleFileResult(file.RemotePath, result.Success, result.BytesTransferred, result.Checksum, result.ErrorMessage));

                    if (!result.Success && request.StopOnError)
                    {
                        throw new OperationCanceledException($"Batch upload stopped: {result.ErrorMessage}");
                    }
                }
                finally
                {
                    semaphore.Release();
                }
            });

            await Task.WhenAll(tasks);
        }
        catch (OperationCanceledException)
        {
        }

        sw.Stop();
        var resultList = results.ToList();
        var successful = resultList.Count(r => r.Success);
        var failed = resultList.Count(r => !r.Success);
        var totalBytes = resultList.Where(r => r.Success).Sum(r => r.BytesTransferred);

        await _auditTrail.LogAsync("SshBatchUploadCompleted", new
        {
            batchId,
            host = connection.Host,
            totalFiles = request.Files.Count,
            successful,
            failed,
            totalBytes,
            koreId = request.KoreId,
            durationMs = sw.Elapsed.TotalMilliseconds
        });

        return new BatchTransferResult(failed == 0, batchId, request.Files.Count, successful, failed, totalBytes, sw.Elapsed.TotalMilliseconds, resultList, DateTime.UtcNow, failed > 0 ? $"{failed} file(s) failed to upload" : null);
    }

    public async Task<BatchTransferResult> BatchDownloadAsync(SshConnectionConfig connection, BatchTransferRequest request)
    {
        var batchId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();
        var results = new ConcurrentBag<SingleFileResult>();
        var concurrency = request.MaxConcurrency > 0 ? request.MaxConcurrency : 4;

        try
        {
            using var semaphore = new SemaphoreSlim(concurrency);
            var tasks = request.Files.Select(async file =>
            {
                await semaphore.WaitAsync();
                try
                {
                    var downloadRequest = new FileDownloadRequest(file.RemotePath, file.LocalPath, file.Overwrite, request.KoreId);
                    var result = await DownloadFileAsync(connection, downloadRequest);
                    results.Add(new SingleFileResult(file.RemotePath, result.Success, result.BytesTransferred, result.Checksum, result.ErrorMessage));

                    if (!result.Success && request.StopOnError)
                    {
                        throw new OperationCanceledException($"Batch download stopped: {result.ErrorMessage}");
                    }
                }
                finally
                {
                    semaphore.Release();
                }
            });

            await Task.WhenAll(tasks);
        }
        catch (OperationCanceledException)
        {
        }

        sw.Stop();
        var resultList = results.ToList();
        var successful = resultList.Count(r => r.Success);
        var failed = resultList.Count(r => !r.Success);
        var totalBytes = resultList.Where(r => r.Success).Sum(r => r.BytesTransferred);

        await _auditTrail.LogAsync("SshBatchDownloadCompleted", new
        {
            batchId,
            host = connection.Host,
            totalFiles = request.Files.Count,
            successful,
            failed,
            totalBytes,
            koreId = request.KoreId,
            durationMs = sw.Elapsed.TotalMilliseconds
        });

        return new BatchTransferResult(failed == 0, batchId, request.Files.Count, successful, failed, totalBytes, sw.Elapsed.TotalMilliseconds, resultList, DateTime.UtcNow, failed > 0 ? $"{failed} file(s) failed to download" : null);
    }

    public async Task<(bool Success, List<RemoteDirectoryEntry> Entries, string? ErrorMessage)> ListRemoteDirectoryAsync(SshConnectionConfig connection, string remotePath, bool recursive, string? pattern)
    {
        try
        {
            Interlocked.Increment(ref _activeConnections);

            using var sftpClient = CreateSftpClient(connection);
            sftpClient.Connect();

            var entries = ListDirectory(sftpClient, remotePath, recursive, pattern);

            sftpClient.Disconnect();
            Interlocked.Decrement(ref _activeConnections);

            await _auditTrail.LogAsync("SshDirectoryListed", new
            {
                host = connection.Host,
                remotePath,
                recursive,
                entriesFound = entries.Count
            });

            return (true, entries, null);
        }
        catch (Exception ex)
        {
            Interlocked.Decrement(ref _activeConnections);
            _logger.LogError(ex, "SSH directory listing failed for {Host}:{Path}", connection.Host, remotePath);
            return (false, new List<RemoteDirectoryEntry>(), ex.Message);
        }
    }

    public async Task<CommandExecutionResult> ExecuteCommandAsync(SshConnectionConfig connection, CommandExecutionRequest request)
    {
        var executionId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();

        try
        {
            Interlocked.Increment(ref _activeConnections);

            using var client = CreateSshClient(connection);
            client.Connect();

            using var cmd = client.CreateCommand(request.Command);
            if (request.TimeoutSeconds > 0)
            {
                cmd.CommandTimeout = TimeSpan.FromSeconds(request.TimeoutSeconds);
            }

            var stdout = cmd.Execute();
            var stderr = cmd.Error;
            var exitCode = cmd.ExitStatus;

            sw.Stop();
            client.Disconnect();

            Interlocked.Decrement(ref _activeConnections);
            Interlocked.Increment(ref _totalDeliveries);

            await _auditTrail.LogAsync("SshCommandExecuted", new
            {
                executionId,
                host = connection.Host,
                command = request.Command,
                exitCode,
                koreId = request.KoreId,
                durationMs = sw.Elapsed.TotalMilliseconds
            });

            _logger.LogInformation("SSH command executed: {ExecutionId} on {Host} (exit: {ExitCode})", executionId, connection.Host, exitCode);
            return new CommandExecutionResult(exitCode == 0, executionId, exitCode ?? -1, stdout, stderr, sw.Elapsed.TotalMilliseconds, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            sw.Stop();
            Interlocked.Decrement(ref _activeConnections);
            _logger.LogError(ex, "SSH command execution failed: {ExecutionId}", executionId);

            await _auditTrail.LogAsync("SshCommandFailed", new
            {
                executionId,
                host = connection.Host,
                command = request.Command,
                error = ex.Message
            });

            return new CommandExecutionResult(false, executionId, -1, string.Empty, string.Empty, sw.Elapsed.TotalMilliseconds, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<DirectorySyncResult> SyncDirectoryAsync(SshConnectionConfig connection, DirectorySyncRequest request)
    {
        var syncId = GenerateDeliveryId();
        var sw = Stopwatch.StartNew();
        var filesUploaded = 0;
        var filesDownloaded = 0;
        var filesDeleted = 0;
        var filesSkipped = 0;
        long totalBytes = 0;

        try
        {
            Interlocked.Increment(ref _activeConnections);

            using var sftpClient = CreateSftpClient(connection);
            sftpClient.Connect();

            var direction = request.Direction?.ToUpperInvariant() ?? "UPLOAD";
            Regex? excludeRegex = null;
            if (!string.IsNullOrEmpty(request.ExcludePattern))
            {
                excludeRegex = new Regex(request.ExcludePattern, RegexOptions.Compiled);
            }

            if (direction == "UPLOAD")
            {
                var localFiles = Directory.GetFiles(request.LocalPath, "*", SearchOption.AllDirectories);
                foreach (var localFile in localFiles)
                {
                    var relativePath = Path.GetRelativePath(request.LocalPath, localFile).Replace('\\', '/');
                    if (excludeRegex != null && excludeRegex.IsMatch(relativePath))
                    {
                        filesSkipped++;
                        continue;
                    }

                    var remotePath = $"{request.RemotePath.TrimEnd('/')}/{relativePath}";
                    var remoteDir = Path.GetDirectoryName(remotePath)?.Replace('\\', '/');
                    if (!string.IsNullOrEmpty(remoteDir))
                    {
                        CreateRemoteDirectoryRecursive(sftpClient, remoteDir);
                    }

                    using var fileStream = File.OpenRead(localFile);
                    sftpClient.UploadFile(fileStream, remotePath, true);
                    totalBytes += fileStream.Length;
                    filesUploaded++;
                }
            }
            else
            {
                var remoteEntries = ListDirectory(sftpClient, request.RemotePath, true, null);
                foreach (var entry in remoteEntries.Where(e => !e.IsDirectory))
                {
                    var relativePath = entry.FullPath.StartsWith(request.RemotePath)
                        ? entry.FullPath[request.RemotePath.Length..].TrimStart('/')
                        : entry.Name;

                    if (excludeRegex != null && excludeRegex.IsMatch(relativePath))
                    {
                        filesSkipped++;
                        continue;
                    }

                    var localPath = Path.Combine(request.LocalPath, relativePath);
                    var localDir = Path.GetDirectoryName(localPath);
                    if (!string.IsNullOrEmpty(localDir))
                    {
                        Directory.CreateDirectory(localDir);
                    }

                    using var fileStream = File.Create(localPath);
                    sftpClient.DownloadFile(entry.FullPath, fileStream);
                    totalBytes += fileStream.Length;
                    filesDownloaded++;
                }
            }

            sw.Stop();
            sftpClient.Disconnect();

            Interlocked.Decrement(ref _activeConnections);
            Interlocked.Increment(ref _totalDeliveries);

            await _auditTrail.LogAsync("SshDirectorySynced", new
            {
                syncId,
                host = connection.Host,
                localPath = request.LocalPath,
                remotePath = request.RemotePath,
                direction,
                filesUploaded,
                filesDownloaded,
                filesDeleted,
                filesSkipped,
                totalBytes,
                koreId = request.KoreId,
                durationMs = sw.Elapsed.TotalMilliseconds
            });

            _logger.LogInformation("SSH directory sync completed: {SyncId} ({Direction}) {Uploaded}u/{Downloaded}d/{Deleted}del/{Skipped}s", syncId, direction, filesUploaded, filesDownloaded, filesDeleted, filesSkipped);
            return new DirectorySyncResult(true, syncId, filesUploaded, filesDownloaded, filesDeleted, filesSkipped, totalBytes, sw.Elapsed.TotalMilliseconds, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            sw.Stop();
            Interlocked.Decrement(ref _activeConnections);
            _logger.LogError(ex, "SSH directory sync failed: {SyncId}", syncId);

            await _auditTrail.LogAsync("SshDirectorySyncFailed", new
            {
                syncId,
                host = connection.Host,
                error = ex.Message
            });

            return new DirectorySyncResult(false, syncId, filesUploaded, filesDownloaded, filesDeleted, filesSkipped, totalBytes, sw.Elapsed.TotalMilliseconds, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<SshDeliveryRecord?> GetDeliveryStatusAsync(string deliveryId)
    {
        _deliveryRecords.TryGetValue(deliveryId, out var record);
        return Task.FromResult(record);
    }

    public Task<SshHostProfile> CreateHostProfileAsync(string name, string host, int port, string username, string authMethod, string? keyVaultSecretName, string description, Dictionary<string, string> tags)
    {
        var profileId = $"SSHP-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        var profile = new SshHostProfile(profileId, name, host, port, username, authMethod, keyVaultSecretName, description, tags, DateTime.UtcNow, true);
        _hostProfiles[profileId] = profile;

        _logger.LogInformation("SSH host profile created: {ProfileId} for {Host}:{Port}", profileId, host, port);
        return Task.FromResult(profile);
    }

    public Task<SshHostProfile?> GetHostProfileAsync(string profileId)
    {
        _hostProfiles.TryGetValue(profileId, out var profile);
        return Task.FromResult(profile);
    }

    public Task<(List<SshHostProfile> Profiles, int TotalCount)> ListHostProfilesAsync(int pageSize, string? pageToken)
    {
        var allProfiles = _hostProfiles.Values.OrderBy(p => p.CreatedAt).ToList();
        var skip = 0;
        if (!string.IsNullOrEmpty(pageToken) && int.TryParse(pageToken, out var offset))
        {
            skip = offset;
        }
        var effectivePageSize = pageSize > 0 ? pageSize : 50;
        var page = allProfiles.Skip(skip).Take(effectivePageSize).ToList();
        return Task.FromResult((page, allProfiles.Count));
    }

    public Task<bool> DeleteHostProfileAsync(string profileId)
    {
        var removed = _hostProfiles.TryRemove(profileId, out _);
        if (removed)
        {
            _logger.LogInformation("SSH host profile deleted: {ProfileId}", profileId);
        }
        return Task.FromResult(removed);
    }

    private SshClient CreateSshClient(SshConnectionConfig config)
    {
        var connectionInfo = BuildConnectionInfo(config);
        var client = new SshClient(connectionInfo);
        AttachHostKeyPin(client, config);
        return client;
    }

    private SftpClient CreateSftpClient(SshConnectionConfig config)
    {
        var connectionInfo = BuildConnectionInfo(config);
        var client = new SftpClient(connectionInfo);
        AttachHostKeyPin(client, config);
        return client;
    }

    /// <summary>
    /// Metadata key carrying the bank-issued SSH host-key fingerprint, e.g. "SHA256:abc...".
    /// </summary>
    private const string HostKeyPinMetadataKey = "expectedHostKeySha256";

    /// <summary>
    /// Refuses the connection unless the server host key matches the bank-issued pin.
    /// Without this SSH.NET trusts any host key, which would expose bank file transfer
    /// to an active man-in-the-middle.
    /// </summary>
    private void AttachHostKeyPin(BaseClient client, SshConnectionConfig config)
    {
        if (config.Metadata is null
            || !config.Metadata.TryGetValue(HostKeyPinMetadataKey, out var configuredPin)
            || string.IsNullOrWhiteSpace(configuredPin))
        {
            throw new InvalidOperationException(
                $"SSH host-key pin '{HostKeyPinMetadataKey}' is required for {config.Host}:{config.Port}. " +
                "Supply the bank-issued SHA-256 fingerprint; connections are refused without it.");
        }

        var expected = NormalizeHostKeyFingerprint(configuredPin);

        client.HostKeyReceived += (_, e) =>
        {
            var presented = ComputeHostKeyFingerprint(e.HostKey);
            e.CanTrust = FingerprintsMatch(expected, presented);
            if (!e.CanTrust)
            {
                _logger.LogError(
                    "SSH host-key pin mismatch for {Host}:{Port} — presented SHA256:{Presented}",
                    config.Host, config.Port, presented);
            }
        };
    }

    private static string NormalizeHostKeyFingerprint(string fingerprint)
        => fingerprint.Trim()
            .Replace("SHA256:", string.Empty, StringComparison.OrdinalIgnoreCase)
            .TrimEnd('=');

    private static string ComputeHostKeyFingerprint(byte[] hostKey)
        => Convert.ToBase64String(System.Security.Cryptography.SHA256.HashData(hostKey)).TrimEnd('=');

    private static bool FingerprintsMatch(string expected, string presented)
        => System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(
            System.Text.Encoding.UTF8.GetBytes(expected),
            System.Text.Encoding.UTF8.GetBytes(presented));

    private Renci.SshNet.ConnectionInfo BuildConnectionInfo(SshConnectionConfig config)
    {
        var authMethods = new List<AuthenticationMethod>();
        var effectivePort = config.Port > 0 ? config.Port : 22;
        var timeout = config.TimeoutSeconds > 0 ? TimeSpan.FromSeconds(config.TimeoutSeconds) : TimeSpan.FromSeconds(30);

        switch (config.AuthMethod?.ToUpperInvariant())
        {
            case "KEY":
            case "PRIVATEKEY":
                if (!string.IsNullOrEmpty(config.PrivateKey))
                {
                    using var keyStream = new MemoryStream(System.Text.Encoding.UTF8.GetBytes(config.PrivateKey));
                    var keyFile = string.IsNullOrEmpty(config.Passphrase)
                        ? new PrivateKeyFile(keyStream)
                        : new PrivateKeyFile(keyStream, config.Passphrase);
                    authMethods.Add(new PrivateKeyAuthenticationMethod(config.Username, keyFile));
                }
                break;

            case "PASSWORD":
            default:
                if (!string.IsNullOrEmpty(config.Password))
                {
                    authMethods.Add(new PasswordAuthenticationMethod(config.Username, config.Password));
                }
                break;
        }

        if (authMethods.Count == 0)
        {
            throw new InvalidOperationException(
                $"No usable SSH credential for {config.Username}@{config.Host}:{effectivePort} " +
                $"(authMethod '{config.AuthMethod}'). Anonymous authentication is not permitted.");
        }

        var connInfo = new Renci.SshNet.ConnectionInfo(config.Host, effectivePort, config.Username, authMethods.ToArray())
        {
            Timeout = timeout
        };

        return connInfo;
    }

    private void CreateRemoteDirectoryRecursive(SftpClient client, string path)
    {
        var parts = path.Split('/').Where(p => !string.IsNullOrEmpty(p)).ToList();
        var current = path.StartsWith('/') ? "/" : "";

        foreach (var part in parts)
        {
            current = current.TrimEnd('/') + "/" + part;
            try
            {
                client.GetAttributes(current);
            }
            catch (Renci.SshNet.Common.SftpPathNotFoundException)
            {
                client.CreateDirectory(current);
            }
        }
    }

    private List<RemoteDirectoryEntry> ListDirectory(SftpClient client, string path, bool recursive, string? pattern)
    {
        var entries = new List<RemoteDirectoryEntry>();
        Regex? patternRegex = null;
        if (!string.IsNullOrEmpty(pattern))
        {
            patternRegex = new Regex(pattern, RegexOptions.Compiled);
        }

        foreach (var file in client.ListDirectory(path))
        {
            if (file.Name == "." || file.Name == "..")
                continue;

            if (patternRegex != null && !patternRegex.IsMatch(file.Name))
                continue;

            entries.Add(new RemoteDirectoryEntry(
                file.Name,
                file.FullName,
                file.Length,
                file.IsDirectory,
                file.Attributes?.GetPermissionsString() ?? "",
                file.UserId.ToString(),
                file.GroupId.ToString(),
                file.LastWriteTimeUtc
            ));

            if (recursive && file.IsDirectory)
            {
                entries.AddRange(ListDirectory(client, file.FullName, true, pattern));
            }
        }

        return entries;
    }

    private static string GenerateDeliveryId()
    {
        return $"SSHD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
    }

    private static string ComputeSha256(byte[] data)
    {
        var hash = SHA256.HashData(data);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private static string ComputeSha256File(string filePath)
    {
        using var stream = File.OpenRead(filePath);
        var hash = SHA256.HashData(stream);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}

internal static class SftpFileAttributesExtensions
{
    public static string GetPermissionsString(this Renci.SshNet.Sftp.SftpFileAttributes attrs)
    {
        return $"{(attrs.IsDirectory ? 'd' : '-')}" +
               $"{(attrs.OwnerCanRead ? 'r' : '-')}{(attrs.OwnerCanWrite ? 'w' : '-')}{(attrs.OwnerCanExecute ? 'x' : '-')}" +
               $"{(attrs.GroupCanRead ? 'r' : '-')}{(attrs.GroupCanWrite ? 'w' : '-')}{(attrs.GroupCanExecute ? 'x' : '-')}" +
               $"{(attrs.OthersCanRead ? 'r' : '-')}{(attrs.OthersCanWrite ? 'w' : '-')}{(attrs.OthersCanExecute ? 'x' : '-')}";
    }
}
