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

        try
        {
            await _graphApiService.NotifyGoLiveStartAsync(ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[CrossValidation] Graph API start notification failed — continuing pipeline");
        }

        await _auditTrail.LogAsync("GoLiveCrossValidationPipelineStart", new
        {
            timestamp = DateTime.UtcNow
        });
    }

    public async Task OnSectionStartAsync(int sectionNumber, string sectionName, CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Section {Section} ({Name}) starting", sectionNumber, sectionName);

        // Emit UV start event and publish to Service Bus in parallel
        var uvTask = SafeExecuteAsync(() => _uvService.EmitSectionStartEventAsync(sectionNumber, sectionName, ct),
            "UV section start");
        var sbTask = SafeExecuteAsync(() => _serviceBusService.PublishSectionStartAsync(sectionNumber, sectionName, ct),
            "ServiceBus section start");

        await Task.WhenAll(uvTask, sbTask);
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
        var lickTask = SafeExecuteAsync(async () =>
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(new
            {
                sectionNumber,
                sectionName,
                success,
                timestamp = DateTime.UtcNow
            });
            var sig = await _lickService.SignSectionAsync(sectionNumber, sectionName, payload, variant, ct);

            // Publish LICK security event to Service Bus
            await _serviceBusService.PublishLickSecurityEventAsync(
                "LICK_SECTION_SIGNED", sectionNumber, variant, sig.Success, ct);

            return sig;
        }, "LICK section signing");

        // Emit UV complete event
        var uvTask = SafeExecuteAsync(
            () => _uvService.EmitSectionCompleteEventAsync(sectionNumber, sectionName, success, sectionData, ct),
            "UV section complete");

        // Publish to Service Bus
        var sbTask = SafeExecuteAsync(
            () => _serviceBusService.PublishSectionCompleteAsync(sectionNumber, sectionName, success, sectionData, ct),
            "ServiceBus section complete");

        await Task.WhenAll(lickTask, uvTask, sbTask);

        // If section failed, send Graph API notification
        if (!success)
        {
            await SafeExecuteAsync(
                () => _graphApiService.NotifySectionFailureAsync(
                    sectionNumber, sectionName, sectionData?.GetValueOrDefault("error")?.ToString() ?? "Section failed", ct),
                "Graph API section failure notification");
        }
    }

    public async Task OnCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Broadcasting {Count} corridor activations", activations.Count);

        // Broadcast to UV, Service Bus, and Graph API in parallel
        var uvTask = SafeExecuteAsync(
            () => _uvService.BroadcastCorridorActivationsAsync(activations, ct),
            "UV corridor broadcast");
        var sbTask = SafeExecuteAsync(
            () => _serviceBusService.PublishCorridorActivationsAsync(activations, ct),
            "ServiceBus corridor publish");
        var graphTask = SafeExecuteAsync(
            () => _graphApiService.NotifyCorridorActivationsAsync(activations, ct),
            "Graph API corridor notification");

        await Task.WhenAll(uvTask, sbTask, graphTask);
    }

    public async Task<GoLiveCrossValidationResult> OnReportGeneratedAsync(
        GoLiveReport report,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[CrossValidation] Report {ReportId} generated — running full cross-validation",
            report.ReportId);

        // 1. Generate LICK variant matrix (signs all 16 sections with full variant matrix)
        LickVariantMatrix? lickMatrix = null;
        try
        {
            lickMatrix = await _lickService.GenerateVariantMatrixAsync(report, ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[CrossValidation] LICK variant matrix generation failed");
            lickMatrix = new LickVariantMatrix
            {
                ReportId = report.ReportId,
                GeneratedAt = DateTime.UtcNow
            };
        }

        // 2. Broadcast report via UV and Service Bus in parallel
        UvBroadcastSummary? uvBroadcast = null;
        ServiceBusGoLiveSummary? sbSummary = null;
        GraphApiGoLiveSummary? graphSummary = null;

        var uvTask = SafeExecuteAsync(async () =>
        {
            uvBroadcast = await _uvService.BroadcastGoLiveReportAsync(report, ct);
            return uvBroadcast;
        }, "UV report broadcast");

        var sbTask = SafeExecuteAsync(async () =>
        {
            await _serviceBusService.PublishGoLiveReportAsync(report, ct);
            sbSummary = _serviceBusService.GetPublishSummary();
            return sbSummary;
        }, "ServiceBus report publish");

        var graphTask = SafeExecuteAsync(async () =>
        {
            await _graphApiService.NotifyGoLiveReportAsync(report, ct);
            graphSummary = _graphApiService.GetNotificationSummary();
            return graphSummary;
        }, "Graph API report notification");

        await Task.WhenAll(uvTask, sbTask, graphTask);

        // Fill defaults if tasks failed
        uvBroadcast ??= new UvBroadcastSummary { BroadcastedAt = DateTime.UtcNow };
        sbSummary ??= _serviceBusService.GetPublishSummary();
        graphSummary ??= _graphApiService.GetNotificationSummary();

        var result = new GoLiveCrossValidationResult
        {
            ReportId = report.ReportId,
            AllValid = lickMatrix.MultiSigValidation.IsValid,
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

    /// <summary>
    /// Safely executes an async operation, logging warnings on failure but not throwing.
    /// Integration events are non-blocking — the pipeline must not fail because of
    /// Service Bus, Graph API, or UV availability issues.
    /// </summary>
    private async Task SafeExecuteAsync(Func<Task> action, string operationName)
    {
        try
        {
            await action();
        }
        catch (OperationCanceledException)
        {
            throw; // Propagate cancellation — don't swallow shutdown signals
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[CrossValidation] {Operation} failed — continuing pipeline", operationName);
        }
    }

    private async Task<T?> SafeExecuteAsync<T>(Func<Task<T>> action, string operationName) where T : class
    {
        try
        {
            return await action();
        }
        catch (OperationCanceledException)
        {
            throw; // Propagate cancellation — don't swallow shutdown signals
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[CrossValidation] {Operation} failed — continuing pipeline", operationName);
            return null;
        }
    }
}
