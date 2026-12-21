using System.Data;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Azure.Core;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Microsoft.Data.SqlClient;

namespace UmbrellaSnapshotter;

public sealed class SnapshotPersister(IConfiguration configuration, TokenCredential credential)
{
    private static readonly JsonSerializerOptions CompactJson = new() { WriteIndented = false };

    public async Task<PersistenceResult> PersistAsync(
        string snapshotId,
        string correlationId,
        string canonicalPayload,
        string payloadSha256,
        JsonObject signature,
        string acquisitionStatus,
        CancellationToken cancellationToken)
    {
        var persistence = new JsonObject();
        var blob = await PersistBlobAsync(snapshotId, correlationId, canonicalPayload, payloadSha256, signature, acquisitionStatus, cancellationToken);
        persistence["blob"] = blob.Payload;

        var sql = await PersistSqlIndexAsync(snapshotId, correlationId, canonicalPayload, payloadSha256, signature, acquisitionStatus, blob, cancellationToken);
        persistence["sqlIndex"] = sql.Payload;

        var successful = blob.Successful && (!SqlIndexRequired() || sql.Successful);
        persistence["status"] = successful ? "PERSISTED" : "FAILED";
        persistence["persistedAtUtc"] = DateTimeOffset.UtcNow.ToString("O");
        return new PersistenceResult(persistence, successful, blob, sql);
    }

    private bool SqlIndexRequired() => ConfigurationHelper.BooleanValue(configuration, "SNAPSHOT_SQL_INDEX_REQUIRED", true);

    private async Task<BlobPersistenceResult> PersistBlobAsync(
        string snapshotId,
        string correlationId,
        string canonicalPayload,
        string payloadSha256,
        JsonObject signature,
        string acquisitionStatus,
        CancellationToken cancellationToken)
    {
        var output = new JsonObject();
        var connectionString = ConfigurationHelper.FirstNonEmpty(configuration,
            "BLOB_STORAGE_CONNECTION",
            "AZURE_BLOB_CONNECTION_STRING",
            "Azure__Storage__ConnectionString",
            "ConnectionStrings__AzureBlob");
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            output["status"] = "UNCONFIGURED";
            output["error"] = "No blob storage connection string is configured";
            return new BlobPersistenceResult(output, false, null, null, null, null);
        }

        var containerName = ConfigurationHelper.FirstNonEmpty(configuration, "SNAPSHOT_BLOB_CONTAINER") ?? "umbrella-snapshots";
        if (containerName.Length is < 3 or > 63 || containerName.Any(c => !char.IsLower(c) && !char.IsDigit(c) && c != '-'))
            throw new InvalidOperationException("SNAPSHOT_BLOB_CONTAINER is not a valid lowercase Azure blob container name");

        try
        {
            var container = new BlobContainerClient(connectionString, containerName);
            await container.CreateIfNotExistsAsync(PublicAccessType.None, cancellationToken: cancellationToken);
            var capturedDate = DateTimeOffset.UtcNow;
            var prefix = $"snapshots/{capturedDate:yyyy}/{capturedDate:MM}/{capturedDate:dd}/{snapshotId}";
            var payloadPath = prefix + ".payload.json";
            var signaturePath = prefix + ".signature.json";
            var manifestPath = prefix + ".manifest.json";

            var payloadHeaders = new BlobHttpHeaders { ContentType = "application/json; charset=utf-8" };
            var metadata = new Dictionary<string, string>
            {
                ["snapshotid"] = snapshotId,
                ["correlationid"] = correlationId,
                ["payloadsha256"] = payloadSha256,
                ["source"] = "umbrella-snapshotter"
            };

            var payloadBlob = container.GetBlobClient(payloadPath);
            await using (var payloadStream = new MemoryStream(Encoding.UTF8.GetBytes(canonicalPayload)))
            {
                await payloadBlob.UploadAsync(payloadStream, new BlobUploadOptions
                {
                    HttpHeaders = payloadHeaders,
                    Metadata = metadata,
                    Conditions = new BlobRequestConditions { IfNoneMatch = Azure.ETag.All }
                }, cancellationToken);
            }

            var signatureJson = signature.ToJsonString(CompactJson);
            var signatureBlob = container.GetBlobClient(signaturePath);
            await using (var signatureStream = new MemoryStream(Encoding.UTF8.GetBytes(signatureJson)))
            {
                await signatureBlob.UploadAsync(signatureStream, new BlobUploadOptions
                {
                    HttpHeaders = payloadHeaders,
                    Metadata = metadata,
                    Conditions = new BlobRequestConditions { IfNoneMatch = Azure.ETag.All }
                }, cancellationToken);
            }

            var downloadedHash = CanonicalJson.Sha256Hex(await DownloadStringAsync(payloadBlob, cancellationToken));
            if (!string.Equals(downloadedHash, payloadSha256, StringComparison.Ordinal))
                throw new InvalidOperationException("Blob payload read-back hash does not match the signed payload hash");

            var accountName = payloadBlob.AccountName;
            output["status"] = "PERSISTED";
            output["container"] = containerName;
            output["accountName"] = accountName;
            output["payloadPath"] = payloadPath;
            output["signaturePath"] = signaturePath;
            output["manifestPath"] = manifestPath;
            output["payloadUri"] = payloadBlob.Uri.ToString();
            output["signatureUri"] = signatureBlob.Uri.ToString();
            output["payloadBytes"] = Encoding.UTF8.GetByteCount(canonicalPayload);
            output["readBackVerification"] = "SHA256_MATCH";

            var manifest = new JsonObject
            {
                ["schema"] = "korenet.umbrella.snapshot-manifest/v1",
                ["snapshotId"] = snapshotId,
                ["correlationId"] = correlationId,
                ["payloadSha256"] = payloadSha256,
                ["acquisitionStatus"] = acquisitionStatus,
                ["signature"] = signature.DeepClone(),
                ["persistence"] = new JsonObject
                {
                    ["container"] = containerName,
                    ["payloadPath"] = payloadPath,
                    ["signaturePath"] = signaturePath,
                    ["payloadUri"] = payloadBlob.Uri.ToString(),
                    ["signatureUri"] = signatureBlob.Uri.ToString(),
                    ["readBackVerification"] = "SHA256_MATCH"
                },
                ["manifestWrittenAtUtc"] = DateTimeOffset.UtcNow.ToString("O")
            };
            var manifestJson = manifest.ToJsonString(CompactJson);
            var manifestBlob = container.GetBlobClient(manifestPath);
            await using (var manifestStream = new MemoryStream(Encoding.UTF8.GetBytes(manifestJson)))
            {
                await manifestBlob.UploadAsync(manifestStream, new BlobUploadOptions
                {
                    HttpHeaders = payloadHeaders,
                    Metadata = metadata,
                    Conditions = new BlobRequestConditions { IfNoneMatch = Azure.ETag.All }
                }, cancellationToken);
            }

            var latestBlob = container.GetBlobClient("latest/manifest.json");
            await using (var latestStream = new MemoryStream(Encoding.UTF8.GetBytes(manifestJson)))
            {
                await latestBlob.UploadAsync(latestStream, overwrite: true, cancellationToken);
            }
            await latestBlob.SetHttpHeadersAsync(payloadHeaders, cancellationToken: cancellationToken);
            await latestBlob.SetMetadataAsync(metadata, cancellationToken: cancellationToken);
            output["latestPointer"] = latestBlob.Uri.ToString();
            return new BlobPersistenceResult(output, true, containerName, payloadPath, signaturePath, manifestPath);
        }
        catch (Exception error) when (error is Azure.RequestFailedException or InvalidOperationException or ArgumentException or IOException or TaskCanceledException)
        {
            output["status"] = "FAILED";
            output["errorType"] = error.GetType().Name;
            output["error"] = error is Azure.RequestFailedException requestFailed
                ? $"Blob storage request failed with status {requestFailed.Status}"
                : "Blob persistence failed";
            return new BlobPersistenceResult(output, false, null, null, null, null);
        }
    }

    private async Task<SqlPersistenceResult> PersistSqlIndexAsync(
        string snapshotId,
        string correlationId,
        string canonicalPayload,
        string payloadSha256,
        JsonObject signature,
        string acquisitionStatus,
        BlobPersistenceResult blob,
        CancellationToken cancellationToken)
    {
        var output = new JsonObject();
        var connectionString = ConfigurationHelper.FirstNonEmpty(configuration,
            "SNAPSHOT_SQL_CONNECTION_STRING",
            "FABRIC_DB_CONNECTION_STRING",
            "ConnectionStrings__FabricSqlDb",
            "ConnectionStrings__FabricDb",
            "KORENET_SQL_CONNECTION_STRING",
            "ConnectionStrings__DefaultConnection");
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            output["status"] = "UNCONFIGURED";
            output["error"] = "No SQL connection string is configured";
            return new SqlPersistenceResult(output, false);
        }
        if (!blob.Successful)
        {
            output["status"] = "SKIPPED";
            output["error"] = "Blob persistence did not complete";
            return new SqlPersistenceResult(output, false);
        }

        try
        {
            await using var connection = await SqlConnectionFactory.OpenAsync(connectionString, credential, cancellationToken);
            await EnsureSchemaAsync(connection, cancellationToken);

            const string insertSql = """
                INSERT INTO [umbrella].[snapshot_records]
                    ([snapshot_id], [captured_at_utc], [correlation_id], [acquisition_status], [payload_sha256],
                     [signature_algorithm], [signature_key_id], [signature], [payload_json],
                     [payload_blob_path], [signature_blob_path], [manifest_blob_path])
                VALUES
                    (@snapshotId, SYSUTCDATETIME(), @correlationId, @acquisitionStatus, @payloadSha256,
                     @signatureAlgorithm, @signatureKeyId, @signature, @payloadJson,
                     @payloadBlobPath, @signatureBlobPath, @manifestBlobPath)
                """;
            await using (var command = new SqlCommand(insertSql, connection) { CommandTimeout = 30 })
            {
                command.Parameters.AddWithValue("@snapshotId", snapshotId);
                command.Parameters.AddWithValue("@correlationId", correlationId);
                command.Parameters.AddWithValue("@acquisitionStatus", acquisitionStatus);
                command.Parameters.AddWithValue("@payloadSha256", payloadSha256);
                command.Parameters.AddWithValue("@signatureAlgorithm", signature["algorithm"]?.GetValue<string>() ?? "RS256");
                command.Parameters.AddWithValue("@signatureKeyId", signature["keyId"]?.GetValue<string>() ?? string.Empty);
                command.Parameters.AddWithValue("@signature", signature["signature"]?.GetValue<string>() ?? string.Empty);
                command.Parameters.AddWithValue("@payloadJson", canonicalPayload);
                command.Parameters.AddWithValue("@payloadBlobPath", blob.PayloadPath ?? string.Empty);
                command.Parameters.AddWithValue("@signatureBlobPath", blob.SignaturePath ?? string.Empty);
                command.Parameters.AddWithValue("@manifestBlobPath", blob.ManifestPath ?? string.Empty);
                await command.ExecuteNonQueryAsync(cancellationToken);
            }

            const string verifySql = "SELECT COUNT(*) FROM [umbrella].[snapshot_records] WHERE [snapshot_id] = @snapshotId AND [payload_sha256] = @payloadSha256";
            await using var verify = new SqlCommand(verifySql, connection) { CommandTimeout = 10 };
            verify.Parameters.AddWithValue("@snapshotId", snapshotId);
            verify.Parameters.AddWithValue("@payloadSha256", payloadSha256);
            var matches = Convert.ToInt32(await verify.ExecuteScalarAsync(cancellationToken));
            if (matches != 1) throw new InvalidOperationException("SQL snapshot index read-back verification failed");

            output["status"] = "PERSISTED";
            output["schema"] = "umbrella";
            output["table"] = "snapshot_records";
            output["readBackVerification"] = "SNAPSHOT_ID_AND_HASH_MATCH";
            return new SqlPersistenceResult(output, true);
        }
        catch (Exception error) when (error is SqlException or InvalidOperationException or ArgumentException or TaskCanceledException)
        {
            output["status"] = "FAILED";
            output["errorType"] = error.GetType().Name;
            output["error"] = error is SqlException sql ? SqlConnectionFactory.PublicError(sql) : "SQL index persistence failed";
            return new SqlPersistenceResult(output, false);
        }
    }

    private static async Task EnsureSchemaAsync(SqlConnection connection, CancellationToken cancellationToken)
    {
        const string schemaSql = """
            IF SCHEMA_ID(N'umbrella') IS NULL EXEC(N'CREATE SCHEMA [umbrella]');
            IF OBJECT_ID(N'[umbrella].[snapshot_records]', N'U') IS NULL
            BEGIN
                CREATE TABLE [umbrella].[snapshot_records]
                (
                    [id] bigint IDENTITY(1,1) NOT NULL CONSTRAINT [PK_snapshot_records] PRIMARY KEY,
                    [snapshot_id] nvarchar(80) NOT NULL,
                    [captured_at_utc] datetimeoffset(7) NOT NULL,
                    [correlation_id] nvarchar(80) NOT NULL,
                    [acquisition_status] nvarchar(32) NOT NULL,
                    [payload_sha256] char(64) NOT NULL,
                    [signature_algorithm] nvarchar(32) NOT NULL,
                    [signature_key_id] nvarchar(1024) NOT NULL,
                    [signature] nvarchar(max) NOT NULL,
                    [payload_json] nvarchar(max) NOT NULL,
                    [payload_blob_path] nvarchar(1024) NOT NULL,
                    [signature_blob_path] nvarchar(1024) NOT NULL,
                    [manifest_blob_path] nvarchar(1024) NOT NULL,
                    [created_at_utc] datetimeoffset(7) NOT NULL CONSTRAINT [DF_snapshot_records_created_at] DEFAULT SYSUTCDATETIME()
                );
            END;
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE [name] = N'UX_snapshot_records_snapshot_id' AND [object_id] = OBJECT_ID(N'[umbrella].[snapshot_records]'))
                CREATE UNIQUE NONCLUSTERED INDEX [UX_snapshot_records_snapshot_id] ON [umbrella].[snapshot_records]([snapshot_id]);
            """;
        // Replicas and the CronJob can start together. Serialize the idempotent DDL so a cold-start
        // race cannot turn one otherwise-valid first cycle into a readiness failure.
        await using (var lockCommand = new SqlCommand("sp_getapplock", connection)
        {
            CommandType = CommandType.StoredProcedure,
            CommandTimeout = 25
        })
        {
            lockCommand.Parameters.AddWithValue("@Resource", "umbrella-snapshotter-schema-v1");
            lockCommand.Parameters.AddWithValue("@LockMode", "Exclusive");
            lockCommand.Parameters.AddWithValue("@LockOwner", "Session");
            lockCommand.Parameters.AddWithValue("@LockTimeout", 20000);
            var result = new SqlParameter("@Result", SqlDbType.Int) { Direction = ParameterDirection.ReturnValue };
            lockCommand.Parameters.Add(result);
            await lockCommand.ExecuteNonQueryAsync(cancellationToken);
            if ((int)(result.Value ?? -999) < 0)
                throw new InvalidOperationException("Could not acquire the SQL schema migration application lock");
        }

        try
        {
            await using var command = new SqlCommand(schemaSql, connection) { CommandTimeout = 30 };
            await command.ExecuteNonQueryAsync(cancellationToken);
        }
        finally
        {
            await using var release = new SqlCommand("sp_releaseapplock", connection)
            {
                CommandType = CommandType.StoredProcedure,
                CommandTimeout = 10
            };
            release.Parameters.AddWithValue("@Resource", "umbrella-snapshotter-schema-v1");
            release.Parameters.AddWithValue("@LockOwner", "Session");
            try { await release.ExecuteNonQueryAsync(cancellationToken); }
            catch (SqlException) { /* The lock is automatically released when the session closes. */ }
        }
    }

    private static async Task<string> DownloadStringAsync(BlobClient blob, CancellationToken cancellationToken)
    {
        var response = await blob.DownloadContentAsync(cancellationToken);
        return response.Value.Content.ToString();
    }
}

public sealed record PersistenceResult(JsonObject Payload, bool Successful, BlobPersistenceResult Blob, SqlPersistenceResult Sql);
public sealed record BlobPersistenceResult(JsonObject Payload, bool Successful, string? Container, string? PayloadPath, string? SignaturePath, string? ManifestPath);
public sealed record SqlPersistenceResult(JsonObject Payload, bool Successful);
