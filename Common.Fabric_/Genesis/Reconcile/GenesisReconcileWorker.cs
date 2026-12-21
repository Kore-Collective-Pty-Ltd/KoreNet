using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Interface for the Genesis API client.
    /// </summary>
    public interface IGenesisApiClient
    {
        Task<GenesisApiResponse> ExecuteReconcileActionAsync(
            ReconcileAction action,
            string environment,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Genesis API response.
    /// </summary>
    public class GenesisApiResponse
    {
        public bool Success { get; set; }
        public string? TransactionId { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
    }

    /// <summary>
    /// Interface for job enqueuer.
    /// </summary>
    public interface IGenesisReconcileJobEnqueuer
    {
        Task EnqueueJobAsync(GenesisReconcileJobMessage job, CancellationToken ct = default);
        Task DeadLetterJobAsync(GenesisReconcileJobMessage job, string reason, CancellationToken ct = default);
    }

    /// <summary>
    /// Genesis Reconcile Worker - consumes jobs from Service Bus queue.
    /// </summary>
    public class GenesisReconcileWorker : BackgroundService
    {
        private readonly ILogger<GenesisReconcileWorker> _logger;
        private readonly IGenesisApiClient _genesisApiClient;
        private readonly IGenesisReconcileAuditService _auditService;
        private readonly IKillSwitchService _killSwitchService;
        private readonly IAuditTrail _auditTrail;
        private readonly GenesisReconcileConfig _config;
        private readonly string _connectionString;
        private ServiceBusClient? _serviceBusClient;
        private ServiceBusProcessor? _processor;

        public GenesisReconcileWorker(
            ILogger<GenesisReconcileWorker> logger,
            IGenesisApiClient genesisApiClient,
            IGenesisReconcileAuditService auditService,
            IKillSwitchService killSwitchService,
            IAuditTrail auditTrail,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _genesisApiClient = genesisApiClient;
            _auditService = auditService;
            _killSwitchService = killSwitchService;
            _auditTrail = auditTrail;
            _config = config.Value;
            _connectionString = Environment.GetEnvironmentVariable("GENESIS_SERVICEBUS_CONNECTION") ?? string.Empty;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var fqdn = Environment.GetEnvironmentVariable("GENESIS_SERVICEBUS_NAMESPACE_FQDN");
            if (string.IsNullOrWhiteSpace(_connectionString) && string.IsNullOrWhiteSpace(fqdn))
            {
                _logger.LogWarning(
                    "Neither GENESIS_SERVICEBUS_CONNECTION nor GENESIS_SERVICEBUS_NAMESPACE_FQDN configured. " +
                    "Worker will not start.");
                return;
            }

            _logger.LogInformation(
                "Starting Genesis Reconcile Worker for topic {Topic}, subscription {Subscription}",
                _config.ServiceBusTopic, _config.ServiceBusSubscription);

            try
            {
                _serviceBusClient = ServiceBusClientFactory.CreateFromExplicit(
                    fqdn,
                    _connectionString,
                    _logger,
                    clientLabel: "genesis-reconcile-worker");
                if (_serviceBusClient is null)
                {
                    _logger.LogWarning(
                        "Genesis Reconcile Worker: Service Bus client could not be constructed; worker will not start.");
                    return;
                }
                _processor = _serviceBusClient.CreateProcessor(
                    _config.ServiceBusTopic,
                    _config.ServiceBusSubscription,
                    new ServiceBusProcessorOptions
                    {
                        MaxConcurrentCalls = 10,
                        AutoCompleteMessages = false,
                        MaxAutoLockRenewalDuration = TimeSpan.FromMinutes(30)
                    });

                _processor.ProcessMessageAsync += ProcessMessageAsync;
                _processor.ProcessErrorAsync += ProcessErrorAsync;

                await _processor.StartProcessingAsync(stoppingToken);

                _logger.LogInformation("Genesis Reconcile Worker started successfully");

                await Task.Delay(Timeout.Infinite, stoppingToken);
            }
            catch (OperationCanceledException)
            {
                _logger.LogInformation("Genesis Reconcile Worker stopping...");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Genesis Reconcile Worker");
                throw;
            }
        }

        public override async Task StopAsync(CancellationToken cancellationToken)
        {
            _logger.LogInformation("Stopping Genesis Reconcile Worker...");

            if (_processor != null)
            {
                await _processor.StopProcessingAsync(cancellationToken);
                await _processor.DisposeAsync();
            }

            if (_serviceBusClient != null)
            {
                await _serviceBusClient.DisposeAsync();
            }

            await base.StopAsync(cancellationToken);
        }

        private async Task ProcessMessageAsync(ProcessMessageEventArgs args)
        {
            var messageBody = args.Message.Body.ToString();
            GenesisReconcileJobMessage? job = null;

            try
            {
                job = JsonSerializer.Deserialize<GenesisReconcileJobMessage>(messageBody);
                if (job == null)
                {
                    _logger.LogError("Failed to deserialize job message");
                    await args.DeadLetterMessageAsync(args.Message, "DESERIALIZATION_ERROR", "Failed to deserialize job message");
                    return;
                }

                _logger.LogInformation(
                    "Processing job {JobId} for run {RunId}, batch {BatchNumber}/{TotalBatches}",
                    job.JobId, job.RunId, job.BatchNumber, job.TotalBatches);

                var killSwitchStatus = await _killSwitchService.GetStatusAsync(job.Environment, args.CancellationToken);
                if (killSwitchStatus.IsEnabled)
                {
                    _logger.LogWarning(
                        "Kill switch is enabled for environment {Environment}. Abandoning job {JobId}",
                        job.Environment, job.JobId);

                    await args.AbandonMessageAsync(args.Message, new Dictionary<string, object>
                    {
                        { "kill_switch_reason", killSwitchStatus.Reason ?? "Unknown" }
                    });
                    return;
                }

                var result = await ProcessJobAsync(job, args.CancellationToken);

                await _auditService.SaveJobExecutionResultAsync(job.RunId, result, args.CancellationToken);

                await _auditTrail.LogAsync("Genesis.Reconcile.JobProcessed", new
                {
                    job.JobId,
                    job.RunId,
                    job.BatchNumber,
                    result.SuccessCount,
                    result.FailureCount,
                    result.SkippedCount,
                    Duration = result.Duration.TotalSeconds,
                    Timestamp = DateTime.UtcNow
                });

                await args.CompleteMessageAsync(args.Message);

                _logger.LogInformation(
                    "Job {JobId} completed. Success: {SuccessCount}, Failed: {FailureCount}, Skipped: {SkippedCount}",
                    job.JobId, result.SuccessCount, result.FailureCount, result.SkippedCount);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing job {JobId}", job?.JobId ?? "unknown");

                if (job != null && job.RetryCount >= _config.MaxRetries)
                {
                    _logger.LogWarning(
                        "Job {JobId} exceeded max retries ({MaxRetries}). Dead-lettering.",
                        job.JobId, _config.MaxRetries);

                    await args.DeadLetterMessageAsync(
                        args.Message,
                        "MAX_RETRIES_EXCEEDED",
                        $"Job exceeded max retries ({_config.MaxRetries}). Last error: {ex.Message}");

                    await _auditTrail.LogAsync("Genesis.Reconcile.JobDeadLettered", new
                    {
                        JobId = job.JobId,
                        RunId = job.RunId,
                        RetryCount = job.RetryCount,
                        Error = ex.Message,
                        Timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    var backoffMs = CalculateBackoff(job?.RetryCount ?? 0);
                    _logger.LogWarning(
                        "Job {JobId} failed. Scheduling retry in {BackoffMs}ms",
                        job?.JobId ?? "unknown", backoffMs);

                    await args.AbandonMessageAsync(args.Message, new Dictionary<string, object>
                    {
                        { "retry_count", (job?.RetryCount ?? 0) + 1 },
                        { "last_error", ex.Message }
                    });
                }
            }
        }

        private async Task<JobExecutionResult> ProcessJobAsync(
            GenesisReconcileJobMessage job,
            CancellationToken ct)
        {
            var result = new JobExecutionResult
            {
                JobId = job.JobId,
                RunId = job.RunId,
                BatchNumber = job.BatchNumber,
                TotalActions = job.Actions.Count,
                StartedAt = DateTime.UtcNow
            };

            foreach (var action in job.Actions)
            {
                if (ct.IsCancellationRequested)
                {
                    break;
                }

                var actionResult = await ExecuteActionAsync(action, job.Environment, ct);
                result.ActionResults.Add(actionResult);

                if (actionResult.Success)
                {
                    result.SuccessCount++;
                }
                else if (actionResult.ErrorCode == "ALREADY_COMPLETED")
                {
                    result.SkippedCount++;
                }
                else
                {
                    result.FailureCount++;
                }

                await _auditService.AppendExecutionResultAsync(job.RunId, actionResult, ct);
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            return result;
        }

        private async Task<ActionExecutionResult> ExecuteActionAsync(
            ReconcileAction action,
            string environment,
            CancellationToken ct)
        {
            var result = new ActionExecutionResult
            {
                ActionId = action.ActionId,
                TransactionId = action.TransactionId,
                IdempotencyKey = action.IdempotencyKey
            };

            try
            {
                _logger.LogDebug(
                    "Executing action {ActionId} of type {ActionType} for transaction {TransactionId}",
                    action.ActionId, action.ActionType, action.TransactionId);

                var apiResponse = await _genesisApiClient.ExecuteReconcileActionAsync(action, environment, ct);

                result.Success = apiResponse.Success;
                result.ErrorMessage = apiResponse.ErrorMessage;
                result.ErrorCode = apiResponse.ErrorCode;
                result.ResultData = apiResponse.Data;

                if (apiResponse.Success)
                {
                    _logger.LogDebug(
                        "Action {ActionId} executed successfully",
                        action.ActionId);
                }
                else
                {
                    _logger.LogWarning(
                        "Action {ActionId} failed: {ErrorCode} - {ErrorMessage}",
                        action.ActionId, apiResponse.ErrorCode, apiResponse.ErrorMessage);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing action {ActionId}", action.ActionId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.ErrorCode = "EXECUTION_EXCEPTION";
            }

            return result;
        }

        private int CalculateBackoff(int retryCount)
        {
            var backoff = _config.InitialBackoffMs * Math.Pow(_config.BackoffMultiplier, retryCount);
            return (int)Math.Min(backoff, 300000);
        }

        private Task ProcessErrorAsync(ProcessErrorEventArgs args)
        {
            _logger.LogError(args.Exception,
                "Service Bus error. Source: {Source}, Namespace: {Namespace}, Entity: {Entity}",
                args.ErrorSource, args.FullyQualifiedNamespace, args.EntityPath);

            return Task.CompletedTask;
        }
    }

    /// <summary>
    /// Service Bus job enqueuer implementation.
    /// </summary>
    public class ServiceBusGenesisReconcileJobEnqueuer : IGenesisReconcileJobEnqueuer, IAsyncDisposable
    {
        private readonly ILogger<ServiceBusGenesisReconcileJobEnqueuer> _logger;
        private readonly GenesisReconcileConfig _config;
        private readonly ServiceBusClient? _client;
        private readonly ServiceBusSender? _sender;

        public ServiceBusGenesisReconcileJobEnqueuer(
            ILogger<ServiceBusGenesisReconcileJobEnqueuer> logger,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _config = config.Value;

            var connectionString = Environment.GetEnvironmentVariable("GENESIS_SERVICEBUS_CONNECTION");
            var fqdn = Environment.GetEnvironmentVariable("GENESIS_SERVICEBUS_NAMESPACE_FQDN");
            _client = ServiceBusClientFactory.CreateFromExplicit(
                fqdn,
                connectionString,
                _logger,
                clientLabel: "genesis-reconcile-enqueuer");
            if (_client is not null)
            {
                _sender = _client.CreateSender(_config.ServiceBusTopic);
            }
        }

        public async Task EnqueueJobAsync(GenesisReconcileJobMessage job, CancellationToken ct = default)
        {
            if (_sender == null)
            {
                _logger.LogWarning("Service Bus not configured. Job {JobId} not enqueued.", job.JobId);
                return;
            }

            var messageBody = JsonSerializer.Serialize(job);
            var message = new ServiceBusMessage(messageBody)
            {
                MessageId = job.JobId,
                Subject = $"genesis-reconcile-{job.RunId}-batch-{job.BatchNumber}",
                ContentType = "application/json",
                ApplicationProperties =
                {
                    ["runId"] = job.RunId,
                    ["batchNumber"] = job.BatchNumber,
                    ["totalBatches"] = job.TotalBatches,
                    ["idempotencyKey"] = job.IdempotencyKey
                }
            };

            EventEnvelopeStamping.Apply(message, job, "service:genesis-reconcile");
            await _sender.SendMessageAsync(message, ct);

            _logger.LogInformation(
                "Enqueued job {JobId} for run {RunId}, batch {BatchNumber}/{TotalBatches}",
                job.JobId, job.RunId, job.BatchNumber, job.TotalBatches);
        }

        public async Task DeadLetterJobAsync(GenesisReconcileJobMessage job, string reason, CancellationToken ct = default)
        {
            _logger.LogWarning(
                "Dead-lettering job {JobId} for run {RunId}. Reason: {Reason}",
                job.JobId, job.RunId, reason);

        }

        public async ValueTask DisposeAsync()
        {
            if (_sender != null)
            {
                await _sender.DisposeAsync();
            }

            if (_client != null)
            {
                await _client.DisposeAsync();
            }
        }
    }

    /// <summary>
    /// Genesis API client implementation.
    /// </summary>
    public class GenesisApiClient : IGenesisApiClient
    {
        private readonly ILogger<GenesisApiClient> _logger;
        private readonly HttpClient _httpClient;
        private readonly GenesisReconcileConfig _config;

        public GenesisApiClient(
            ILogger<GenesisApiClient> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("GenesisApi");
            _config = config.Value;

            var genesisEndpoint = Environment.GetEnvironmentVariable("GENESIS_ENDPOINT_URL");
            if (!string.IsNullOrEmpty(genesisEndpoint))
            {
                _httpClient.BaseAddress = new Uri(genesisEndpoint);
            }

            var authToken = Environment.GetEnvironmentVariable("GENESIS_AUTH_TOKEN");
            if (!string.IsNullOrEmpty(authToken))
            {
                _httpClient.DefaultRequestHeaders.Authorization =
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", authToken);
            }
        }

        public async Task<GenesisApiResponse> ExecuteReconcileActionAsync(
            ReconcileAction action,
            string environment,
            CancellationToken ct = default)
        {
            var response = new GenesisApiResponse();

            try
            {
                var requestPayload = new
                {
                    mode = _config.GenesisMode,
                    resend = _config.ResendPolicy,
                    no_recredit = _config.NoRecredit,
                    preserve_refs = _config.PreserveRefs,
                    notify_ops = _config.OpsNotify,
                    environment = environment,
                    action = new
                    {
                        action_id = action.ActionId,
                        transaction_id = action.TransactionId,
                        action_type = action.ActionType,
                        idempotency_key = action.IdempotencyKey,
                        uetr = action.UETR,
                        internal_ref = action.InternalRef,
                        preserved_hash = action.PreservedHash,
                        payload = action.Payload
                    }
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(requestPayload),
                    System.Text.Encoding.UTF8,
                    "application/json");

                content.Headers.Add("X-Idempotency-Key", action.IdempotencyKey);

                var httpResponse = await _httpClient.PostAsync("/api/genesis/reconcile/execute", content, ct);

                if (httpResponse.IsSuccessStatusCode)
                {
                    var responseBody = await httpResponse.Content.ReadAsStringAsync(ct);
                    var apiResult = JsonSerializer.Deserialize<Dictionary<string, object>>(responseBody);

                    response.Success = true;
                    response.TransactionId = action.TransactionId;
                    response.Data = apiResult ?? new Dictionary<string, object>();
                }
                else
                {
                    var errorBody = await httpResponse.Content.ReadAsStringAsync(ct);
                    response.Success = false;
                    response.ErrorCode = httpResponse.StatusCode.ToString();
                    response.ErrorMessage = errorBody;

                    _logger.LogWarning(
                        "Genesis API returned {StatusCode} for action {ActionId}: {Error}",
                        httpResponse.StatusCode, action.ActionId, errorBody);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calling Genesis API for action {ActionId}", action.ActionId);

                response.Success = false;
                response.ErrorCode = "API_EXCEPTION";
                response.ErrorMessage = ex.Message;
            }

            return response;
        }
    }
}
