using System.Net.Http.Json;
using System.Text.Json;
using Azure.Identity;
using Azure.Messaging.ServiceBus.Administration;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Services.OperatorConsole;

public sealed class OperatorConsoleService : IOperatorConsoleService
{
    private const string Pass = "PASS";
    private const string Blocked = "BLOCKED";
    private const string Unknown = "UNKNOWN";

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly OperatorConsoleOptions _options;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<OperatorConsoleService> _logger;
    private readonly ServiceBusAdministrationClient? _serviceBusAdministration;

    public OperatorConsoleService(
        IHttpClientFactory httpClientFactory,
        IOptions<OperatorConsoleOptions> options,
        IAuditTrail auditTrail,
        ILogger<OperatorConsoleService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _options = options.Value;
        _auditTrail = auditTrail;
        _logger = logger;

        if (!string.IsNullOrWhiteSpace(_options.ServiceBusNamespaceFqdn))
        {
            var credentialOptions = new DefaultAzureCredentialOptions();
            if (!string.IsNullOrWhiteSpace(_options.ManagedIdentityClientId))
            {
                credentialOptions.ManagedIdentityClientId = _options.ManagedIdentityClientId;
            }

            _serviceBusAdministration = new ServiceBusAdministrationClient(
                _options.ServiceBusNamespaceFqdn,
                new DefaultAzureCredential(credentialOptions));
        }
    }

    public async Task<OperatorOverview> GetOverviewAsync(
        string correlationId,
        CancellationToken cancellationToken)
    {
        var pnrTask = ReadPnrAsync(correlationId, cancellationToken);
        var runbookTask = ReadRunbooksAsync(correlationId, cancellationToken);
        var dlqTask = ReadDlqAsync(correlationId, cancellationToken);

        await Task.WhenAll(pnrTask, runbookTask, dlqTask);

        var pnr = await pnrTask;
        var runbooks = await runbookTask;
        var dlq = await dlqTask;
        var gates = new List<OperatorGateCheck>(pnr.Gates)
        {
            new(
                "runbook-catalog",
                "Registered runbook catalog",
                runbooks.State,
                runbooks.Detail,
                DateTime.UtcNow),
            new(
                "service-bus-dlq",
                "Service Bus DLQ observability",
                dlq.State,
                dlq.Detail,
                DateTime.UtcNow),
        };

        return new OperatorOverview(
            correlationId,
            DateTime.UtcNow,
            "OBSERVE_AND_AUTHORIZE",
            gates,
            runbooks.Items,
            dlq.Items);
    }

    private async Task<PnrResult> ReadPnrAsync(string correlationId, CancellationToken cancellationToken)
    {
        if (!Uri.TryCreate(_options.PnrStatusUrl, UriKind.Absolute, out var statusUri))
        {
            return PnrResult.Unknown("PNR status URL is not configured.");
        }

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, statusUri);
            request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
            using var response = await _httpClientFactory.CreateClient("OperatorConsole")
                .SendAsync(request, cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return PnrResult.Unknown($"PNR returned HTTP {(int)response.StatusCode}.");
            }

            using var document = await JsonDocument.ParseAsync(
                await response.Content.ReadAsStreamAsync(cancellationToken),
                cancellationToken: cancellationToken);
            var root = document.RootElement;
            var state = ReadString(root, "state", "State");
            var killSwitch = ReadBoolean(root, "killSwitchArmed", "KillSwitchArmed");
            if (state is null || killSwitch is null)
            {
                return PnrResult.Unknown("PNR response is missing state or kill-switch evidence.");
            }

            return new PnrResult([
                new("pnr-state", "PNR GO-LIVE", state == "Armed" ? Pass : Blocked, $"State: {state}", DateTime.UtcNow),
                new("kill-switch", "Kill switch", killSwitch == false ? Pass : Blocked, killSwitch == false ? "Clear" : "Armed", DateTime.UtcNow),
            ]);
        }
        catch (Exception exception)
        {
            await RecordDependencyFailureAsync(correlationId, "pnr", exception);
            return PnrResult.Unknown("PNR status is unreachable; authorization is blocked.");
        }
    }

    private async Task<RunbookResult> ReadRunbooksAsync(string correlationId, CancellationToken cancellationToken)
    {
        if (!Uri.TryCreate(_options.RunbookCatalogUrl, UriKind.Absolute, out var catalogUri))
        {
            return RunbookResult.Unknown("Runbook catalog URL is not configured.");
        }

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, catalogUri);
            request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
            using var response = await _httpClientFactory.CreateClient("OperatorConsole")
                .SendAsync(request, cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return RunbookResult.Unknown($"Runbook catalog returned HTTP {(int)response.StatusCode}.");
            }

            var items = await response.Content.ReadFromJsonAsync<List<RunbookCatalogItem>>(
                cancellationToken: cancellationToken) ?? [];
            return new RunbookResult(
                items.Select(item => new OperatorRunbook(
                    item.RunbookId,
                    item.Title,
                    item.Executable,
                    item.DisabledForExecution,
                    item.ExecutionIntentRequired,
                    $"CONFIRM RUNBOOK EXECUTION: {item.RunbookId}"))
                .ToList(),
                Pass,
                $"{items.Count} registered runbooks retrieved.");
        }
        catch (Exception exception)
        {
            await RecordDependencyFailureAsync(correlationId, "runbook-catalog", exception);
            return RunbookResult.Unknown("Runbook catalog is unreachable; execution is blocked.");
        }
    }

    private async Task<DlqResult> ReadDlqAsync(string correlationId, CancellationToken cancellationToken)
    {
        if (_serviceBusAdministration is null || _options.DlqEntities.Count == 0)
        {
            return DlqResult.Unknown("Service Bus namespace or DLQ entity catalog is not configured.");
        }

        var summaries = new List<OperatorDlqSummary>();
        try
        {
            foreach (var entity in _options.DlqEntities)
            {
                if (!string.IsNullOrWhiteSpace(entity.Queue))
                {
                    var properties = await _serviceBusAdministration.GetQueueRuntimePropertiesAsync(
                        entity.Queue,
                        cancellationToken);
                    summaries.Add(new(entity.DisplayName, properties.Value.DeadLetterMessageCount, null, Pass));
                    continue;
                }

                if (string.IsNullOrWhiteSpace(entity.Topic) || string.IsNullOrWhiteSpace(entity.Subscription))
                {
                    summaries.Add(new(entity.DisplayName, 0, null, Unknown));
                    continue;
                }

                var subscription = await _serviceBusAdministration.GetSubscriptionRuntimePropertiesAsync(
                    entity.Topic,
                    entity.Subscription,
                    cancellationToken);
                summaries.Add(new(entity.DisplayName, subscription.Value.DeadLetterMessageCount, null, Pass));
            }

            return new DlqResult(summaries, Pass, $"{summaries.Count} DLQ entities inspected.");
        }
        catch (Exception exception)
        {
            await RecordDependencyFailureAsync(correlationId, "service-bus-dlq", exception);
            return new DlqResult(summaries, Unknown, "DLQ inspection failed; replay and purge remain blocked.");
        }
    }

    private async Task RecordDependencyFailureAsync(string correlationId, string dependency, Exception exception)
    {
        _logger.LogError(
            exception,
            "Operator console dependency {Dependency} failed for {CorrelationId}",
            dependency,
            correlationId);
        await _auditTrail.LogAsync("OperatorConsoleDependencyFailed", new
        {
            correlationId,
            causationId = "operator-console-overview",
            timestampUtc = DateTime.UtcNow,
            eventType = "operator.console.dependency.failed.v1",
            severity = "HIGH",
            dependency,
            error = exception.GetType().Name,
        });
    }

    private static string? ReadString(JsonElement root, params string[] names)
    {
        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
            {
                return value.GetString();
            }
        }

        return null;
    }

    private static bool? ReadBoolean(JsonElement root, params string[] names)
    {
        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var value) && value.ValueKind is JsonValueKind.True or JsonValueKind.False)
            {
                return value.GetBoolean();
            }
        }

        return null;
    }

    private sealed record PnrResult(IReadOnlyList<OperatorGateCheck> Gates)
    {
        public static PnrResult Unknown(string detail) => new([
            new("pnr-state", "PNR GO-LIVE", OperatorConsoleService.Unknown, detail, DateTime.UtcNow),
            new("kill-switch", "Kill switch", OperatorConsoleService.Unknown, "Kill-switch state cannot be verified.", DateTime.UtcNow),
        ]);
    }

    private sealed record RunbookResult(
        IReadOnlyList<OperatorRunbook> Items,
        string State,
        string Detail)
    {
        public static RunbookResult Unknown(string detail) => new([], OperatorConsoleService.Unknown, detail);
    }

    private sealed record DlqResult(
        IReadOnlyList<OperatorDlqSummary> Items,
        string State,
        string Detail)
    {
        public static DlqResult Unknown(string detail) => new([], OperatorConsoleService.Unknown, detail);
    }

    private sealed record RunbookCatalogItem(
        string RunbookId,
        string Title,
        bool Executable,
        bool DisabledForExecution,
        bool ExecutionIntentRequired);
}