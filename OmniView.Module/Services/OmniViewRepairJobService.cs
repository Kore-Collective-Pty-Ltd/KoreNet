using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewRepairJobService : IOmniViewRepairJobService
    {
        private readonly ILogger<OmniViewRepairJobService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, RepairJob> _repairJobs;
        private readonly string _fabricDataEndpoint;
        private readonly string _krptEndpoint;

        public OmniViewRepairJobService(
            ILogger<OmniViewRepairJobService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _repairJobs = new ConcurrentDictionary<string, RepairJob>();
            
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
            _krptEndpoint = _configuration["OmniView:KRPTEndpoint"] ?? "https://krpt.korenet.cloud";
        }

        public async Task<RepairJob> CreateRepairJobAsync(RepairJob repairJob, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating repair job: {JobType} for {TargetEntity}",
                repairJob.JobType, repairJob.TargetEntity);

            if (string.IsNullOrEmpty(repairJob.JobId))
            {
                // PRODUCTION: Job ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            }

            repairJob.CreatedAt = DateTime.UtcNow;
            repairJob.Status = RepairJobStatus.Pending;
            repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job created");

            _repairJobs.TryAdd(repairJob.JobId, repairJob);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(repairJob);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_fabricDataEndpoint}/api/v1/repair-jobs", content, ct);
                
                _logger.LogInformation("Repair job {JobId} created successfully", repairJob.JobId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting repair job {JobId}", repairJob.JobId);
            }

            return repairJob;
        }

        public async Task<RepairJob> GetRepairJobAsync(string jobId, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching repair job {JobId}", jobId);

            if (_repairJobs.TryGetValue(jobId, out var repairJob))
            {
                return repairJob;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/repair-jobs/{jobId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedJob = System.Text.Json.JsonSerializer.Deserialize<RepairJob>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (fetchedJob != null)
                    {
                        _repairJobs.TryAdd(fetchedJob.JobId, fetchedJob);
                        return fetchedJob;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching repair job {JobId}", jobId);
            }

            return new RepairJob
            {
                JobId = jobId,
                Status = RepairJobStatus.Failed,
                ErrorMessage = "Job not found"
            };
        }

        public async Task<List<RepairJob>> GetAllRepairJobsAsync(
            RepairJobStatus? status = null, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching all repair jobs with status filter: {Status}", status);

            var jobs = _repairJobs.Values.ToList();

            if (status.HasValue)
            {
                jobs = jobs.Where(j => j.Status == status.Value).ToList();
            }

            try
            {
                var url = $"{_fabricDataEndpoint}/api/v1/repair-jobs";
                if (status.HasValue)
                {
                    url += $"?status={status.Value}";
                }

                var response = await _httpClient.GetAsync(url, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteJobs = System.Text.Json.JsonSerializer.Deserialize<List<RepairJob>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteJobs != null)
                    {
                        foreach (var job in remoteJobs)
                        {
                            if (!jobs.Any(j => j.JobId == job.JobId))
                            {
                                jobs.Add(job);
                                _repairJobs.TryAdd(job.JobId, job);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching repair jobs from FabricData");
            }

            jobs = jobs.OrderByDescending(j => j.CreatedAt).ToList();

            _logger.LogInformation("Retrieved {Count} repair jobs", jobs.Count);
            return jobs;
        }

        public async Task<RepairJob> ExecuteRepairJobAsync(string jobId, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing repair job {JobId}", jobId);

            if (!_repairJobs.TryGetValue(jobId, out var repairJob))
            {
                repairJob = await GetRepairJobAsync(jobId, ct);
            }

            if (repairJob.Status == RepairJobStatus.Completed)
            {
                _logger.LogWarning("Repair job {JobId} is already completed", jobId);
                return repairJob;
            }

            repairJob.Status = RepairJobStatus.InProgress;
            repairJob.StartedAt = DateTime.UtcNow;
            repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job execution started");

            _repairJobs[jobId] = repairJob;

            try
            {
                var executionResult = await ExecuteRepairLogicAsync(repairJob, ct);

                if (executionResult.Success)
                {
                    repairJob.Status = RepairJobStatus.Completed;
                    repairJob.Result = executionResult.Message;
                    repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job completed successfully: {executionResult.Message}");
                }
                else
                {
                    repairJob.Status = RepairJobStatus.Failed;
                    repairJob.ErrorMessage = executionResult.Message;
                    repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job failed: {executionResult.Message}");
                }

                repairJob.CompletedAt = DateTime.UtcNow;
                _repairJobs[jobId] = repairJob;

                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(repairJob);
                    var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                    
                    await _httpClient.PutAsync($"{_fabricDataEndpoint}/api/v1/repair-jobs/{jobId}", content, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error updating repair job status in FabricData");
                }

                _logger.LogInformation("Repair job {JobId} execution completed: {Status}",
                    jobId, repairJob.Status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing repair job {JobId}", jobId);
                repairJob.Status = RepairJobStatus.Failed;
                repairJob.ErrorMessage = ex.Message;
                repairJob.CompletedAt = DateTime.UtcNow;
                repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job failed with exception: {ex.Message}");
                _repairJobs[jobId] = repairJob;
            }

            return repairJob;
        }

        public async Task<bool> CancelRepairJobAsync(string jobId, CancellationToken ct = default)
        {
            _logger.LogInformation("Cancelling repair job {JobId}", jobId);

            if (!_repairJobs.TryGetValue(jobId, out var repairJob))
            {
                _logger.LogWarning("Repair job {JobId} not found for cancellation", jobId);
                return false;
            }

            if (repairJob.Status == RepairJobStatus.Completed || repairJob.Status == RepairJobStatus.Failed)
            {
                _logger.LogWarning("Cannot cancel repair job {JobId} with status {Status}", jobId, repairJob.Status);
                return false;
            }

            repairJob.Status = RepairJobStatus.Failed;
            repairJob.ErrorMessage = "Job cancelled by user";
            repairJob.CompletedAt = DateTime.UtcNow;
            repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job cancelled by user");

            _repairJobs[jobId] = repairJob;

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(new
                {
                    Status = "CANCELLED",
                    CancelledAt = DateTime.UtcNow
                });
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_fabricDataEndpoint}/api/v1/repair-jobs/{jobId}/cancel", content, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error notifying FabricData of job cancellation");
            }

            _logger.LogInformation("Repair job {JobId} cancelled successfully", jobId);
            return true;
        }

        public async Task<RepairJob> RetryRepairJobAsync(string jobId, CancellationToken ct = default)
        {
            _logger.LogInformation("Retrying repair job {JobId}", jobId);

            if (!_repairJobs.TryGetValue(jobId, out var repairJob))
            {
                repairJob = await GetRepairJobAsync(jobId, ct);
            }

            if (repairJob.Status != RepairJobStatus.Failed)
            {
                _logger.LogWarning("Cannot retry repair job {JobId} with status {Status}", jobId, repairJob.Status);
                return repairJob;
            }

            repairJob.Status = RepairJobStatus.Pending;
            repairJob.ErrorMessage = string.Empty;
            repairJob.StartedAt = null;
            repairJob.CompletedAt = null;
            repairJob.AuditTrail.Add($"{DateTime.UtcNow:O} - Repair job queued for retry");

            _repairJobs[jobId] = repairJob;

            return await ExecuteRepairJobAsync(jobId, ct);
        }

        public async Task<List<RepairJob>> GetPendingRepairJobsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching pending repair jobs");

            var pendingJobs = _repairJobs.Values
                .Where(j => j.Status == RepairJobStatus.Pending)
                .OrderBy(j => j.CreatedAt)
                .ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/repair-jobs?status=Pending", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteJobs = System.Text.Json.JsonSerializer.Deserialize<List<RepairJob>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteJobs != null)
                    {
                        foreach (var job in remoteJobs)
                        {
                            if (!pendingJobs.Any(j => j.JobId == job.JobId))
                            {
                                pendingJobs.Add(job);
                                _repairJobs.TryAdd(job.JobId, job);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching pending repair jobs from FabricData");
            }

            _logger.LogInformation("Found {Count} pending repair jobs", pendingJobs.Count);
            return pendingJobs;
        }

        private async Task<(bool Success, string Message)> ExecuteRepairLogicAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            switch (repairJob.JobType.ToLower())
            {
                case "missingpostingrepair":
                    return await ExecuteMissingPostingRepairAsync(repairJob, ct);

                case "ledgerreconciliation":
                    return await ExecuteLedgerReconciliationRepairAsync(repairJob, ct);

                case "visibilityrepair":
                    return await ExecuteVisibilityRepairAsync(repairJob, ct);

                case "beneficiarysync":
                    return await ExecuteBeneficiarySyncRepairAsync(repairJob, ct);

                case "chainanchor":
                    return await ExecuteChainAnchorRepairAsync(repairJob, ct);

                default:
                    return await ExecuteGenericRepairAsync(repairJob, ct);
            }
        }

        private async Task<(bool Success, string Message)> ExecuteMissingPostingRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing missing posting repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    TargetEntity = repairJob.TargetEntity,
                    TargetSystem = repairJob.TargetSystem,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/missing-posting", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Missing posting repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Missing posting repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Missing posting repair error: {ex.Message}");
            }
        }

        private async Task<(bool Success, string Message)> ExecuteLedgerReconciliationRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing ledger reconciliation repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    TargetEntity = repairJob.TargetEntity,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/ledger-reconciliation", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Ledger reconciliation repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Ledger reconciliation repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Ledger reconciliation repair error: {ex.Message}");
            }
        }

        private async Task<(bool Success, string Message)> ExecuteVisibilityRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing visibility repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    TargetEntity = repairJob.TargetEntity,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/visibility", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Visibility repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Visibility repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Visibility repair error: {ex.Message}");
            }
        }

        private async Task<(bool Success, string Message)> ExecuteBeneficiarySyncRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing beneficiary sync repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    TargetEntity = repairJob.TargetEntity,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/beneficiary-sync", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Beneficiary sync repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Beneficiary sync repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Beneficiary sync repair error: {ex.Message}");
            }
        }

        private async Task<(bool Success, string Message)> ExecuteChainAnchorRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing chain anchor repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    TargetEntity = repairJob.TargetEntity,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/chain-anchor", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Chain anchor repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Chain anchor repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Chain anchor repair error: {ex.Message}");
            }
        }

        private async Task<(bool Success, string Message)> ExecuteGenericRepairAsync(
            RepairJob repairJob, 
            CancellationToken ct)
        {
            _logger.LogInformation("Executing generic repair for {TargetEntity}", repairJob.TargetEntity);

            try
            {
                var payload = new
                {
                    JobId = repairJob.JobId,
                    JobType = repairJob.JobType,
                    TargetEntity = repairJob.TargetEntity,
                    TargetSystem = repairJob.TargetSystem,
                    Parameters = repairJob.Parameters
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/repair/generic", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    return (true, "Generic repair completed successfully");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    return (false, $"Generic repair failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                return (false, $"Generic repair error: {ex.Message}");
            }
        }
    }
}
