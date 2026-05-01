using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using KoreNet.Common.Constants;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public sealed class GbccTeamsBridgeService : BackgroundService
{
    private static readonly string[] SourceQueues =
    {
        "gbcc-decision-events",
        "gbcc-sentinel-commands",
        "gbcc-withdrawal-events",
        "gbcc-regulator-dispatch-events",
        "gbcc-emergency-events"
    };

    private readonly IMessageBus _messageBus;
    private readonly ILogger<GbccTeamsBridgeService> _logger;

    public GbccTeamsBridgeService(
        IMessageBus messageBus,
        ILogger<GbccTeamsBridgeService> logger)
    {
        _messageBus = messageBus;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await InitializeSubscriptionsAsync(stoppingToken);

        try
        {
            await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("GBCC Teams bridge stopping");
        }
    }

    internal async Task InitializeSubscriptionsAsync(CancellationToken stoppingToken)
    {
        foreach (var queueName in SourceQueues)
        {
            if (stoppingToken.IsCancellationRequested)
            {
                break;
            }

            try
            {
                await _messageBus.SubscribeAsync<JsonElement>(queueName, payload => HandleMessageAsync(queueName, payload));
                _logger.LogInformation("GBCC Teams bridge subscribed to {Queue}", queueName);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GBCC Teams bridge failed to subscribe to {Queue}", queueName);
            }
        }
    }

    private async Task HandleMessageAsync(string queueName, JsonElement payload)
    {
        var eventDto = GbccTeamsEventMapper.BuildTeamsEvent(queueName, payload);
        if (eventDto == null)
        {
            _logger.LogWarning("GBCC Teams bridge received unsupported payload from {Queue}", queueName);
            return;
        }

        await _messageBus.PublishAsync(TeamsConstants.ServiceBusTopics.TeamsEvents, eventDto);

        _logger.LogInformation(
            "GBCC Teams bridge published {EventType} from {Queue} to {TeamsTopic}",
            eventDto.EventType,
            queueName,
            TeamsConstants.ServiceBusTopics.TeamsEvents);
    }
}