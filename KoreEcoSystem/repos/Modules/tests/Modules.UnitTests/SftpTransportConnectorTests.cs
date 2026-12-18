using KoreSshDelivery.Module.Models;
using KoreSshDelivery.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Modules.Core;
using Modules.Core.Transports;
using Xunit;

namespace Modules.UnitTests;

public sealed class SftpTransportConnectorTests
{
    [Fact]
    public async Task Dispatch_UsesRealDeliveryService_AndReturnsItsDeliveryId()
    {
        var delivery = new RecordingDeliveryService();
        var connector = Build(delivery);

        var result = await connector.DispatchAsync(
            "bank-file-content",
            new Dictionary<string, string>
            {
                ["remotePath"] = "/outbound/payroll.dat",
                ["koreId"] = "KID-TEST",
            });

        Assert.True(result.Success);
        Assert.Equal("delivery-1", result.DispatchId);
        Assert.Equal("/outbound/payroll.dat", delivery.LastUpload?.RemotePath);
        Assert.Equal("bank-file-content", System.Text.Encoding.UTF8.GetString(delivery.LastUpload!.FileContent!));
        Assert.False(delivery.LastUpload.Overwrite);
    }

    [Fact]
    public async Task Dispatch_RejectsOverwriteForBankInstructionFiles()
    {
        var delivery = new RecordingDeliveryService();
        var connector = Build(delivery);

        var result = await connector.DispatchAsync(
            "bank-file-content",
            new Dictionary<string, string>
            {
                ["remotePath"] = "/outbound/payroll.dat",
                ["overwrite"] = "true",
            });

        Assert.False(result.Success);
        Assert.Null(delivery.LastUpload);
    }

    [Fact]
    public async Task Dispatch_WhenPgpRequired_RejectsPlaintext()
    {
        var delivery = new RecordingDeliveryService();
        var connector = Build(delivery, requirePgp: true);

        var result = await connector.DispatchAsync(
            "plaintext",
            new Dictionary<string, string> { ["remotePath"] = "/outbound/payroll.pgp" });

        Assert.False(result.Success);
        Assert.Contains("PGP", result.ErrorMessage, StringComparison.Ordinal);
        Assert.Null(delivery.LastUpload);
    }

    [Fact]
    public async Task ConfirmReceipt_MapsOnlyCompletedDeliveryToTransportDelivered()
    {
        var delivery = new RecordingDeliveryService
        {
            Status = new SshDeliveryRecord(
                "delivery-1",
                "UPLOAD",
                "sftp.standardbank.test",
                "/outbound/payroll.dat",
                "COMPLETED",
                10,
                "sha256",
                "KID-TEST",
                DateTime.UtcNow.AddSeconds(-1),
                DateTime.UtcNow,
                null),
        };
        var connector = Build(delivery);

        var result = await connector.ConfirmReceiptAsync("delivery-1");

        Assert.Equal("TRANSPORT_DELIVERED", result.Status);
        Assert.NotNull(result.ConfirmedAt);
    }

    [Fact]
    public async Task SigningAndReconciliation_AreDelegatedToConfiguredServices()
    {
        var signer = new RecordingSigner();
        var sink = new RecordingReconciliationSink();
        var connector = Build(new RecordingDeliveryService(), signer: signer, sink: sink);

        var signature = await connector.SignOrVerifyWithLICKAsync("payload", "sign");
        await connector.EmitReconciliationEventAsync("delivery-1", "TRANSPORT_DELIVERED");

        Assert.True(signature.IsValid);
        Assert.Equal("payload", signer.Payload);
        Assert.Equal(("delivery-1", "TRANSPORT_DELIVERED"), sink.LastEvent);
    }

    private static SftpTransportConnector Build(
        RecordingDeliveryService delivery,
        bool requirePgp = false,
        RecordingSigner? signer = null,
        RecordingReconciliationSink? sink = null) => new(
            NullLogger<SftpTransportConnector>.Instance,
            delivery,
            signer ?? new RecordingSigner(),
            sink ?? new RecordingReconciliationSink(),
            new SftpTransportOptions(
                new SshConnectionConfig(
                    "sftp.standardbank.test",
                    22,
                    "service-user",
                    "PRIVATEKEY",
                    null,
                    "private-key-from-secret-provider",
                    null,
                    null,
                    null,
                    30,
                    new Dictionary<string, string>
                    {
                        ["expectedHostKeySha256"] = "SHA256:bank-issued-pin",
                    }),
                requirePgp,
                false,
                416));

    private sealed class RecordingSigner : ISftpPayloadSigner
    {
        public string? Payload { get; private set; }

        public Task<SignResult> SignOrVerifyAsync(
            string canonicalPayload,
            string operation,
            CancellationToken cancellationToken)
        {
            Payload = canonicalPayload;
            return Task.FromResult(new SignResult("signature", "key-id", true));
        }
    }

    private sealed class RecordingReconciliationSink : ISftpReconciliationSink
    {
        public (string DispatchId, string Status)? LastEvent { get; private set; }

        public Task EmitAsync(
            string dispatchId,
            string status,
            CancellationToken cancellationToken)
        {
            LastEvent = (dispatchId, status);
            return Task.CompletedTask;
        }
    }

    private sealed class RecordingDeliveryService : ISshDeliveryService
    {
        public FileUploadRequest? LastUpload { get; private set; }
        public SshDeliveryRecord? Status { get; init; }

        public Task<FileUploadResult> UploadFileAsync(
            SshConnectionConfig connection,
            FileUploadRequest request)
        {
            LastUpload = request;
            return Task.FromResult(new FileUploadResult(
                true,
                "delivery-1",
                request.RemotePath,
                request.FileContent?.LongLength ?? 0,
                1,
                "sha256",
                DateTime.UtcNow,
                null));
        }

        public Task<SshDeliveryRecord?> GetDeliveryStatusAsync(string deliveryId) =>
            Task.FromResult(Status);

        public Task<(bool Success, string Message, string? ServerFingerprint, string? ServerVersion, double LatencyMs)> TestConnectionAsync(
            SshConnectionConfig connection) =>
            Task.FromResult<(bool, string, string?, string?, double)>((true, "Connected", "pin", "ssh", 1));

        public Task<(bool IsHealthy, int ActiveConnections, int TotalDeliveries)> GetHealthAsync() =>
            throw new NotSupportedException();
        public Task<FileDownloadResult> DownloadFileAsync(SshConnectionConfig connection, FileDownloadRequest request) =>
            throw new NotSupportedException();
        public Task<BatchTransferResult> BatchUploadAsync(SshConnectionConfig connection, BatchTransferRequest request) =>
            throw new NotSupportedException();
        public Task<BatchTransferResult> BatchDownloadAsync(SshConnectionConfig connection, BatchTransferRequest request) =>
            throw new NotSupportedException();
        public Task<(bool Success, List<RemoteDirectoryEntry> Entries, string? ErrorMessage)> ListRemoteDirectoryAsync(
            SshConnectionConfig connection,
            string remotePath,
            bool recursive,
            string? pattern) => throw new NotSupportedException();
        public Task<CommandExecutionResult> ExecuteCommandAsync(SshConnectionConfig connection, CommandExecutionRequest request) =>
            throw new NotSupportedException();
        public Task<DirectorySyncResult> SyncDirectoryAsync(SshConnectionConfig connection, DirectorySyncRequest request) =>
            throw new NotSupportedException();
        public Task<SshHostProfile> CreateHostProfileAsync(
            string name,
            string host,
            int port,
            string username,
            string authMethod,
            string? keyVaultSecretName,
            string description,
            Dictionary<string, string> tags) => throw new NotSupportedException();
        public Task<SshHostProfile?> GetHostProfileAsync(string profileId) =>
            throw new NotSupportedException();
        public Task<(List<SshHostProfile> Profiles, int TotalCount)> ListHostProfilesAsync(
            int pageSize,
            string? pageToken) => throw new NotSupportedException();
        public Task<bool> DeleteHostProfileAsync(string profileId) =>
            throw new NotSupportedException();
    }
}