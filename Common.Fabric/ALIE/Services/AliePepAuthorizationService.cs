using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text.Json;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.Audit;

// Common.Fabric.ALIE.Models declares MarketCondition and ApprovalStatus with the same simple
// names as the generated proto enums, so model types are pulled in by alias rather than by
// importing the namespace.
using AlieAttestation = Common.Fabric.ALIE.Models.AlieAttestation;
using AlieRiskFlags = Common.Fabric.ALIE.Models.AlieRiskFlags;
using AliePepStaticData = Common.Fabric.ALIE.Models.AliePepStaticData;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;
using AlieOperationKind = Common.Fabric.ALIE.Models.AlieOperationKind;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Policy Enforcement Point. This is a direct port of alie-spec/pep/opa/alie_pep.rego; the rule
/// set, ordering and messages are deliberately identical so the two cannot drift silently.
/// Default-deny: anything not explicitly permitted is denied.
/// </summary>
public sealed class AliePepAuthorizationService : IAliePepService
{
    private const int AttestationTtlSeconds = 60;

    private readonly ILogger<AliePepAuthorizationService> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IAlieTelemetryService _telemetry;
    private readonly AliePepStaticData? _staticData;
    private readonly ConcurrentDictionary<string, AlieAttestation> _attestations = new();

    // Attestations must outlive a request, so this is a singleton; IAuditTrail, IAlieEngineService
    // and IAlieConfigRegistryService are scoped and are resolved per call rather than captured.
    public AliePepAuthorizationService(
        ILogger<AliePepAuthorizationService> logger,
        IServiceScopeFactory scopeFactory,
        IAlieTelemetryService telemetry,
        IConfiguration configuration)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _scopeFactory = scopeFactory ?? throw new ArgumentNullException(nameof(scopeFactory));
        _telemetry = telemetry ?? throw new ArgumentNullException(nameof(telemetry));
        _staticData = LoadStaticData(configuration, logger);
    }

    public async Task<PEPAuthorizationResponse> AuthorizeAsync(PEPAuthorizationRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.MissingIdempotencyKey, "IdempotencyKey is required.");
        if (request.IdempotencyKey.Length is < 16 or > 128)
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.InvalidIdempotencyKeyFormat, "IdempotencyKey must be 16-128 characters.");
        if (request.Context is null)
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.ForbiddenByPolicy, "Context is required for authorization.");

        var started = DateTime.UtcNow;

        // Without reference data there is no basis on which to permit anything, so deny.
        if (_staticData is null)
        {
            _telemetry.RecordOperation(AlieOperationKind.PepEvaluation, (DateTime.UtcNow - started).TotalMilliseconds, false);
            throw Rpc(StatusCode.Unavailable, AlieErrorCodes.PepUnavailable,
                "PEP reference data is unavailable; authorization denied. Configure Alie:Pep:StaticDataPath.");
        }

        var riskFlags = await DeriveRiskFlagsAsync(request.ObjectiveId, ct);
        var denyReasons = EvaluateDenyRules(request.Context, riskFlags);
        var obligations = EvaluateObligations(request.Context);

        var response = new PEPAuthorizationResponse();
        response.DenyReasons.AddRange(denyReasons);
        response.Obligations.AddRange(obligations);

        if (denyReasons.Count > 0)
        {
            response.Decision = PEPDecision.Deny;
        }
        else
        {
            // The rego emits an unconditional enforce_tif obligation, so a bare allow never occurs.
            response.Decision = obligations.Count > 0 ? PEPDecision.AllowWithObligations : PEPDecision.Allow;
            response.AttestationToken = MintAttestation(request, obligations);
        }

        await AuditAsync("Alie.Pep.Authorize", new
        {
            objectiveId = request.ObjectiveId,
            action = request.Action,
            instrument = request.Context.Instrument,
            venue = request.Context.Venue,
            notional = request.Context.Notional,
            decision = response.Decision.ToString(),
            denyReasons,
            obligationTypes = obligations.Select(o => o.Type).ToList(),
            idempotencyKey = request.IdempotencyKey
        });

        _telemetry.RecordOperation(AlieOperationKind.PepEvaluation, (DateTime.UtcNow - started).TotalMilliseconds, true);
        return response;
    }

    public Task<AlieAttestation?> ValidateAttestationAsync(string attestationToken, string objectiveId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(attestationToken))
            return Task.FromResult<AlieAttestation?>(null);
        if (!_attestations.TryGetValue(attestationToken, out var attestation))
            return Task.FromResult<AlieAttestation?>(null);
        if (!string.Equals(attestation.ObjectiveId, objectiveId, StringComparison.Ordinal))
            return Task.FromResult<AlieAttestation?>(null);

        // Single-use: remove on expiry so a stale token cannot be replayed.
        if (DateTime.UtcNow > attestation.ExpiresAtUtc)
        {
            _attestations.TryRemove(attestationToken, out _);
            return Task.FromResult<AlieAttestation?>(null);
        }

        return Task.FromResult<AlieAttestation?>(attestation);
    }

    private List<string> EvaluateDenyRules(PEPContext context, AlieRiskFlags risk)
    {
        var deny = new List<string>();
        var data = _staticData!;

        if (data.BlacklistedInstruments.Contains(context.Instrument, StringComparer.Ordinal))
            deny.Add($"Instrument {context.Instrument} is blacklisted.");

        if (data.BlacklistedVenues.Contains(context.Venue, StringComparer.Ordinal))
            deny.Add($"Venue {context.Venue} is not approved.");

        if (!data.AllowedInstruments.Contains(context.Instrument, StringComparer.Ordinal))
            deny.Add($"Instrument {context.Instrument} is not in the allowed list.");

        var counterparty = data.CounterpartyLimits.FirstOrDefault(c => string.Equals(c.Name, context.Venue, StringComparison.Ordinal));
        if (counterparty is not null && context.Notional > counterparty.Limit)
            deny.Add($"Notional {context.Notional} exceeds counterparty limit {counterparty.Limit} for {context.Venue}.");

        // DIVERGENCE from alie_pep.rego, deliberately fail-closed: the rego only caps a venue that
        // HAS a limit, so a venue absent from counterparty_limits would trade uncapped. A credit
        // limit is a treasury control and cannot be defaulted here. Mirror this back into
        // alie_pep.rego and alie_pep.cedar so the three do not drift.
        if (counterparty is null)
            deny.Add($"Venue {context.Venue} has no counterparty limit configured. Set one in counterparty_limits before trading with it.");

        if (risk.VarBreached)
            deny.Add("VaR breach flag is active. All executions denied until resolved.");

        if (risk.LiquidityFloorBreached)
            deny.Add("Liquidity floor breach. Only defensive actions permitted.");

        if (risk.VolatilityCapBreached && context.Side == Side.Buy)
            deny.Add("Volatility cap breached. Buy-side executions denied.");

        // The rego's pep_attestation_present rule is not evaluated here: this call is what mints the
        // attestation, so it is never present yet. It is enforced where it applies -- execution
        // submission, which refuses a request without a live attestation (ALIE-4222).

        return deny;
    }

    private List<PEPObligation> EvaluateObligations(PEPContext context)
    {
        var obligations = new List<PEPObligation>();
        var data = _staticData!;

        if (context.MarketRegime == MarketCondition.Stressed)
        {
            obligations.Add(new PEPObligation { Type = "require_human_approval", Detail = "Market regime is STRESSED. Human approval required before execution." });
            obligations.Add(new PEPObligation { Type = "dual_control", Detail = "Dual-control approval required in stressed market conditions." });
        }

        if (context.Notional > data.MaxNotionalPerOrder)
            obligations.Add(new PEPObligation { Type = "cap_notional", Detail = $"Notional {context.Notional} exceeds max {data.MaxNotionalPerOrder}. Must be reduced or split." });

        obligations.Add(new PEPObligation { Type = "enforce_tif", Detail = $"Time-in-force must be {data.TimeInForceDefault} per policy default." });

        if (context.MarketRegime == MarketCondition.Volatile)
            obligations.Add(new PEPObligation { Type = "downgrade_aggressiveness", Detail = "Market is volatile. Aggressiveness downgraded to LOW." });

        if (context.MarketRegime == MarketCondition.Stressed)
            obligations.Add(new PEPObligation { Type = "downgrade_aggressiveness", Detail = "Market is stressed. Aggressiveness downgraded to DEFENSIVE." });

        return obligations;
    }

    private async Task<AlieRiskFlags> DeriveRiskFlagsAsync(string objectiveId, CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var engineService = scope.ServiceProvider.GetRequiredService<IAlieEngineService>();
        var configRegistry = scope.ServiceProvider.GetRequiredService<IAlieConfigRegistryService>();

        var state = await engineService.GetEngineStateAsync(ct);
        var version = string.IsNullOrWhiteSpace(objectiveId) ? null : await configRegistry.GetActiveConfigAsync(objectiveId, ct);
        var config = version?.Config;

        // No active config means no thresholds to measure against, so nothing can be cleared.
        if (config is null)
            return new AlieRiskFlags { VarBreached = true, LiquidityFloorBreached = true, VolatilityCapBreached = true };

        return new AlieRiskFlags
        {
            VarBreached = config.RiskPolicy.MaxVar > 0m && state.CurrentVar > config.RiskPolicy.MaxVar,
            LiquidityFloorBreached = config.Targets.MinimumBuffer > 0m && state.CurrentLiquidity < config.Targets.MinimumBuffer,
            VolatilityCapBreached = config.RiskPolicy.VolatilityCap > 0m && state.CurrentVolatility > config.RiskPolicy.VolatilityCap
        };
    }

    private string MintAttestation(PEPAuthorizationRequest request, List<PEPObligation> obligations)
    {
        var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(32)).ToLowerInvariant();
        var now = DateTime.UtcNow;
        _attestations[token] = new AlieAttestation
        {
            Token = token,
            ObjectiveId = request.ObjectiveId,
            Action = request.Action,
            Instrument = request.Context.Instrument,
            Venue = request.Context.Venue,
            Notional = request.Context.Notional,
            IssuedAtUtc = now,
            ExpiresAtUtc = now.AddSeconds(AttestationTtlSeconds),
            RequiresHumanApproval = obligations.Any(o => o.Type == "require_human_approval"),
            ObligationTypes = obligations.Select(o => o.Type).ToList()
        };
        return token;
    }

    private async Task AuditAsync(string action, object data)
    {
        using var scope = _scopeFactory.CreateScope();
        await scope.ServiceProvider.GetRequiredService<IAuditTrail>().LogAsync(action, data);
    }

    private static AliePepStaticData? LoadStaticData(IConfiguration configuration, ILogger logger)
    {
        var configured = configuration["Alie:Pep:StaticDataPath"];
        var candidates = new List<string>();
        if (!string.IsNullOrWhiteSpace(configured)) candidates.Add(configured);
        candidates.Add(Path.Combine(AppContext.BaseDirectory, "ALIE", "alie-spec", "pep", "opa", "data.static.json"));

        foreach (var path in candidates)
        {
            try
            {
                if (!File.Exists(path)) continue;
                var data = JsonSerializer.Deserialize<AliePepStaticData>(File.ReadAllText(path));
                if (data is null) continue;
                logger.LogInformation("ALIE PEP static data loaded from {Path}", path);
                return data;
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "ALIE PEP static data at {Path} could not be read; PEP will deny.", path);
                return null;
            }
        }

        logger.LogError("ALIE PEP static data not found. PEP will deny all authorizations.");
        return null;
    }

    private static RpcException Rpc(StatusCode code, string alieCode, string message) =>
        new(new Status(code, $"{alieCode}: {message}"));
}
