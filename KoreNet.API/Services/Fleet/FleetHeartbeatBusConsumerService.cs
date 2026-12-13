using System;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Security;
using KoreNet.API.Auth;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Fleet
{
    /// <summary>
    /// Subscribes to the <c>sentinel-events</c> Service Bus topic and feeds
    /// <c>agent.heartbeat</c>-labelled messages into the in-memory
    /// <see cref="IFleetHeartbeatStore"/>.
    /// <para>
    /// This is the bus complement to <see cref="FleetHeartbeatController"/>:
    /// any agent in the fleet may publish a heartbeat to Service Bus and be
    /// tracked here, without requiring HTTP connectivity to the API.
    /// </para>
    /// <para>
    /// Peek-lock discipline: every received message is explicitly completed,
    /// abandoned, or dead-lettered.  Heartbeats whose <c>agentId</c> is not in
    /// the fleet registry are dead-lettered with reason
    /// <c>agent-not-in-registry</c>.  Malformed JSON envelopes are
    /// dead-lettered with reason <c>malformed-heartbeat</c>.  Messages with a
    /// non-heartbeat subject are completed without action (the
    /// <c>sentinel-events</c> topic carries multiple event families; only
    /// heartbeats are handled here).
    /// </para>
    /// </summary>
    public sealed class FleetHeartbeatBusConsumerService : BackgroundService
    {
        private readonly FleetHeartbeatBusConsumerOptions _options;
        private readonly IFleetRegistry _registry;
        private readonly IFleetHeartbeatStore _store;
        private readonly IFleetAgentLickKeyProvider _agentLickKeys;
        private readonly ILogger<FleetHeartbeatBusConsumerService> _logger;

        private ServiceBusClient? _client;
        private ServiceBusProcessor? _processor;

        public FleetHeartbeatBusConsumerService(
            FleetHeartbeatBusConsumerOptions options,
            IFleetRegistry registry,
            IFleetHeartbeatStore store,
            IFleetAgentLickKeyProvider agentLickKeys,
            ILogger<FleetHeartbeatBusConsumerService> logger)
        {
            _options  = options;
            _registry = registry;
            _store    = store;
            _agentLickKeys = agentLickKeys;
            _logger   = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            if (!_options.Enabled)
            {
                _logger.LogInformation("Fleet heartbeat bus consumer disabled via Fleet:HeartbeatConsumer:Enabled=false");
                return;
            }

            try
            {
                _client = BuildClient();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat bus consumer: no Service Bus client could be built; consumer disabled. " +
                    "HTTP heartbeat path remains active.");
                return;
            }

            var processorOptions = new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls   = Math.Max(1, _options.MaxConcurrentCalls),
                PrefetchCount        = 0,
                ReceiveMode          = ServiceBusReceiveMode.PeekLock,
            };

            try
            {
                _processor = _client.CreateProcessor(_options.HeartbeatTopic, _options.SubscriptionName, processorOptions);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat bus consumer: failed to create processor for topic={Topic} subscription={Subscription}. Consumer disabled.",
                    _options.HeartbeatTopic, _options.SubscriptionName);
                return;
            }

            _processor.ProcessMessageAsync += OnMessageAsync;
            _processor.ProcessErrorAsync   += OnProcessErrorAsync;

            try
            {
                await _processor.StartProcessingAsync(stoppingToken);
                _logger.LogInformation(
                    "Fleet heartbeat bus consumer started on topic={Topic} subscription={Subscription}",
                    _options.HeartbeatTopic, _options.SubscriptionName);

                await Task.Delay(Timeout.Infinite, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                // graceful shutdown
            }
            finally
            {
                try
                {
                    if (_processor is not null)
                    {
                        await _processor.StopProcessingAsync(CancellationToken.None);
                        await _processor.DisposeAsync();
                    }
                    if (_client is not null)
                        await _client.DisposeAsync();
                }
                catch (Exception ex)
                {
                    _logger.LogDebug(ex, "Fleet heartbeat bus consumer: error during shutdown");
                }
            }
        }

        private ServiceBusClient BuildClient()
        {
            if (!string.IsNullOrWhiteSpace(_options.ServiceBusNamespaceFqdn))
            {
                _logger.LogInformation(
                    "Fleet heartbeat bus consumer: connecting to namespace FQDN {Fqdn} via Workload Identity",
                    _options.ServiceBusNamespaceFqdn);
                return new ServiceBusClient(_options.ServiceBusNamespaceFqdn, new DefaultAzureCredential());
            }

            if (!string.IsNullOrWhiteSpace(_options.ServiceBusConnectionString))
            {
                _logger.LogInformation(
                    "Fleet heartbeat bus consumer: connecting via connection string fallback");
                return new ServiceBusClient(_options.ServiceBusConnectionString);
            }

            throw new InvalidOperationException(
                "Neither ServiceBusNamespaceFqdn nor ServiceBusConnectionString configured for Fleet:HeartbeatConsumer.");
        }

        private async Task OnMessageAsync(ProcessMessageEventArgs args)
        {
            var subject = args.Message.Subject;
            if (!string.Equals(subject, FleetHeartbeatEnvelopeParser.HeartbeatSubject, StringComparison.OrdinalIgnoreCase))
            {
                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                return;
            }

            string body;
            try
            {
                body = Encoding.UTF8.GetString(args.Message.Body.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Fleet heartbeat bus consumer: failed to decode message body");
                await DeadLetterAsync(args, "body-decode-failed", ex.Message);
                return;
            }

            var envelope = FleetHeartbeatEnvelopeParser.TryParse(body);
            if (envelope is null)
            {
                _logger.LogWarning(
                    "Fleet heartbeat bus consumer: malformed envelope, MessageId={MessageId}",
                    args.Message.MessageId);
                await DeadLetterAsync(args, "malformed-heartbeat", "envelope did not parse to a valid agentId");
                return;
            }

            var canonicalAgentId = TryResolveCanonicalAgentId(envelope.AgentId);
            if (canonicalAgentId is null)
            {
                _logger.LogInformation(
                    "Fleet heartbeat bus consumer: unknown agentId={AgentId} (MessageId={MessageId})",
                    envelope.AgentId, args.Message.MessageId);
                // Expected noise (agents not yet in the registry, retired agents, or
                // ShortName drift). Complete (drop) rather than dead-letter so the DLQ
                // does not accumulate unbounded — dead-lettered messages have no TTL and
                // previously grew past 227k, contributing to a sentinel-events 1GB topic
                // overflow. Genuinely malformed envelopes are still dead-lettered below.
                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                return;
            }

            if (_options.MaxHeartbeatAgeSeconds > 0 && envelope.ReportedAt is { } reported)
            {
                var age = DateTime.UtcNow - reported;
                if (age > TimeSpan.FromSeconds(_options.MaxHeartbeatAgeSeconds))
                {
                    _logger.LogInformation(
                        "Fleet heartbeat bus consumer: stale heartbeat for {AgentId}, age={Age}s",
                        envelope.AgentId, age.TotalSeconds);
                    // Stale heartbeats carry no value and can never become valid; complete
                    // (drop) rather than dead-letter to keep the DLQ bounded (see the
                    // agent-not-in-registry note above).
                    await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                    return;
                }
            }

            // Non-synthetic bus heartbeats count as agent-reported liveness, so
            // they must carry the same per-agent LICK attestation as the HTTP
            // ingress path. Synthetic roster sweeps remain explicitly accepted
            // for contrast/activity, but can never be promoted to self-reports.
            if (envelope.Synthetic is not { Length: > 0 })
            {
                var validSignature = await VerifyBusLickSignatureAsync(envelope, canonicalAgentId, args.CancellationToken);
                if (!validSignature)
                {
                    _logger.LogWarning(
                        "Fleet heartbeat bus consumer: dropping unsigned or invalidly signed self-report agentId={AgentId} MessageId={MessageId}",
                        envelope.AgentId, args.Message.MessageId);
                    await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                    return;
                }
            }

            try
            {
                // Always record under the canonical registry AgentId (UUID) so the heartbeat
                // is reachable from FleetController.QueryFleet and FleetHeartbeatController.GetHeartbeats,
                // both of which key their store lookups by registry AgentId.  Heartbeats arriving with
                // a ShortName as the envelope agentId would otherwise be silently invisible to readers.
                // A producer-declared synthetic marker forces swept
                // classification downstream — proxy-emitted heartbeats must
                // never be readable as agent self-reported liveness.
                var source = envelope.Synthetic is { Length: > 0 } syn
                    ? $"roster-sweep:{syn}:{envelope.Source ?? "bus"}"
                    : envelope.Source ?? "bus";
                _store.Record(
                    agentId:    canonicalAgentId,
                    source:     source,
                    errorCount: envelope.ErrorCount,
                    load:       envelope.CurrentLoad);

                _logger.LogDebug(
                    "Fleet heartbeat bus consumer: recorded heartbeat agentId={AgentId} (raw={Raw}) source={Source} errorCount={ErrorCount}",
                    canonicalAgentId, envelope.AgentId, envelope.Source ?? "bus", envelope.ErrorCount);

                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat bus consumer: failed to record heartbeat for {AgentId}; abandoning for redelivery",
                    canonicalAgentId);
                await args.AbandonMessageAsync(args.Message, cancellationToken: args.CancellationToken);
            }
        }


        private async Task<bool> VerifyBusLickSignatureAsync(
            FleetHeartbeatEnvelope envelope,
            string canonicalAgentId,
            CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(envelope.LickSignature) ||
                string.IsNullOrWhiteSpace(envelope.LickTimestamp) ||
                string.IsNullOrWhiteSpace(envelope.LickAgent) ||
                !string.Equals(envelope.LickAgent, envelope.AgentId, StringComparison.OrdinalIgnoreCase) ||
                !long.TryParse(envelope.LickTimestamp, out var ts))
            {
                return false;
            }

            var skewSeconds = 120;
            var delta = Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - ts);
            if (delta > skewSeconds)
                return false;

            var key = await _agentLickKeys.TryGetKeyAsync(canonicalAgentId, ct);
            if (key is null)
                return false;

            // Bus envelopes sign the registry identity as the canonical input;
            // LickHmac appends the timestamp separator exactly as on HTTP.
            var expected = LickHmac.ComputeHexHmac(envelope.AgentId, envelope.LickTimestamp, key);
            return LickHmac.EqualsSig(expected, envelope.LickSignature);
        }

        /// <summary>
        /// Returns the canonical <see cref="FleetAgent.AgentId"/> (UUID) for the supplied envelope
        /// agentId — which may itself be a UUID or a registry <c>ShortName</c> — or <c>null</c> if
        /// the agent is not present in the registry.
        /// </summary>
        private string? TryResolveCanonicalAgentId(string envelopeAgentId)
        {
            var normalizedEnvelope = NormalizeAgentIdentity(envelopeAgentId);
            foreach (var agent in _registry.Agents)
            {
                if (string.Equals(agent.AgentId, envelopeAgentId, StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(agent.ShortName, envelopeAgentId, StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(agent.DisplayName, envelopeAgentId, StringComparison.OrdinalIgnoreCase) ||
                    normalizedEnvelope == NormalizeAgentIdentity(agent.ShortName) ||
                    normalizedEnvelope == NormalizeAgentIdentity(agent.DisplayName))
                {
                    return agent.AgentId;
                }
            }
            return null;
        }

        private static string NormalizeAgentIdentity(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
                return string.Empty;
            var chars = value.Trim().ToLowerInvariant()
                .Where(char.IsLetterOrDigit)
                .ToArray();
            return new string(chars);
        }

        private async Task DeadLetterAsync(ProcessMessageEventArgs args, string reason, string description)
        {
            try
            {
                await args.DeadLetterMessageAsync(
                    args.Message,
                    deadLetterReason: reason,
                    deadLetterErrorDescription: description,
                    cancellationToken: args.CancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat bus consumer: dead-letter call failed (reason={Reason}); completing to avoid redelivery loop",
                    reason);
                try
                {
                    await args.CompleteMessageAsync(args.Message, args.CancellationToken);
                }
                catch (Exception cex)
                {
                    _logger.LogWarning(cex,
                        "Fleet heartbeat bus consumer: complete after failed dead-letter also failed; broker will redeliver on lock expiry");
                }
            }
        }

        private Task OnProcessErrorAsync(ProcessErrorEventArgs args)
        {
            _logger.LogWarning(args.Exception,
                "Fleet heartbeat bus consumer error: source={Source} entityPath={EntityPath}",
                args.ErrorSource, args.EntityPath);
            return Task.CompletedTask;
        }
    }
}
