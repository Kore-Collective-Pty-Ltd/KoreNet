using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Go-Live Service Bus Integration Service.
/// Publishes Go-Live pipeline events to Azure Service Bus topics for cross-system consumption.
/// Each Go-Live section emits start/complete events; critical sections emit additional detail events.
/// Subscribes to feedback events from downstream systems for real-time pipeline monitoring.
/// 
/// Topics:
///   golive.section.start     — Emitted when a section begins execution
///   golive.section.complete  — Emitted when a section completes (success or failure)
///   golive.corridor          — Corridor activation/deactivation events
///   golive.report            — Final Go-Live report broadcast
///   golive.security          — LICK signing and security events
///   golive.monitoring        — Monitoring loop activation events
/// </summary>
public interface IGoLiveServiceBusIntegrationService
{
    /// <summary>
    /// Publishes a section start event to Service Bus.
    /// </summary>
    Task<ServiceBusPublishResult> PublishSectionStartAsync(
        int sectionNumber,
        string sectionName,
        CancellationToken ct = default);

    /// <summary>
    /// Publishes a section complete event to Service Bus.
    /// </summary>
    Task<ServiceBusPublishResult> PublishSectionCompleteAsync(
        int sectionNumber,
        string sectionName,
        bool success,
        Dictionary<string, object>? sectionData = null,
        CancellationToken ct = default);

    /// <summary>
    /// Publishes corridor activation events to Service Bus.
    /// </summary>
    Task<List<ServiceBusPublishResult>> PublishCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default);

    /// <summary>
    /// Publishes the final Go-Live report to Service Bus.
    /// </summary>
    Task<ServiceBusPublishResult> PublishGoLiveReportAsync(
        GoLiveReport report,
        CancellationToken ct = default);

    /// <summary>
    /// Publishes a LICK security event to Service Bus.
    /// </summary>
    Task<ServiceBusPublishResult> PublishLickSecurityEventAsync(
        string eventType,
        int sectionNumber,
        string variant,
        bool success,
        CancellationToken ct = default);

    /// <summary>
    /// Returns the summary of all Service Bus events published during this Go-Live execution.
    /// </summary>
    ServiceBusGoLiveSummary GetPublishSummary();
}

public class GoLiveServiceBusIntegrationService : IGoLiveServiceBusIntegrationService
{
    private readonly IMessageBus _messageBus;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GoLiveServiceBusIntegrationService> _logger;
    private readonly ConcurrentBag<ServiceBusPublishResult> _publishResults = new();

    // Service Bus topic names for Go-Live events
    private const string TopicSectionStart = "golive.section.start";
    private const string TopicSectionComplete = "golive.section.complete";
    private const string TopicCorridor = "golive.corridor";
    private const string TopicReport = "golive.report";
    private const string TopicSecurity = "golive.security";
    private const string TopicMonitoring = "golive.monitoring";

    public GoLiveServiceBusIntegrationService(
        IMessageBus messageBus,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GoLiveServiceBusIntegrationService> logger)
    {
        _messageBus = messageBus;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<ServiceBusPublishResult> PublishSectionStartAsync(
        int sectionNumber,
        string sectionName,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[ServiceBus] Publishing section start: Section {Section} ({Name})",
            sectionNumber, sectionName);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var messageId = $"GL-SEC-{sectionNumber:D2}-START-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var signature = _lickSigner.Sign($"SB:{messageId}:{sectionNumber}:START", ts);

        var message = new
        {
            MessageId = messageId,
            EventType = "GOLIVE_SECTION_START",
            SectionNumber = sectionNumber,
            SectionName = sectionName,
            LickSignature = signature,
            Timestamp = ts,
            EmittedAt = DateTime.UtcNow
        };

        var result = new ServiceBusPublishResult
        {
            Topic = TopicSectionStart,
            MessageId = messageId,
            PublishedAt = DateTime.UtcNow
        };

        try
        {
            await _messageBus.PublishAsync(TopicSectionStart, message);
            result.Success = true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[ServiceBus] Failed to publish section start for Section {Section}", sectionNumber);
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _publishResults.Add(result);

        await _auditTrail.LogAsync("GoLiveServiceBusSectionStart", new
        {
            messageId,
            sectionNumber,
            sectionName,
            success = result.Success,
            topic = TopicSectionStart
        });

        return result;
    }

    public async Task<ServiceBusPublishResult> PublishSectionCompleteAsync(
        int sectionNumber,
        string sectionName,
        bool success,
        Dictionary<string, object>? sectionData = null,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[ServiceBus] Publishing section complete: Section {Section} ({Name}) success={Success}",
            sectionNumber, sectionName, success);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var messageId = $"GL-SEC-{sectionNumber:D2}-COMPLETE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var signature = _lickSigner.Sign($"SB:{messageId}:{sectionNumber}:COMPLETE:{success}", ts);

        var message = new
        {
            MessageId = messageId,
            EventType = "GOLIVE_SECTION_COMPLETE",
            SectionNumber = sectionNumber,
            SectionName = sectionName,
            Success = success,
            SectionData = sectionData ?? new Dictionary<string, object>(),
            LickSignature = signature,
            Timestamp = ts,
            EmittedAt = DateTime.UtcNow
        };

        var result = new ServiceBusPublishResult
        {
            Topic = TopicSectionComplete,
            MessageId = messageId,
            PublishedAt = DateTime.UtcNow
        };

        try
        {
            await _messageBus.PublishAsync(TopicSectionComplete, message);
            result.Success = true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[ServiceBus] Failed to publish section complete for Section {Section}", sectionNumber);
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _publishResults.Add(result);

        await _auditTrail.LogAsync("GoLiveServiceBusSectionComplete", new
        {
            messageId,
            sectionNumber,
            sectionName,
            success,
            topic = TopicSectionComplete
        });

        return result;
    }

    public async Task<List<ServiceBusPublishResult>> PublishCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[ServiceBus] Publishing {Count} corridor activation events", activations.Count);

        var results = new List<ServiceBusPublishResult>();
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        foreach (var activation in activations)
        {
            var messageId = $"GL-CORRIDOR-{activation.Corridor}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var signature = _lickSigner.Sign(
                $"SB:{messageId}:{activation.Corridor}:{activation.ExecutionEnabled}", ts);

            var message = new
            {
                MessageId = messageId,
                EventType = activation.ExecutionEnabled ? "CORRIDOR_ACTIVATED" : "CORRIDOR_BLOCKED",
                Corridor = activation.Corridor,
                ExecutionEnabled = activation.ExecutionEnabled,
                DriftGrade = activation.DriftGrade,
                ParityValidated = activation.ParityValidated,
                SentinelApproved = activation.SentinelApproved,
                BlockReason = activation.BlockReason,
                LickSignature = signature,
                Timestamp = ts,
                EmittedAt = DateTime.UtcNow
            };

            var result = new ServiceBusPublishResult
            {
                Topic = TopicCorridor,
                MessageId = messageId,
                PublishedAt = DateTime.UtcNow
            };

            try
            {
                await _messageBus.PublishAsync(TopicCorridor, message);
                result.Success = true;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[ServiceBus] Failed to publish corridor event for {Corridor}", activation.Corridor);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            results.Add(result);
            _publishResults.Add(result);
        }

        await _auditTrail.LogAsync("GoLiveServiceBusCorridorBroadcast", new
        {
            totalCorridors = activations.Count,
            activated = activations.Count(a => a.ExecutionEnabled),
            published = results.Count(r => r.Success),
            failed = results.Count(r => !r.Success)
        });

        return results;
    }

    public async Task<ServiceBusPublishResult> PublishGoLiveReportAsync(
        GoLiveReport report,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[ServiceBus] Publishing Go-Live report {ReportId}", report.ReportId);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var messageId = $"GL-REPORT-{report.ReportId}";
        var signature = _lickSigner.Sign($"SB:{messageId}:{report.ReportId}:{report.GlobalAutonomyState}", ts);

        var message = new
        {
            MessageId = messageId,
            EventType = "GOLIVE_REPORT_GENERATED",
            ReportId = report.ReportId,
            GlobalAutonomyState = report.GlobalAutonomyState,
            ConnectorsDeployed = report.ConnectorsDeployed.Count,
            CorridorsActivated = report.CorridorsActivated.Count,
            TransactionsRecovered = report.TransactionsRecovered,
            LedgerRepairsExecuted = report.LedgerRepairsExecuted,
            OutstandingIncidents = report.OutstandingIncidents.Count,
            LickSignature = signature,
            Timestamp = ts,
            GeneratedAt = report.GeneratedAt
        };

        var result = new ServiceBusPublishResult
        {
            Topic = TopicReport,
            MessageId = messageId,
            PublishedAt = DateTime.UtcNow
        };

        try
        {
            await _messageBus.PublishAsync(TopicReport, message);
            result.Success = true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[ServiceBus] Failed to publish Go-Live report {ReportId}", report.ReportId);
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _publishResults.Add(result);

        await _auditTrail.LogAsync("GoLiveServiceBusReportPublished", new
        {
            messageId,
            report.ReportId,
            report.GlobalAutonomyState,
            success = result.Success
        });

        return result;
    }

    public async Task<ServiceBusPublishResult> PublishLickSecurityEventAsync(
        string eventType,
        int sectionNumber,
        string variant,
        bool success,
        CancellationToken ct = default)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var messageId = $"GL-LICK-{sectionNumber:D2}-{variant}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

        var message = new
        {
            MessageId = messageId,
            EventType = eventType,
            SectionNumber = sectionNumber,
            Variant = variant,
            Success = success,
            Timestamp = ts,
            EmittedAt = DateTime.UtcNow
        };

        var result = new ServiceBusPublishResult
        {
            Topic = TopicSecurity,
            MessageId = messageId,
            PublishedAt = DateTime.UtcNow
        };

        try
        {
            await _messageBus.PublishSecurityEventAsync(eventType, message);
            result.Success = true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[ServiceBus] Failed to publish LICK security event for Section {Section}", sectionNumber);
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _publishResults.Add(result);

        await _auditTrail.LogAsync("GoLiveServiceBusSecurityEvent", new
        {
            messageId,
            eventType,
            sectionNumber,
            variant,
            success
        });

        return result;
    }

    public ServiceBusGoLiveSummary GetPublishSummary()
    {
        return new ServiceBusGoLiveSummary
        {
            TotalEventsPublished = _publishResults.Count,
            SuccessfulPublishes = _publishResults.Count(r => r.Success),
            FailedPublishes = _publishResults.Count(r => !r.Success),
            PublishResults = _publishResults.ToArray().ToList(),
            TopicsUsed = _publishResults.ToArray().Select(r => r.Topic).Distinct().ToList(),
            CompletedAt = DateTime.UtcNow
        };
    }
}
