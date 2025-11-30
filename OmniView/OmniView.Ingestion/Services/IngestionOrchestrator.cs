using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Ingestion.Services
{
    public class IngestionOrchestrator
    {
        private readonly ILogger<IngestionOrchestrator> _logger;
        private readonly OmniViewConfiguration _config;
        private readonly IEnumerable<ISourceAdapter> _adapters;

        public IngestionOrchestrator(
            ILogger<IngestionOrchestrator> logger,
            IOptions<OmniViewConfiguration> config,
            IEnumerable<ISourceAdapter> adapters)
        {
            _logger = logger;
            _config = config.Value;
            _adapters = adapters;
        }

        public async Task<IngestionResult> IngestAllSourcesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new IngestionResult
            {
                DateFrom = dateFrom,
                DateTo = dateTo,
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation(
                "Starting ingestion from all sources. DateFrom: {DateFrom}, DateTo: {DateTo}, EnabledAdapters: {Count}",
                dateFrom, dateTo, _adapters.Count(a => a.IsEnabled));

            var enabledAdapters = _adapters.Where(a => a.IsEnabled).ToList();

            var tasks = enabledAdapters.Select(async adapter =>
            {
                try
                {
                    _logger.LogInformation("Starting ingestion from {Source}", adapter.SourceName);
                    var sourceResult = await adapter.IngestTransactionsAsync(dateFrom, dateTo, accountFilter, ct);
                    return sourceResult;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to ingest from {Source}", adapter.SourceName);
                    return new SourceIngestionResult
                    {
                        SourceName = adapter.SourceName,
                        Success = false,
                        ErrorMessage = ex.Message
                    };
                }
            });

            var sourceResults = await Task.WhenAll(tasks);

            foreach (var sourceResult in sourceResults)
            {
                result.SourceResults.Add(sourceResult);

                if (sourceResult.Success)
                {
                    result.TotalTransactionsIngested += sourceResult.RecordsIngested;
                    result.Transactions.AddRange(sourceResult.Transactions);
                }
                else
                {
                    result.FailedSources.Add(sourceResult.SourceName);
                }
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            result.Success = result.FailedSources.Count == 0;

            _logger.LogInformation(
                "Ingestion completed. TotalTransactions: {Total}, SuccessfulSources: {Success}, FailedSources: {Failed}, Duration: {Duration}ms",
                result.TotalTransactionsIngested,
                result.SourceResults.Count(r => r.Success),
                result.FailedSources.Count,
                result.Duration.TotalMilliseconds);

            return result;
        }

        public async Task<IngestionResult> IngestFromSourceAsync(
            string sourceName,
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new IngestionResult
            {
                DateFrom = dateFrom,
                DateTo = dateTo,
                StartedAt = DateTime.UtcNow
            };

            var adapter = _adapters.FirstOrDefault(a => 
                a.SourceName.Equals(sourceName, StringComparison.OrdinalIgnoreCase));

            if (adapter == null)
            {
                result.Success = false;
                result.FailedSources.Add(sourceName);
                _logger.LogWarning("Source adapter not found: {Source}", sourceName);
                return result;
            }

            if (!adapter.IsEnabled)
            {
                result.Success = false;
                result.FailedSources.Add(sourceName);
                _logger.LogWarning("Source adapter is disabled: {Source}", sourceName);
                return result;
            }

            try
            {
                var sourceResult = await adapter.IngestTransactionsAsync(dateFrom, dateTo, accountFilter, ct);
                result.SourceResults.Add(sourceResult);

                if (sourceResult.Success)
                {
                    result.TotalTransactionsIngested = sourceResult.RecordsIngested;
                    result.Transactions.AddRange(sourceResult.Transactions);
                    result.Success = true;
                }
                else
                {
                    result.FailedSources.Add(sourceName);
                    result.Success = false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest from {Source}", sourceName);
                result.FailedSources.Add(sourceName);
                result.Success = false;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            return result;
        }

        public async Task<Dictionary<string, bool>> TestAllConnectionsAsync(CancellationToken ct = default)
        {
            var results = new Dictionary<string, bool>();

            var tasks = _adapters.Select(async adapter =>
            {
                try
                {
                    var isConnected = await adapter.TestConnectionAsync(ct);
                    return (adapter.SourceName, IsConnected: isConnected);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to test connection for {Source}", adapter.SourceName);
                    return (adapter.SourceName, IsConnected: false);
                }
            });

            var connectionResults = await Task.WhenAll(tasks);

            foreach (var (sourceName, isConnected) in connectionResults)
            {
                results[sourceName] = isConnected;
            }

            return results;
        }

        public List<SourceInfo> GetAvailableSources()
        {
            return _adapters.Select(a => new SourceInfo
            {
                Name = a.SourceName,
                Type = a.SourceType,
                IsEnabled = a.IsEnabled
            }).ToList();
        }
    }

    public class IngestionResult
    {
        public DateTime DateFrom { get; set; }
        public DateTime DateTo { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public bool Success { get; set; }
        public int TotalTransactionsIngested { get; set; }
        public List<TransactionUnified> Transactions { get; set; } = new();
        public List<SourceIngestionResult> SourceResults { get; set; } = new();
        public List<string> FailedSources { get; set; } = new();
    }

    public class SourceInfo
    {
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public bool IsEnabled { get; set; }
    }
}
