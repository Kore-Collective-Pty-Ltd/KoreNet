using KoreNet.Common.Krpt;
using System.Text.Json;
using KoreNet.Persistence.SqlServer.Krpt;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public sealed class KrptUetrOutboxReplayWorker : BackgroundService
{
    private readonly KrptUetrOutboxHostBinding _binding;
    private readonly KrptUetrOutboxOptions _options;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly Func<IServiceProvider, IEventPublisher> _publisherFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<KrptUetrOutboxReplayWorker> _logger;

    public KrptUetrOutboxReplayWorker(KrptUetrOutboxHostBinding binding, KrptUetrOutboxOptions options,
        IServiceScopeFactory scopeFactory, Func<IServiceProvider, IEventPublisher> publisherFactory,
        IConfiguration configuration, ILogger<KrptUetrOutboxReplayWorker> logger)
    {
        options.Validate();
        if (!options.Enabled)
            throw new InvalidOperationException("UETR replay is not enabled.");
        _binding = binding;
        _options = options;
        _scopeFactory = scopeFactory;
        _publisherFactory = publisherFactory;
        _configuration = configuration;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            foreach (var tenantId in _binding.AuthenticatedTenants.Values)
            {
                await ReplayTenantOnceAsync(tenantId, stoppingToken);
                await Task.Delay(_options.PollInterval, stoppingToken);
            }
        }
    }

    internal async Task<bool> ReplayTenantOnceAsync(Guid tenantId, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (!_binding.AuthenticatedTenants.Values.Contains(tenantId))
            throw new UnauthorizedAccessException("Tenant is outside the reviewed UETR replay binding.");
        await using var scope = _scopeFactory.CreateAsyncScope();
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(_options.AttemptTimeout);
        try
        {
            var sink = new KrptUetrOutboxAuditSink(tenantId,
                scope.ServiceProvider.GetRequiredService<SqlServerKrptAuditOutbox>(),
                scope.ServiceProvider.GetRequiredService<KrptUetrAuditSink>());
            return await sink.DeliverNextAsync(_options.MaxAttempts, _options.DeliveryTimeout, deadline.Token);
        }
        catch (Exception) when (!ct.IsCancellationRequested)
        {
            await ReportFailureAsync(scope.ServiceProvider, tenantId, ct);
            return false;
        }
    }

    private async Task ReportFailureAsync(IServiceProvider provider, Guid tenantId, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("D");
        var timestamp = DateTimeOffset.UtcNow;
        var failure = new
        {
            eventType = "krpt.uetr.outbox.replay.failed", correlationId, causationId = correlationId,
            tenantId, timestampUtc = timestamp, severity = "HIGH", source = "krpt-uetr-outbox-replay",
            status = "REPLAY_FAILED_OR_ACKNOWLEDGEMENT_UNKNOWN", deliveryConfirmed = false,
        };
        var reportingFailed = false;
        try
        {
            _logger.LogError("{KrptUetrOutboxFailure}", JsonSerializer.Serialize(failure));
        }
        catch (Exception)
        {
            reportingFailed = true;
        }
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await _publisherFactory(provider).PublishAsync("korenet-infrastructure-errors", failure, deadline.Token)
                .WaitAsync(deadline.Token);
        }
        catch (Exception)
        {
            reportingFailed = true;
        }
        using var alertDeadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        alertDeadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            reportingFailed |= !await provider.GetRequiredService<ITeamsNotificationService>().SendAlertAsync(new TeamsAlert(
                _configuration["Krpt:Uetr:TeamsChannelId"]!, "KRPT_UETR_OUTBOX", "HIGH",
                "UETR audit replay requires attention", "Delivery or acknowledgement failed; inspect pending and failed UETR audit rows.",
                "krpt-uetr-outbox-replay", timestamp.UtcDateTime,
                new Dictionary<string, string> { ["correlationId"] = correlationId, ["tenantId"] = tenantId.ToString("D") }))
                .WaitAsync(alertDeadline.Token);
        }
        catch (Exception)
        {
            reportingFailed = true;
        }
        ct.ThrowIfCancellationRequested();
        if (reportingFailed)
            throw new InvalidOperationException("UETR replay failed and failure routing was incomplete; replay stopped.");
    }
}
