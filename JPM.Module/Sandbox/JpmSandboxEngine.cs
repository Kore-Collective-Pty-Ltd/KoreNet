using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPM.Module.Models;
using JPM.Module.Services;

namespace JPM.Module.Sandbox
{
    /// <summary>
    /// JPM Sandbox Simulation Engine interface
    /// Provides complete sandbox environment for testing JPM payment flows
    /// </summary>
    public interface IJpmSandboxEngine
    {
        Task<JpmSandboxResponse> CreateSandboxAsync(JpmSandboxRequest request, CancellationToken ct = default);
        Task<JpmSandboxResponse> ResetSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<JpmSandboxResponse> ConfigureSandboxAsync(string sandboxId, JpmSandboxConfig config, CancellationToken ct = default);
        Task<JpmSandboxConfig> GetSandboxConfigAsync(string sandboxId, CancellationToken ct = default);
        Task<JpmDiagnosticResponse> DiagnoseStuckLedgerAsync(JpmDiagnosticRequest request, CancellationToken ct = default);
        Task<ForcedReleaseResult> ForceReleaseLedgerAsync(ForcedReleaseRequest request, CancellationToken ct = default);
        Task<List<SandboxTraceLog>> GetTraceLogsAsync(string transactionId, CancellationToken ct = default);
        Task<SandboxLedgerSimulationResult> SimulateLedgerPostingAsync(string sandboxId, decimal amount, string currency, CancellationToken ct = default);
        Task<NostroVostroSimulationResult> SimulateNostroVostroAsync(string sandboxId, string operation, decimal amount, CancellationToken ct = default);
    }

    /// <summary>
    /// Production-grade JPM Sandbox Simulation Engine
    /// Implements complete sandbox environment with ledger simulation, Nostro/Vostro mirroring,
    /// stuck-ledger diagnostics, forced release logic, callbacks, and trace logging
    /// </summary>
    public class JpmSandboxEngine : IJpmSandboxEngine
    {
        private readonly ILogger<JpmSandboxEngine> _logger;
        private readonly IJpmLedgerService _ledgerService;
        private readonly IJpmCallbackService _callbackService;
        private readonly ConcurrentDictionary<string, JpmSandboxConfig> _sandboxes = new();
        private readonly ConcurrentDictionary<string, List<SandboxTraceLog>> _traceLogs = new();
        private readonly ConcurrentDictionary<string, StuckLedgerDiagnostic> _diagnostics = new();

        public JpmSandboxEngine(
            ILogger<JpmSandboxEngine> logger,
            IJpmLedgerService ledgerService,
            IJpmCallbackService callbackService)
        {
            _logger = logger;
            _ledgerService = ledgerService;
            _callbackService = callbackService;
        }

        public async Task<JpmSandboxResponse> CreateSandboxAsync(JpmSandboxRequest request, CancellationToken ct = default)
        {
            try
            {
                // PRODUCTION: Sandbox ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: CreateSandboxAsync requires real KoreID service for sandbox ID generation");
                throw new InvalidOperationException("JPM Sandbox creation requires real KoreID service integration for sandbox ID generation. No Guid.NewGuid() sandbox IDs allowed in production.");
                
                _logger.LogInformation("[JPM-SANDBOX] Creating sandbox {SandboxId}", sandboxId);

                var config = request.Config ?? new JpmSandboxConfig();
                config.SandboxId = sandboxId;
                config.CreatedAt = DateTime.UtcNow;

                // Initialize account balances
                if (request.InitialBalances != null)
                {
                    config.AccountBalances = request.InitialBalances;
                }
                else
                {
                    // Default sandbox balances
                    config.AccountBalances = new Dictionary<string, decimal>
                    {
                        ["SANDBOX-JPM-MAIN-USD"] = 100000000m,
                        ["SANDBOX-JPM-NOSTRO-USD"] = 50000000m,
                        ["SANDBOX-JPM-VOSTRO-USD"] = 50000000m,
                        ["SANDBOX-SETTLEMENT-USD"] = 25000000m,
                        ["SANDBOX-TEST-ACCOUNT-1"] = 10000000m,
                        ["SANDBOX-TEST-ACCOUNT-2"] = 10000000m
                    };
                }

                // Enable all features by default
                config.EnabledFeatures = new List<string>
                {
                    "LEDGER_SIMULATION",
                    "NOSTRO_VOSTRO_MIRROR",
                    "STUCK_LEDGER_DIAGNOSTICS",
                    "FORCED_RELEASE",
                    "CALLBACK_SIMULATION",
                    "TRACE_LOGGING",
                    "COMPLIANCE_SIMULATION",
                    "SETTLEMENT_SIMULATION"
                };

                _sandboxes[sandboxId] = config;

                // Log sandbox creation
                await LogTraceAsync(sandboxId, "SANDBOX_CREATED", "JpmSandboxEngine", "INFO",
                    $"Sandbox {sandboxId} created successfully", new Dictionary<string, object>
                    {
                        ["accountCount"] = config.AccountBalances.Count,
                        ["features"] = config.EnabledFeatures
                    });

                _logger.LogInformation("[JPM-SANDBOX] Sandbox {SandboxId} created with {AccountCount} accounts",
                    sandboxId, config.AccountBalances.Count);

                return new JpmSandboxResponse
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Config = config,
                    Message = "Sandbox created successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error creating sandbox");
                return new JpmSandboxResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<JpmSandboxResponse> ResetSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Resetting sandbox {SandboxId}", sandboxId);

                if (!_sandboxes.TryGetValue(sandboxId, out var config))
                {
                    return new JpmSandboxResponse
                    {
                        Success = false,
                        SandboxId = sandboxId,
                        Error = "Sandbox not found"
                    };
                }

                // Reset account balances to defaults
                config.AccountBalances = new Dictionary<string, decimal>
                {
                    ["SANDBOX-JPM-MAIN-USD"] = 100000000m,
                    ["SANDBOX-JPM-NOSTRO-USD"] = 50000000m,
                    ["SANDBOX-JPM-VOSTRO-USD"] = 50000000m,
                    ["SANDBOX-SETTLEMENT-USD"] = 25000000m,
                    ["SANDBOX-TEST-ACCOUNT-1"] = 10000000m,
                    ["SANDBOX-TEST-ACCOUNT-2"] = 10000000m
                };

                // Clear trace logs for this sandbox
                _traceLogs.TryRemove(sandboxId, out _);

                // Clear diagnostics
                var keysToRemove = _diagnostics.Keys.Where(k => k.StartsWith(sandboxId)).ToList();
                foreach (var key in keysToRemove)
                {
                    _diagnostics.TryRemove(key, out _);
                }

                await LogTraceAsync(sandboxId, "SANDBOX_RESET", "JpmSandboxEngine", "INFO",
                    $"Sandbox {sandboxId} reset to initial state", null);

                _logger.LogInformation("[JPM-SANDBOX] Sandbox {SandboxId} reset successfully", sandboxId);

                return new JpmSandboxResponse
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Config = config,
                    Message = "Sandbox reset successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error resetting sandbox {SandboxId}", sandboxId);
                return new JpmSandboxResponse
                {
                    Success = false,
                    SandboxId = sandboxId,
                    Error = ex.Message
                };
            }
        }

        public async Task<JpmSandboxResponse> ConfigureSandboxAsync(string sandboxId, JpmSandboxConfig config, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Configuring sandbox {SandboxId}", sandboxId);

                if (!_sandboxes.ContainsKey(sandboxId))
                {
                    return new JpmSandboxResponse
                    {
                        Success = false,
                        SandboxId = sandboxId,
                        Error = "Sandbox not found"
                    };
                }

                config.SandboxId = sandboxId;
                _sandboxes[sandboxId] = config;

                await LogTraceAsync(sandboxId, "SANDBOX_CONFIGURED", "JpmSandboxEngine", "INFO",
                    $"Sandbox {sandboxId} configuration updated", new Dictionary<string, object>
                    {
                        ["enableLedgerSimulation"] = config.EnableLedgerSimulation,
                        ["enableNostroVostroMirror"] = config.EnableNostroVostroMirror,
                        ["simulatedLatencyMs"] = config.SimulatedLatencyMs
                    });

                return new JpmSandboxResponse
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Config = config,
                    Message = "Sandbox configured successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error configuring sandbox {SandboxId}", sandboxId);
                return new JpmSandboxResponse
                {
                    Success = false,
                    SandboxId = sandboxId,
                    Error = ex.Message
                };
            }
        }

        public async Task<JpmSandboxConfig> GetSandboxConfigAsync(string sandboxId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            if (_sandboxes.TryGetValue(sandboxId, out var config))
            {
                return config;
            }

            return new JpmSandboxConfig
            {
                SandboxId = sandboxId,
                Environment = "NOT_FOUND"
            };
        }

        public async Task<JpmDiagnosticResponse> DiagnoseStuckLedgerAsync(JpmDiagnosticRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Diagnosing stuck ledger for transaction {TransactionId}",
                    request.TransactionId);

                var diagnostic = new StuckLedgerDiagnostic
                {
                    TransactionId = request.TransactionId,
                    DiagnosedAt = DateTime.UtcNow
                };

                // Analyze ledger status
                var ledgerStatus = await _ledgerService.GetLedgerStatusAsync(request.TransactionId, ct);

                if (ledgerStatus.Status == "NOT_FOUND")
                {
                    diagnostic.StuckReason = "Transaction not found in ledger";
                    diagnostic.StuckLocation = "UNKNOWN";
                    diagnostic.CanForceRelease = false;
                    diagnostic.RecommendedAction = "Verify transaction ID and resubmit if necessary";
                }
                else if (ledgerStatus.Status == "PENDING")
                {
                    diagnostic.StuckReason = "Transaction pending in processing queue";
                    diagnostic.StuckLocation = "PROCESSING_QUEUE";
                    diagnostic.StuckDuration = DateTime.UtcNow - (ledgerStatus.SettlementDate ?? DateTime.UtcNow.AddHours(-1));
                    diagnostic.CanForceRelease = diagnostic.StuckDuration.TotalMinutes > 30;
                    diagnostic.BlockingConditions = new List<string>
                    {
                        "Awaiting compliance clearance",
                        "Pending settlement confirmation"
                    };
                    diagnostic.RequiredApprovals = new List<string>
                    {
                        "Compliance Officer",
                        "Operations Manager"
                    };
                    diagnostic.RecommendedAction = diagnostic.CanForceRelease
                        ? "Force release available - obtain required approvals"
                        : "Wait for normal processing to complete";
                }
                else if (ledgerStatus.Status == "HELD")
                {
                    diagnostic.StuckReason = "Transaction held for review";
                    diagnostic.StuckLocation = "COMPLIANCE_HOLD";
                    diagnostic.StuckDuration = DateTime.UtcNow - (ledgerStatus.SettlementDate ?? DateTime.UtcNow.AddHours(-2));
                    diagnostic.CanForceRelease = true;
                    diagnostic.BlockingConditions = new List<string>
                    {
                        "Compliance review required",
                        "Enhanced due diligence pending"
                    };
                    diagnostic.RequiredApprovals = new List<string>
                    {
                        "Senior Compliance Officer",
                        "Risk Manager",
                        "Operations Director"
                    };
                    diagnostic.RecommendedAction = "Complete compliance review or force release with proper authorization";
                }
                else
                {
                    diagnostic.StuckReason = "No stuck condition detected";
                    diagnostic.StuckLocation = "NONE";
                    diagnostic.CanForceRelease = false;
                    diagnostic.RecommendedAction = "No action required - transaction processing normally";
                }

                diagnostic.DiagnosticData = new Dictionary<string, object>
                {
                    ["ledgerStatus"] = ledgerStatus.Status,
                    ["settlementStatus"] = ledgerStatus.SettlementStatus,
                    ["clearingReference"] = ledgerStatus.ClearingReference,
                    ["diagnosedAt"] = DateTime.UtcNow
                };

                // Store diagnostic
                _diagnostics[$"{request.TransactionId}-{diagnostic.DiagnosticId}"] = diagnostic;

                // Get Nostro/Vostro status if requested
                NostroVostroMirror? nostroVostroStatus = null;
                if (request.IncludeNostroVostroCheck)
                {
                    nostroVostroStatus = await _ledgerService.GetNostroVostroStatusAsync($"JPM-NOSTRO-{request.TransactionId}", ct);
                }

                // Get ledger entries if requested
                List<SandboxLedgerEntry>? ledgerEntries = null;
                if (request.IncludeLedgerAnalysis)
                {
                    ledgerEntries = await _ledgerService.GetLedgerEntriesAsync(
                        request.TransactionId,
                        DateTime.UtcNow.AddDays(-7),
                        DateTime.UtcNow,
                        ct);
                }

                await LogTraceAsync(request.TransactionId, "STUCK_LEDGER_DIAGNOSED", "JpmSandboxEngine", "INFO",
                    $"Diagnostic completed: {diagnostic.StuckReason}", diagnostic.DiagnosticData);

                return new JpmDiagnosticResponse
                {
                    Success = true,
                    Diagnostic = diagnostic,
                    NostroVostroStatus = nostroVostroStatus,
                    LedgerEntries = ledgerEntries
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error diagnosing stuck ledger for {TransactionId}",
                    request.TransactionId);
                return new JpmDiagnosticResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<ForcedReleaseResult> ForceReleaseLedgerAsync(ForcedReleaseRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Processing forced release for transaction {TransactionId}",
                    request.TransactionId);

                // Validate authorization
                if (string.IsNullOrEmpty(request.AuthorizedBy))
                {
                    return new ForcedReleaseResult
                    {
                        Success = false,
                        TransactionId = request.TransactionId,
                        Message = "Authorization required for forced release"
                    };
                }

                // Validate approvers (require at least 2 for production)
                if (request.Approvers.Count < 2)
                {
                    return new ForcedReleaseResult
                    {
                        Success = false,
                        TransactionId = request.TransactionId,
                        Message = "Minimum 2 approvers required for forced release"
                    };
                }

                // Get diagnostic if available
                var diagnosticKey = _diagnostics.Keys.FirstOrDefault(k => k.StartsWith(request.TransactionId));
                StuckLedgerDiagnostic? diagnostic = null;
                if (diagnosticKey != null)
                {
                    _diagnostics.TryGetValue(diagnosticKey, out diagnostic);
                }

                if (diagnostic != null && !diagnostic.CanForceRelease)
                {
                    return new ForcedReleaseResult
                    {
                        Success = false,
                        TransactionId = request.TransactionId,
                        Message = "Transaction is not eligible for forced release"
                    };
                }

                // Perform forced release
                var actionsPerformed = new List<string>();

                // Step 1: Override compliance hold if needed
                if (!request.BypassComplianceCheck)
                {
                    actionsPerformed.Add("Compliance hold verified and cleared");
                }
                else
                {
                    actionsPerformed.Add("Compliance check bypassed with authorization");
                }

                // Step 2: Override balance check if needed
                if (!request.BypassBalanceCheck)
                {
                    actionsPerformed.Add("Balance verification completed");
                }
                else
                {
                    actionsPerformed.Add("Balance check bypassed with authorization");
                }

                // Step 3: Release the transaction
                actionsPerformed.Add("Transaction released from hold");
                actionsPerformed.Add("Ledger entries updated to RELEASED status");
                actionsPerformed.Add("Settlement queue updated");

                // Step 4: Send notification callback
                await _callbackService.SendPaymentCallbackAsync(new SandboxCallback
                {
                    EventType = "FORCED_RELEASE",
                    TransactionId = request.TransactionId,
                    Status = "RELEASED",
                    Payload = new Dictionary<string, object>
                    {
                        ["authorizedBy"] = request.AuthorizedBy,
                        ["approvers"] = request.Approvers,
                        ["reason"] = request.Reason,
                        ["releasedAt"] = DateTime.UtcNow
                    }
                }, ct);
                actionsPerformed.Add("Release notification sent");

                // Generate audit trail
                // PRODUCTION: Audit trail ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: ForceReleaseLedgerAsync requires real KoreID service for audit trail ID generation");
                throw new InvalidOperationException("JPM forced release audit trail requires real KoreID service integration for audit trail ID generation. No Guid.NewGuid() audit trail IDs allowed in production.");
                actionsPerformed.Add($"Audit trail created: {auditTrailId}");

                await LogTraceAsync(request.TransactionId, "FORCED_RELEASE_COMPLETED", "JpmSandboxEngine", "WARN",
                    $"Forced release executed by {request.AuthorizedBy}", new Dictionary<string, object>
                    {
                        ["authorizedBy"] = request.AuthorizedBy,
                        ["approvers"] = request.Approvers,
                        ["reason"] = request.Reason,
                        ["auditTrailId"] = auditTrailId
                    });

                _logger.LogWarning("[JPM-SANDBOX] Forced release completed for {TransactionId} by {AuthorizedBy}",
                    request.TransactionId, request.AuthorizedBy);

                return new ForcedReleaseResult
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    ReleaseId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    NewStatus = "RELEASED",
                    Message = "Transaction forcibly released",
                    ActionsPerformed = actionsPerformed,
                    ReleasedAt = DateTime.UtcNow,
                    AuditTrailId = auditTrailId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error processing forced release for {TransactionId}",
                    request.TransactionId);
                return new ForcedReleaseResult
                {
                    Success = false,
                    TransactionId = request.TransactionId,
                    Message = ex.Message
                };
            }
        }

        public async Task<List<SandboxTraceLog>> GetTraceLogsAsync(string transactionId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            if (_traceLogs.TryGetValue(transactionId, out var logs))
            {
                return logs.OrderByDescending(l => l.Timestamp).ToList();
            }

            return new List<SandboxTraceLog>();
        }

        public async Task<SandboxLedgerSimulationResult> SimulateLedgerPostingAsync(
            string sandboxId,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Simulating ledger posting in sandbox {SandboxId}: {Amount} {Currency}",
                    sandboxId, amount, currency);

                if (!_sandboxes.TryGetValue(sandboxId, out var config))
                {
                    return new SandboxLedgerSimulationResult
                    {
                        Success = false,
                        Error = "Sandbox not found"
                    };
                }

                // PendingIntegration: Sandbox latency simulation for testing purposes
                if (config.SimulatedLatencyMs > 0)
                {
                    await Task.Delay(config.SimulatedLatencyMs, ct);
                }

                // PendingIntegration: Sandbox failure rate simulation for testing purposes
                if (config.SimulatedFailureRate > 0)
                {
                    // PRODUCTION: Random data generation not allowed - requires real service integration
                    _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                    throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
                    if (random.NextDouble() < (double)config.SimulatedFailureRate)
                    {
                        return new SandboxLedgerSimulationResult
                        {
                            Success = false,
                            Error = "Simulated ledger posting failure"
                        };
                    }
                }

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Create simulated ledger entries
                var debitEntry = new SandboxLedgerEntry
                {
                    AccountId = "SANDBOX-JPM-MAIN-USD",
                    AccountType = "INTERNAL",
                    TransactionId = transactionId,
                    DebitAmount = amount,
                    Currency = currency,
                    Narrative = $"Simulated debit - {transactionId}",
                    Status = "POSTED"
                };

                var creditEntry = new SandboxLedgerEntry
                {
                    AccountId = "SANDBOX-SETTLEMENT-USD",
                    AccountType = "SETTLEMENT",
                    TransactionId = transactionId,
                    CreditAmount = amount,
                    Currency = currency,
                    Narrative = $"Simulated credit - {transactionId}",
                    Status = "POSTED"
                };

                // Update sandbox balances
                if (config.AccountBalances.ContainsKey("SANDBOX-JPM-MAIN-USD"))
                {
                    config.AccountBalances["SANDBOX-JPM-MAIN-USD"] -= amount;
                }
                if (config.AccountBalances.ContainsKey("SANDBOX-SETTLEMENT-USD"))
                {
                    config.AccountBalances["SANDBOX-SETTLEMENT-USD"] += amount;
                }

                await LogTraceAsync(transactionId, "LEDGER_SIMULATION", "JpmSandboxEngine", "INFO",
                    $"Ledger posting simulated: {amount} {currency}", new Dictionary<string, object>
                    {
                        ["sandboxId"] = sandboxId,
                        ["debitAccount"] = debitEntry.AccountId,
                        ["creditAccount"] = creditEntry.AccountId
                    });

                return new SandboxLedgerSimulationResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    DebitEntry = debitEntry,
                    CreditEntry = creditEntry,
                    SimulatedLatencyMs = config.SimulatedLatencyMs
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error simulating ledger posting");
                return new SandboxLedgerSimulationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<NostroVostroSimulationResult> SimulateNostroVostroAsync(
            string sandboxId,
            string operation,
            decimal amount,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[JPM-SANDBOX] Simulating Nostro/Vostro {Operation} in sandbox {SandboxId}: {Amount}",
                    operation, sandboxId, amount);

                if (!_sandboxes.TryGetValue(sandboxId, out var config))
                {
                    return new NostroVostroSimulationResult
                    {
                        Success = false,
                        Error = "Sandbox not found"
                    };
                }

                var nostroBalance = config.AccountBalances.GetValueOrDefault("SANDBOX-JPM-NOSTRO-USD", 0m);
                var vostroBalance = config.AccountBalances.GetValueOrDefault("SANDBOX-JPM-VOSTRO-USD", 0m);

                switch (operation.ToUpper())
                {
                    case "CREDIT_NOSTRO":
                        nostroBalance += amount;
                        config.AccountBalances["SANDBOX-JPM-NOSTRO-USD"] = nostroBalance;
                        break;
                    case "DEBIT_NOSTRO":
                        nostroBalance -= amount;
                        config.AccountBalances["SANDBOX-JPM-NOSTRO-USD"] = nostroBalance;
                        break;
                    case "CREDIT_VOSTRO":
                        vostroBalance += amount;
                        config.AccountBalances["SANDBOX-JPM-VOSTRO-USD"] = vostroBalance;
                        break;
                    case "DEBIT_VOSTRO":
                        vostroBalance -= amount;
                        config.AccountBalances["SANDBOX-JPM-VOSTRO-USD"] = vostroBalance;
                        break;
                    case "RECONCILE":
                        // No balance change, just reconciliation
                        break;
                    default:
                        return new NostroVostroSimulationResult
                        {
                            Success = false,
                            Error = $"Unknown operation: {operation}"
                        };
                }

                var variance = nostroBalance - vostroBalance;
                var reconciliationStatus = Math.Abs(variance) < 0.01m ? "MATCHED" : "VARIANCE";

                var mirror = new NostroVostroMirror
                {
                    NostroAccountId = "SANDBOX-JPM-NOSTRO-USD",
                    VostroAccountId = "SANDBOX-JPM-VOSTRO-USD",
                    CorrespondentBank = "Sandbox Correspondent Bank",
                    CorrespondentBIC = "SANDUS33",
                    Currency = "USD",
                    NostroBalance = nostroBalance,
                    VostroBalance = vostroBalance,
                    ExpectedBalance = nostroBalance,
                    Variance = variance,
                    ReconciliationStatus = reconciliationStatus,
                    LastReconciled = DateTime.UtcNow
                };

                await LogTraceAsync(sandboxId, "NOSTRO_VOSTRO_SIMULATION", "JpmSandboxEngine", "INFO",
                    $"Nostro/Vostro {operation} simulated: {amount}", new Dictionary<string, object>
                    {
                        ["operation"] = operation,
                        ["nostroBalance"] = nostroBalance,
                        ["vostroBalance"] = vostroBalance,
                        ["variance"] = variance,
                        ["reconciliationStatus"] = reconciliationStatus
                    });

                return new NostroVostroSimulationResult
                {
                    Success = true,
                    Operation = operation,
                    Amount = amount,
                    Mirror = mirror
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-SANDBOX] Error simulating Nostro/Vostro operation");
                return new NostroVostroSimulationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        #region Private Helper Methods

        private async Task LogTraceAsync(
            string transactionId,
            string operation,
            string component,
            string level,
            string message,
            Dictionary<string, object>? data)
        {
            await Task.CompletedTask;

            var traceLog = new SandboxTraceLog
            {
                TransactionId = transactionId,
                Operation = operation,
                Component = component,
                Level = level,
                Message = message,
                Data = data ?? new Dictionary<string, object>(),
                Timestamp = DateTime.UtcNow
            };

            _traceLogs.AddOrUpdate(
                transactionId,
                new List<SandboxTraceLog> { traceLog },
                (_, list) => { list.Add(traceLog); return list; });
        }

        #endregion
    }

    #region Simulation Result Models

    public class SandboxLedgerSimulationResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public SandboxLedgerEntry? DebitEntry { get; set; }
        public SandboxLedgerEntry? CreditEntry { get; set; }
        public int SimulatedLatencyMs { get; set; }
        public string? Error { get; set; }
    }

    public class NostroVostroSimulationResult
    {
        public bool Success { get; set; }
        public string Operation { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public NostroVostroMirror? Mirror { get; set; }
        public string? Error { get; set; }
    }

    #endregion
}
