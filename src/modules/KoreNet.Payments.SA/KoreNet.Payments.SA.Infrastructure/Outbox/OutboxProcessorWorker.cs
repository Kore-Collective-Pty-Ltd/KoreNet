using System.Text.Json;
using KoreNet.Persistence.Postgres.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using KoreNet.Payments.SA.Infrastructure.Persistence;

namespace KoreNet.Payments.SA.Infrastructure.Outbox;

public sealed class OutboxProcessorWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<OutboxProcessorWorker> _logger;
    private readonly OutboxProcessorOptions _options;

    public OutboxProcessorWorker(
        IServiceScopeFactory scopeFactory,
        ILogger<OutboxProcessorWorker> logger,
        OutboxProcessorOptions? options = null)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _options = options ?? new OutboxProcessorOptions();
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("OutboxProcessorWorker started. Polling interval: {Interval}s, Batch size: {BatchSize}",
            _options.PollingIntervalSeconds, _options.BatchSize);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                var processedCount = await ProcessBatchAsync(stoppingToken);

                if (processedCount > 0)
                {
                    _logger.LogDebug("Outbox: Processed {Count} messages", processedCount);
                }

                await Task.Delay(TimeSpan.FromSeconds(
                    processedCount > 0 ? 1 : _options.PollingIntervalSeconds), stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OutboxProcessorWorker: Error processing outbox batch");
                await Task.Delay(TimeSpan.FromSeconds(_options.ErrorBackoffSeconds), stoppingToken);
            }
        }

        _logger.LogInformation("OutboxProcessorWorker stopped.");
    }

    private async Task<int> ProcessBatchAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<PaymentsSADbContext>();
        var publisher = scope.ServiceProvider.GetService<IOutboxMessagePublisher>();

        if (publisher is null)
        {
            _logger.LogWarning("OutboxProcessorWorker: No IOutboxMessagePublisher registered. Skipping.");
            return 0;
        }

        var pendingMessages = await dbContext.OutboxMessages
            .Where(m => m.Status == OutboxStatus.Pending && m.RetryCount < _options.MaxRetries)
            .OrderBy(m => m.CreatedAt)
            .Take(_options.BatchSize)
            .ToListAsync(ct);

        if (pendingMessages.Count == 0) return 0;

        var processedCount = 0;

        foreach (var message in pendingMessages)
        {
            try
            {
                await publisher.PublishAsync(message, ct);

                message.Status = OutboxStatus.Dispatched;
                message.DispatchedAt = DateTime.UtcNow;
                processedCount++;
            }
            catch (Exception ex)
            {
                message.RetryCount++;
                message.ErrorMessage = ex.Message;

                if (message.RetryCount >= _options.MaxRetries)
                {
                    message.Status = OutboxStatus.Failed;
                    message.FailedAt = DateTime.UtcNow;
                    _logger.LogError(ex,
                        "Outbox message {MessageId} permanently failed after {RetryCount} retries",
                        message.Id, message.RetryCount);
                }
                else
                {
                    _logger.LogWarning(ex,
                        "Outbox message {MessageId} failed (attempt {RetryCount}/{MaxRetries})",
                        message.Id, message.RetryCount, _options.MaxRetries);
                }
            }
        }

        await dbContext.SaveChangesAsync(ct);
        return processedCount;
    }
}

public interface IOutboxMessagePublisher
{
    Task PublishAsync(OutboxMessage message, CancellationToken ct = default);
}

public sealed class OutboxProcessorOptions
{
    public int PollingIntervalSeconds { get; set; } = 5;
    public int BatchSize { get; set; } = 100;
    public int MaxRetries { get; set; } = 5;
    public int ErrorBackoffSeconds { get; set; } = 30;
}
