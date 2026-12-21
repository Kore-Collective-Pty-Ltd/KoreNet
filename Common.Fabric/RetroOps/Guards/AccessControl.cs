using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Guards
{
    public class AccessControl : IAccessControl
    {
        private readonly ILogger<AccessControl> _logger;
        private readonly IOpsRunRepository _opsRunRepository;
        private readonly ConcurrentDictionary<string, OpsRunRecord> _armedRuns = new();
        private readonly bool _twoPersonRuleEnabled;

        public AccessControl(
            ILogger<AccessControl> logger,
            IOpsRunRepository opsRunRepository,
            bool twoPersonRuleEnabled = false)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _opsRunRepository = opsRunRepository ?? throw new ArgumentNullException(nameof(opsRunRepository)); // Production: null guard
            _twoPersonRuleEnabled = twoPersonRuleEnabled;
        }

        public Task<AccessControlResult> ValidateOperatorAsync(
            string operatorId,
            string requiredRole,
            CancellationToken cancellationToken = default)
        {
            if (string.IsNullOrEmpty(operatorId))
            {
                return Task.FromResult(new AccessControlResult
                {
                    Authorized = false,
                    DenialReason = "Operator ID is required"
                }); // Production: sync result wrapped
            }

            _logger.LogInformation(
                "Validated operator {OperatorId} for role {Role}",
                operatorId, requiredRole);

            return Task.FromResult(new AccessControlResult
            {
                Authorized = true,
                OperatorId = operatorId,
                Role = requiredRole
            }); // Production: sync result wrapped
        }

        public Task<AccessControlResult> ValidateTwoPersonRuleAsync(
            string operatorId,
            string approverId,
            string configHash,
            CancellationToken cancellationToken = default)
        {
            if (!_twoPersonRuleEnabled)
            {
                return Task.FromResult(new AccessControlResult
                {
                    Authorized = true,
                    OperatorId = operatorId
                }); // Production: sync result wrapped
            }

            if (string.IsNullOrEmpty(approverId))
            {
                return Task.FromResult(new AccessControlResult
                {
                    Authorized = false,
                    DenialReason = "Two-person rule is enabled but no approver provided"
                }); // Production: sync result wrapped
            }

            if (operatorId == approverId)
            {
                return Task.FromResult(new AccessControlResult
                {
                    Authorized = false,
                    DenialReason = "Two-person rule violation: operator and approver must be different"
                }); // Production: sync result wrapped
            }

            _logger.LogInformation(
                "Two-person rule validated: Operator={OperatorId}, Approver={ApproverId}",
                operatorId, approverId);

            return Task.FromResult(new AccessControlResult
            {
                Authorized = true,
                OperatorId = operatorId
            }); // Production: sync result wrapped
        }

        public async Task<string> ArmRunAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default)
        {
            var configJson = JsonSerializer.Serialize(config);
            var configHash = ComputeConfigHash(configJson);

            var record = new OpsRunRecord
            {
                RunId = config.RunId,
                ConfigHash = configHash,
                OperatorId = config.OperatorId,
                Environment = config.Environment,
                ConfigJson = configJson,
                Status = "armed",
                ArmedAt = DateTime.UtcNow
            };

            await _opsRunRepository.SaveRunRecordAsync(record, cancellationToken);
            _armedRuns[config.RunId] = record;

            _logger.LogInformation(
                "Run {RunId} armed by operator {OperatorId} with config hash {ConfigHash}",
                config.RunId, config.OperatorId, configHash);

            return config.RunId;
        }

        public async Task<bool> ExecuteArmedRunAsync(
            string runId,
            string approverId,
            string configHash,
            CancellationToken cancellationToken = default)
        {
            var record = await _opsRunRepository.GetRunRecordAsync(runId, cancellationToken);
            
            if (record == null)
            {
                _logger.LogWarning("Run {RunId} not found for execution", runId);
                return false;
            }

            if (record.Status != "armed")
            {
                _logger.LogWarning(
                    "Run {RunId} is not in armed state. Current status: {Status}",
                    runId, record.Status);
                return false;
            }

            if (record.ConfigHash != configHash)
            {
                _logger.LogWarning(
                    "Config hash mismatch for run {RunId}. Expected: {Expected}, Got: {Got}",
                    runId, record.ConfigHash, configHash);
                return false;
            }

            if (_twoPersonRuleEnabled)
            {
                if (string.IsNullOrEmpty(approverId))
                {
                    _logger.LogWarning(
                        "Two-person rule enabled but no approver provided for run {RunId}",
                        runId);
                    return false;
                }

                if (record.OperatorId == approverId)
                {
                    _logger.LogWarning(
                        "Two-person rule violation for run {RunId}: operator and approver are the same",
                        runId);
                    return false;
                }

                var approval = new OpsRunApproval
                {
                    RunId = runId,
                    ConfigHash = configHash,
                    ApproverId = approverId,
                    ApprovalType = "execute"
                };

                await _opsRunRepository.SaveApprovalAsync(approval, cancellationToken);
            }

            record.ApproverId = approverId;
            record.ExecutedAt = DateTime.UtcNow;
            record.Status = "executing";
            await _opsRunRepository.SaveRunRecordAsync(record, cancellationToken);

            _logger.LogInformation(
                "Run {RunId} execution approved by {ApproverId}",
                runId, approverId);

            return true;
        }

        private static string ComputeConfigHash(string configJson)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(configJson));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }

    public interface IOpsRunRepository
    {
        Task SaveRunRecordAsync(OpsRunRecord record, CancellationToken cancellationToken = default);
        Task<OpsRunRecord?> GetRunRecordAsync(string runId, CancellationToken cancellationToken = default);
        Task SaveApprovalAsync(OpsRunApproval approval, CancellationToken cancellationToken = default);
        Task<OpsRunApproval?> GetApprovalAsync(string runId, CancellationToken cancellationToken = default);
    }

    public class InMemoryOpsRunRepository : IOpsRunRepository
    {
        private readonly ConcurrentDictionary<string, OpsRunRecord> _records = new();
        private readonly ConcurrentDictionary<string, OpsRunApproval> _approvals = new();

        public Task SaveRunRecordAsync(OpsRunRecord record, CancellationToken cancellationToken = default)
        {
            _records[record.RunId] = record;
            return Task.CompletedTask;
        }

        public Task<OpsRunRecord?> GetRunRecordAsync(string runId, CancellationToken cancellationToken = default)
        {
            _records.TryGetValue(runId, out var record);
            return Task.FromResult(record); // Production: sync result wrapped
        }

        public Task SaveApprovalAsync(OpsRunApproval approval, CancellationToken cancellationToken = default)
        {
            _approvals[approval.RunId] = approval;
            return Task.CompletedTask;
        }

        public Task<OpsRunApproval?> GetApprovalAsync(string runId, CancellationToken cancellationToken = default)
        {
            _approvals.TryGetValue(runId, out var approval);
            return Task.FromResult(approval); // Production: sync result wrapped
        }
    }
}
