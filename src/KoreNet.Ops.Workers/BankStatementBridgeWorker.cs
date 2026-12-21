namespace KoreNet.Ops.Workers;

using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Grpc.Core;
using Grpc.Net.Client;
using KoreNet.AzureSql.Grpc;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

/// <summary>
/// G-P0-007 statement-store bridge. Consumes <c>BankStatementIngest</c>
/// messages from the <c>banking-rail-events</c> topic subscription and forwards
/// the full-fidelity statement payload to korenet-azuresql-host
/// (KoreNetDataService.IngestBankStatement), then records the collection
/// attempt. Idempotency is server-side on (BankBic, StatementId); the Service
/// Bus message is only completed after a successful ingest or a definitive
/// rejection — transport failures abandon for retry, malformed payloads
/// dead-letter. Nothing is silently dropped.
/// </summary>
public sealed class BankStatementBridgeWorker : BackgroundService
{
    private const string TopicName = "banking-rail-events";
    private const string DefaultSubscription = "korenet-ops-bank-statement-bridge";
    private const string DefaultEndpoint = "http://korenet-azuresql-host:8081";

    private readonly ServiceBusClient _serviceBusClient;
    private readonly IConfiguration _configuration;
    private readonly TelemetryClient _telemetryClient;
    private readonly ILogger<BankStatementBridgeWorker> _logger;

    public BankStatementBridgeWorker(
        ServiceBusClient serviceBusClient,
        IConfiguration configuration,
        TelemetryClient telemetryClient,
        ILogger<BankStatementBridgeWorker> logger)
    {
        _serviceBusClient = serviceBusClient;
        _configuration = configuration;
        _telemetryClient = telemetryClient;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var subscription = _configuration["BankStatementBridge:SubscriptionName"]
            ?? DefaultSubscription;
        var endpoint = _configuration["BankStatementBridge:AzureSqlEndpoint"]
            ?? DefaultEndpoint;

        using var channel = GrpcChannel.ForAddress(endpoint);
        var client = new KoreNetDataService.KoreNetDataServiceClient(channel);

        var processor = _serviceBusClient.CreateProcessor(
            TopicName,
            subscription,
            new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls = 4,
                PrefetchCount = 8,
            });

        processor.ProcessMessageAsync += args =>
            ProcessMessageAsync(args, client, stoppingToken);

        processor.ProcessErrorAsync += args =>
        {
            _logger.LogError(args.Exception,
                "BankStatementBridge processor error: {Source}", args.ErrorSource);
            return Task.CompletedTask;
        };

        await processor.StartProcessingAsync(stoppingToken);
        _logger.LogInformation(
            "BankStatementBridgeWorker listening on {Topic}/{Subscription} -> {Endpoint}",
            TopicName, subscription, endpoint);

        try
        {
            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("BankStatementBridgeWorker shutting down");
        }

        await processor.StopProcessingAsync();
        await processor.DisposeAsync();
    }

    private async Task ProcessMessageAsync(
        ProcessMessageEventArgs args,
        KoreNetDataService.KoreNetDataServiceClient client,
        CancellationToken stoppingToken)
    {
        var ct = args.CancellationToken;
        using var operation = _telemetryClient.StartOperation<RequestTelemetry>(
            "BankStatementBridge");

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(args.Message.Body);
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "BankStatementIngest payload is not JSON; dead-lettering");
            await args.DeadLetterMessageAsync(
                args.Message, "MalformedPayload", ex.Message, cancellationToken: ct);
            return;
        }

        using (document)
        {
            var root = document.RootElement;

            // The subscription may carry sibling event types during rollout;
            // complete anything that is not ours rather than poisoning the queue.
            if (!BankStatementBridgeMapper.IsBridgeMessage(root))
            {
                await args.CompleteMessageAsync(args.Message, ct);
                return;
            }

            if (!BankStatementBridgeMapper.TryMapStatementIngest(root, out var request))
            {
                _logger.LogError(
                    "BankStatementIngest missing bank BIC or statement id; dead-lettering corr={CorrelationId}",
                    request.CorrelationId);
                await args.DeadLetterMessageAsync(
                    args.Message, "MissingStatementIdentity",
                    "bankBic and statementId are required", cancellationToken: ct);
                return;
            }

            try
            {
                var response = await client.IngestBankStatementAsync(request, cancellationToken: ct);
                await RecordAttemptAsync(client, request, "INGESTED",
                    response.Message ?? "ingested", ct);

                _telemetryClient.TrackEvent("BankStatementBridged", new Dictionary<string, string>
                {
                    ["BankBic"] = request.Statement?.BankBic ?? string.Empty,
                    ["StatementId"] = request.Statement?.StatementId ?? string.Empty,
                    ["Entries"] = (request.Entries?.Count ?? 0).ToString(),
                });

                await args.CompleteMessageAsync(args.Message, ct);
            }
            catch (RpcException ex) when (IsDefinitiveRejection(ex.StatusCode))
            {
                // The store refused the payload itself — replaying cannot help.
                _logger.LogWarning(ex,
                    "IngestBankStatement definitively rejected {Bic}/{StatementId}: {Status}",
                    request.Statement?.BankBic, request.Statement?.StatementId, ex.StatusCode);
                await RecordAttemptAsync(client, request, "TRANSPORT_FAILED",
                    $"rejected:{ex.StatusCode}", CancellationToken.None);
                await args.DeadLetterMessageAsync(
                    args.Message, "IngestRejected", ex.Status.Detail, cancellationToken: ct);
            }
            catch (Exception ex)
            {
                // Transport/availability failure — record the attempt and
                // abandon so Service Bus redelivers (server-side idempotency on
                // (BankBic, StatementId) makes the replay safe).
                _logger.LogError(ex,
                    "IngestBankStatement failed for {Bic}/{StatementId}; abandoning for retry",
                    request.Statement?.BankBic, request.Statement?.StatementId);
                operation.Telemetry.Success = false;
                await RecordAttemptAsync(client, request, "TRANSPORT_FAILED",
                    $"{ex.GetType().Name}:{ex.Message}", CancellationToken.None);
                await args.AbandonMessageAsync(args.Message, cancellationToken: ct);
            }
        }
    }

    private async Task RecordAttemptAsync(
        KoreNetDataService.KoreNetDataServiceClient client,
        IngestBankStatementRequest request,
        string outcome,
        string detail,
        CancellationToken ct)
    {
        try
        {
            await client.RecordCollectionAttemptAsync(
                BankStatementBridgeMapper.BuildCollectionAttempt(request, outcome, detail),
                cancellationToken: ct);
        }
        catch (Exception ex)
        {
            // The attempt record is observability, not the ingest itself — a
            // failure here must not turn a stored statement into a redelivery.
            _logger.LogWarning(ex,
                "RecordCollectionAttempt({Outcome}) failed for {Bic}/{StatementId}",
                outcome, request.Statement?.BankBic, request.Statement?.StatementId);
        }
    }

    /// <summary>
    /// Statuses where redelivery cannot change the outcome. Everything else
    /// (Unavailable, DeadlineExceeded, ResourceExhausted, cancelled) is
    /// transient and abandons for retry.
    /// </summary>
    private static bool IsDefinitiveRejection(StatusCode code) => code is
        StatusCode.InvalidArgument
        or StatusCode.NotFound
        or StatusCode.Unimplemented
        or StatusCode.PermissionDenied
        or StatusCode.Unauthenticated;
}
