using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services
{
    /// <summary>
    /// Emits an audit envelope to the <c>sentinel-events</c> Service Bus topic
    /// every time a KoreNet Teams Adaptive Card action is invoked, so Sentinel
    /// (and any other <c>sentinel-events</c> consumer) has a tamper-evident record
    /// of who executed which card verb, on which record/correlation, and in which
    /// team/channel — the "Adaptive Cards with Sentinel wiring" surface.
    ///
    /// Publication is <b>best-effort</b>: a bus outage or missing configuration
    /// never blocks the card invoke from completing. Mirrors the bus wiring in
    /// <see cref="FleetHeartbeatReporterService"/> (same topic, same
    /// <see cref="ServiceBusClientFactory"/> — Workload-Identity first, then a
    /// managed connection-string fallback).
    /// </summary>
    public sealed class SentinelCardAuditPublisher : IAsyncDisposable
    {
        /// <summary>Service Bus subject applied to every card-action audit event.</summary>
        public const string EventSubject = "teams.card.action";

        private readonly IConfiguration _configuration;
        private readonly ILogger<SentinelCardAuditPublisher> _logger;
        private readonly SemaphoreSlim _initGate = new(1, 1);

        private ServiceBusClient? _busClient;
        private ServiceBusSender? _busSender;
        private bool _initialised;

        public SentinelCardAuditPublisher(
            IConfiguration configuration,
            ILogger<SentinelCardAuditPublisher> logger)
        {
            _configuration = configuration;
            _logger = logger;
        }

        /// <summary>
        /// Publish a <c>teams.card.action</c> audit event describing an invoked
        /// Adaptive Card action. Never throws — failures are logged and swallowed.
        /// </summary>
        /// <param name="actionKind">The card verb (e.g. <c>ncd.logCall</c>).</param>
        /// <param name="correlationId">Correlation id carried on the card, if any.</param>
        /// <param name="context">Free-form card context (team, recordId, mode, …).</param>
        public async Task PublishCardActionAsync(
            string actionKind,
            string? correlationId,
            IReadOnlyDictionary<string, string?>? context,
            CancellationToken cancellationToken = default)
        {
            if (!_configuration.GetValue("Sentinel:CardAuditEnabled", true))
            {
                return;
            }

            var sender = await GetBusSenderAsync(cancellationToken).ConfigureAwait(false);
            if (sender is null)
            {
                return;
            }

            try
            {
                var effectiveCorrelation = string.IsNullOrWhiteSpace(correlationId)
                    ? Guid.NewGuid().ToString("D")
                    : correlationId!;

                var payload = new Dictionary<string, object?>
                {
                    ["eventType"] = EventSubject,
                    ["actionKind"] = actionKind,
                    ["source"] = "msteams-notification",
                    ["appId"] = "ec240c51-f030-4c33-8691-55d7a9dffb0b",
                    ["correlationId"] = effectiveCorrelation,
                    ["observedAt"] = DateTime.UtcNow.ToString("o"),
                };
                if (context is not null)
                {
                    foreach (var kvp in context)
                    {
                        payload[kvp.Key] = kvp.Value;
                    }
                }

                var body = JsonSerializer.Serialize(payload);
                var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
                {
                    Subject = EventSubject,
                    ContentType = "application/json",
                    MessageId = Guid.NewGuid().ToString("D"),
                    CorrelationId = effectiveCorrelation,
                };
                message.ApplicationProperties["eventType"] = EventSubject;
                message.ApplicationProperties["actionKind"] = actionKind;
                message.ApplicationProperties["source"] = "msteams-notification";

                await sender.SendMessageAsync(message, cancellationToken).ConfigureAwait(false);
                _logger.LogInformation(
                    "Sentinel card-action audit published: kind={ActionKind} correlation={CorrelationId}",
                    actionKind, effectiveCorrelation);
            }
            catch (Exception ex) when (!cancellationToken.IsCancellationRequested)
            {
                _logger.LogWarning(ex,
                    "Sentinel card-action audit publish failed for kind={ActionKind} (card handling continues)",
                    actionKind);
            }
        }

        private async ValueTask<ServiceBusSender?> GetBusSenderAsync(CancellationToken ct)
        {
            if (_initialised)
            {
                return _busSender;
            }

            await _initGate.WaitAsync(ct).ConfigureAwait(false);
            try
            {
                if (_initialised)
                {
                    return _busSender;
                }
                _initialised = true;

                var topic = _configuration["Sentinel:CardAuditTopic"]
                    ?? _configuration["Fleet:HeartbeatTopic"]
                    ?? "sentinel-events";

                var fqdn = _configuration["Fleet:ServiceBusNamespaceFqdn"]
                    ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN");

                var conn = _configuration["Fleet:ServiceBusConnectionString"]
                    ?? _configuration["ServiceBus:ConnectionString"]
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

                _busClient = ServiceBusClientFactory.CreateFromExplicit(
                    fqdn,
                    conn,
                    _logger,
                    clientLabel: "sentinel-card-audit");

                if (_busClient is null)
                {
                    _logger.LogInformation(
                        "Sentinel card-audit publisher: bus client could not be constructed; " +
                        "card-action audit disabled (card handling still active)");
                    return null;
                }

                try
                {
                    _busSender = _busClient.CreateSender(topic);
                    return _busSender;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex,
                        "Sentinel card-audit publisher: failed to create sender for topic={Topic}; " +
                        "card-action audit disabled (card handling still active)", topic);
                    _busSender = null;
                    try { await _busClient.DisposeAsync().ConfigureAwait(false); } catch { /* ignore */ }
                    _busClient = null;
                    return null;
                }
            }
            finally
            {
                _initGate.Release();
            }
        }

        public async ValueTask DisposeAsync()
        {
            try
            {
                if (_busSender is not null)
                {
                    await _busSender.DisposeAsync().ConfigureAwait(false);
                }
                if (_busClient is not null)
                {
                    await _busClient.DisposeAsync().ConfigureAwait(false);
                }
            }
            catch
            {
                /* best-effort cleanup */
            }
            finally
            {
                _initGate.Dispose();
                GC.SuppressFinalize(this);
            }
        }
    }
}
