using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Teams.Services;

public interface ITeamsApprovalNotificationSink
{
    Task SendBusAsync(TeamsApprovalOutboxEntry entry, CancellationToken cancellationToken);
    Task SendTeamsAsync(TeamsApprovalOutboxEntry entry, CancellationToken cancellationToken);
}

public sealed class TeamsApprovalNotificationSink : ITeamsApprovalNotificationSink, IAsyncDisposable
{
    private readonly ServiceBusClient _bus;
    private readonly ServiceBusSender _sender;
    private readonly ServiceBusSender _errors;
    private readonly IHttpClientFactory _http;
    private readonly Uri? _webhook;

    public TeamsApprovalNotificationSink(IConfiguration configuration, IHttpClientFactory http)
    {
<<<<<<< origin/main
        // appsettings placeholders ("#{VAR}#", "${VAR}") are not substituted at
        // runtime — skip them so resolution falls through to real env vars.
        static string? Real(string? v)
        {
            var t = v?.Trim();
            return string.IsNullOrEmpty(t) || t.StartsWith("#{", StringComparison.Ordinal) ||
                   t.StartsWith("${", StringComparison.Ordinal) ? null : t;
        }
        var connectionString = Real(configuration["Teams:ApprovalNotifications:ConnectionString"])
            ?? Real(configuration["MessageBus:ServiceBusConnectionString"])
            ?? Real(configuration["SERVICEBUS_CONNECTION_STRING"]);
        var namespaceFqdn = Real(configuration["Teams:ApprovalNotifications:ServiceBusNamespace"])
            ?? Real(configuration["SERVICE_BUS_NAMESPACE_FQDN"])
            ?? Real(configuration["MessageBus:Namespace"]);
=======
        var connectionString = FirstResolvedConfigurationValue(
            configuration["Teams:ApprovalNotifications:ConnectionString"],
            configuration["MessageBus:ServiceBusConnectionString"],
            configuration["SERVICEBUS_CONNECTION_STRING"]);
        var namespaceFqdn = FirstResolvedConfigurationValue(
            configuration["Teams:ApprovalNotifications:ServiceBusNamespace"],
            configuration["SERVICE_BUS_NAMESPACE_FQDN"],
            configuration["MessageBus:Namespace"]);
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        var webhook = configuration["Teams:ApprovalNotifications:WebhookUrl"] ?? configuration["TEAMS_WEBHOOK_URL"];
        var options = new ServiceBusClientOptions
        {
            RetryOptions = new ServiceBusRetryOptions { MaxRetries = 0, TryTimeout = TimeSpan.FromSeconds(10) }
        };
        if (!string.IsNullOrWhiteSpace(connectionString))
            _bus = new ServiceBusClient(connectionString, options);
        else if (!string.IsNullOrWhiteSpace(namespaceFqdn))
            _bus = new ServiceBusClient(namespaceFqdn, global::Common.Fabric.Security.AzureCredentialFactory.Create(), options);
        else
            throw new InvalidOperationException(
                "Approval notification Service Bus is not configured: set MessageBus:ServiceBusConnectionString or a namespace FQDN");
        // Direct webhook is optional: SendBusAsync publishes to korenet-infrastructure-events,
        // which the msteams-notification dispatcher already fans out to Teams.
        _webhook = Uri.TryCreate(webhook, UriKind.Absolute, out var uri) && uri.Scheme == Uri.UriSchemeHttps ? uri : null;
        _http = http;
        _sender = _bus.CreateSender("korenet-infrastructure-events");
        _errors = _bus.CreateSender("korenet-infrastructure-errors");
    }

    private static string? FirstResolvedConfigurationValue(params string?[] values)
    {
        foreach (var value in values)
        {
            if (string.IsNullOrWhiteSpace(value))
                continue;
            var trimmed = value.Trim();
            if (trimmed.StartsWith("${", StringComparison.Ordinal)
                || trimmed.StartsWith("#{", StringComparison.Ordinal))
                continue;
            return value;
        }
        return null;
    }

    public Task SendBusAsync(TeamsApprovalOutboxEntry entry, CancellationToken cancellationToken) =>
        (entry.IsError ? _errors : _sender).SendMessageAsync(new ServiceBusMessage(JsonSerializer.Serialize(new
        {
            eventId = entry.Id, correlationId = entry.CorrelationId, causationId = entry.Id,
            eventType = entry.EventType, timestampUtc = entry.CreatedAt, source = "teams-approval-outbox", severity = entry.IsError ? "HIGH" : "INFO"
        })) { MessageId = entry.Id.ToString(), CorrelationId = entry.CorrelationId.ToString(),
            Subject = entry.EventType, ContentType = "application/json" }, cancellationToken);

    public async Task SendTeamsAsync(TeamsApprovalOutboxEntry entry, CancellationToken cancellationToken)
    {
        if (_webhook is null)
            return;
        using var request = new HttpRequestMessage(HttpMethod.Post, _webhook)
        {
            Content = new StringContent(JsonSerializer.Serialize(new
            {
                text = $"{entry.EventType}; eventId={entry.Id}; correlationId={entry.CorrelationId}. Decision evidence only; no execution authorization."
            }), System.Text.Encoding.UTF8, "application/json")
        };
        using var response = await _http.CreateClient("TeamsApprovalNotifications").SendAsync(request, cancellationToken);
        if (!response.IsSuccessStatusCode) throw new HttpRequestException("Teams approval notification rejected");
    }

    public async ValueTask DisposeAsync()
    {
        await _sender.DisposeAsync();
        await _errors.DisposeAsync();
        await _bus.DisposeAsync();
    }
}

public sealed class TeamsApprovalOutboxDispatcher(FabricDbContext database,
    ITeamsApprovalNotificationSink sink, ILogger<TeamsApprovalOutboxDispatcher> logger)
{
    public async Task<bool> DispatchOneAsync(CancellationToken cancellationToken)
    {
        await using var transaction = await database.Database.BeginTransactionAsync(cancellationToken);
        database.ChangeTracker.Clear();
        var isSqlServer = database.Database.IsSqlServer();
        // SQL Server cannot use a filtered index for an OR predicate, so each pending flag
        // is seeked separately (IX_teams_approval_outbox_{bus,teams}_pending) without update
        // locks; only the earliest due row of the two is then claimed with UPDLOCK.
        var entries = await database.TeamsApprovalOutbox.FromSqlRaw(isSqlServer ? """
            WITH pick AS (
                SELECT TOP 1 id FROM (
                    SELECT * FROM (
                        SELECT TOP 1 id, next_attempt_at FROM teams.teams_approval_outbox WITH (READPAST)
                        WHERE bus_delivered = 0 AND next_attempt_at <= SYSUTCDATETIME()
                        ORDER BY next_attempt_at, id) AS bus_pending
                    UNION ALL
                    SELECT * FROM (
                        SELECT TOP 1 id, next_attempt_at FROM teams.teams_approval_outbox WITH (READPAST)
                        WHERE teams_delivered = 0 AND next_attempt_at <= SYSUTCDATETIME()
                        ORDER BY next_attempt_at, id) AS teams_pending
                ) AS pending
                ORDER BY next_attempt_at, id)
            SELECT outbox.* FROM teams.teams_approval_outbox AS outbox WITH (UPDLOCK, READPAST)
            JOIN pick ON outbox.id = pick.id
            WHERE (outbox.bus_delivered = 0 OR outbox.teams_delivered = 0)
              AND outbox.next_attempt_at <= SYSUTCDATETIME()
            """ : """
            SELECT * FROM teams.teams_approval_outbox
            WHERE (NOT bus_delivered OR NOT teams_delivered) AND next_attempt_at <= now()
            ORDER BY next_attempt_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
            """).ToListAsync(cancellationToken);
        if (entries.Count == 0) return false;
        var entry = entries[0];
        entry.Attempts++;
        entry.LastError = null;
        if (!entry.BusDelivered) entry.BusDelivered = await DeliverAsync("EventBus", sink.SendBusAsync, entry, cancellationToken);
        if (!entry.TeamsDelivered) entry.TeamsDelivered = await DeliverAsync("Teams", sink.SendTeamsAsync, entry, cancellationToken);
        entry.NextAttemptAt = DateTimeOffset.UtcNow.AddSeconds(Math.Min(300, Math.Pow(2, Math.Min(entry.Attempts, 8))) + Random.Shared.Next(1, 5)).UtcDateTime;
        await database.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return true;
    }

    private async Task<bool> DeliverAsync(string destination,
        Func<TeamsApprovalOutboxEntry, CancellationToken, Task> send, TeamsApprovalOutboxEntry entry, CancellationToken cancellationToken)
    {
        try
        {
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(TimeSpan.FromSeconds(15));
            await send(entry, timeout.Token);
            return true;
        }
        catch (Exception error) when (!cancellationToken.IsCancellationRequested)
        {
            entry.LastError = $"{destination}:{error.GetType().Name}";
            logger.LogError("Approval notification pending; source=teams-approval-outbox severity=HIGH timestampUtc={TimestampUtc} correlationId={CorrelationId} eventId={EventId} destination={Destination} errorType={ErrorType}",
                DateTime.UtcNow, entry.CorrelationId, entry.Id, destination, error.GetType().Name);
            return false;
        }
    }
}

public sealed class TeamsApprovalOutboxWorker(IServiceScopeFactory scopes, ILogger<TeamsApprovalOutboxWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(5));
        while (await timer.WaitForNextTickAsync(stoppingToken))
        {
            try
            {
                // Async scope: TeamsApprovalNotificationSink is IAsyncDisposable-only;
                // a sync Dispose() throws InvalidOperationException every cycle.
                await using var scope = scopes.CreateAsyncScope();
                var dispatcher = scope.ServiceProvider.GetRequiredService<TeamsApprovalOutboxDispatcher>();
                for (var count = 0; count < 20 && await dispatcher.DispatchOneAsync(stoppingToken); count++) { }
            }
            catch (Exception error) when (!stoppingToken.IsCancellationRequested)
            {
                logger.LogError("Approval outbox unavailable; source=teams-approval-outbox severity=HIGH timestampUtc={TimestampUtc} correlationId={CorrelationId} errorType={ErrorType}",
                    DateTime.UtcNow, Guid.NewGuid(), error.GetType().Name);
            }
        }
    }
}
