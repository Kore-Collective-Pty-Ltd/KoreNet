using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreSshDelivery.Module.Models;
using KoreSshDelivery.Module.Protos;

namespace KoreSshDelivery.Module.Services;

public class SshDeliveryGrpcService : Protos.SshDeliveryService.SshDeliveryServiceBase
{
    private readonly ISshDeliveryService _service;
    private readonly ILogger<SshDeliveryGrpcService> _logger;

    public SshDeliveryGrpcService(ISshDeliveryService service, ILogger<SshDeliveryGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<SshHealthResponse> GetHealth(SshHealthRequest request, ServerCallContext context)
    {
        try
        {

            var (isHealthy, activeConnections, totalDeliveries) = await _service.GetHealthAsync();
            return new SshHealthResponse
            {
                IsHealthy = isHealthy,
                Version = "7.7.7",
                Timestamp = DateTime.UtcNow.ToString("O"),
                ActiveConnections = activeConnections,
                TotalDeliveries = totalDeliveries
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<TestConnectionResponse> TestConnection(TestConnectionRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var (success, message, fingerprint, version, latencyMs) = await _service.TestConnectionAsync(config);
            return new TestConnectionResponse
            {
                Success = success,
                Message = message,
                ServerFingerprint = fingerprint ?? "",
                ServerVersion = version ?? "",
                LatencyMs = latencyMs,
                TestedAt = DateTime.UtcNow.ToString("O"),
                ErrorMessage = success ? "" : message
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TestConnection failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TestConnection failed: {ex.Message}"));
        }
    }

    public override async Task<UploadFileResponse> UploadFile(UploadFileRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var uploadRequest = new Models.FileUploadRequest(
                request.LocalPath,
                request.RemotePath,
                request.Overwrite,
                request.CreateDirectories,
                request.FilePermissions,
                request.KoreId,
                request.FileContent?.ToByteArray()
            );
            var result = await _service.UploadFileAsync(config, uploadRequest);
            return new UploadFileResponse
            {
                Success = result.Success,
                DeliveryId = result.DeliveryId,
                RemotePath = result.RemotePath,
                BytesTransferred = result.BytesTransferred,
                TransferDurationMs = result.TransferDurationMs,
                Checksum = result.Checksum ?? "",
                DeliveredAt = result.DeliveredAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "UploadFile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"UploadFile failed: {ex.Message}"));
        }
    }

    public override async Task<DownloadFileResponse> DownloadFile(DownloadFileRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var downloadRequest = new Models.FileDownloadRequest(
                request.RemotePath,
                request.LocalPath,
                request.Overwrite,
                request.KoreId
            );
            var result = await _service.DownloadFileAsync(config, downloadRequest);
            return new DownloadFileResponse
            {
                Success = result.Success,
                DeliveryId = result.DeliveryId,
                LocalPath = result.LocalPath ?? "",
                BytesTransferred = result.BytesTransferred,
                TransferDurationMs = result.TransferDurationMs,
                Checksum = result.Checksum ?? "",
                DownloadedAt = result.DownloadedAt.ToString("O"),
                FileContent = result.FileContent != null ? Google.Protobuf.ByteString.CopyFrom(result.FileContent) : Google.Protobuf.ByteString.Empty,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "DownloadFile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"DownloadFile failed: {ex.Message}"));
        }
    }

    public override async Task<BatchUploadResponse> BatchUpload(BatchUploadRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var batchRequest = new Models.BatchTransferRequest(
                request.Files.Select(f => new Models.BatchFileItem(f.LocalPath, f.RemotePath, f.Overwrite, f.FilePermissions)).ToList(),
                request.StopOnError,
                request.KoreId,
                request.MaxConcurrency
            );
            var result = await _service.BatchUploadAsync(config, batchRequest);
            var response = new BatchUploadResponse
            {
                Success = result.Success,
                BatchId = result.BatchId,
                TotalFiles = result.TotalFiles,
                Successful = result.Successful,
                Failed = result.Failed,
                TotalBytes = result.TotalBytes,
                TotalDurationMs = result.TotalDurationMs,
                CompletedAt = result.CompletedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            response.Results.AddRange(result.Results.Select(r => new Protos.FileTransferResult
            {
                FilePath = r.FilePath,
                Success = r.Success,
                BytesTransferred = r.BytesTransferred,
                Checksum = r.Checksum ?? "",
                ErrorMessage = r.ErrorMessage ?? ""
            }));
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "BatchUpload failed");
            throw new RpcException(new Status(StatusCode.Internal, $"BatchUpload failed: {ex.Message}"));
        }
    }

    public override async Task<BatchDownloadResponse> BatchDownload(BatchDownloadRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var batchRequest = new Models.BatchTransferRequest(
                request.Files.Select(f => new Models.BatchFileItem(f.LocalPath, f.RemotePath, f.Overwrite, f.FilePermissions)).ToList(),
                request.StopOnError,
                request.KoreId,
                request.MaxConcurrency
            );
            var result = await _service.BatchDownloadAsync(config, batchRequest);
            var response = new BatchDownloadResponse
            {
                Success = result.Success,
                BatchId = result.BatchId,
                TotalFiles = result.TotalFiles,
                Successful = result.Successful,
                Failed = result.Failed,
                TotalBytes = result.TotalBytes,
                TotalDurationMs = result.TotalDurationMs,
                CompletedAt = result.CompletedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            response.Results.AddRange(result.Results.Select(r => new Protos.FileTransferResult
            {
                FilePath = r.FilePath,
                Success = r.Success,
                BytesTransferred = r.BytesTransferred,
                Checksum = r.Checksum ?? "",
                ErrorMessage = r.ErrorMessage ?? ""
            }));
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "BatchDownload failed");
            throw new RpcException(new Status(StatusCode.Internal, $"BatchDownload failed: {ex.Message}"));
        }
    }

    public override async Task<ListRemoteDirectoryResponse> ListRemoteDirectory(ListRemoteDirectoryRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var (success, entries, errorMessage) = await _service.ListRemoteDirectoryAsync(config, request.RemotePath, request.Recursive, request.Pattern);
            var response = new ListRemoteDirectoryResponse
            {
                Success = success,
                TotalEntries = entries.Count,
                ErrorMessage = errorMessage ?? ""
            };
            response.Entries.AddRange(entries.Select(e => new Protos.RemoteFileEntry
            {
                Name = e.Name,
                FullPath = e.FullPath,
                Size = e.Size,
                IsDirectory = e.IsDirectory,
                Permissions = e.Permissions,
                Owner = e.Owner,
                Group = e.Group,
                LastModified = e.LastModified.ToString("O")
            }));
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ListRemoteDirectory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ListRemoteDirectory failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteCommandResponse> ExecuteCommand(ExecuteCommandRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var cmdRequest = new Models.CommandExecutionRequest(
                request.Command,
                request.TimeoutSeconds,
                request.KoreId,
                request.Environment?.ToDictionary(k => k.Key, v => v.Value)
            );
            var result = await _service.ExecuteCommandAsync(config, cmdRequest);
            return new ExecuteCommandResponse
            {
                Success = result.Success,
                ExecutionId = result.ExecutionId,
                ExitCode = result.ExitCode,
                Stdout = result.Stdout,
                Stderr = result.Stderr,
                DurationMs = result.DurationMs,
                ExecutedAt = result.ExecutedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteCommand failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteCommand failed: {ex.Message}"));
        }
    }

    public override async Task<SyncDirectoryResponse> SyncDirectory(SyncDirectoryRequest request, ServerCallContext context)
    {
        try
        {

            var config = MapConnectionInfo(request.Connection);
            var syncRequest = new Models.DirectorySyncRequest(
                request.LocalPath,
                request.RemotePath,
                request.Direction,
                request.DeleteExtra,
                request.ExcludePattern,
                request.KoreId
            );
            var result = await _service.SyncDirectoryAsync(config, syncRequest);
            return new SyncDirectoryResponse
            {
                Success = result.Success,
                SyncId = result.SyncId,
                FilesUploaded = result.FilesUploaded,
                FilesDownloaded = result.FilesDownloaded,
                FilesDeleted = result.FilesDeleted,
                FilesSkipped = result.FilesSkipped,
                TotalBytes = result.TotalBytes,
                DurationMs = result.DurationMs,
                SyncedAt = result.SyncedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SyncDirectory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SyncDirectory failed: {ex.Message}"));
        }
    }

    public override async Task<GetDeliveryStatusResponse> GetDeliveryStatus(GetDeliveryStatusRequest request, ServerCallContext context)
    {
        try
        {

            var record = await _service.GetDeliveryStatusAsync(request.DeliveryId);
            if (record == null)
            {
                return new GetDeliveryStatusResponse
                {
                    Success = false,
                    DeliveryId = request.DeliveryId,
                    ErrorMessage = "Delivery not found"
                };
            }
            return new GetDeliveryStatusResponse
            {
                Success = true,
                DeliveryId = record.DeliveryId,
                Status = record.Status,
                DeliveryType = record.DeliveryType,
                Host = record.Host,
                RemotePath = record.RemotePath,
                BytesTransferred = record.BytesTransferred,
                StartedAt = record.StartedAt.ToString("O"),
                CompletedAt = record.CompletedAt?.ToString("O") ?? "",
                ErrorMessage = record.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetDeliveryStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetDeliveryStatus failed: {ex.Message}"));
        }
    }

    public override async Task<CreateHostProfileResponse> CreateHostProfile(CreateHostProfileRequest request, ServerCallContext context)
    {
        try
        {

            var profile = await _service.CreateHostProfileAsync(
                request.Name, request.Host, request.Port, request.Username,
                request.AuthMethod, request.KeyVaultSecretName, request.Description,
                request.Tags?.ToDictionary(k => k.Key, v => v.Value) ?? new Dictionary<string, string>()
            );
            return new CreateHostProfileResponse
            {
                Success = true,
                ProfileId = profile.ProfileId,
                CreatedAt = profile.CreatedAt.ToString("O"),
                ErrorMessage = ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateHostProfile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateHostProfile failed: {ex.Message}"));
        }
    }

    public override async Task<GetHostProfileResponse> GetHostProfile(GetHostProfileRequest request, ServerCallContext context)
    {
        try
        {

            var profile = await _service.GetHostProfileAsync(request.ProfileId);
            if (profile == null)
            {
                return new GetHostProfileResponse
                {
                    Success = false,
                    ErrorMessage = "Host profile not found"
                };
            }
            var response = new GetHostProfileResponse
            {
                Success = true,
                ProfileId = profile.ProfileId,
                Name = profile.Name,
                Host = profile.Host,
                Port = profile.Port,
                Username = profile.Username,
                AuthMethod = profile.AuthMethod,
                Description = profile.Description,
                CreatedAt = profile.CreatedAt.ToString("O"),
                ErrorMessage = ""
            };
            foreach (var tag in profile.Tags)
            {
                response.Tags.Add(tag.Key, tag.Value);
            }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHostProfile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHostProfile failed: {ex.Message}"));
        }
    }

    public override async Task<ListHostProfilesResponse> ListHostProfiles(ListHostProfilesRequest request, ServerCallContext context)
    {
        try
        {

            var (profiles, totalCount) = await _service.ListHostProfilesAsync(request.PageSize, request.PageToken);
            var response = new ListHostProfilesResponse
            {
                Success = true,
                TotalCount = totalCount,
                ErrorMessage = ""
            };
            response.Profiles.AddRange(profiles.Select(p =>
            {
                var pResponse = new GetHostProfileResponse
                {
                    Success = true,
                    ProfileId = p.ProfileId,
                    Name = p.Name,
                    Host = p.Host,
                    Port = p.Port,
                    Username = p.Username,
                    AuthMethod = p.AuthMethod,
                    Description = p.Description,
                    CreatedAt = p.CreatedAt.ToString("O"),
                    ErrorMessage = ""
                };
                foreach (var tag in p.Tags)
                {
                    pResponse.Tags.Add(tag.Key, tag.Value);
                }
                return pResponse;
            }));
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ListHostProfiles failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ListHostProfiles failed: {ex.Message}"));
        }
    }

    public override async Task<DeleteHostProfileResponse> DeleteHostProfile(DeleteHostProfileRequest request, ServerCallContext context)
    {
        try
        {

            var deleted = await _service.DeleteHostProfileAsync(request.ProfileId);
            return new DeleteHostProfileResponse
            {
                Success = deleted,
                DeletedAt = deleted ? DateTime.UtcNow.ToString("O") : "",
                ErrorMessage = deleted ? "" : "Host profile not found"
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "DeleteHostProfile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"DeleteHostProfile failed: {ex.Message}"));
        }
    }

    private static SshConnectionConfig MapConnectionInfo(SshConnectionInfo? info)
    {
        if (info == null)
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Connection info is required"));
        }

        return new SshConnectionConfig(
            info.Host,
            info.Port,
            info.Username,
            info.AuthMethod,
            info.Password,
            info.PrivateKey,
            info.Passphrase,
            info.KeyVaultSecretName,
            info.HostProfileId,
            info.TimeoutSeconds,
            info.Metadata?.ToDictionary(k => k.Key, v => v.Value) ?? new Dictionary<string, string>()
        );
    }
}
