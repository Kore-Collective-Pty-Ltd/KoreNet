using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;

namespace MSTeamsNotification.Module.Services;

public sealed class TeamsEventBusDispatcherService : BackgroundService, IAsyncDisposable
{
    private const string LegacySubscription = "teams-dispatcher";

    private readonly IConfiguration _configuration;
    private readonly IKoreOpsCommsNotifier _notifier;
    private readonly ILogger<TeamsEventBusDispatcherService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusProcessor? _processor;

    public TeamsEventBusDispatcherService(
        IConfiguration configuration,
        IKoreOpsCommsNotifier notifier,
        ILogger<TeamsEventBusDispatcherService> logger)
    {
        _configuration = configuration;
        _notifier = notifier;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_configuration.GetValue("TeamsEventBus:Enabled", false))
        {
            _logger.LogInformation("Teams EventBus dispatcher is disabled");
            return;
        }

        var topic = RequiredSetting("TeamsEventBus:Topic", "TEAMS_EVENTBUS_TOPIC");
        var subscription = RequiredSetting(
            "TeamsEventBus:Subscription", "TEAMS_EVENTBUS_SUBSCRIPTION");
        var teamId = RequiredSetting("TeamsEventBus:TeamId", "TEAMS_TEAM_ID");
        var channelMap = ParseChannelMap(RequiredSetting(
            "TeamsEventBus:TopicChannelMap", "TEAMS_EVENTBUS_TOPIC_CHANNEL_MAP"));

        ValidateSubscription(
            subscription,
            _configuration.GetValue("TeamsEventBus:AllowLegacySubscription", false));

        if (!channelMap.TryGetValue(topic, out var channelId)
            || string.IsNullOrWhiteSpace(channelId))
        {
            throw new InvalidOperationException(
                $"No Teams channel mapping is configured for topic '{topic}'.");
        }

        _client = ServiceBusClientFactory.Create(
            _configuration, _logger, "ServiceBus", "teams-eventbus-dispatcher")
            ?? throw new InvalidOperationException("Teams EventBus Service Bus client is unavailable.");
        _processor = _client.CreateProcessor(topic, subscription, new ServiceBusProcessorOptions
        {
            AutoCompleteMessages = false,
            MaxConcurrentCalls = 1,
            PrefetchCount = 0,
        });

        _processor.ProcessMessageAsync += args =>
            ProcessMessageAsync(args, teamId, channelId, stoppingToken);
        _processor.ProcessErrorAsync += ProcessErrorAsync;

        await _processor.StartProcessingAsync(stoppingToken).ConfigureAwait(false);
        _logger.LogInformation(
            "Teams EventBus dispatcher started for {Topic}/{Subscription}", topic, subscription);

        try
        {
            await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
        }
        finally
        {
            await _processor.StopProcessingAsync(CancellationToken.None).ConfigureAwait(false);
        }
    }

    private async Task ProcessMessageAsync(
        ProcessMessageEventArgs args,
        string teamId,
        string channelId,
        CancellationToken stoppingToken)
    {
        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(args.Message.Body);
        }
        catch (JsonException exception)
        {
            await args.DeadLetterMessageAsync(
                args.Message,
                "invalid-json",
                Truncate(exception.Message, 512),
                stoppingToken).ConfigureAwait(false);
            return;
        }

        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
            {
                await args.DeadLetterMessageAsync(
                    args.Message,
                    "invalid-envelope",
                    "Event body must be a JSON object.",
                    stoppingToken).ConfigureAwait(false);
                return;
            }

            var correlationId = ReadString(root, "correlationId", "correlation_id")
                ?? args.Message.CorrelationId
                ?? args.Message.MessageId;
            var eventType = ReadString(root, "eventType", "event_type") ?? "Infrastructure event";
            var source = ReadString(root, "source") ?? "unknown";
            var card = BuildAdaptiveCard(root, eventType, source, correlationId, args.Message.EnqueuedTime);
            var result = await _notifier.SendAdaptiveCardToChannelAsync(
                teamId,
                channelId,
                card,
                $"{eventType} from {source}",
                correlationId,
                stoppingToken).ConfigureAwait(false);

            if (result.Sent)
            {
                await args.CompleteMessageAsync(args.Message, stoppingToken).ConfigureAwait(false);
                return;
            }

            if (result.StatusCode == 0 || result.StatusCode == 429 || result.StatusCode >= 500)
            {
                await args.AbandonMessageAsync(
                    args.Message,
                    cancellationToken: stoppingToken).ConfigureAwait(false);
                return;
            }

            await args.DeadLetterMessageAsync(
                args.Message,
                "teams-delivery-rejected",
                Truncate(result.Detail ?? $"Graph returned HTTP {result.StatusCode}.", 512),
                stoppingToken).ConfigureAwait(false);
        }
    }

    private Task ProcessErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(
            args.Exception,
            "Teams EventBus processor error on {EntityPath} ({ErrorSource})",
            args.EntityPath,
            args.ErrorSource);
        return Task.CompletedTask;
    }

    internal static object BuildAdaptiveCard(
        JsonElement root,
        string eventType,
        string source,
        string correlationId,
        DateTimeOffset enqueuedTime)
    {
        var facts = new List<object>
        {
            new { title = "Source", value = source },
            new { title = "Enqueued", value = enqueuedTime.UtcDateTime.ToString("O") },
            new { title = "Correlation", value = correlationId },
        };
        facts.AddRange(BuildEventFacts(root));

        return new
        {
            type = "AdaptiveCard",
            version = "1.5",
            body = new object[]
            {
                new { type = "TextBlock", text = eventType, weight = "Bolder", wrap = true },
                new { type = "FactSet", facts },
            },
        };
    }

    private static IEnumerable<object> BuildEventFacts(JsonElement root)
    {
        var excluded = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "eventType", "event_type", "source", "correlationId", "correlation_id",
            "causationId", "causation_id", "lick_signature", "signature",
        };

        return root.EnumerateObject()
            .Where(property => !excluded.Contains(property.Name))
            .Take(8)
            .Select(property => (object)new
            {
                title = FormatFactTitle(property.Name),
                value = FormatFactValue(property.Value),
            });
    }

    private static string FormatFactTitle(string name)
    {
        if (string.IsNullOrWhiteSpace(name))
        {
            return "Detail";
        }

        var title = string.Concat(name.Select((character, index) =>
            index > 0 && char.IsUpper(character) ? $" {character}" : character.ToString()))
            .Replace('_', ' ');
        return char.ToUpperInvariant(title[0]) + title[1..];
    }

    private static string FormatFactValue(JsonElement value) => value.ValueKind switch
    {
        JsonValueKind.String => Truncate(value.GetString() ?? string.Empty, 180),
        JsonValueKind.Number or JsonValueKind.True or JsonValueKind.False => value.GetRawText(),
        JsonValueKind.Array => $"{value.GetArrayLength()} items",
        JsonValueKind.Object => $"{value.EnumerateObject().Count()} fields",
        JsonValueKind.Null or JsonValueKind.Undefined => "Not provided",
        _ => "Available",
    };

    internal static void ValidateSubscription(string subscription, bool allowLegacySubscription)
    {
        if (string.Equals(subscription, LegacySubscription, StringComparison.OrdinalIgnoreCase)
            && !allowLegacySubscription)
        {
            throw new InvalidOperationException(
                "The legacy teams-dispatcher subscription is blocked because it contains historical events. "
                + "Provision a future-only subscription or explicitly allow legacy replay.");
        }
    }

    private string RequiredSetting(string configurationKey, string environmentKey)
    {
        var value = _configuration[configurationKey]
            ?? Environment.GetEnvironmentVariable(environmentKey);
        return !string.IsNullOrWhiteSpace(value)
            ? value
            : throw new InvalidOperationException(
                $"Required Teams EventBus setting '{configurationKey}' is missing.");
    }

    private static IReadOnlyDictionary<string, string> ParseChannelMap(string json)
    {
        var map = JsonSerializer.Deserialize<Dictionary<string, string>>(json)
            ?? throw new InvalidOperationException("Teams EventBus channel map is empty.");
        return new Dictionary<string, string>(map, StringComparer.OrdinalIgnoreCase);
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

    private static string Truncate(string value, int maximumLength) =>
        value.Length <= maximumLength ? value : value[..maximumLength];

    public async ValueTask DisposeAsync()
    {
        if (_processor is not null)
        {
            await _processor.DisposeAsync().ConfigureAwait(false);
        }
        if (_client is not null)
        {
            await _client.DisposeAsync().ConfigureAwait(false);
        }
        GC.SuppressFinalize(this);
    }
}