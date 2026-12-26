using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Go-Live Cross-Validation Service.
/// Orchestrates LICK, UV, Service Bus, and Graph API integrations across all 16 Go-Live sections.
/// Provides a single entry point for the GoLiveOrchestrator to emit events, sign sections,
/// publish to Service Bus, and send Graph API notifications at each pipeline stage.
/// </summary>
public interface IGoLiveCrossValidationService
{
    /// <summary>
    /// Called before each section executes. Emits UV start event and publishes to Service Bus.
    /// </summary>
    Task OnSectionStartAsync(int sectionNumber, string sectionName, CancellationToken ct = default);

    /// <summary>
    /// Called after each section completes. Signs with LICK, emits UV complete event,
    /// publishes to Service Bus, and sends Graph API notification on failure.
    /// </summary>
    Task OnSectionCompleteAsync(
        int sectionNumber,
        string sectionName,
        bool success,
        Dictionary<string, object>? sectionData = null,
        CancellationToken ct = default);

    /// <summary>
    /// Called after corridor activation (Section 13). Broadcasts to UV, Service Bus, and Graph API.
    /// </summary>
    Task OnCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default);

    /// <summary>
    /// Called after the final report is generated (Section 16).
    /// Generates LICK variant matrix, broadcasts via UV and Service Bus, sends Graph API report email.
    /// </summary>
    Task<GoLiveCrossValidationResult> OnReportGeneratedAsync(
        GoLiveReport report,
        CancellationToken ct = default);

    /// <summary>
    /// Called at the start of the Go-Live pipeline. Sends Graph API start notification.
    /// </summary>
    Task OnPipelineStartAsync(CancellationToken ct = default);
}

public class GoLiveCrossValidationService : IGoLiveCrossValidationService
{
    private readonly IGoLiveLickIntegrationService _lickService;
    private readonly IGoLiveUvIntegrationService _uvService;
    private readonly IGoLiveServiceBusIntegrationService _serviceBusService;
    private readonly IGoLiveGraphApiIntegrationService _graphApiService;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GoLiveCrossValidationService> _logger;

    public GoLiveCrossValidationService(
        IGoLiveLickIntegrationService lickService,
        IGoLiveUvIntegrationService uvService,
        IGoLiveServiceBusIntegrationService serviceBusService,
        IGoLiveGraphApiIntegrationService graphApiService,
        IAuditTrail auditTrail,
        ILogger<GoLiveCrossValidationService> logger)
    {
        _lickService = lickService;
        _uvService = uvService;
        _serviceBusService = serviceBusService;
        _graphApiService = graphApiService;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task OnPipelineStartAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Pipeline starting — sending start notification via Graph API");

        var notification = await _graphApiService.NotifyGoLiveStartAsync(ct);
        EnsureGraphNotification(notification, "Graph API start notification");

        await _auditTrail.LogAsync("GoLiveCrossValidationPipelineStart", new
        {
            timestamp = DateTime.UtcNow
        });
    }

    public async Task OnSectionStartAsync(int sectionNumber, string sectionName, CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Section {Section} ({Name}) starting", sectionNumber, sectionName);

        var uvTask = _uvService.EmitSectionStartEventAsync(sectionNumber, sectionName, ct);
        var sbTask = _serviceBusService.PublishSectionStartAsync(sectionNumber, sectionName, ct);

        await Task.WhenAll(uvTask, sbTask);

        EnsureUvSectionEvent(await uvTask, $"UV section start for Section {sectionNumber}");
        EnsureServiceBusPublish(await sbTask, $"Service Bus section start for Section {sectionNumber}");
    }

    public async Task OnSectionCompleteAsync(
        int sectionNumber,
        string sectionName,
        bool success,
        Dictionary<string, object>? sectionData = null,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Section {Section} ({Name}) complete success={Success}",
            sectionNumber, sectionName, success);

        // Sign with LICK using the section's designated variant
        var variant = _lickService.DetermineVariantForSection(sectionNumber);
        var lickTask = Task.Run(async () =>
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(new
            {
                sectionNumber,
                sectionName,
                success,
                timestamp = DateTime.UtcNow
            });
            var sig = await _lickService.SignSectionAsync(sectionNumber, sectionName, payload, variant, ct);
            EnsureLickSignature(sig, $"LICK section signing for Section {sectionNumber}");

            var securityEvent = await _serviceBusService.PublishLickSecurityEventAsync(
                "LICK_SECTION_SIGNED", sectionNumber, variant, sig.Success, ct);
            EnsureServiceBusPublish(securityEvent, $"Service Bus LICK security event for Section {sectionNumber}");

            return sig;
        }, ct);

        var uvTask = _uvService.EmitSectionCompleteEventAsync(sectionNumber, sectionName, success, sectionData, ct);

        var sbTask = _serviceBusService.PublishSectionCompleteAsync(sectionNumber, sectionName, success, sectionData, ct);

        await Task.WhenAll(lickTask, uvTask, sbTask);

        EnsureLickSignature(await lickTask, $"LICK section signing for Section {sectionNumber}");
        EnsureUvSectionEvent(await uvTask, $"UV section complete for Section {sectionNumber}");
        EnsureServiceBusPublish(await sbTask, $"Service Bus section complete for Section {sectionNumber}");

        if (!success)
        {
            var notification = await _graphApiService.NotifySectionFailureAsync(
                sectionNumber, sectionName, sectionData?.GetValueOrDefault("error")?.ToString() ?? "Section failed", ct);
            EnsureGraphNotification(notification, $"Graph API section failure notification for Section {sectionNumber}");
        }
    }

    public async Task OnCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Broadcasting {Count} corridor activations", activations.Count);

        var uvTask = _uvService.BroadcastCorridorActivationsAsync(activations, ct);
        var sbTask = _serviceBusService.PublishCorridorActivationsAsync(activations, ct);
        var graphTask = _graphApiService.NotifyCorridorActivationsAsync(activations, ct);

        await Task.WhenAll(uvTask, sbTask, graphTask);

        EnsureUvBroadcast(await uvTask, "UV corridor broadcast");
        EnsureServiceBusBatch(await sbTask, "Service Bus corridor publish");
        EnsureGraphNotification(await graphTask, "Graph API corridor notification");
    }

    public async Task<GoLiveCrossValidationResult> OnReportGeneratedAsync(
        GoLiveReport report,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Report {ReportId} generated — running full cross-validation",
            report.ReportId);

        var lickMatrix = await _lickService.GenerateVariantMatrixAsync(report, ct);
        EnsureLickMatrix(lickMatrix);

        var uvTask = _uvService.BroadcastGoLiveReportAsync(report, ct);
        var sbTask = _serviceBusService.PublishGoLiveReportAsync(report, ct);
        var graphTask = _graphApiService.NotifyGoLiveReportAsync(report, ct);

        await Task.WhenAll(uvTask, sbTask, graphTask);

        var uvBroadcast = await uvTask;
        var sbPublish = await sbTask;
        var graphNotification = await graphTask;

        EnsureUvBroadcast(uvBroadcast, "UV report broadcast");
        EnsureServiceBusPublish(sbPublish, "Service Bus report publish");
        EnsureGraphNotification(graphNotification, "Graph API report notification");

        var sbSummary = _serviceBusService.GetPublishSummary();
        var graphSummary = _graphApiService.GetNotificationSummary();
        EnsureServiceBusSummary(sbSummary);
        EnsureGraphSummary(graphSummary);

        var result = new GoLiveCrossValidationResult
        {
            ReportId = report.ReportId,
            AllValid = lickMatrix.MultiSigValidation.IsValid && sbSummary.FailedPublishes == 0 && graphSummary.FailedNotifications == 0,
            LickMatrix = lickMatrix,
            UvBroadcast = uvBroadcast,
            ServiceBusSummary = sbSummary,
            GraphApiSummary = graphSummary,
            TotalLickSignatures = lickMatrix.TotalSignaturesGenerated,
            TotalUvEvents = uvBroadcast.TotalEvents,
            TotalServiceBusMessages = sbSummary.TotalEventsPublished,
            TotalGraphNotifications = graphSummary.TotalNotificationsSent,
            ValidatedAt = DateTime.UtcNow
        };

        await _auditTrail.LogAsync("GoLiveCrossValidationComplete", new
        {
            report.ReportId,
            result.AllValid,
            result.TotalLickSignatures,
            result.TotalUvEvents,
            result.TotalServiceBusMessages,
            result.TotalGraphNotifications
        });

        _logger.LogInformation(
            "[CrossValidation] Complete: LICK={LickSigs} sigs, UV={UvEvents} events, SB={SbMessages} msgs, Graph={GraphNotifs} emails",
            result.TotalLickSignatures, result.TotalUvEvents, result.TotalServiceBusMessages, result.TotalGraphNotifications);

        return result;
    }

    private void EnsureLickSignature(LickSectionSignature signature, string operationName)
    {
        if (!signature.Success)
        {
            throw new InvalidOperationException($"{operationName} failed: {signature.ErrorMessage}");
        }

        if (string.IsNullOrWhiteSpace(signature.LickSignature))
        {
            throw new InvalidOperationException($"{operationName} returned an empty LICK signature.");
        }
    }

    private void EnsureLickMatrix(LickVariantMatrix matrix)
    {
        if (matrix.TotalSignaturesGenerated <= 0)
        {
            throw new InvalidOperationException("LICK variant matrix generation produced no signatures.");
        }

        if (!matrix.MultiSigValidation.IsValid)
        {
            throw new InvalidOperationException(
                $"LICK multi-signature validation failed: {matrix.MultiSigValidation.ErrorMessage}");
        }
    }

    private void EnsureUvSectionEvent(UvSectionEvent sectionEvent, string operationName)
    {
        // UvSectionEvent.Success carries the *section* outcome being broadcast — a failed
        // section still emits a valid, signed, LICK-verified event. The emit gate is the
        // broadcast itself; emit failures surface as thrown faults from the UV service.
        if (sectionEvent.BroadcastCount <= 0 || sectionEvent.TargetSystems.Count == 0)
        {
            throw new InvalidOperationException($"{operationName} did not broadcast to any UV targets.");
        }
    }

    private void EnsureUvBroadcast(UvBroadcastSummary broadcast, string operationName)
    {
        if (broadcast.TotalEvents <= 0)
        {
            throw new InvalidOperationException($"{operationName} produced no events.");
        }

        if (broadcast.FailedBroadcasts > 0 || broadcast.SuccessfulBroadcasts != broadcast.TotalEvents)
        {
            throw new InvalidOperationException(
                $"{operationName} was incomplete: {broadcast.SuccessfulBroadcasts}/{broadcast.TotalEvents} succeeded.");
        }
    }

    private void EnsureServiceBusPublish(ServiceBusPublishResult result, string operationName)
    {
        if (!result.Success)
        {
            throw new InvalidOperationException($"{operationName} failed: {result.ErrorMessage}");
        }
    }

    private void EnsureServiceBusBatch(List<ServiceBusPublishResult> results, string operationName)
    {
        if (results.Count == 0)
        {
            throw new InvalidOperationException($"{operationName} produced no Service Bus events.");
        }

        var failures = results.Where(r => !r.Success).ToList();
        if (failures.Count > 0)
        {
            throw new InvalidOperationException(
                $"{operationName} failed for {failures.Count} messages. First error: {failures[0].ErrorMessage}");
        }
    }

    private void EnsureServiceBusSummary(ServiceBusGoLiveSummary summary)
    {
        if (summary.FailedPublishes > 0)
        {
            throw new InvalidOperationException(
                $"Service Bus summary contains {summary.FailedPublishes} failed publishes.");
        }
    }

    private void EnsureGraphNotification(GraphEmailNotificationResult notification, string operationName)
    {
        if (!notification.Success)
        {
            throw new InvalidOperationException($"{operationName} failed: {notification.ErrorMessage}");
        }
    }

    private void EnsureGraphSummary(GraphApiGoLiveSummary summary)
    {
        if (summary.FailedNotifications > 0)
        {
            throw new InvalidOperationException(
                $"Graph API summary contains {summary.FailedNotifications} failed notifications.");
        }
    }
}
