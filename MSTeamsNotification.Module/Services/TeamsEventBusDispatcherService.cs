using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;

namespace MSTeamsNotification.Module.Services;

public sealed class TeamsEventBusDispatcherService : BackgroundService, IAsyncDisposable
{
    private const string LegacySubscription = "teams-dispatcher";
    private const string InfrastructureErrorTopic = "korenet-infrastructure-errors";
    private const string NotificationFailureEventType = "payment.response.notification.failure";

    private readonly IConfiguration _configuration;
    private readonly IKoreOpsCommsNotifier _notifier;
    private readonly ITeamsAlertDeduplication? _deduplication;
    private readonly ILogger<TeamsEventBusDispatcherService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusSender? _escalationSender;
    private readonly List<ServiceBusProcessor> _processors = new();

    private sealed record DispatcherRoute(string Topic, string Subscription, string ChannelId);

    public TeamsEventBusDispatcherService(
        IConfiguration configuration,
        IKoreOpsCommsNotifier notifier,
        ILogger<TeamsEventBusDispatcherService> logger,
        ITeamsAlertDeduplication? deduplication = null)
    {
        _configuration = configuration;
        _notifier = notifier;
        _logger = logger;
        _deduplication = deduplication;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_configuration.GetValue("TeamsEventBus:Enabled", false))
        {
            _logger.LogInformation("Teams EventBus dispatcher is disabled");
            return;
        }

        var teamId = RequiredSetting("TeamsEventBus:TeamId", "TEAMS_TEAM_ID");
        var channelMap = ParseChannelMap(RequiredSetting(
            "TeamsEventBus:TopicChannelMap", "TEAMS_EVENTBUS_TOPIC_CHANNEL_MAP"));
        var routes = ResolveRoutes(channelMap);
        if (routes.Count == 0)
        {
            throw new InvalidOperationException("Teams EventBus dispatcher has no topic routes configured.");
        }

        _client = ServiceBusClientFactory.Create(
            _configuration, _logger, "ServiceBus", "teams-eventbus-dispatcher")
            ?? throw new InvalidOperationException("Teams EventBus Service Bus client is unavailable.");

        foreach (var route in routes)
        {
            ValidateSubscription(
                route.Subscription,
                _configuration.GetValue("TeamsEventBus:AllowLegacySubscription", false));

            var processor = _client.CreateProcessor(route.Topic, route.Subscription, new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls = 1,
                PrefetchCount = 0,
            });

            var topic = route.Topic;
            var channelId = route.ChannelId;
            processor.ProcessMessageAsync += args =>
                ProcessMessageAsync(args, teamId, channelId, topic, stoppingToken);
            processor.ProcessErrorAsync += ProcessErrorAsync;
            _processors.Add(processor);
        }

        foreach (var processor in _processors)
        {
            await processor.StartProcessingAsync(stoppingToken).ConfigureAwait(false);
        }
        _logger.LogInformation(
            "Teams EventBus dispatcher started for {Routes}",
            string.Join(",", routes.Select(route => route.Topic + "/" + route.Subscription)));

        try
        {
            await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
        }
        finally
        {
            foreach (var processor in _processors)
            {
                await processor.StopProcessingAsync(CancellationToken.None).ConfigureAwait(false);
            }
        }
    }

    private List<DispatcherRoute> ResolveRoutes(IReadOnlyDictionary<string, string> channelMap)
    {
        var topics = ParseStringList(
            _configuration["TeamsEventBus:Topics"]
            ?? Environment.GetEnvironmentVariable("TEAMS_EVENTBUS_TOPICS"));
        var singleTopic = _configuration["TeamsEventBus:Topic"]
            ?? Environment.GetEnvironmentVariable("TEAMS_EVENTBUS_TOPIC");
        if (topics.Count == 0 && !string.IsNullOrWhiteSpace(singleTopic))
        {
            topics.Add(singleTopic.Trim());
        }
        if (topics.Count == 0)
        {
            throw new InvalidOperationException(
                "Required Teams EventBus setting 'TeamsEventBus:Topics' or legacy 'TeamsEventBus:Topic' is missing.");
        }

        var subscriptionMap = ParseChannelMapAllowEmpty(
            _configuration["TeamsEventBus:TopicSubscriptionMap"]
            ?? Environment.GetEnvironmentVariable("TEAMS_EVENTBUS_TOPIC_SUBSCRIPTION_MAP"));
        var singleSubscription = _configuration["TeamsEventBus:Subscription"]
            ?? Environment.GetEnvironmentVariable("TEAMS_EVENTBUS_SUBSCRIPTION");

        var routes = new List<DispatcherRoute>();
        foreach (var topic in topics.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            if (!channelMap.TryGetValue(topic, out var channelId) || string.IsNullOrWhiteSpace(channelId))
            {
                throw new InvalidOperationException(
                    $"No Teams channel mapping is configured for topic '{topic}'.");
            }

            var subscription = subscriptionMap.TryGetValue(topic, out var mappedSubscription)
                ? mappedSubscription
                : (topics.Count == 1 ? singleSubscription : null);
            if (string.IsNullOrWhiteSpace(subscription))
            {
                throw new InvalidOperationException(
                    $"No Teams EventBus subscription is configured for topic '{topic}'. " +
                    "Set TeamsEventBus:TopicSubscriptionMap.");
            }
            routes.Add(new DispatcherRoute(topic, subscription, channelId));
        }
        return routes;
    }

    private async Task ProcessMessageAsync(
        ProcessMessageEventArgs args,
        string teamId,
        string channelId,
        string topic,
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
            var dedupeKey = ReadString(root, "dedupeKey", "dedupe_key", "incidentId")
                ?? args.Message.MessageId
                ?? correlationId;

            TeamsAlertLease? lease = null;
            if (_deduplication is not null)
            {
                try
                {
                    lease = await _deduplication.TryBeginAsync(dedupeKey, stoppingToken).ConfigureAwait(false);
                }
                catch (Exception exception) when (!stoppingToken.IsCancellationRequested)
                {
                    // Dedupe is part of the delivery control plane. If it is unavailable,
                    // redelivery is safer than silently dropping the operational alert.
                    _logger.LogError(
                        exception,
                        "Teams alert dedupe unavailable for {DedupeKey}; message will be retried (corr={CorrelationId})",
                        dedupeKey,
                        correlationId);
                    await args.AbandonMessageAsync(args.Message, cancellationToken: stoppingToken).ConfigureAwait(false);
                    return;
                }

                if (lease.Status == TeamsAlertLeaseStatus.AlreadyDelivered)
                {
                    await args.CompleteMessageAsync(args.Message, stoppingToken).ConfigureAwait(false);
                    return;
                }
                if (lease.Status == TeamsAlertLeaseStatus.InProgress)
                {
                    await args.AbandonMessageAsync(args.Message, cancellationToken: stoppingToken).ConfigureAwait(false);
                    return;
                }
            }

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
                if (lease is not null)
                {
                    try
                    {
                        await _deduplication!.MarkDeliveredAsync(
                            lease,
                            result.DeliveryReceiptId ?? result.MessageId,
                            stoppingToken).ConfigureAwait(false);
                    }
                    catch (Exception exception) when (!stoppingToken.IsCancellationRequested)
                    {
                        // The alert is already visible. Completing avoids a duplicate post; the
                        // receipt itself remains in the notifier/Sentinel audit trail.
                        _logger.LogWarning(
                            exception,
                            "Teams alert dedupe delivered marker write failed for {DedupeKey} (corr={CorrelationId})",
                            dedupeKey,
                            correlationId);
                    }
                }
                _logger.LogInformation(
                    "Teams alert delivered for {DedupeKey}: provider={Provider}, receipt={ReceiptId}, receiptStatus={ReceiptStatus}, request={RequestId}, corr={CorrelationId}",
                    dedupeKey,
                    result.DeliveryProvider,
                    result.DeliveryReceiptId,
                    result.DeliveryReceiptStatus,
                    result.DeliveryRequestId,
                    correlationId);
                await args.CompleteMessageAsync(args.Message, stoppingToken).ConfigureAwait(false);
                return;
            }

            if (lease is not null)
            {
                try
                {
                    await _deduplication!.AbandonLeaseAsync(lease, stoppingToken).ConfigureAwait(false);
                }
                catch (Exception exception) when (!stoppingToken.IsCancellationRequested)
                {
                    _logger.LogWarning(
                        exception,
                        "Teams alert dedupe lease release failed for {DedupeKey} (corr={CorrelationId})",
                        dedupeKey,
                        correlationId);
                }
            }

            var transient = result.StatusCode == 0 || result.StatusCode == 429 || result.StatusCode >= 500;
            var escalationThreshold = Math.Max(1, _configuration.GetValue("TeamsEventBus:NotifyFailureEscalationDeliveryCount", 3));
            var suppressEscalation = string.Equals(eventType, NotificationFailureEventType, StringComparison.OrdinalIgnoreCase);
            if (!suppressEscalation && (!transient || args.Message.DeliveryCount >= escalationThreshold))
            {
                await PublishNotificationFailureEscalationAsync(
                    root,
                    topic,
                    channelId,
                    dedupeKey,
                    correlationId,
                    result,
                    args.Message.DeliveryCount,
                    stoppingToken).ConfigureAwait(false);
            }

            if (transient)
            {
                await args.AbandonMessageAsync(
                    args.Message,
                    cancellationToken: stoppingToken).ConfigureAwait(false);
                return;
            }

            await args.DeadLetterMessageAsync(
                args.Message,
                "teams-delivery-rejected",
                Truncate(result.Detail ?? $"Teams delivery returned HTTP {result.StatusCode}.", 512),
                stoppingToken).ConfigureAwait(false);
        }
    }

    private async Task PublishNotificationFailureEscalationAsync(
        JsonElement original,
        string topic,
        string channelId,
        string dedupeKey,
        string correlationId,
        KoreOpsCommsSendResult result,
        int deliveryCount,
        CancellationToken cancellationToken)
    {
        if (_client is null)
        {
            _logger.LogError(
                "Teams notification failure escalation could not be published because the Service Bus client is unavailable (corr={CorrelationId})",
                correlationId);
            return;
        }

        var escalationDedupeKey = "teams-notification-failure:" + dedupeKey;
        TeamsAlertLease? escalationLease = null;
        if (_deduplication is not null)
        {
            try
            {
                escalationLease = await _deduplication.TryBeginAsync(escalationDedupeKey, cancellationToken).ConfigureAwait(false);
                if (escalationLease.Status != TeamsAlertLeaseStatus.Acquired)
                {
                    return;
                }
            }
            catch (Exception exception)
            {
                // Escalation is safety-critical. If the dedupe control plane itself is down,
                // publish with a deterministic Service Bus message id rather than suppressing it.
                _logger.LogWarning(
                    exception,
                    "Escalation dedupe unavailable for {DedupeKey}; deterministic Service Bus id remains the fallback",
                    escalationDedupeKey);
            }
        }

        var envelope = new
        {
            eventType = NotificationFailureEventType,
            correlationId,
            causationId = ReadString(original, "incidentId", "incident_id") ?? dedupeKey,
            timestampUtc = DateTimeOffset.UtcNow.ToString("O"),
            severity = "CRITICAL",
            source = "msteams-notification.teams-eventbus-dispatcher",
            originalIncidentId = ReadString(original, "incidentId", "incident_id"),
            paymentId = ReadString(original, "paymentId", "payment_id"),
            paymentKey = ReadString(original, "paymentKey", "payment_key"),
            originalTopic = topic,
            teamsChannelId = channelId,
            deliveryCount,
            error = new
            {
                code = "TEAMS_NOTIFICATION_DELIVERY_UNVERIFIED",
                message = Truncate(result.Detail ?? $"Teams delivery returned HTTP {result.StatusCode}.", 500),
                provider = result.DeliveryProvider ?? "unknown",
                statusCode = result.StatusCode,
            },
            routing = new
            {
                topic = InfrastructureErrorTopic,
                teamsChannel = "Infrastructure Errors",
                deliveryReceiptRequired = true,
            },
        };

        try
        {
            _escalationSender ??= _client.CreateSender(InfrastructureErrorTopic);
            var messageId = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(escalationDedupeKey))).ToLowerInvariant();
            var message = new ServiceBusMessage(BinaryData.FromString(JsonSerializer.Serialize(envelope)))
            {
                MessageId = messageId,
                CorrelationId = correlationId,
                Subject = NotificationFailureEventType,
                ContentType = "application/json",
            };
            message.ApplicationProperties["dedupeKey"] = escalationDedupeKey;
            message.ApplicationProperties["teamsChannel"] = "Infrastructure Errors";
            message.ApplicationProperties["deliveryReceiptRequired"] = true;
            await _escalationSender.SendMessageAsync(message, cancellationToken).ConfigureAwait(false);
            if (escalationLease is not null)
            {
                await _deduplication!.MarkDeliveredAsync(escalationLease, messageId, cancellationToken).ConfigureAwait(false);
            }
        }
        catch (Exception exception) when (!cancellationToken.IsCancellationRequested)
        {
            if (escalationLease is not null)
            {
                await _deduplication!.AbandonLeaseAsync(escalationLease, CancellationToken.None).ConfigureAwait(false);
            }
            _logger.LogError(
                exception,
                "Teams notification failure escalation publish failed for {DedupeKey} (corr={CorrelationId})",
                dedupeKey,
                correlationId);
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
        var eventType = ReadString(root, "eventType", "event_type");
        if (string.Equals(eventType, "payment.response.incident", StringComparison.OrdinalIgnoreCase))
        {
            return BuildPaymentIncidentFacts(root);
        }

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

    private static IEnumerable<object> BuildPaymentIncidentFacts(JsonElement root)
    {
        var facts = new List<object>();
        void Add(string title, string? value)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                facts.Add(new { title, value = Truncate(value, 220) });
            }
        }

        Add("Payment ID", ReadString(root, "paymentId", "payment_id"));
        Add("UETR", ReadString(root, "uetr"));
        Add("Incident", ReadString(root, "incidentType", "incident_type"));
        Add("Outcome", ReadString(root, "outcome"));
        Add("Severity", ReadString(root, "severity"));
        Add("Provider", ReadString(root, "provider"));
        Add("Rail", ReadString(root, "rail"));
        Add("Bank Reference", ReadString(root, "bankReference", "bank_reference"));
        Add("Discrepancy", ReadString(root, "discrepancy"));
        Add("Exception ID", ReadString(root, "exceptionId", "exception_id"));
        Add("Evidence", ReadString(root, "evidenceLink", "evidence_link"));
        Add("Owner", ReadString(root, "owner"));
        Add("Next Check", ReadString(root, "nextCheck", "next_check"));

        if (root.TryGetProperty("maskedDetails", out var masked) && masked.ValueKind == JsonValueKind.Object)
        {
            foreach (var property in masked.EnumerateObject().Take(8))
            {
                Add("Masked " + FormatFactTitle(property.Name), FormatFactValue(property.Value));
            }
        }
        if (root.TryGetProperty("hold", out var hold) && hold.ValueKind == JsonValueKind.Object)
        {
            Add("Hold", ReadString(hold, "state"));
            Add("Finality Blocked", ReadString(hold, "finalityBlocked"));
            Add("Automatic Resend", ReadString(hold, "automaticResend"));
        }
        return facts;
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
        if (map.Count == 0)
        {
            throw new InvalidOperationException("Teams EventBus channel map is empty.");
        }
        return new Dictionary<string, string>(map, StringComparer.OrdinalIgnoreCase);
    }

    private static IReadOnlyDictionary<string, string> ParseChannelMapAllowEmpty(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            return new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        }
        var map = JsonSerializer.Deserialize<Dictionary<string, string>>(json)
            ?? new Dictionary<string, string>();
        return new Dictionary<string, string>(map, StringComparer.OrdinalIgnoreCase);
    }

    private static List<string> ParseStringList(string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw))
        {
            return new List<string>();
        }
        raw = raw.Trim();
        if (raw.StartsWith("[", StringComparison.Ordinal))
        {
            return JsonSerializer.Deserialize<List<string>>(raw)?
                .Where(value => !string.IsNullOrWhiteSpace(value))
                .Select(value => value.Trim())
                .ToList()
                ?? new List<string>();
        }
        return raw.Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToList();
    }

    private static string? ReadString(JsonElement root, params string[] names)
    {
        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var value))
            {
                if (value.ValueKind == JsonValueKind.String)
                {
                    return value.GetString();
                }
                if (value.ValueKind is JsonValueKind.Number or JsonValueKind.True or JsonValueKind.False)
                {
                    return value.GetRawText();
                }
            }
        }
        return null;
    }

    private static string Truncate(string value, int maximumLength) =>
        value.Length <= maximumLength ? value : value[..maximumLength];

    public async ValueTask DisposeAsync()
    {
        foreach (var processor in _processors)
        {
            await processor.DisposeAsync().ConfigureAwait(false);
        }
        if (_escalationSender is not null)
        {
            await _escalationSender.DisposeAsync().ConfigureAwait(false);
        }
        if (_client is not null)
        {
            await _client.DisposeAsync().ConfigureAwait(false);
        }
        GC.SuppressFinalize(this);
    }
}
