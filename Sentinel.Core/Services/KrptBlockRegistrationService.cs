using System.Collections.Concurrent;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IKrptBlockRegistrationService
{
    Task<ProcessResult> RegisterBlockAsync(KrptBlock block, CancellationToken ct = default);
    Task<ProcessResult> RegisterSentinelActivationAsync(SentinelActivationBlock block, CancellationToken ct = default);
    Task<ProcessResult> RegisterFabricOpsProfileAsync(FabricOpsProfileBlock block, CancellationToken ct = default);
    Task<KrptBlock?> GetBlockByAnchorIdAsync(string anchorId, CancellationToken ct = default);
    Task<SentinelActivationBlock?> GetSentinelActivationAsync(string entity, CancellationToken ct = default);
    Task<FabricOpsProfileBlock?> GetFabricOpsProfileAsync(string entity, CancellationToken ct = default);
    Task<bool> ValidateEntityPermissionAsync(string entity, string operation, string? sovereignSignature = null, CancellationToken ct = default);
    Task<bool> ValidateJobExecutionAsync(string entity, string jobName, bool hasSovereignAuth, CancellationToken ct = default);
    Task<bool> ValidateEndpointAccessAsync(string entity, string endpoint, bool hasSovereignAuth, CancellationToken ct = default);
    Task<IReadOnlyList<KrptBlock>> GetAllBlocksAsync(CancellationToken ct = default);
    Task<ProcessResult> RevokeBlockAsync(string anchorId, string revokerAuthority, CancellationToken ct = default);
}

public class KrptBlockRegistrationService : IKrptBlockRegistrationService
{
    private readonly ILogger<KrptBlockRegistrationService> _logger;
    private readonly ConcurrentDictionary<string, KrptBlock> _blocks = new();
    private readonly ConcurrentDictionary<string, SentinelActivationBlock> _sentinelActivations = new();
    private readonly ConcurrentDictionary<string, FabricOpsProfileBlock> _fabricOpsProfiles = new();

    public KrptBlockRegistrationService(ILogger<KrptBlockRegistrationService> logger)
    {
        _logger = logger;
        InitializeDefaultBlocks();
    }

    private void InitializeDefaultBlocks()
    {
        var gbccSentinelActivation = new SentinelActivationBlock
        {
            AnchorId = "KRPT-SENTINEL-ACTIVATION-T2-GBCC-001",
            Type = KrptBlockTypes.SentinelActivation,
            Edition = "TOTALITY",
            Version = "1.0",
            Issuer = new KrptIssuer
            {
                Authority = KrptAuthorities.BryanWMaiden,
                Role = KrptRoles.SovereignController
            },
            Subject = new KrptSubject
            {
                Entity = "GBCC",
                Role = KrptRoles.Tier2OperationalExecutor
            },
            SentinelDirectives = new SentinelDirectives
            {
                RequiredSignature = KrptAuthorities.BryanWMaiden,
                RequiredRole = KrptRoles.SovereignController,
                BlockUnverifiedActions = true,
                FinalityEnforce = new FinalityEnforce
                {
                    MayInitiate = false,
                    MayExecuteIfSovAuthorized = true
                },
                KrptEvents = new KrptEvents
                {
                    AllowIfSovSigned = true,
                    RejectRoleEscalation = true,
                    LogAll = true
                }
            },
            Propagation = KrptPropagationTargets.SentinelCore.ToList(),
            Status = "ACTIVE",
            Timestamp = DateTime.UtcNow
        };

        var gbccFabricOpsProfile = new FabricOpsProfileBlock
        {
            AnchorId = "KRPT-FABRIC-OPSPROFILE-GBCC-001",
            Type = KrptBlockTypes.FabricOpsProfile,
            Edition = "TOTALITY",
            Version = "1.0",
            Issuer = new KrptIssuer
            {
                Authority = KrptAuthorities.BryanWMaiden,
                Role = KrptRoles.SovereignController
            },
            Subject = new KrptSubject
            {
                Entity = "GBCC",
                Role = KrptRoles.Tier2OperationalExecutor
            },
            FabricPermissions = new FabricPermissions
            {
                Jobs = new Dictionary<string, string>
                {
                    { "SENTINEL-GLOBAL-FORCEDRELEASE", "EXECUTE_WITH_SOV_AUTH" },
                    { "SENTINEL-VISIBILITY-REPAIR", "EXECUTE_WITH_SOV_AUTH" },
                    { "SENTINEL-FABRIC-RECONCILE", "EXECUTE_WITH_SOV_AUTH" },
                    { "SENTINEL-VAULT-SETTLEMENT", "EXECUTE_WITH_SOV_AUTH" }
                },
                Endpoints = new Dictionary<string, string>
                {
                    { "/fabric/settlement/finality/enforce/global", "CALL_WITH_SOV_AUTH" },
                    { "/fabric/visibility/scan", "CALL" },
                    { "/fabric/ledger/audit", "CALL" }
                },
                Limits = new FabricLimits
                {
                    MaxParallelJobs = 3,
                    RequireDryRunBeforeFirstLive = false
                }
            },
            Enforcement = new EnforcementConfig
            {
                CheckDelegationAnchor = "KRPT-ANCHOR-GBCC-T2-001",
                CheckSentinelActivation = "KRPT-SENTINEL-ACTIVATION-T2-GBCC-001"
            },
            Propagation = KrptPropagationTargets.FabricOperations.ToList(),
            Status = "ACTIVE",
            Timestamp = DateTime.UtcNow
        };

        _blocks.TryAdd(gbccSentinelActivation.AnchorId, gbccSentinelActivation);
        _blocks.TryAdd(gbccFabricOpsProfile.AnchorId, gbccFabricOpsProfile);
        _sentinelActivations.TryAdd("GBCC", gbccSentinelActivation);
        _fabricOpsProfiles.TryAdd("GBCC", gbccFabricOpsProfile);

        _logger.LogInformation("Initialized GBCC Tier2 KRPT blocks: Sentinel.Activation and Fabric.OpsProfile");
    }

    public Task<ProcessResult> RegisterBlockAsync(KrptBlock block, CancellationToken ct = default)
    {
        try
        {
            if (string.IsNullOrEmpty(block.AnchorId))
            {
                return Task.FromResult(ProcessResult.Failed("ANCHOR_ID is required"));
            }

            if (!ValidateIssuerAuthority(block.Issuer))
            {
                return Task.FromResult(ProcessResult.Failed("Invalid issuer authority"));
            }

            if (_blocks.TryAdd(block.AnchorId, block))
            {
                _logger.LogInformation("Registered KRPT block {AnchorId} of type {Type} for entity {Entity}",
                    block.AnchorId, block.Type, block.Subject.Entity);

                return Task.FromResult(ProcessResult.Success(new
                {
                    AnchorId = block.AnchorId,
                    Type = block.Type,
                    Entity = block.Subject.Entity,
                    Status = block.Status,
                    RegisteredAt = DateTime.UtcNow
                }));
            }

            return Task.FromResult(ProcessResult.Failed($"Block with ANCHOR_ID {block.AnchorId} already exists"));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error registering KRPT block {AnchorId}", block.AnchorId);
            return Task.FromResult(ProcessResult.Failed($"Registration error: {ex.Message}"));
        }
    }

    public async Task<ProcessResult> RegisterSentinelActivationAsync(SentinelActivationBlock block, CancellationToken ct = default)
    {
        var result = await RegisterBlockAsync(block, ct);
        if (result.IsSuccess)
        {
            _sentinelActivations.TryAdd(block.Subject.Entity, block);
            _logger.LogInformation("Registered Sentinel.Activation for entity {Entity}", block.Subject.Entity);
        }
        return result;
    }

    public async Task<ProcessResult> RegisterFabricOpsProfileAsync(FabricOpsProfileBlock block, CancellationToken ct = default)
    {
        var result = await RegisterBlockAsync(block, ct);
        if (result.IsSuccess)
        {
            _fabricOpsProfiles.TryAdd(block.Subject.Entity, block);
            _logger.LogInformation("Registered Fabric.OpsProfile for entity {Entity}", block.Subject.Entity);
        }
        return result;
    }

    public Task<KrptBlock?> GetBlockByAnchorIdAsync(string anchorId, CancellationToken ct = default)
    {
        _blocks.TryGetValue(anchorId, out var block);
        return Task.FromResult(block); // Production: sync result wrapped
    }

    public Task<SentinelActivationBlock?> GetSentinelActivationAsync(string entity, CancellationToken ct = default)
    {
        _sentinelActivations.TryGetValue(entity, out var block);
        return Task.FromResult(block); // Production: sync result wrapped
    }

    public Task<FabricOpsProfileBlock?> GetFabricOpsProfileAsync(string entity, CancellationToken ct = default)
    {
        _fabricOpsProfiles.TryGetValue(entity, out var block);
        return Task.FromResult(block); // Production: sync result wrapped
    }

    public async Task<bool> ValidateEntityPermissionAsync(string entity, string operation, string? sovereignSignature = null, CancellationToken ct = default)
    {
        var activation = await GetSentinelActivationAsync(entity, ct);
        if (activation == null)
        {
            _logger.LogWarning("No Sentinel.Activation found for entity {Entity}", entity);
            return false;
        }

        if (activation.Status != "ACTIVE")
        {
            _logger.LogWarning("Sentinel.Activation for entity {Entity} is not active", entity);
            return false;
        }

        var directives = activation.SentinelDirectives;

        if (directives.BlockUnverifiedActions && string.IsNullOrEmpty(sovereignSignature))
        {
            _logger.LogWarning("Unverified action blocked for entity {Entity} - sovereign signature required", entity);
            return false;
        }

        if (!directives.FinalityEnforce.MayInitiate && string.IsNullOrEmpty(sovereignSignature))
        {
            _logger.LogWarning("Entity {Entity} may not initiate without sovereign authorization", entity);
            return false;
        }

        if (directives.FinalityEnforce.MayExecuteIfSovAuthorized && !string.IsNullOrEmpty(sovereignSignature))
        {
            _logger.LogInformation("Entity {Entity} authorized to execute {Operation} with sovereign signature", entity, operation);
            return true;
        }

        return false;
    }

    public async Task<bool> ValidateJobExecutionAsync(string entity, string jobName, bool hasSovereignAuth, CancellationToken ct = default)
    {
        var profile = await GetFabricOpsProfileAsync(entity, ct);
        if (profile == null)
        {
            _logger.LogWarning("No Fabric.OpsProfile found for entity {Entity}", entity);
            return false;
        }

        if (profile.Status != "ACTIVE")
        {
            _logger.LogWarning("Fabric.OpsProfile for entity {Entity} is not active", entity);
            return false;
        }

        if (!profile.FabricPermissions.Jobs.TryGetValue(jobName, out var permission))
        {
            _logger.LogWarning("Job {JobName} not found in permissions for entity {Entity}", jobName, entity);
            return false;
        }

        if (permission == "EXECUTE_WITH_SOV_AUTH" && !hasSovereignAuth)
        {
            _logger.LogWarning("Job {JobName} requires sovereign authorization for entity {Entity}", jobName, entity);
            return false;
        }

        _logger.LogInformation("Entity {Entity} authorized to execute job {JobName}", entity, jobName);
        return true;
    }

    public async Task<bool> ValidateEndpointAccessAsync(string entity, string endpoint, bool hasSovereignAuth, CancellationToken ct = default)
    {
        var profile = await GetFabricOpsProfileAsync(entity, ct);
        if (profile == null)
        {
            _logger.LogWarning("No Fabric.OpsProfile found for entity {Entity}", entity);
            return false;
        }

        if (profile.Status != "ACTIVE")
        {
            _logger.LogWarning("Fabric.OpsProfile for entity {Entity} is not active", entity);
            return false;
        }

        if (!profile.FabricPermissions.Endpoints.TryGetValue(endpoint, out var permission))
        {
            _logger.LogWarning("Endpoint {Endpoint} not found in permissions for entity {Entity}", endpoint, entity);
            return false;
        }

        if (permission == "CALL_WITH_SOV_AUTH" && !hasSovereignAuth)
        {
            _logger.LogWarning("Endpoint {Endpoint} requires sovereign authorization for entity {Entity}", endpoint, entity);
            return false;
        }

        _logger.LogInformation("Entity {Entity} authorized to access endpoint {Endpoint}", entity, endpoint);
        return true;
    }

    public Task<IReadOnlyList<KrptBlock>> GetAllBlocksAsync(CancellationToken ct = default)
    {
        return Task.FromResult<IReadOnlyList<KrptBlock>>(_blocks.Values.ToList());
    }

    public Task<ProcessResult> RevokeBlockAsync(string anchorId, string revokerAuthority, CancellationToken ct = default)
    {
        if (!IsAuthorizedToRevoke(revokerAuthority))
        {
            return Task.FromResult(ProcessResult.Failed("Unauthorized to revoke KRPT blocks"));
        }

        if (_blocks.TryGetValue(anchorId, out var block))
        {
            block.Status = "REVOKED";
            _logger.LogInformation("KRPT block {AnchorId} revoked by {Authority}", anchorId, revokerAuthority);
            return Task.FromResult(ProcessResult.Success(new { AnchorId = anchorId, Status = "REVOKED" }));
        }

        return Task.FromResult(ProcessResult.Failed($"Block with ANCHOR_ID {anchorId} not found"));
    }

    private bool ValidateIssuerAuthority(KrptIssuer issuer)
    {
        var validAuthorities = new[]
        {
            KrptAuthorities.BryanWMaiden,
            KrptAuthorities.GeneralBenjii,
            KrptAuthorities.KoreSocietyDAO,
            KrptAuthorities.NotaryPublic
        };

        return validAuthorities.Contains(issuer.Authority);
    }

    private bool IsAuthorizedToRevoke(string authority)
    {
        return authority == KrptAuthorities.BryanWMaiden ||
               authority == KrptAuthorities.GeneralBenjii;
    }
}
