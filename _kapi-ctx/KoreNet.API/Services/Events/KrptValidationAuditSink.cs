using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;
using System.Text.Json;

namespace KoreNet.API.Messaging;

public sealed class KrptValidationAuditSink(
    IEventPublisher publisher, ITeamsNotificationService teams, IConfiguration configuration,
    ILogger<KrptValidationAuditSink> logger) : IKrptSchemaValidationAuditSink,
    IKrptConfigDriftAuditSink, IKrptCryptoVerifyAuditSink, IKrptSloBreachAuditSink, IKrptReconAuditSink,
    IKrptLatencyBreachAuditSink, IKrptErrorRateAuditSink, IKrptRetentionAuditSink, IKrptRecoveryAuditSink,
    IKrptDuplicateEventAuditSink, IKrptMetricAuditSink
{
    public async Task PublishAsync(KrptMetricAudit audit, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            deadline.Token.ThrowIfCancellationRequested();
            if (audit.Metric is not { } metric)
            {
                await PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId,
                    audit.TriggerId, audit.Status, deadline.Token).WaitAsync(deadline.Token);
                deadline.Token.ThrowIfCancellationRequested();
                return;
            }
            if (audit.TriggerId != KrptMetricHandler.Id || audit.EventType != "krpt.metric.completed" ||
                audit.Status != "SUPPLIED_METRIC_RECORDED" ||
                metric.Samples is not { Count: > 0 and <= KrptMetricHandler.MaxSamples })
                throw new InvalidOperationException("Invalid metric publication contract.");

            await PublishAsync("krpt.metric.publication.started", audit.CorrelationId, audit.CausationId,
                audit.TriggerId, "PUBLISHING_SUPPLIED_METRIC", deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
            const int chunkSize = 100;
            var sampleCount = metric.Samples.Count;
            var batchCount = (sampleCount + chunkSize - 1) / chunkSize;
            for (var batchIndex = 0; batchIndex < batchCount; batchIndex++)
            {
                deadline.Token.ThrowIfCancellationRequested();
                var samples = metric.Samples.Skip(batchIndex * chunkSize).Take(chunkSize).ToArray();
                await publisher.PublishAsync("sentinel-events", new
                {
                    eventType = "krpt.metric.samples", correlationId = audit.CorrelationId,
                    causationId = audit.CausationId, timestampUtc = audit.TimestampUtc,
                    source = "krpt-supplied-evidence-validation", severity = "LOW", triggerId = audit.TriggerId,
                    status = "SUPPLIED_METRIC_CHUNK", schemaVersion = "1.0.0",
                    auditClassification = "OPERATIONAL", dataClassification = "INTERNAL",
                    batchIndex, batchCount, sampleCount, metric = metric with { Samples = samples },
                }, deadline.Token).WaitAsync(deadline.Token);
                deadline.Token.ThrowIfCancellationRequested();
            }
            await PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId,
                audit.TriggerId, audit.Status, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (Exception)
        {
            using var failureDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await PublishAsync("krpt.metric.failed", audit.CorrelationId, audit.CausationId,
                    audit.TriggerId, ct.IsCancellationRequested ? "CANCELLED" : "METRIC_PUBLICATION_FAILED",
                    failureDeadline.Token).WaitAsync(failureDeadline.Token);
            }
            catch (Exception)
            {
                TryLog(LogLevel.Error, new
                {
                    eventType = "krpt.metric.failure-audit.failed", correlationId = audit.CorrelationId,
                    causationId = audit.CausationId, timestampUtc = DateTimeOffset.UtcNow,
                    source = "krpt-supplied-evidence-validation", severity = "HIGH", triggerId = audit.TriggerId,
                    status = "METRIC_FAILURE_AUDIT_DELIVERY_FAILED",
                });
            }
            if (ct.IsCancellationRequested)
                throw new OperationCanceledException("Metric publication cancelled.", ct);
            throw new InvalidOperationException("Metric publication or lifecycle delivery failed.");
        }
    }

    public Task PublishAsync(KrptDuplicateEventAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptRetentionAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptRecoveryAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptLatencyBreachAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptErrorRateAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptReconAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);
    public Task PublishAsync(KrptCryptoVerifyAudit audit, CancellationToken ct) =>
        PublishCoreAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct, audit);
    public Task PublishAsync(KrptSloBreachAudit audit, CancellationToken ct) =>
        PublishAsync(audit.EventType, audit.CorrelationId, audit.CausationId, audit.TriggerId, audit.Status, ct);

    public IKrptCryptoVerifyAuditSink BindCryptoEnvelope(KrptEnvelope envelope) =>
        new BoundCryptoAuditSink(this, envelope with { EvidenceReferences = envelope.EvidenceReferences.ToArray() });

    public IKrptSchemaValidationAuditSink BindSchemaEnvelope(KrptEnvelope envelope) =>
        new BoundSchemaAuditSink(this, envelope with { EvidenceReferences = envelope.EvidenceReferences.ToArray() });

    private sealed class BoundSchemaAuditSink(KrptValidationAuditSink sink, KrptEnvelope envelope) : IKrptSchemaValidationAuditSink
    {
        public Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct) =>
            sink.PublishCoreAsync(audit.EventType, audit.CorrelationId, audit.CausationId,
                audit.TriggerId, audit.Status, ct, schemaEnvelope: envelope);
    }

    private sealed class BoundCryptoAuditSink(KrptValidationAuditSink sink, KrptEnvelope envelope) : IKrptCryptoVerifyAuditSink
    {
        public Task PublishAsync(KrptCryptoVerifyAudit audit, CancellationToken ct) =>
            sink.PublishCoreAsync(audit.EventType, audit.CorrelationId, audit.CausationId,
                audit.TriggerId, audit.Status, ct, audit, envelope);
    }

    public Task PublishAsync(string eventType, string? correlationId, string? causationId,
        string triggerId, string status, CancellationToken ct) =>
        PublishCoreAsync(eventType, correlationId, causationId, triggerId, status, ct);

    private async Task PublishCoreAsync(string eventType, string? correlationId, string? causationId,
        string triggerId, string status, CancellationToken ct,
        KrptCryptoVerifyAudit? cryptoAudit = null, KrptEnvelope? cryptoEnvelope = null,
        KrptEnvelope? schemaEnvelope = null)
    {
        ct.ThrowIfCancellationRequested();
        var failure = !eventType.EndsWith(".started", StringComparison.Ordinal) &&
            !eventType.EndsWith(".completed", StringComparison.Ordinal);
        failure |= status is "SUPPLIED_DIVERGENCE" or "BREACH_SUPPORTED" ||
            (triggerId == KrptCryptoSignatureFailureHandler.Id && status == "VERIFIER_SIGNATURE_FAILURE_RECORDED");
        var crypto = cryptoAudit is null ? null : new
        {
            krptId = cryptoAudit.KrptId, organizationId = cryptoEnvelope?.OrganizationId,
            entityId = cryptoEnvelope?.EntityId, evidenceReferences = cryptoEnvelope?.EvidenceReferences,
            idempotencyKey = cryptoEnvelope?.IdempotencyKey, sourceEventId = cryptoEnvelope?.SourceEventId,
            createdAt = cryptoEnvelope?.CreatedAt, auditClassification = cryptoEnvelope?.AuditClassification,
            dataClassification = cryptoEnvelope?.DataClassification,
        };
        var payload = new
        {
            eventType, correlationId, causationId, timestampUtc = cryptoAudit?.TimestampUtc ?? DateTimeOffset.UtcNow,
            source = "krpt-supplied-evidence-validation", severity = failure ? "HIGH" : "INFO", triggerId, status,
            crypto,
            schema = schemaEnvelope is null ? null : new
            {
                organizationId = schemaEnvelope.OrganizationId, entityId = schemaEnvelope.EntityId,
                krptId = schemaEnvelope.KrptId, idempotencyKey = schemaEnvelope.IdempotencyKey,
                sourceEventId = schemaEnvelope.SourceEventId, createdAt = schemaEnvelope.CreatedAt,
                auditClassification = schemaEnvelope.AuditClassification,
                dataClassification = schemaEnvelope.DataClassification,
            },
        };
        var loggingFailed = !TryLog(LogLevel.Information, payload);
        if (loggingFailed)
        {
            failure = true;
            payload = payload with
            {
                eventType = "krpt.validation.failed", status = "LOGGING_FAILED", severity = "HIGH",
            };
        }
        var channel = configuration["Krpt:Validation:TeamsChannelId"];
        if (string.IsNullOrWhiteSpace(channel))
        {
            await publisher.PublishAsync("korenet-infrastructure-errors", new
            {
                eventType = "krpt.validation.delivery.failed", correlationId, causationId,
                timestampUtc = DateTimeOffset.UtcNow, source = "krpt-supplied-evidence-validation",
                severity = "HIGH", triggerId, status = "TEAMS_CHANNEL_UNCONFIGURED",
                crypto,
            }, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            throw new InvalidOperationException("Krpt:Validation:TeamsChannelId is required.");
        }
        var busFailed = false;
        var teamsFailed = false;
        try
        {
            await publisher.PublishAsync(failure ? "korenet-infrastructure-errors" : "sentinel-events", payload, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            busFailed = true;
        }
        if (failure || busFailed)
        {
            try
            {
                teamsFailed = !await teams.SendAlertAsync(new TeamsAlert(channel, "KRPT_VALIDATION", "HIGH",
                    "KRPT validation requires attention", busFailed ? "AUDIT_PUBLICATION_FAILED" : payload.status,
                    "krpt-supplied-evidence-validation", DateTime.UtcNow,
                    new Dictionary<string, string>
                    {
                        ["correlationId"] = correlationId ?? "unavailable", ["triggerId"] = triggerId,
                        ["causationId"] = causationId ?? "unavailable", ["krptId"] = cryptoAudit?.KrptId ?? "unavailable",
                    }))
                    .WaitAsync(ct);
                ct.ThrowIfCancellationRequested();
            }
            catch (Exception error) when (error is not OperationCanceledException)
            {
                teamsFailed = true;
            }
        }
        ct.ThrowIfCancellationRequested();
        if (!busFailed && !teamsFailed && !loggingFailed) return;
        var delivery = new
        {
            eventType = "krpt.validation.delivery.failed", correlationId, causationId,
            timestampUtc = DateTimeOffset.UtcNow, source = "krpt-supplied-evidence-validation", severity = "HIGH",
            triggerId, busFailed, teamsFailed, loggingFailed,
            crypto,
        };
        TryLog(LogLevel.Error, delivery);
        try
        {
            await publisher.PublishAsync("korenet-infrastructure-errors", delivery, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            TryLog(LogLevel.Error, delivery);
        }
        throw new InvalidOperationException("KRPT validation audit or alert delivery failed.");
    }

    private bool TryLog(LogLevel level, object payload)
    {
        try
        {
            logger.Log(level, "{KrptValidationAudit}", JsonSerializer.Serialize(payload));
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}