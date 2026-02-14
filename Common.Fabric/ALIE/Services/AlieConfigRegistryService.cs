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
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.ALIE.Services;

public class AlieConfigRegistryService : IAlieConfigRegistryService
{
    private readonly ILogger<AlieConfigRegistryService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IAlieConfigValidationService _validationService;
    private readonly ConcurrentDictionary<string, List<AlieConfigVersion>> _configStore = new();
    private static readonly object _registryLock = new();
    private const string VERSION = "7.7.7";

    public AlieConfigRegistryService(
        ILogger<AlieConfigRegistryService> logger,
        IAuditTrail auditTrail,
        IAlieConfigValidationService validationService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _validationService = validationService;
    }

    public async Task<AlieConfigVersion> RegisterConfigAsync(
        LiquidityObjectiveConfig config,
        AliePolicyRuleset policy,
        string changedBy,
        string changeReason,
        ConfigChangeType changeType,
        CancellationToken ct = default)
    {
        var versionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{VersionId}] Registering new ALIE config for objective {ObjectiveId}", versionId, config.ObjectiveId);

        var crossValidation = await _validationService.CrossValidateConfigAndPolicyAsync(config, policy, ct);
        if (!crossValidation.CrossValidationPassed)
        {
            var errorMessages = string.Join("; ", crossValidation.Errors.Select(e => e.Message));
            throw new InvalidOperationException($"Config registration rejected - validation failed: {errorMessages}");
        }

        var configHash = await ComputeConfigHashAsync(config, policy, ct);

        lock (_registryLock)
        {
            var versions = _configStore.GetOrAdd(config.ObjectiveId, _ => new List<AlieConfigVersion>());

            var existingActive = versions.FirstOrDefault(v => v.IsActive);
            if (existingActive != null && existingActive.ConfigHash == configHash)
            {
                _logger.LogWarning("[{VersionId}] Config hash unchanged from active version {ActiveVersion}", versionId, existingActive.VersionNumber);
                throw new InvalidOperationException("Config registration rejected - no changes detected from active version");
            }

            var versionNumber = versions.Count > 0 ? versions.Max(v => v.VersionNumber) + 1 : 1;

            var configVersion = new AlieConfigVersion
            {
                VersionId = versionId,
                ObjectiveId = config.ObjectiveId,
                VersionNumber = versionNumber,
                ChangeType = changeType,
                ChangedBy = changedBy,
                ChangeReason = changeReason,
                Config = config,
                Policy = policy,
                ConfigHash = configHash,
                ApprovalStatus = ApprovalStatus.Pending,
                IsActive = false
            };

            versions.Add(configVersion);

            _logger.LogInformation("[{VersionId}] Config version {Version} registered for {ObjectiveId} - pending dual approval",
                versionId, versionNumber, config.ObjectiveId);

            _ = _auditTrail.LogAsync($"[{versionId}] ALIE config registered: ObjectiveId={config.ObjectiveId}, Version={versionNumber}, ChangeType={changeType}, ChangedBy={changedBy}",
                new { versionId, config.ObjectiveId, versionNumber, changeType, changedBy, configHash });

            return configVersion;
        }
    }

    public Task<AlieConfigVersion?> GetActiveConfigAsync(string objectiveId, CancellationToken ct = default)
    {
        if (_configStore.TryGetValue(objectiveId, out var versions))
        {
            var active = versions.FirstOrDefault(v => v.IsActive && v.ApprovalStatus == ApprovalStatus.Approved);
            return Task.FromResult(active);
        }
        return Task.FromResult<AlieConfigVersion?>(null);
    }

    public Task<AlieConfigVersion?> GetConfigVersionAsync(string objectiveId, int versionNumber, CancellationToken ct = default)
    {
        if (_configStore.TryGetValue(objectiveId, out var versions))
        {
            var version = versions.FirstOrDefault(v => v.VersionNumber == versionNumber);
            return Task.FromResult(version);
        }
        return Task.FromResult<AlieConfigVersion?>(null);
    }

    public Task<List<AlieConfigVersion>> GetConfigHistoryAsync(string objectiveId, CancellationToken ct = default)
    {
        if (_configStore.TryGetValue(objectiveId, out var versions))
        {
            return Task.FromResult(versions.OrderByDescending(v => v.VersionNumber).ToList());
        }
        return Task.FromResult(new List<AlieConfigVersion>());
    }

    public async Task<bool> ApproveConfigAsync(string versionId, string approver, CancellationToken ct = default)
    {
        _logger.LogInformation("[{VersionId}] Config approval request from {Approver}", versionId, approver);

        lock (_registryLock)
        {
            foreach (var versions in _configStore.Values)
            {
                var version = versions.FirstOrDefault(v => v.VersionId == versionId);
                if (version == null) continue;

                if (version.ApprovalStatus == ApprovalStatus.Approved)
                {
                    _logger.LogWarning("[{VersionId}] Config already fully approved", versionId);
                    return false;
                }

                if (version.ApprovalStatus == ApprovalStatus.Rejected)
                {
                    _logger.LogWarning("[{VersionId}] Cannot approve rejected config", versionId);
                    return false;
                }

                if (version.ApprovalStatus == ApprovalStatus.Pending)
                {
                    version.FirstApprover = approver;
                    version.FirstApprovalTime = DateTime.UtcNow;
                    version.ApprovalStatus = ApprovalStatus.FirstApproval;

                    _ = _auditTrail.LogAsync($"[{versionId}] First approval by {approver}",
                        new { versionId, approver, version.ObjectiveId, version.VersionNumber });

                    _logger.LogInformation("[{VersionId}] First approval granted by {Approver} - awaiting second approval", versionId, approver);
                    return true;
                }

                if (version.ApprovalStatus == ApprovalStatus.FirstApproval)
                {
                    if (version.FirstApprover == approver)
                    {
                        _logger.LogWarning("[{VersionId}] Second approver must be different from first approver", versionId);
                        return false;
                    }

                    version.SecondApprover = approver;
                    version.SecondApprovalTime = DateTime.UtcNow;
                    version.ApprovalStatus = ApprovalStatus.Approved;

                    var previousActive = versions.FirstOrDefault(v => v.IsActive && v.VersionId != versionId);
                    if (previousActive != null)
                    {
                        previousActive.IsActive = false;
                    }
                    version.IsActive = true;

                    _ = _auditTrail.LogAsync($"[{versionId}] Dual approval complete by {approver} - config now ACTIVE",
                        new { versionId, approver, version.ObjectiveId, version.VersionNumber, firstApprover = version.FirstApprover });

                    _logger.LogInformation("[{VersionId}] Dual approval complete - config version {Version} is now ACTIVE for {ObjectiveId}",
                        versionId, version.VersionNumber, version.ObjectiveId);
                    return true;
                }

                return false;
            }
        }

        _logger.LogWarning("[{VersionId}] Config version not found", versionId);
        return false;
    }

    public async Task<bool> RejectConfigAsync(string versionId, string rejector, string reason, CancellationToken ct = default)
    {
        _logger.LogInformation("[{VersionId}] Config rejection by {Rejector}: {Reason}", versionId, rejector, reason);

        lock (_registryLock)
        {
            foreach (var versions in _configStore.Values)
            {
                var version = versions.FirstOrDefault(v => v.VersionId == versionId);
                if (version == null) continue;

                if (version.ApprovalStatus == ApprovalStatus.Approved)
                {
                    _logger.LogWarning("[{VersionId}] Cannot reject already approved config", versionId);
                    return false;
                }

                version.ApprovalStatus = ApprovalStatus.Rejected;

                _ = _auditTrail.LogAsync($"[{versionId}] Config REJECTED by {rejector}: {reason}",
                    new { versionId, rejector, reason, version.ObjectiveId, version.VersionNumber });

                return true;
            }
        }

        return false;
    }

    public Task<string> ComputeConfigHashAsync(LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var configJson = JsonSerializer.Serialize(config, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            WriteIndented = false
        });
        var policyJson = JsonSerializer.Serialize(policy, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            WriteIndented = false
        });

        var combined = configJson + "|" + policyJson;
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(combined));
        var hash = Convert.ToHexStringLower(hashBytes);

        return Task.FromResult(hash);
    }
}
