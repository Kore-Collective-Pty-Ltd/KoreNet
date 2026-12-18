using Dapper;
using KoreNet.API.Data;
using Microsoft.Data.SqlClient;

namespace KoreNet.API.Services.Wise;

/// <summary>Azure SQL store for Wise webhook receipts (<c>dbo.wise_webhook_receipt</c>).</summary>
public sealed class SqlWiseWebhookReceiptStore : IWiseWebhookReceiptStore
{
    private const string Columns = @"id AS Id, delivery_id AS DeliveryId, payload_sha256 AS PayloadSha256,
        signature_verified AS SignatureVerified, is_test AS IsTest, event_type AS EventType,
        subscription_id AS SubscriptionId, schema_version AS SchemaVersion, profile_id AS ProfileId,
        resource_type AS ResourceType, resource_id AS ResourceId, provider_status AS ProviderStatus,
        occurred_at AS OccurredAt, sent_at AS SentAt, raw_body AS RawBody, received_at AS ReceivedAt,
        status AS Status, status_reason AS StatusReason, ingress_reason AS IngressReason, correlation_id AS CorrelationId,
        target_state AS TargetState, attempts AS Attempts";

    private static readonly string OutputColumns = string.Join(", ",
        Columns.Split(',').Select(c => "inserted." + c.Trim()));

    private const string Schema = @"
IF OBJECT_ID(N'dbo.wise_webhook_receipt', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.wise_webhook_receipt (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        delivery_id NVARCHAR(100) NULL,
        payload_sha256 CHAR(64) NOT NULL,
        signature_verified BIT NOT NULL,
        is_test BIT NOT NULL,
        event_type NVARCHAR(100) NULL,
        subscription_id NVARCHAR(100) NULL,
        schema_version NVARCHAR(20) NULL,
        profile_id NVARCHAR(50) NULL,
        resource_type NVARCHAR(50) NULL,
        resource_id NVARCHAR(100) NULL,
        provider_status NVARCHAR(60) NULL,
        occurred_at DATETIMEOFFSET NULL,
        sent_at DATETIMEOFFSET NULL,
        raw_body NVARCHAR(MAX) NOT NULL,
        received_at DATETIMEOFFSET NOT NULL,
        status NVARCHAR(30) NOT NULL,
        status_reason NVARCHAR(400) NULL,
        ingress_reason NVARCHAR(100) NULL,
        correlation_id NVARCHAR(100) NULL,
        target_state NVARCHAR(40) NULL,
        attempts INT NOT NULL DEFAULT 0,
        claimed_at DATETIMEOFFSET NULL,
        processed_at DATETIMEOFFSET NULL
    );
    CREATE UNIQUE INDEX ux_wise_webhook_receipt_verified_sha
        ON dbo.wise_webhook_receipt (payload_sha256) WHERE signature_verified = 1;
    CREATE INDEX ix_wise_webhook_receipt_status ON dbo.wise_webhook_receipt (status, received_at);
    CREATE INDEX ix_wise_webhook_receipt_resource ON dbo.wise_webhook_receipt (resource_type, resource_id, status);
END;
IF COL_LENGTH(N'dbo.wise_webhook_receipt', N'ingress_reason') IS NULL
    ALTER TABLE dbo.wise_webhook_receipt ADD ingress_reason NVARCHAR(100) NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_wise_webhook_receipt_delivery'
               AND object_id = OBJECT_ID(N'dbo.wise_webhook_receipt'))
    CREATE INDEX ix_wise_webhook_receipt_delivery ON dbo.wise_webhook_receipt (delivery_id);";

    private readonly IDbConnectionSource _db;
    private readonly ILogger<SqlWiseWebhookReceiptStore> _logger;
    private static volatile bool _schemaReady;

    public SqlWiseWebhookReceiptStore(IDbConnectionSource db, ILogger<SqlWiseWebhookReceiptStore> logger)
    {
        _db = db;
        _logger = logger;
    }

    public async Task<WiseWebhookRecordResult> RecordAsync(WiseWebhookReceipt r, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        try
        {
            await conn.ExecuteAsync(new CommandDefinition(@"
INSERT INTO dbo.wise_webhook_receipt
 (id, delivery_id, payload_sha256, signature_verified, is_test, event_type, subscription_id, schema_version,
  profile_id, resource_type, resource_id, provider_status, occurred_at, sent_at, raw_body, received_at,
  status, status_reason, ingress_reason, attempts)
SELECT
  @Id, @DeliveryId, @PayloadSha256, @SignatureVerified, @IsTest, @EventType, @SubscriptionId, @SchemaVersion,
  @ProfileId, @ResourceType, @ResourceId, @ProviderStatus, @OccurredAt, @SentAt, @RawBody, @ReceivedAt,
  @Status, @StatusReason,
  COALESCE(@IngressReason, CASE WHEN @DeliveryId IS NOT NULL AND EXISTS (
      SELECT 1 FROM dbo.wise_webhook_receipt WITH (UPDLOCK, HOLDLOCK)
      WHERE delivery_id = @DeliveryId AND signature_verified = 1 AND payload_sha256 <> @PayloadSha256)
    THEN 'DELIVERY_ID_CONFLICT' END),
  0", r, cancellationToken: ct));
            return new WiseWebhookRecordResult(false, r.Id, r.Status);
        }
        catch (SqlException ex) when (r.SignatureVerified && ex.Number is 2601 or 2627)
        {
            var existing = await conn.QueryFirstAsync<(Guid Id, string Status)>(new CommandDefinition(
                "SELECT id AS Id, status AS Status FROM dbo.wise_webhook_receipt WHERE payload_sha256 = @Sha AND signature_verified = 1",
                new { Sha = r.PayloadSha256 }, cancellationToken: ct));
            return new WiseWebhookRecordResult(true, existing.Id, existing.Status);
        }
    }

    public async Task<IReadOnlyList<WiseWebhookReceipt>> ClaimPendingAsync(int max, TimeSpan staleClaim, CancellationToken ct = default)
    {
        // Claims are serialized by an app lock, and a resource with an in-flight receipt is skipped,
        // so two replicas never apply events for the same transfer concurrently (ordering check stays valid).
        // Every monolith replica can host this worker, so contention is normal. Use a zero-timeout
        // app-lock attempt and return no rows rather than queueing a lock convoy or throwing.
        await using var conn = await OpenAsync(ct);
        await using var tx = await conn.BeginTransactionAsync(ct);
        var rows = await conn.QueryAsync<WiseWebhookReceipt>(new CommandDefinition($@"
DECLARE @lock INT;
EXEC @lock = sp_getapplock @Resource = N'wise_webhook_receipt_claim', @LockMode = 'Exclusive',
    @LockOwner = 'Transaction', @LockTimeout = 0;
IF @lock < 0 RETURN; -- Another replica is claiming receipts; skip this pass.

DECLARE @cutoff DATETIMEOFFSET = DATEADD(SECOND, -@StaleSeconds, SYSDATETIMEOFFSET());
DECLARE @ids TABLE (id UNIQUEIDENTIFIER PRIMARY KEY);

INSERT INTO @ids (id)
SELECT TOP (@Max) c.id FROM (
    SELECT r.id, r.received_at,
           ROW_NUMBER() OVER (
               PARTITION BY ISNULL(r.resource_type, N''), ISNULL(r.resource_id, CONVERT(NVARCHAR(36), r.id))
               ORDER BY r.received_at) AS rn
    FROM dbo.wise_webhook_receipt r
    WHERE r.signature_verified = 1
      AND (r.status = 'RECEIVED' OR (r.status = 'PROCESSING' AND r.claimed_at < @cutoff))
      AND NOT EXISTS (
          SELECT 1 FROM dbo.wise_webhook_receipt p
          WHERE p.resource_type = r.resource_type AND p.resource_id = r.resource_id
            AND p.id <> r.id AND p.status = 'PROCESSING' AND p.claimed_at >= @cutoff)
) c
WHERE c.rn = 1
ORDER BY c.received_at;

UPDATE w SET status = 'PROCESSING', claimed_at = SYSDATETIMEOFFSET(), attempts = attempts + 1
OUTPUT {OutputColumns}
FROM dbo.wise_webhook_receipt w
JOIN @ids i ON i.id = w.id;",
            new { Max = max, StaleSeconds = (int)staleClaim.TotalSeconds }, tx, cancellationToken: ct));
        var claimed = rows.ToList();
        await tx.CommitAsync(ct);
        return claimed;
    }

    public async Task CompleteAsync(Guid id, string status, string? reason, string? correlationId, string? targetState, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await conn.ExecuteAsync(new CommandDefinition(@"
UPDATE dbo.wise_webhook_receipt
SET status = @Status, status_reason = @Reason, correlation_id = @CorrelationId, target_state = @TargetState,
    processed_at = SYSDATETIMEOFFSET()
WHERE id = @Id", new { Id = id, Status = status, Reason = reason, CorrelationId = correlationId, TargetState = targetState },
            cancellationToken: ct));
    }

    public async Task ReleaseAsync(Guid id, string reason, int maxAttempts, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await conn.ExecuteAsync(new CommandDefinition(@"
UPDATE dbo.wise_webhook_receipt
SET status = CASE WHEN attempts >= @Max THEN 'FAILED' ELSE 'RECEIVED' END,
    status_reason = @Reason, claimed_at = NULL
WHERE id = @Id", new { Id = id, Reason = reason, Max = maxAttempts }, cancellationToken: ct));
    }

    public async Task<DateTimeOffset?> LatestAppliedOccurredAtAsync(string resourceType, string resourceId, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        return await conn.ExecuteScalarAsync<DateTimeOffset?>(new CommandDefinition(@"
SELECT MAX(occurred_at) FROM dbo.wise_webhook_receipt
WHERE resource_type = @Type AND resource_id = @Id AND status = 'APPLIED'",
            new { Type = resourceType, Id = resourceId }, cancellationToken: ct));
    }

    private async Task<System.Data.Common.DbConnection> OpenAsync(CancellationToken ct)
    {
        var conn = await _db.OpenConnectionAsync(cancellationToken: ct);
        if (_schemaReady) return conn;
        try
        {
            await conn.ExecuteAsync(new CommandDefinition(Schema, cancellationToken: ct));
            _schemaReady = true;
            _logger.LogDebug("dbo.wise_webhook_receipt schema ensured");
            return conn;
        }
        catch
        {
            await conn.DisposeAsync();
            throw;
        }
    }
}
