using System;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Interface for Genesis Reconcile audit service.
    /// </summary>
    public interface IGenesisReconcileAuditService
    {
        Task SaveRunHeaderAsync(string runId, GenesisReconcileRunHeader header, CancellationToken ct = default);
        Task SaveReconcilePlanAsync(string runId, ReconcilePlan plan, CancellationToken ct = default);
        Task SaveDryRunReportAsync(string runId, string report, CancellationToken ct = default);
        Task SaveExceptionsCsvAsync(string runId, string csv, CancellationToken ct = default);
        Task SaveCompletionCertificateAsync(string runId, GenesisReconcileCompletionCertificate certificate, CancellationToken ct = default);
        Task SaveJobExecutionResultAsync(string runId, JobExecutionResult result, CancellationToken ct = default);
        Task AppendExecutionResultAsync(string runId, ActionExecutionResult result, CancellationToken ct = default);
        Task<GenesisReconcileRunHeader?> GetRunHeaderAsync(string runId, CancellationToken ct = default);
        Task<ReconcilePlan?> GetReconcilePlanAsync(string runId, CancellationToken ct = default);
        Task<GenesisReconcileCompletionCertificate?> GetCompletionCertificateAsync(string runId, CancellationToken ct = default);
    }

    /// <summary>
    /// File-based implementation of Genesis Reconcile audit service.
    /// Stores audit artifacts locally with optional blob storage upload via HTTP.
    /// </summary>
    public class FileBasedGenesisReconcileAuditService : IGenesisReconcileAuditService
    {
        private readonly ILogger<FileBasedGenesisReconcileAuditService> _logger;
        private readonly GenesisReconcileConfig _config;
        private readonly HttpClient? _httpClient;
        private readonly string _localAuditPath;
        private readonly string? _remoteStorageEndpoint;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        };

        public FileBasedGenesisReconcileAuditService(
            ILogger<FileBasedGenesisReconcileAuditService> logger,
            IOptions<GenesisReconcileConfig> config,
            IHttpClientFactory? httpClientFactory = null)
        {
            _logger = logger;
            _config = config.Value;

            _remoteStorageEndpoint = Environment.GetEnvironmentVariable("GENESIS_REMOTE_STORAGE_ENDPOINT");
            if (!string.IsNullOrEmpty(_remoteStorageEndpoint) && httpClientFactory != null)
            {
                _httpClient = httpClientFactory.CreateClient("BlobStorage");
            }

            _localAuditPath = Environment.GetEnvironmentVariable("GENESIS_LOCAL_AUDIT_PATH")
                ?? Path.Combine(Path.GetTempPath(), "gbcc_audit");
        }

        public async Task SaveRunHeaderAsync(string runId, GenesisReconcileRunHeader header, CancellationToken ct = default)
        {
            var json = JsonSerializer.Serialize(header, JsonOptions);
            await SaveArtifactAsync(runId, "run_header.json", json, ct);

            _logger.LogInformation("Saved run header for run {RunId}", runId);
        }

        public async Task SaveReconcilePlanAsync(string runId, ReconcilePlan plan, CancellationToken ct = default)
        {
            var json = JsonSerializer.Serialize(plan, JsonOptions);
            await SaveArtifactAsync(runId, "reconcile_plan.json", json, ct);

            _logger.LogInformation("Saved reconcile plan for run {RunId} with {ActionCount} actions", runId, plan.Actions.Count);
        }

        public async Task SaveDryRunReportAsync(string runId, string report, CancellationToken ct = default)
        {
            await SaveArtifactAsync(runId, "dry_run_report.md", report, ct);

            _logger.LogInformation("Saved dry run report for run {RunId}", runId);
        }

        public async Task SaveExceptionsCsvAsync(string runId, string csv, CancellationToken ct = default)
        {
            await SaveArtifactAsync(runId, "exceptions.csv", csv, ct);

            _logger.LogInformation("Saved exceptions CSV for run {RunId}", runId);
        }

        public async Task SaveCompletionCertificateAsync(string runId, GenesisReconcileCompletionCertificate certificate, CancellationToken ct = default)
        {
            var json = JsonSerializer.Serialize(certificate, JsonOptions);
            await SaveArtifactAsync(runId, "completion_certificate.json", json, ct);

            _logger.LogInformation("Saved completion certificate for run {RunId}", runId);
        }

        public async Task SaveJobExecutionResultAsync(string runId, JobExecutionResult result, CancellationToken ct = default)
        {
            var json = JsonSerializer.Serialize(result, JsonOptions);
            var fileName = $"job_result_batch_{result.BatchNumber}.json";
            await SaveArtifactAsync(runId, fileName, json, ct);

            _logger.LogInformation(
                "Saved job execution result for run {RunId}, batch {BatchNumber}",
                runId, result.BatchNumber);
        }

        public async Task AppendExecutionResultAsync(string runId, ActionExecutionResult result, CancellationToken ct = default)
        {
            var jsonLine = JsonSerializer.Serialize(result, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            await AppendToArtifactAsync(runId, "execution_results.jsonl", jsonLine + "\n", ct);
        }

        public async Task<GenesisReconcileRunHeader?> GetRunHeaderAsync(string runId, CancellationToken ct = default)
        {
            var json = await GetArtifactAsync(runId, "run_header.json", ct);
            if (string.IsNullOrEmpty(json))
            {
                return null;
            }

            return JsonSerializer.Deserialize<GenesisReconcileRunHeader>(json, JsonOptions);
        }

        public async Task<ReconcilePlan?> GetReconcilePlanAsync(string runId, CancellationToken ct = default)
        {
            var json = await GetArtifactAsync(runId, "reconcile_plan.json", ct);
            if (string.IsNullOrEmpty(json))
            {
                return null;
            }

            return JsonSerializer.Deserialize<ReconcilePlan>(json, JsonOptions);
        }

        public async Task<GenesisReconcileCompletionCertificate?> GetCompletionCertificateAsync(string runId, CancellationToken ct = default)
        {
            var json = await GetArtifactAsync(runId, "completion_certificate.json", ct);
            if (string.IsNullOrEmpty(json))
            {
                return null;
            }

            return JsonSerializer.Deserialize<GenesisReconcileCompletionCertificate>(json, JsonOptions);
        }

        private async Task SaveArtifactAsync(string runId, string fileName, string content, CancellationToken ct)
        {
            // Always save locally first
            await SaveLocalArtifactAsync(runId, fileName, content, ct);

            // Optionally upload to remote storage if configured
            if (_httpClient != null && !string.IsNullOrEmpty(_remoteStorageEndpoint))
            {
                try
                {
                    var remotePath = $"{_config.AuditStoragePath}/{runId}/{fileName}";
                    var requestUri = $"{_remoteStorageEndpoint}/{remotePath}";
                    
                    using var httpContent = new StringContent(content, Encoding.UTF8, GetContentType(fileName));
                    var response = await _httpClient.PutAsync(requestUri, httpContent, ct);
                    
                    if (response.IsSuccessStatusCode)
                    {
                        _logger.LogDebug("Uploaded artifact to remote storage: {RemotePath}", remotePath);
                    }
                    else
                    {
                        _logger.LogWarning(
                            "Failed to upload artifact to remote storage. Status: {StatusCode}",
                            response.StatusCode);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to upload artifact to remote storage. Local copy preserved.");
                }
            }
        }

        private async Task AppendToArtifactAsync(string runId, string fileName, string content, CancellationToken ct)
        {
            // Always append locally
            await AppendLocalArtifactAsync(runId, fileName, content, ct);

            // Optionally upload to remote storage if configured
            if (_httpClient != null && !string.IsNullOrEmpty(_remoteStorageEndpoint))
            {
                try
                {
                    var remotePath = $"{_config.AuditStoragePath}/{runId}/{fileName}";
                    var requestUri = $"{_remoteStorageEndpoint}/{remotePath}?append=true";
                    
                    using var httpContent = new StringContent(content, Encoding.UTF8, "application/x-ndjson");
                    var response = await _httpClient.PostAsync(requestUri, httpContent, ct);
                    
                    if (!response.IsSuccessStatusCode)
                    {
                        _logger.LogWarning(
                            "Failed to append to remote storage. Status: {StatusCode}",
                            response.StatusCode);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to append to remote storage. Local copy preserved.");
                }
            }
        }

        private async Task<string?> GetArtifactAsync(string runId, string fileName, CancellationToken ct)
        {
            // Try remote storage first if configured
            if (_httpClient != null && !string.IsNullOrEmpty(_remoteStorageEndpoint))
            {
                try
                {
                    var remotePath = $"{_config.AuditStoragePath}/{runId}/{fileName}";
                    var requestUri = $"{_remoteStorageEndpoint}/{remotePath}";
                    
                    var response = await _httpClient.GetAsync(requestUri, ct);
                    if (response.IsSuccessStatusCode)
                    {
                        return await response.Content.ReadAsStringAsync(ct);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to get artifact from remote storage. Trying local storage.");
                }
            }

            // Fall back to local storage
            return await GetLocalArtifactAsync(runId, fileName, ct);
        }

        private async Task SaveLocalArtifactAsync(string runId, string fileName, string content, CancellationToken ct)
        {
            var directory = Path.Combine(_localAuditPath, "genesis_runs", runId);
            Directory.CreateDirectory(directory);

            var filePath = Path.Combine(directory, fileName);
            await File.WriteAllTextAsync(filePath, content, ct);

            _logger.LogDebug("Saved artifact locally: {FilePath}", filePath);
        }

        private async Task AppendLocalArtifactAsync(string runId, string fileName, string content, CancellationToken ct)
        {
            var directory = Path.Combine(_localAuditPath, "genesis_runs", runId);
            Directory.CreateDirectory(directory);

            var filePath = Path.Combine(directory, fileName);
            await File.AppendAllTextAsync(filePath, content, ct);
        }

        private async Task<string?> GetLocalArtifactAsync(string runId, string fileName, CancellationToken ct)
        {
            var filePath = Path.Combine(_localAuditPath, "genesis_runs", runId, fileName);
            if (File.Exists(filePath))
            {
                return await File.ReadAllTextAsync(filePath, ct);
            }

            return null;
        }

        private static string GetContentType(string fileName)
        {
            return Path.GetExtension(fileName).ToLowerInvariant() switch
            {
                ".json" => "application/json",
                ".md" => "text/markdown",
                ".csv" => "text/csv",
                ".jsonl" => "application/x-ndjson",
                _ => "application/octet-stream"
            };
        }
    }
}
