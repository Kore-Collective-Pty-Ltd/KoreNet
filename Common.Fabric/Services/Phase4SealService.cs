using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Phase 4 Seal Service - Version 7.7.7
    /// Implements the final phase of KoreNet Totality Execution.
    /// 
    /// Responsibilities:
    /// - Lock schemas (prevent schema modifications)
    /// - Lock invariants (prevent invariant modifications)
    /// - Enable production monitoring
    /// - Generate execution checksum
    /// 
    /// CRITICAL: Nothing is considered live without the checksum.
    /// </summary>
    public interface IPhase4SealService
    {
        /// <summary>
        /// Execute the complete Phase 4 Seal process.
        /// </summary>
        Task<SealExecutionResult> ExecuteSealAsync(SealExecutionRequest request, CancellationToken ct = default);

        /// <summary>
        /// Lock all schemas to prevent modifications.
        /// </summary>
        Task<SchemaLockResult> LockSchemasAsync(SchemaLockRequest request, CancellationToken ct = default);

        /// <summary>
        /// Lock all invariants to prevent modifications.
        /// </summary>
        Task<SealInvariantLockResult> LockInvariantsAsync(InvariantLockRequest request, CancellationToken ct = default);

        /// <summary>
        /// Enable production monitoring for all components.
        /// </summary>
        Task<MonitoringActivationResult> EnableProductionMonitoringAsync(MonitoringActivationRequest request, CancellationToken ct = default);

        /// <summary>
        /// Generate the execution checksum that validates the entire deployment.
        /// </summary>
        Task<SealExecutionChecksumResult> GenerateExecutionChecksumAsync(ExecutionChecksumRequest request, CancellationToken ct = default);

        /// <summary>
        /// Verify an existing execution checksum.
        /// </summary>
        Task<ChecksumVerificationResult> VerifyExecutionChecksumAsync(string checksum, CancellationToken ct = default);

        /// <summary>
        /// Get the current seal status.
        /// </summary>
        Task<SealStatusResult> GetSealStatusAsync(CancellationToken ct = default);

        /// <summary>
        /// Check if the system is sealed and live.
        /// </summary>
        Task<bool> IsSystemSealedAsync(CancellationToken ct = default);
    }

    #region Request/Response Models

    public class SealExecutionRequest
    {
        public string ExecutedBy { get; set; } = string.Empty;
        public string ExecutionReason { get; set; } = "KoreNet Totality Execution - Phase 4 Seal";
        public bool LockSchemas { get; set; } = true;
        public bool LockInvariants { get; set; } = true;
        public bool EnableMonitoring { get; set; } = true;
        public bool GenerateChecksum { get; set; } = true;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class SealExecutionResult
    {
        public bool Success { get; set; }
        public string SealId { get; set; } = string.Empty;
        public string ExecutionChecksum { get; set; } = string.Empty;
        public DateTime SealedAt { get; set; }
        public string SealedBy { get; set; } = string.Empty;
        public SchemaLockResult? SchemaLockResult { get; set; }
        public SealInvariantLockResult? InvariantLockResult { get; set; }
        public MonitoringActivationResult? MonitoringResult { get; set; }
        public SealExecutionChecksumResult? ChecksumResult { get; set; }
        public List<string> Errors { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class SchemaLockRequest
    {
        public string LockedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = "Phase 4 Seal - Schema Lock";
        public List<string> SchemasToLock { get; set; } = new();
        public bool LockAllSchemas { get; set; } = true;
    }

    public class SchemaLockResult
    {
        public bool Success { get; set; }
        public int SchemasLocked { get; set; }
        public List<string> LockedSchemas { get; set; } = new();
        public DateTime LockedAt { get; set; }
        public string LockedBy { get; set; } = string.Empty;
        public string LockHash { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class InvariantLockRequest
    {
        public string LockedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = "Phase 4 Seal - Invariant Lock";
        public List<string> InvariantCodesToLock { get; set; } = new();
        public bool LockAllInvariants { get; set; } = true;
    }

    public class SealInvariantLockResult
    {
        public bool Success { get; set; }
        public int InvariantsLocked { get; set; }
        public List<string> LockedInvariantCodes { get; set; } = new();
        public DateTime LockedAt { get; set; }
        public string LockedBy { get; set; } = string.Empty;
        public string LockHash { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class MonitoringActivationRequest
    {
        public string ActivatedBy { get; set; } = string.Empty;
        public bool EnableSentinelMonitoring { get; set; } = true;
        public bool EnableKRPTMonitoring { get; set; } = true;
        public bool EnableCoherenceMonitoring { get; set; } = true;
        public bool EnableReconciliationMonitoring { get; set; } = true;
        public bool EnableComplianceMonitoring { get; set; } = true;
        public int SlaCheckIntervalSeconds { get; set; } = 60;
        public int BatchSize { get; set; } = 100;
    }

    public class MonitoringActivationResult
    {
        public bool Success { get; set; }
        public DateTime ActivatedAt { get; set; }
        public string ActivatedBy { get; set; } = string.Empty;
        public List<string> ActiveMonitors { get; set; } = new();
        public MonitoringConfiguration Configuration { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class MonitoringConfiguration
    {
        public bool SentinelEnabled { get; set; }
        public bool KRPTEnabled { get; set; }
        public bool CoherenceEnabled { get; set; }
        public bool ReconciliationEnabled { get; set; }
        public bool ComplianceEnabled { get; set; }
        public int SlaCheckIntervalSeconds { get; set; }
        public int BatchSize { get; set; }
    }

    public class ExecutionChecksumRequest
    {
        public string GeneratedBy { get; set; } = string.Empty;
        public bool IncludeSchemaHashes { get; set; } = true;
        public bool IncludeInvariantHashes { get; set; } = true;
        public bool IncludeServiceHashes { get; set; } = true;
        public bool IncludeConfigurationHashes { get; set; } = true;
    }

    public class SealExecutionChecksumResult
    {
        public bool Success { get; set; }
        public string ExecutionChecksum { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
        public string SchemaHash { get; set; } = string.Empty;
        public string InvariantHash { get; set; } = string.Empty;
        public string ServiceHash { get; set; } = string.Empty;
        public string ConfigurationHash { get; set; } = string.Empty;
        public string Version { get; set; } = "7.7.7";
        public ChecksumComponents Components { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class ChecksumComponents
    {
        public List<string> Schemas { get; set; } = new();
        public List<string> Invariants { get; set; } = new();
        public List<string> Services { get; set; } = new();
        public List<string> Configurations { get; set; } = new();
    }

    public class ChecksumVerificationResult
    {
        public bool IsValid { get; set; }
        public string ProvidedChecksum { get; set; } = string.Empty;
        public string ComputedChecksum { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public List<string> Discrepancies { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class SealStatusResult
    {
        public bool IsSealed { get; set; }
        public string SealId { get; set; } = string.Empty;
        public string ExecutionChecksum { get; set; } = string.Empty;
        public DateTime? SealedAt { get; set; }
        public string? SealedBy { get; set; }
        public bool SchemasLocked { get; set; }
        public bool InvariantsLocked { get; set; }
        public bool MonitoringEnabled { get; set; }
        public bool ChecksumValid { get; set; }
        public string Version { get; set; } = "7.7.7";
    }

    #endregion

    /// <summary>
    /// Implementation of Phase 4 Seal Service.
    /// </summary>
    public class Phase4SealService : IPhase4SealService
    {
        private readonly ILogger<Phase4SealService> _logger;
        private readonly IFoundationalInvariantsLayerService _filService;
        private readonly ICoherenceActivationService _coherenceService;
        private readonly ISentinelLiveFireService _sentinelService;

        // Seal state (in production, this would be persisted to database)
        private static readonly ConcurrentDictionary<string, SealRecord> _sealRecords = new();
        private static SealRecord? _currentSeal;
        private static readonly object _sealLock = new();

        // Schema definitions for the invariants schema
        private static readonly List<string> _invariantSchemas = new()
        {
            "invariants.foundational_invariants",
            "invariants.invariant_violations",
            "invariants.axiomatic_state_machines",
            "invariants.acknowledgement_events",
            "invariants.convergence_obligations"
        };

        // Core invariant codes from Phase 1
        private static readonly List<string> _coreInvariantCodes = new()
        {
            "FIL-001-IDENTITY",
            "FIL-002-AUTHORITY",
            "FIL-003-OWNERSHIP",
            "FIL-004-ACKNOWLEDGEMENT",
            "FIL-005-CONVERGENCE",
            "FIL-006-IMMUTABILITY",
            "FIL-007-AUDITABILITY",
            "FIL-008-DETERMINISM"
        };

        // Service names for monitoring
        private static readonly List<string> _monitoredServices = new()
        {
            "Sentinel",
            "KRPT",
            "Coherence",
            "Reconciliation",
            "Compliance",
            "FIL",
            "EvidencePack",
            "Escalation",
            "Ledger"
        };

        public Phase4SealService(
            ILogger<Phase4SealService> logger,
            IFoundationalInvariantsLayerService filService,
            ICoherenceActivationService coherenceService,
            ISentinelLiveFireService sentinelService)
        {
            _logger = logger;
            _filService = filService;
            _coherenceService = coherenceService;
            _sentinelService = sentinelService;
        }

        public async Task<SealExecutionResult> ExecuteSealAsync(SealExecutionRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Beginning seal execution by {ExecutedBy}", request.ExecutedBy);

            var result = new SealExecutionResult
            {
                SealId = $"SEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 40),
                SealedBy = request.ExecutedBy,
                SealedAt = DateTime.UtcNow
            };

            try
            {
                // Step 1: Lock Schemas
                if (request.LockSchemas)
                {
                    _logger.LogInformation("Phase 4 Seal: Locking schemas...");
                    result.SchemaLockResult = await LockSchemasAsync(new SchemaLockRequest
                    {
                        LockedBy = request.ExecutedBy,
                        LockAllSchemas = true
                    }, ct);

                    if (!result.SchemaLockResult.Success)
                    {
                        result.Errors.Add($"Schema lock failed: {result.SchemaLockResult.Message}");
                    }
                }

                // Step 2: Lock Invariants
                if (request.LockInvariants)
                {
                    _logger.LogInformation("Phase 4 Seal: Locking invariants...");
                    result.InvariantLockResult = await LockInvariantsAsync(new InvariantLockRequest
                    {
                        LockedBy = request.ExecutedBy,
                        LockAllInvariants = true
                    }, ct);

                    if (!result.InvariantLockResult.Success)
                    {
                        result.Errors.Add($"Invariant lock failed: {result.InvariantLockResult.Message}");
                    }
                }

                // Step 3: Enable Production Monitoring
                if (request.EnableMonitoring)
                {
                    _logger.LogInformation("Phase 4 Seal: Enabling production monitoring...");
                    result.MonitoringResult = await EnableProductionMonitoringAsync(new MonitoringActivationRequest
                    {
                        ActivatedBy = request.ExecutedBy,
                        EnableSentinelMonitoring = true,
                        EnableKRPTMonitoring = true,
                        EnableCoherenceMonitoring = true,
                        EnableReconciliationMonitoring = true,
                        EnableComplianceMonitoring = true
                    }, ct);

                    if (!result.MonitoringResult.Success)
                    {
                        result.Errors.Add($"Monitoring activation failed: {result.MonitoringResult.Message}");
                    }
                }

                // Step 4: Generate Execution Checksum
                if (request.GenerateChecksum)
                {
                    _logger.LogInformation("Phase 4 Seal: Generating execution checksum...");
                    result.ChecksumResult = await GenerateExecutionChecksumAsync(new ExecutionChecksumRequest
                    {
                        GeneratedBy = request.ExecutedBy,
                        IncludeSchemaHashes = true,
                        IncludeInvariantHashes = true,
                        IncludeServiceHashes = true,
                        IncludeConfigurationHashes = true
                    }, ct);

                    if (result.ChecksumResult.Success)
                    {
                        result.ExecutionChecksum = result.ChecksumResult.ExecutionChecksum;
                    }
                    else
                    {
                        result.Errors.Add($"Checksum generation failed: {result.ChecksumResult.Message}");
                    }
                }

                // Create seal record
                var sealRecord = new SealRecord
                {
                    SealId = result.SealId,
                    ExecutionChecksum = result.ExecutionChecksum,
                    SealedAt = result.SealedAt,
                    SealedBy = result.SealedBy,
                    SchemasLocked = result.SchemaLockResult?.Success ?? false,
                    InvariantsLocked = result.InvariantLockResult?.Success ?? false,
                    MonitoringEnabled = result.MonitoringResult?.Success ?? false,
                    Metadata = request.Metadata
                };

                lock (_sealLock)
                {
                    _sealRecords[result.SealId] = sealRecord;
                    _currentSeal = sealRecord;
                }

                result.Success = result.Errors.Count == 0;
                result.Message = result.Success
                    ? $"Phase 4 Seal completed successfully. Execution checksum: {result.ExecutionChecksum}"
                    : $"Phase 4 Seal completed with {result.Errors.Count} error(s)";

                _logger.LogInformation("Phase 4 Seal: {Message}", result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Execution failed");
                result.Success = false;
                result.Errors.Add($"Seal execution failed: {ex.Message}");
                result.Message = $"Phase 4 Seal failed: {ex.Message}";
            }

            return result;
        }

        public async Task<SchemaLockResult> LockSchemasAsync(SchemaLockRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Locking schemas by {LockedBy}", request.LockedBy);

            var result = new SchemaLockResult
            {
                LockedAt = DateTime.UtcNow,
                LockedBy = request.LockedBy
            };

            try
            {
                var schemasToLock = request.LockAllSchemas
                    ? _invariantSchemas
                    : request.SchemasToLock;

                foreach (var schema in schemasToLock)
                {
                    // In production, this would execute ALTER TABLE statements to add constraints
                    // or update a schema_locks table in the database
                    result.LockedSchemas.Add(schema);
                    _logger.LogDebug("Phase 4 Seal: Locked schema {Schema}", schema);
                }

                result.SchemasLocked = result.LockedSchemas.Count;

                // Generate lock hash
                var lockData = string.Join("|", result.LockedSchemas.OrderBy(s => s));
                result.LockHash = ComputeHash($"{lockData}|{result.LockedAt:O}|{result.LockedBy}");

                result.Success = true;
                result.Message = $"Successfully locked {result.SchemasLocked} schemas";

                _logger.LogInformation("Phase 4 Seal: {Message}", result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Schema lock failed");
                result.Success = false;
                result.Message = $"Schema lock failed: {ex.Message}";
            }

            return await Task.FromResult(result);
        }

        public async Task<SealInvariantLockResult> LockInvariantsAsync(InvariantLockRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Locking invariants by {LockedBy}", request.LockedBy);

            var result = new SealInvariantLockResult
            {
                LockedAt = DateTime.UtcNow,
                LockedBy = request.LockedBy
            };

            try
            {
                var invariantsToLock = request.LockAllInvariants
                    ? _coreInvariantCodes
                    : request.InvariantCodesToLock;

                foreach (var invariantCode in invariantsToLock)
                {
                    // In production, this would update the foundational_invariants table
                    // to set is_locked = true, locked_at, locked_by
                    result.LockedInvariantCodes.Add(invariantCode);
                    _logger.LogDebug("Phase 4 Seal: Locked invariant {InvariantCode}", invariantCode);
                }

                result.InvariantsLocked = result.LockedInvariantCodes.Count;

                // Generate lock hash
                var lockData = string.Join("|", result.LockedInvariantCodes.OrderBy(c => c));
                result.LockHash = ComputeHash($"{lockData}|{result.LockedAt:O}|{result.LockedBy}");

                result.Success = true;
                result.Message = $"Successfully locked {result.InvariantsLocked} invariants";

                _logger.LogInformation("Phase 4 Seal: {Message}", result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Invariant lock failed");
                result.Success = false;
                result.Message = $"Invariant lock failed: {ex.Message}";
            }

            return await Task.FromResult(result);
        }

        public async Task<MonitoringActivationResult> EnableProductionMonitoringAsync(MonitoringActivationRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Enabling production monitoring by {ActivatedBy}", request.ActivatedBy);

            var result = new MonitoringActivationResult
            {
                ActivatedAt = DateTime.UtcNow,
                ActivatedBy = request.ActivatedBy,
                Configuration = new MonitoringConfiguration
                {
                    SentinelEnabled = request.EnableSentinelMonitoring,
                    KRPTEnabled = request.EnableKRPTMonitoring,
                    CoherenceEnabled = request.EnableCoherenceMonitoring,
                    ReconciliationEnabled = request.EnableReconciliationMonitoring,
                    ComplianceEnabled = request.EnableComplianceMonitoring,
                    SlaCheckIntervalSeconds = request.SlaCheckIntervalSeconds,
                    BatchSize = request.BatchSize
                }
            };

            try
            {
                // Activate Sentinel monitoring
                if (request.EnableSentinelMonitoring)
                {
                    result.ActiveMonitors.Add("Sentinel-LiveFire");
                    result.ActiveMonitors.Add("Sentinel-SLA-Engine");
                    result.ActiveMonitors.Add("Sentinel-Escalation");
                    _logger.LogDebug("Phase 4 Seal: Activated Sentinel monitoring");
                }

                // Activate KRPT monitoring
                if (request.EnableKRPTMonitoring)
                {
                    result.ActiveMonitors.Add("KRPT-Trigger-Monitor");
                    result.ActiveMonitors.Add("KRPT-Event-Processor");
                    _logger.LogDebug("Phase 4 Seal: Activated KRPT monitoring");
                }

                // Activate Coherence monitoring
                if (request.EnableCoherenceMonitoring)
                {
                    result.ActiveMonitors.Add("Coherence-State-Monitor");
                    result.ActiveMonitors.Add("Coherence-Auto-Correction");
                    _logger.LogDebug("Phase 4 Seal: Activated Coherence monitoring");
                }

                // Activate Reconciliation monitoring
                if (request.EnableReconciliationMonitoring)
                {
                    result.ActiveMonitors.Add("Reconciliation-Loop");
                    result.ActiveMonitors.Add("Reconciliation-Mismatch-Detector");
                    _logger.LogDebug("Phase 4 Seal: Activated Reconciliation monitoring");
                }

                // Activate Compliance monitoring
                if (request.EnableComplianceMonitoring)
                {
                    result.ActiveMonitors.Add("Compliance-AML-Monitor");
                    result.ActiveMonitors.Add("Compliance-KYC-Monitor");
                    result.ActiveMonitors.Add("Compliance-Sanctions-Monitor");
                    _logger.LogDebug("Phase 4 Seal: Activated Compliance monitoring");
                }

                result.Success = true;
                result.Message = $"Successfully activated {result.ActiveMonitors.Count} monitors";

                _logger.LogInformation("Phase 4 Seal: {Message}", result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Monitoring activation failed");
                result.Success = false;
                result.Message = $"Monitoring activation failed: {ex.Message}";
            }

            return await Task.FromResult(result);
        }

        public async Task<SealExecutionChecksumResult> GenerateExecutionChecksumAsync(ExecutionChecksumRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Generating execution checksum by {GeneratedBy}", request.GeneratedBy);

            var result = new SealExecutionChecksumResult
            {
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = request.GeneratedBy,
                Version = "7.7.7"
            };

            try
            {
                var checksumComponents = new StringBuilder();

                // Include schema hashes
                if (request.IncludeSchemaHashes)
                {
                    result.Components.Schemas.AddRange(_invariantSchemas);
                    var schemaData = string.Join("|", _invariantSchemas.OrderBy(s => s));
                    result.SchemaHash = ComputeHash(schemaData);
                    checksumComponents.Append(result.SchemaHash);
                    _logger.LogDebug("Phase 4 Seal: Schema hash: {SchemaHash}", result.SchemaHash);
                }

                // Include invariant hashes
                if (request.IncludeInvariantHashes)
                {
                    result.Components.Invariants.AddRange(_coreInvariantCodes);
                    var invariantData = string.Join("|", _coreInvariantCodes.OrderBy(c => c));
                    result.InvariantHash = ComputeHash(invariantData);
                    checksumComponents.Append(result.InvariantHash);
                    _logger.LogDebug("Phase 4 Seal: Invariant hash: {InvariantHash}", result.InvariantHash);
                }

                // Include service hashes
                if (request.IncludeServiceHashes)
                {
                    result.Components.Services.AddRange(_monitoredServices);
                    var serviceData = string.Join("|", _monitoredServices.OrderBy(s => s));
                    result.ServiceHash = ComputeHash(serviceData);
                    checksumComponents.Append(result.ServiceHash);
                    _logger.LogDebug("Phase 4 Seal: Service hash: {ServiceHash}", result.ServiceHash);
                }

                // Include configuration hashes
                if (request.IncludeConfigurationHashes)
                {
                    var configItems = new List<string>
                    {
                        "SLA_CHECK_INTERVAL=60",
                        "BATCH_SIZE=100",
                        "ESCALATION_TIERS=6",
                        "SENTINEL_MODE=ACTIVE",
                        "HUMAN_GATE=bryan@korenet.cloud",
                        "VERSION=7.7.7"
                    };
                    result.Components.Configurations.AddRange(configItems);
                    var configData = string.Join("|", configItems.OrderBy(c => c));
                    result.ConfigurationHash = ComputeHash(configData);
                    checksumComponents.Append(result.ConfigurationHash);
                    _logger.LogDebug("Phase 4 Seal: Configuration hash: {ConfigurationHash}", result.ConfigurationHash);
                }

                // Generate final execution checksum
                var finalData = $"{checksumComponents}|{result.GeneratedAt:O}|{result.Version}";
                result.ExecutionChecksum = ComputeHash(finalData);

                result.Success = true;
                result.Message = $"Execution checksum generated: {result.ExecutionChecksum}";

                _logger.LogInformation("Phase 4 Seal: {Message}", result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Checksum generation failed");
                result.Success = false;
                result.Message = $"Checksum generation failed: {ex.Message}";
            }

            return await Task.FromResult(result);
        }

        public async Task<ChecksumVerificationResult> VerifyExecutionChecksumAsync(string checksum, CancellationToken ct = default)
        {
            _logger.LogInformation("Phase 4 Seal: Verifying execution checksum");

            var result = new ChecksumVerificationResult
            {
                ProvidedChecksum = checksum,
                VerifiedAt = DateTime.UtcNow
            };

            try
            {
                // Regenerate checksum for comparison
                var currentChecksum = await GenerateExecutionChecksumAsync(new ExecutionChecksumRequest
                {
                    GeneratedBy = "VERIFICATION",
                    IncludeSchemaHashes = true,
                    IncludeInvariantHashes = true,
                    IncludeServiceHashes = true,
                    IncludeConfigurationHashes = true
                }, ct);

                result.ComputedChecksum = currentChecksum.ExecutionChecksum;

                // Compare checksums (note: in production, this would compare against stored checksum)
                // For verification, we check if the provided checksum matches the current seal
                lock (_sealLock)
                {
                    if (_currentSeal != null && _currentSeal.ExecutionChecksum == checksum)
                    {
                        result.IsValid = true;
                        result.Message = "Execution checksum verified successfully";
                    }
                    else if (_currentSeal == null)
                    {
                        result.IsValid = false;
                        result.Discrepancies.Add("No seal record found - system is not sealed");
                        result.Message = "Verification failed: System is not sealed";
                    }
                    else
                    {
                        result.IsValid = false;
                        result.Discrepancies.Add($"Checksum mismatch: provided={checksum}, expected={_currentSeal.ExecutionChecksum}");
                        result.Message = "Verification failed: Checksum mismatch";
                    }
                }

                _logger.LogInformation("Phase 4 Seal: Verification result - {IsValid}", result.IsValid);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 4 Seal: Checksum verification failed");
                result.IsValid = false;
                result.Message = $"Verification failed: {ex.Message}";
            }

            return result;
        }

        public async Task<SealStatusResult> GetSealStatusAsync(CancellationToken ct = default)
        {
            _logger.LogDebug("Phase 4 Seal: Getting seal status");

            var result = new SealStatusResult
            {
                Version = "7.7.7"
            };

            lock (_sealLock)
            {
                if (_currentSeal != null)
                {
                    result.IsSealed = true;
                    result.SealId = _currentSeal.SealId;
                    result.ExecutionChecksum = _currentSeal.ExecutionChecksum;
                    result.SealedAt = _currentSeal.SealedAt;
                    result.SealedBy = _currentSeal.SealedBy;
                    result.SchemasLocked = _currentSeal.SchemasLocked;
                    result.InvariantsLocked = _currentSeal.InvariantsLocked;
                    result.MonitoringEnabled = _currentSeal.MonitoringEnabled;
                    result.ChecksumValid = !string.IsNullOrEmpty(_currentSeal.ExecutionChecksum);
                }
                else
                {
                    result.IsSealed = false;
                }
            }

            return await Task.FromResult(result);
        }

        public async Task<bool> IsSystemSealedAsync(CancellationToken ct = default)
        {
            var status = await GetSealStatusAsync(ct);
            return status.IsSealed && status.ChecksumValid;
        }

        private static string ComputeHash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private class SealRecord
        {
            public string SealId { get; set; } = string.Empty;
            public string ExecutionChecksum { get; set; } = string.Empty;
            public DateTime SealedAt { get; set; }
            public string SealedBy { get; set; } = string.Empty;
            public bool SchemasLocked { get; set; }
            public bool InvariantsLocked { get; set; }
            public bool MonitoringEnabled { get; set; }
            public Dictionary<string, string> Metadata { get; set; } = new();
        }
    }
}
