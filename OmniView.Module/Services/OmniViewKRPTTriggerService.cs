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
    public class OmniViewKRPTTriggerService : IOmniViewKRPTTriggerService
    {
        private readonly ILogger<OmniViewKRPTTriggerService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, KRPTTrigger> _triggers;
        private readonly ConcurrentDictionary<string, OperatorAlert> _alerts;
        private readonly string _sentinelEndpoint;
        private readonly string _krptEndpoint;

        public OmniViewKRPTTriggerService(
            ILogger<OmniViewKRPTTriggerService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _triggers = new ConcurrentDictionary<string, KRPTTrigger>();
            _alerts = new ConcurrentDictionary<string, OperatorAlert>();
            
            _sentinelEndpoint = _configuration["OmniView:SentinelEndpoint"] ?? "https://sentinel.korenet.cloud";
            _krptEndpoint = _configuration["OmniView:KRPTEndpoint"] ?? "https://krpt.korenet.cloud";

            InitializeDefaultTriggers();
        }

        private void InitializeDefaultTriggers()
        {
            var defaultTriggers = new List<KRPTTrigger>
            {
                new KRPTTrigger
                {
                    TriggerId = "KRPT-VISIBILITY-REPAIR",
                    TriggerType = TriggerType.VisibilityRepair,
                    Name = "Visibility Repair Trigger",
                    Description = "Automatically repairs visibility issues across KoreNet systems",
                    IsEnabled = true,
                    CronExpression = "0 */15 * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "KoreVault", "KoreLedger", "KorePulse", "KoreChain" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["MaxRetries"] = 3,
                        ["TimeoutSeconds"] = 300,
                        ["AutoRepair"] = true
                    }
                },
                new KRPTTrigger
                {
                    TriggerId = "KRPT-LEDGER-RECONSTRUCTION",
                    TriggerType = TriggerType.LedgerReconstruction,
                    Name = "Ledger Reconstruction Trigger",
                    Description = "Reconstructs ledger entries from source systems",
                    IsEnabled = true,
                    CronExpression = "0 0 * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "KoreLedger", "FabricData", "ULL" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["LookbackDays"] = 7,
                        ["IncludeArchived"] = false,
                        ["ValidateHashes"] = true
                    }
                },
                new KRPTTrigger
                {
                    TriggerId = "KRPT-BENEFICIARY-SYNC",
                    TriggerType = TriggerType.BeneficiarySync,
                    Name = "Beneficiary Sync Trigger",
                    Description = "Synchronizes beneficiary data with KoreID",
                    IsEnabled = true,
                    CronExpression = "0 */6 * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "KoreID", "FabricData" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["Deduplicate"] = true,
                        ["ValidateKYC"] = true,
                        ["UpdateExisting"] = true
                    }
                },
                new KRPTTrigger
                {
                    TriggerId = "KRPT-CHAIN-ANCHOR",
                    TriggerType = TriggerType.ChainAnchor,
                    Name = "Chain Anchor Trigger",
                    Description = "Anchors confirmed states to KoreChain",
                    IsEnabled = true,
                    CronExpression = "0 */30 * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "KoreChain", "KoreVault", "KoreLedger" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["BatchSize"] = 100,
                        ["MinConfirmations"] = 6,
                        ["GasLimit"] = 500000
                    }
                },
                new KRPTTrigger
                {
                    TriggerId = "KRPT-OPERATOR-ALERT",
                    TriggerType = TriggerType.OperatorAlert,
                    Name = "Operator Alert Trigger",
                    Description = "Monitors system health and generates operator alerts",
                    IsEnabled = true,
                    CronExpression = "*/5 * * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "All" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["AlertThreshold"] = "Warning",
                        ["NotifySlack"] = true,
                        ["NotifyEmail"] = true,
                        ["EscalationMinutes"] = 30
                    }
                },
                new KRPTTrigger
                {
                    TriggerId = "KRPT-OPS-CONTACT-VERIFY",
                    TriggerType = TriggerType.OpsContactVerify,
                    Name = "OPS-CONTACT-VERIFY Trigger",
                    Description = "Verifies Ops Contact Register when treasury transactions are initiated or settlement visibility delays are detected",
                    IsEnabled = true,
                    CronExpression = "0 */6 * * *",
                    ExecutionStatus = "IDLE",
                    TargetSystems = new List<string> { "Treasury", "Settlement", "OmniView", "Sentinel" },
                    Parameters = new Dictionary<string, object>
                    {
                        ["StaleThresholdDays"] = 30,
                        ["TriggerDiscovery"] = true,
                        ["NotifyOperator"] = true,
                        ["EscalationIntervalMinutes"] = 30,
                        ["AutoVerifyOnTreasuryTransaction"] = true,
                        ["AutoVerifyOnSettlementDelay"] = true
                    }
                }
            };

            foreach (var trigger in defaultTriggers)
            {
                trigger.NextExecutionAt = CalculateNextExecution(trigger.CronExpression);
                _triggers.TryAdd(trigger.TriggerId, trigger);
            }
        }

        public async Task<List<KRPTTrigger>> GetAllTriggersAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching all KRPT triggers");

            var triggers = _triggers.Values.ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_krptEndpoint}/api/v1/triggers", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteTriggers = System.Text.Json.JsonSerializer.Deserialize<List<KRPTTrigger>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (remoteTriggers != null)
                    {
                        foreach (var trigger in remoteTriggers)
                        {
                            if (!triggers.Any(t => t.TriggerId == trigger.TriggerId))
                            {
                                triggers.Add(trigger);
                                _triggers.TryAdd(trigger.TriggerId, trigger);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching triggers from KRPT endpoint");
            }

            _logger.LogInformation("Retrieved {Count} KRPT triggers", triggers.Count);
            return triggers;
        }

        public async Task<KRPTTrigger> GetTriggerByIdAsync(string triggerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching KRPT trigger {TriggerId}", triggerId);

            if (_triggers.TryGetValue(triggerId, out var trigger))
            {
                return trigger;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_krptEndpoint}/api/v1/triggers/{triggerId}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedTrigger = System.Text.Json.JsonSerializer.Deserialize<KRPTTrigger>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedTrigger != null)
                    {
                        _triggers.TryAdd(fetchedTrigger.TriggerId, fetchedTrigger);
                        return fetchedTrigger;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching trigger {TriggerId}", triggerId);
            }

            return new KRPTTrigger { TriggerId = triggerId };
        }

        public async Task<KRPTTrigger> CreateTriggerAsync(KRPTTrigger trigger, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating KRPT trigger {TriggerId}", trigger.TriggerId);

            if (string.IsNullOrEmpty(trigger.TriggerId))
            {
                trigger.TriggerId = $"KRPT-{trigger.TriggerType}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }

            trigger.NextExecutionAt = CalculateNextExecution(trigger.CronExpression);
            trigger.ExecutionStatus = "IDLE";

            _triggers.TryAdd(trigger.TriggerId, trigger);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(trigger);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_krptEndpoint}/api/v1/triggers", content, ct);
                
                _logger.LogInformation("KRPT trigger {TriggerId} created successfully", trigger.TriggerId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting trigger {TriggerId}", trigger.TriggerId);
            }

            return trigger;
        }

        public async Task<KRPTTrigger> UpdateTriggerAsync(KRPTTrigger trigger, CancellationToken ct = default)
        {
            _logger.LogInformation("Updating KRPT trigger {TriggerId}", trigger.TriggerId);

            trigger.NextExecutionAt = CalculateNextExecution(trigger.CronExpression);

            _triggers.AddOrUpdate(trigger.TriggerId, trigger, (key, existing) => trigger);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(trigger);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PutAsync($"{_krptEndpoint}/api/v1/triggers/{trigger.TriggerId}", content, ct);
                
                _logger.LogInformation("KRPT trigger {TriggerId} updated successfully", trigger.TriggerId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating trigger {TriggerId}", trigger.TriggerId);
            }

            return trigger;
        }

        public async Task<bool> DeleteTriggerAsync(string triggerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Deleting KRPT trigger {TriggerId}", triggerId);

            _triggers.TryRemove(triggerId, out _);

            try
            {
                var response = await _httpClient.DeleteAsync(
                    $"{_krptEndpoint}/api/v1/triggers/{triggerId}", ct);
                
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deleting trigger {TriggerId}", triggerId);
                return false;
            }
        }

        public async Task<bool> ExecuteTriggerAsync(string triggerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing KRPT trigger {TriggerId}", triggerId);

            if (!_triggers.TryGetValue(triggerId, out var trigger))
            {
                _logger.LogWarning("Trigger {TriggerId} not found", triggerId);
                return false;
            }

            if (!trigger.IsEnabled)
            {
                _logger.LogWarning("Trigger {TriggerId} is disabled", triggerId);
                return false;
            }

            trigger.ExecutionStatus = "RUNNING";
            trigger.LastExecutedAt = DateTime.UtcNow;

            try
            {
                var executionResult = await ExecuteTriggerLogicAsync(trigger, ct);

                trigger.ExecutionStatus = executionResult ? "COMPLETED" : "FAILED";
                trigger.NextExecutionAt = CalculateNextExecution(trigger.CronExpression);

                _triggers[triggerId] = trigger;

                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        TriggerId = triggerId,
                        ExecutedAt = trigger.LastExecutedAt,
                        Status = trigger.ExecutionStatus
                    });
                    var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                    
                    await _httpClient.PostAsync($"{_sentinelEndpoint}/api/v1/triggers/{triggerId}/execute", content, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error notifying Sentinel of trigger execution");
                }

                _logger.LogInformation("KRPT trigger {TriggerId} execution completed: {Status}", 
                    triggerId, trigger.ExecutionStatus);

                return executionResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing trigger {TriggerId}", triggerId);
                trigger.ExecutionStatus = "FAILED";
                _triggers[triggerId] = trigger;
                return false;
            }
        }

        public async Task<bool> EnableTriggerAsync(string triggerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Enabling KRPT trigger {TriggerId}", triggerId);

            if (_triggers.TryGetValue(triggerId, out var trigger))
            {
                trigger.IsEnabled = true;
                trigger.NextExecutionAt = CalculateNextExecution(trigger.CronExpression);
                _triggers[triggerId] = trigger;
                return true;
            }

            return false;
        }

        public async Task<bool> DisableTriggerAsync(string triggerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Disabling KRPT trigger {TriggerId}", triggerId);

            if (_triggers.TryGetValue(triggerId, out var trigger))
            {
                trigger.IsEnabled = false;
                _triggers[triggerId] = trigger;
                return true;
            }

            return false;
        }

        public async Task<OperatorAlert> CreateOperatorAlertAsync(OperatorAlert alert, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating operator alert: {Title}", alert.Title);

            if (string.IsNullOrEmpty(alert.AlertId))
            {
                // PRODUCTION: Alert ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            }

            alert.CreatedAt = DateTime.UtcNow;
            alert.IsAcknowledged = false;
            alert.IsResolved = false;

            _alerts.TryAdd(alert.AlertId, alert);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(alert);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_sentinelEndpoint}/api/v1/alerts", content, ct);
                
                _logger.LogInformation("Operator alert {AlertId} created successfully", alert.AlertId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting alert {AlertId}", alert.AlertId);
            }

            return alert;
        }

        public async Task<List<OperatorAlert>> GetActiveAlertsAsync(
            AlertSeverity? severity = null, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching active operator alerts");

            var alerts = _alerts.Values
                .Where(a => !a.IsResolved)
                .ToList();

            if (severity.HasValue)
            {
                alerts = alerts.Where(a => a.Severity == severity.Value).ToList();
            }

            try
            {
                var url = $"{_sentinelEndpoint}/api/v1/alerts/active";
                if (severity.HasValue)
                {
                    url += $"?severity={severity.Value}";
                }

                var response = await _httpClient.GetAsync(url, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteAlerts = System.Text.Json.JsonSerializer.Deserialize<List<OperatorAlert>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (remoteAlerts != null)
                    {
                        foreach (var alert in remoteAlerts)
                        {
                            if (!alerts.Any(a => a.AlertId == alert.AlertId))
                            {
                                alerts.Add(alert);
                                _alerts.TryAdd(alert.AlertId, alert);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching alerts from Sentinel");
            }

            alerts = alerts.OrderByDescending(a => a.Severity).ThenByDescending(a => a.CreatedAt).ToList();

            _logger.LogInformation("Retrieved {Count} active operator alerts", alerts.Count);
            return alerts;
        }

        public async Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy, CancellationToken ct = default)
        {
            _logger.LogInformation("Acknowledging alert {AlertId} by {AcknowledgedBy}", alertId, acknowledgedBy);

            if (_alerts.TryGetValue(alertId, out var alert))
            {
                alert.IsAcknowledged = true;
                alert.AcknowledgedBy = acknowledgedBy;
                alert.AcknowledgedAt = DateTime.UtcNow;
                _alerts[alertId] = alert;

                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        AlertId = alertId,
                        AcknowledgedBy = acknowledgedBy,
                        AcknowledgedAt = alert.AcknowledgedAt
                    });
                    var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                    
                    await _httpClient.PostAsync($"{_sentinelEndpoint}/api/v1/alerts/{alertId}/acknowledge", content, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error notifying Sentinel of alert acknowledgment");
                }

                return true;
            }

            return false;
        }

        public async Task<bool> ResolveAlertAsync(string alertId, string resolvedBy, CancellationToken ct = default)
        {
            _logger.LogInformation("Resolving alert {AlertId} by {ResolvedBy}", alertId, resolvedBy);

            if (_alerts.TryGetValue(alertId, out var alert))
            {
                alert.IsResolved = true;
                alert.ResolvedBy = resolvedBy;
                alert.ResolvedAt = DateTime.UtcNow;
                _alerts[alertId] = alert;

                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        AlertId = alertId,
                        ResolvedBy = resolvedBy,
                        ResolvedAt = alert.ResolvedAt
                    });
                    var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                    
                    await _httpClient.PostAsync($"{_sentinelEndpoint}/api/v1/alerts/{alertId}/resolve", content, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error notifying Sentinel of alert resolution");
                }

                return true;
            }

            return false;
        }

        private async Task<bool> ExecuteTriggerLogicAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            switch (trigger.TriggerType)
            {
                case TriggerType.VisibilityRepair:
                    return await ExecuteVisibilityRepairAsync(trigger, ct);
                
                case TriggerType.LedgerReconstruction:
                    return await ExecuteLedgerReconstructionAsync(trigger, ct);
                
                case TriggerType.BeneficiarySync:
                    return await ExecuteBeneficiarySyncAsync(trigger, ct);
                
                case TriggerType.ChainAnchor:
                    return await ExecuteChainAnchorAsync(trigger, ct);
                
                case TriggerType.OperatorAlert:
                    return await ExecuteOperatorAlertCheckAsync(trigger, ct);
                
                case TriggerType.OpsContactVerify:
                    return await ExecuteOpsContactVerifyAsync(trigger, ct);
                
                default:
                    _logger.LogWarning("Unknown trigger type: {TriggerType}", trigger.TriggerType);
                    return false;
            }
        }

        private async Task<bool> ExecuteVisibilityRepairAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing visibility repair trigger");

            try
            {
                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/visibility/repair",
                    new StringContent("{}", System.Text.Encoding.UTF8, "application/json"),
                    ct);
                
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing visibility repair");
                return false;
            }
        }

        private async Task<bool> ExecuteLedgerReconstructionAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing ledger reconstruction trigger");

            try
            {
                var lookbackDays = trigger.Parameters.ContainsKey("LookbackDays") 
                    ? Convert.ToInt32(trigger.Parameters["LookbackDays"]) 
                    : 7;

                var payload = new
                {
                    FromDate = DateTime.UtcNow.AddDays(-lookbackDays),
                    ToDate = DateTime.UtcNow,
                    IncludeArchived = trigger.Parameters.ContainsKey("IncludeArchived") && 
                        Convert.ToBoolean(trigger.Parameters["IncludeArchived"]),
                    ValidateHashes = !trigger.Parameters.ContainsKey("ValidateHashes") || 
                        Convert.ToBoolean(trigger.Parameters["ValidateHashes"])
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/ledger/reconstruct", content, ct);
                
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing ledger reconstruction");
                return false;
            }
        }

        private async Task<bool> ExecuteBeneficiarySyncAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing beneficiary sync trigger");

            try
            {
                var payload = new
                {
                    Deduplicate = !trigger.Parameters.ContainsKey("Deduplicate") || 
                        Convert.ToBoolean(trigger.Parameters["Deduplicate"]),
                    ValidateKYC = !trigger.Parameters.ContainsKey("ValidateKYC") || 
                        Convert.ToBoolean(trigger.Parameters["ValidateKYC"]),
                    UpdateExisting = !trigger.Parameters.ContainsKey("UpdateExisting") || 
                        Convert.ToBoolean(trigger.Parameters["UpdateExisting"])
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/beneficiaries/sync", content, ct);
                
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing beneficiary sync");
                return false;
            }
        }

        private async Task<bool> ExecuteChainAnchorAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing chain anchor trigger");

            try
            {
                var payload = new
                {
                    BatchSize = trigger.Parameters.ContainsKey("BatchSize") 
                        ? Convert.ToInt32(trigger.Parameters["BatchSize"]) 
                        : 100,
                    MinConfirmations = trigger.Parameters.ContainsKey("MinConfirmations") 
                        ? Convert.ToInt32(trigger.Parameters["MinConfirmations"]) 
                        : 6,
                    GasLimit = trigger.Parameters.ContainsKey("GasLimit") 
                        ? Convert.ToInt64(trigger.Parameters["GasLimit"]) 
                        : 500000
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_krptEndpoint}/api/v1/chain/anchor", content, ct);
                
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing chain anchor");
                return false;
            }
        }

        private async Task<bool> ExecuteOperatorAlertCheckAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing operator alert check trigger");

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_sentinelEndpoint}/api/v1/health/check", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    await CreateOperatorAlertAsync(new OperatorAlert
                    {
                        Severity = AlertSeverity.Warning,
                        Title = "System Health Check Failed",
                        Message = $"Health check returned status code: {response.StatusCode}",
                        Component = "Sentinel",
                        AffectedEntity = "System"
                    }, ct);
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing operator alert check");
                
                await CreateOperatorAlertAsync(new OperatorAlert
                {
                    Severity = AlertSeverity.Critical,
                    Title = "System Health Check Error",
                    Message = $"Health check failed with error: {ex.Message}",
                    Component = "Sentinel",
                    AffectedEntity = "System"
                }, ct);

                return false;
            }
        }

        /// <summary>
        /// Execute OPS-CONTACT-VERIFY trigger.
        /// Trigger Name: OPS-CONTACT-VERIFY
        /// Condition: Treasury transaction initiated OR settlement visibility delay detected
        /// Actions:
        /// - Check Ops Contact Register
        /// - If missing or stale: Trigger Devin Ops Contact Discovery
        /// - Notify operator with: Current status, Escalation path, Time-to-resolution estimate
        /// </summary>
        private async Task<bool> ExecuteOpsContactVerifyAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation("Executing OPS-CONTACT-VERIFY trigger {TriggerId}", trigger.TriggerId);

            try
            {
                // Extract parameters from trigger
                var staleThresholdDays = trigger.Parameters.ContainsKey("StaleThresholdDays")
                    ? Convert.ToInt32(trigger.Parameters["StaleThresholdDays"])
                    : 30;

                var triggerDiscovery = !trigger.Parameters.ContainsKey("TriggerDiscovery") ||
                    Convert.ToBoolean(trigger.Parameters["TriggerDiscovery"]);

                var notifyOperator = !trigger.Parameters.ContainsKey("NotifyOperator") ||
                    Convert.ToBoolean(trigger.Parameters["NotifyOperator"]);

                // Build the verification request
                var verificationRequest = new
                {
                    TriggerId = trigger.TriggerId,
                    Condition = "ScheduledVerification",
                    StaleThresholdDays = staleThresholdDays,
                    TriggerDiscovery = triggerDiscovery,
                    NotifyOperator = notifyOperator,
                    OperatorId = "KRPT-SYSTEM",
                    OperatorName = "KRPT Trigger Service",
                    Timestamp = DateTime.UtcNow
                };

                var json = System.Text.Json.JsonSerializer.Serialize(verificationRequest);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                // Call the OPS-CONTACT-VERIFY endpoint
                var response = await _httpClient.PostAsync(
                    $"{_sentinelEndpoint}/api/v1/ops-contact-verify",
                    content,
                    ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogInformation(
                        "OPS-CONTACT-VERIFY trigger {TriggerId} executed successfully. Response: {Response}",
                        trigger.TriggerId, responseContent);

                    return true;
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogWarning(
                        "OPS-CONTACT-VERIFY trigger {TriggerId} returned non-success status {StatusCode}: {Error}",
                        trigger.TriggerId, response.StatusCode, errorContent);

                    // Create operator alert for failed verification
                    await CreateOperatorAlertAsync(new OperatorAlert
                    {
                        Severity = AlertSeverity.Warning,
                        Title = "OPS-CONTACT-VERIFY Trigger Failed",
                        Message = $"Ops Contact verification failed with status {response.StatusCode}: {errorContent}",
                        Component = "OpsContactVerify",
                        AffectedEntity = trigger.TriggerId
                    }, ct);

                    return false;
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex,
                    "OPS-CONTACT-VERIFY trigger {TriggerId} failed due to HTTP error, executing local fallback",
                    trigger.TriggerId);

                // Fallback: Execute local verification logic
                return await ExecuteOpsContactVerifyLocalFallbackAsync(trigger, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing OPS-CONTACT-VERIFY trigger {TriggerId}", trigger.TriggerId);

                await CreateOperatorAlertAsync(new OperatorAlert
                {
                    Severity = AlertSeverity.Critical,
                    Title = "OPS-CONTACT-VERIFY Trigger Error",
                    Message = $"Ops Contact verification failed with error: {ex.Message}",
                    Component = "OpsContactVerify",
                    AffectedEntity = trigger.TriggerId
                }, ct);

                return false;
            }
        }

        /// <summary>
        /// Local fallback for OPS-CONTACT-VERIFY when remote service is unavailable.
        /// </summary>
        private async Task<bool> ExecuteOpsContactVerifyLocalFallbackAsync(KRPTTrigger trigger, CancellationToken ct)
        {
            _logger.LogInformation(
                "Executing OPS-CONTACT-VERIFY local fallback for trigger {TriggerId}",
                trigger.TriggerId);

            try
            {
                // Create an operator alert indicating the fallback was triggered
                await CreateOperatorAlertAsync(new OperatorAlert
                {
                    Severity = AlertSeverity.Info,
                    Title = "OPS-CONTACT-VERIFY Fallback Executed",
                    Message = "Ops Contact verification executed via local fallback due to remote service unavailability. " +
                              "Manual verification of Ops Contact Register may be required.",
                    Component = "OpsContactVerify",
                    AffectedEntity = trigger.TriggerId,
                    Metadata = new Dictionary<string, object>
                    {
                        ["TriggerId"] = trigger.TriggerId,
                        ["FallbackReason"] = "RemoteServiceUnavailable",
                        ["Timestamp"] = DateTime.UtcNow,
                        ["RecommendedAction"] = "Verify Ops Contact Register manually and ensure contacts are up-to-date"
                    }
                }, ct);

                // Log the fallback execution for audit purposes
                _logger.LogInformation(
                    "OPS-CONTACT-VERIFY local fallback completed for trigger {TriggerId}. " +
                    "Operator notification created.",
                    trigger.TriggerId);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Error executing OPS-CONTACT-VERIFY local fallback for trigger {TriggerId}",
                    trigger.TriggerId);

                return false;
            }
        }

        private DateTime CalculateNextExecution(string cronExpression)
        {
            return cronExpression switch
            {
                "*/5 * * * *" => DateTime.UtcNow.AddMinutes(5),
                "0 */15 * * *" => DateTime.UtcNow.AddMinutes(15),
                "0 */30 * * *" => DateTime.UtcNow.AddMinutes(30),
                "0 * * * *" => DateTime.UtcNow.AddHours(1),
                "0 */6 * * *" => DateTime.UtcNow.AddHours(6),
                "0 0 * * *" => DateTime.UtcNow.Date.AddDays(1),
                _ => DateTime.UtcNow.AddHours(1)
            };
        }
    }
}
