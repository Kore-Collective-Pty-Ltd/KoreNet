using System.Collections.Concurrent;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;
using KoreNation.Module;

namespace KoreNation.Module.Services;

/// <summary>
/// gRPC surface for KoreNation. Registry state (passports, citizens,
/// jurisdictions, sovereign entities, proposals, governance actions, omega
/// operations) is persisted in Redis through <see cref="RegistryStore"/> so it
/// survives pod restarts and is shared across replicas. Every mutation is
/// audit-logged. Operations that have no real backend (module broadcast/sync
/// fan-out, omega batch execution) fail closed instead of reporting fabricated
/// success.
/// </summary>
public class KoreNationGrpcService : global::KoreNation.Module.KoreNationService.KoreNationServiceBase
{
    private readonly IKoreNationService _service;
    private readonly ILogger<KoreNationGrpcService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IConfiguration _configuration;
    private readonly ILickSigner? _lickSigner;
    private readonly RegistryStore _registry;
    private readonly TimeProvider _clock;

    private const string PassportsRegistry = "passports";
    private const string CitizensRegistry = "citizens";
    private const string JurisdictionsRegistry = "jurisdictions";
    private const string SovereignEntitiesRegistry = "sovereign-entities";
    private const string ProposalsRegistry = "proposals";
    private const string GovernanceActionsRegistry = "governance-actions";
    private const string OmegaOperationsRegistry = "omega-operations";

    public KoreNationGrpcService(
        IKoreNationService service,
        ILogger<KoreNationGrpcService> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IConfiguration configuration,
        IServiceProvider serviceProvider,
        RegistryStore registry,
        TimeProvider clock)
    {
        _clock = clock;
        _service = service;
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _configuration = configuration;
        _lickSigner = serviceProvider.GetService<ILickSigner>();
        _registry = registry;
    }

    private sealed class PassportRecord
    {
        public required string PassportId;
        public required string KoreId;
        public required string EntityType;
        public required string EntityName;
        public List<string> Roles = new();
        public int ClearanceLevel;
        public List<string> Jurisdictions = new();
        public List<string> AllowedRails = new();
        public DateTime IssuedAt;
        public DateTime ExpiresAt;
        public bool Revoked;
        public DateTime? RevokedAt;
        public string? RevokedBy;
        public string? RevocationReason;
        public string? JwtToken;
        public Dictionary<string, string> AdditionalClaims = new();
    }

    private sealed class CitizenRecord
    {
        public required string CitizenId;
        public required string KoreId;
        public required string FullName;
        public required string Email;
        public required string Jurisdiction;
        public string Status = "ACTIVE";
        public int ClearanceLevel;
        public List<string> Roles = new();
        public string? PassportId;
        public DateTime RegisteredAt;
        public List<string> AllowedRails = new();
    }

    private sealed class JurisdictionRecord
    {
        public required string JurisdictionId;
        public required string Code;
        public required string Name;
        public required string CloudProvider;
        public List<string> DataCenters = new();
        public List<string> ComplianceFrameworks = new();
        public List<string> EncryptionStandards = new();
        public bool DataResidencyGuaranteed;
        public DateTime EstablishedAt;
    }

    private sealed class SovereignEntityRecord
    {
        public required string EntityId;
        public required string KoreId;
        public required string Name;
        public required string Type;
        public required string Jurisdiction;
        public required string SovereigntyLevel;
        public string? PassportId;
        public DateTime RegisteredAt;
    }

    private sealed class ProposalRecord
    {
        public required string ProposalId;
        public required string Title;
        public required string Description;
        public required string Type;
        public required string ProposerId;
        public string? PassportId;
        public DateTime CreatedAt;
        public DateTime VotingDeadline;
        public string Status = "OPEN";
        public int VotesFor;
        public int VotesAgainst;
        public HashSet<string> Voters = new(StringComparer.OrdinalIgnoreCase);
    }

    private sealed class GovernanceActionRecord
    {
        public required string ActionId;
        public required string ProposalId;
        public required string ExecutorId;
        public string Status = "EXECUTED";
        public DateTime ExecutedAt;
    }

    private sealed class OmegaOperationRecord
    {
        public required string OperationId;
        public required string OperationType;
        public required string ExecutorId;
        public string Status = "FAILED";
        public int ExecutionsCompleted;
        public int ExecutionsFailed;
        public double AverageLatencyMs;
        public DateTime ExecutedAt;
        public string? ErrorMessage;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O"),
                Mode = "MILITARY_GRADE",
                State = "omega-celestial-sovereign"
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override Task<OmniversalStatusResponse> GetOmniversalStatus(OmniversalStatusRequest request, ServerCallContext context)
    {
        return Task.FromResult(new OmniversalStatusResponse
        {
            IsOperational = true,
            Version = "7.7.7",
            Mode = "MILITARY_GRADE",
            Capabilities = new OmniversalCapabilities
            {
                AiMlEnabled = false,
                MonitoringEnabled = false,
                OrchestrationEnabled = true,
                ValidationEnabled = true,
                CrossModuleIntegration = false,
                QuestEnabled = false,
                GrandmasterMode = false,
                SymbolicPassport = true,
                PrimevalAudit = true,
                ImaxVisualization = false,
                TotalityMode = false,
                QuantumSignatures = false,
                MilitaryGradeSecurity = true,
                WorldExpertLevel = false
            }
        });
    }

    // ---------- Global Passports ----------

    public override async Task<GlobalPassportResponse> CreateGlobalPassport(CreateGlobalPassportRequest request, ServerCallContext context)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.KoreId) || string.IsNullOrWhiteSpace(request.EntityName))
                return PassportError("kore_id and entity_name are required");

            var jwtToken = MintPassportToken(request);
            if (jwtToken == null)
                return PassportError("JWT signing key is not configured; cannot issue passport token");

            var passport = new PassportRecord
            {
                PassportId = $"PASSPORT-{Guid.NewGuid():N}"[..18].ToUpperInvariant(),
                KoreId = request.KoreId,
                EntityType = request.EntityType,
                EntityName = request.EntityName,
                Roles = request.Roles.ToList(),
                ClearanceLevel = request.ClearanceLevel,
                Jurisdictions = request.Jurisdictions.ToList(),
                AllowedRails = new List<string>(),
                IssuedAt = UtcNow,
                ExpiresAt = UtcNow.AddMinutes(GetTokenLifetimeMinutes()),
                JwtToken = jwtToken
            };
            await _registry.UpdateAsync<PassportRecord, bool>(PassportsRegistry, passports =>
            {
                passports[passport.PassportId] = passport;
                return RegistryMutation<bool>.Save(true);
            }, context.CancellationToken);

            await _auditTrail.LogAsync("KoreNation.PassportCreated", new { passport.PassportId, passport.KoreId, passport.EntityName });
            return ToPassportResponse(passport);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateGlobalPassport failed");
            return PassportError($"CreateGlobalPassport failed: {ex.Message}");
        }
    }

    public override async Task<GlobalPassportValidationResponse> ValidateGlobalPassport(ValidateGlobalPassportRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request.PassportId) && string.IsNullOrWhiteSpace(request.JwtToken))
            return PassportValidationError("passport_id or jwt_token is required");

        var passports = await _registry.LoadAsync<PassportRecord>(PassportsRegistry, context.CancellationToken);
        PassportRecord? passport = null;
        if (!string.IsNullOrWhiteSpace(request.PassportId))
            passports.TryGetValue(request.PassportId, out passport);
        else if (!string.IsNullOrWhiteSpace(request.JwtToken))
            passport = passports.Values.FirstOrDefault(p => p.JwtToken == request.JwtToken);

        if (passport == null)
            return PassportValidationError("Passport not found");
        if (passport.Revoked)
            return PassportValidationError($"Passport revoked at {passport.RevokedAt:O}: {passport.RevocationReason}");
        if (passport.ExpiresAt < UtcNow)
            return PassportValidationError($"Passport expired at {passport.ExpiresAt:O}");

        if (!string.IsNullOrWhiteSpace(request.LickSignature))
        {
            if (_lickSigner == null || string.IsNullOrWhiteSpace(request.LickTimestamp)
                || !long.TryParse(request.LickTimestamp, out var lickTs)
                || !_lickSigner.Verify(string.Empty, lickTs, request.LickSignature))
                return PassportValidationError("LICK signature verification failed");
        }

        var response = new GlobalPassportValidationResponse
        {
            IsValid = true,
            PassportId = passport.PassportId,
            KoreId = passport.KoreId,
            ClearanceLevel = passport.ClearanceLevel,
            ValidationTimestamp = UtcNow.ToString("O")
        };
        response.ActiveRoles.AddRange(passport.Roles);
        response.ActiveJurisdictions.AddRange(passport.Jurisdictions);
        return response;
    }

    public override async Task<GlobalPassportResponse> EnrichGlobalPassport(EnrichGlobalPassportRequest request, ServerCallContext context)
    {
        var response = await _registry.UpdateAsync<PassportRecord, GlobalPassportResponse>(PassportsRegistry, passports =>
        {
            if (!passports.TryGetValue(request.PassportId, out var passport))
                return RegistryMutation<GlobalPassportResponse>.NoChange(PassportError("Passport not found"));
            if (passport.Revoked)
                return RegistryMutation<GlobalPassportResponse>.NoChange(PassportError("Cannot enrich a revoked passport"));
            if (passport.ExpiresAt < UtcNow)
                return RegistryMutation<GlobalPassportResponse>.NoChange(PassportError("Cannot enrich an expired passport"));

            foreach (var (key, value) in request.AdditionalClaims)
                passport.AdditionalClaims[key] = value;

            var jwtToken = MintPassportToken(passport);
            if (jwtToken == null)
                return RegistryMutation<GlobalPassportResponse>.NoChange(PassportError("JWT signing key is not configured; cannot re-issue passport token"));
            passport.JwtToken = jwtToken;
            return RegistryMutation<GlobalPassportResponse>.Save(ToPassportResponse(passport));
        }, context.CancellationToken);

        if (response.Success)
            await _auditTrail.LogAsync("KoreNation.PassportEnriched", new { request.PassportId, claims = request.AdditionalClaims.Keys.ToArray() });
        return response;
    }

    public override async Task<RevokeGlobalPassportResponse> RevokeGlobalPassport(RevokeGlobalPassportRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request.RevokedBy))
            return new RevokeGlobalPassportResponse { Success = false, PassportId = request.PassportId, ErrorMessage = "revoked_by is required" };

        var (response, revoked) = await _registry.UpdateAsync<PassportRecord, (RevokeGlobalPassportResponse Response, bool Revoked)>(PassportsRegistry, passports =>
        {
            if (!passports.TryGetValue(request.PassportId, out var passport))
                return RegistryMutation<(RevokeGlobalPassportResponse, bool)>.NoChange((
                    new RevokeGlobalPassportResponse { Success = false, PassportId = request.PassportId, ErrorMessage = "Passport not found" }, false));
            if (passport.Revoked)
                return RegistryMutation<(RevokeGlobalPassportResponse, bool)>.NoChange((new RevokeGlobalPassportResponse
                {
                    Success = true,
                    PassportId = passport.PassportId,
                    RevokedAt = passport.RevokedAt?.ToString("O") ?? ""
                }, false));

            passport.Revoked = true;
            passport.RevokedAt = UtcNow;
            passport.RevokedBy = request.RevokedBy;
            passport.RevocationReason = request.Reason;
            return RegistryMutation<(RevokeGlobalPassportResponse, bool)>.Save((new RevokeGlobalPassportResponse
            {
                Success = true,
                PassportId = passport.PassportId,
                RevokedAt = passport.RevokedAt.Value.ToString("O")
            }, true));
        }, context.CancellationToken);

        if (revoked)
            await _auditTrail.LogAsync("KoreNation.PassportRevoked", new { request.PassportId, request.RevokedBy, request.Reason });
        return response;
    }

    // ---------- Sovereignty ----------

    public override async Task<SovereigntyValidationResponse> ValidateSovereignty(ValidateSovereigntyRequest request, ServerCallContext context)
    {
        var validationId = $"SOV-VAL-{Guid.NewGuid():N}"[..20].ToUpperInvariant();
        var validatedAt = UtcNow.ToString("O");

        var passports = await _registry.LoadAsync<PassportRecord>(PassportsRegistry, context.CancellationToken);
        PassportRecord? passport = null;
        if (!string.IsNullOrWhiteSpace(request.PassportId))
            passports.TryGetValue(request.PassportId, out passport);

        var jurisdictions = await _registry.LoadAsync<JurisdictionRecord>(JurisdictionsRegistry, context.CancellationToken);
        var sovereignEntities = await _registry.LoadAsync<SovereignEntityRecord>(SovereignEntitiesRegistry, context.CancellationToken);
        var passportValid = IsPassportActive(passport);
        var jurisdictionRecord = jurisdictions.Values.FirstOrDefault(j =>
            j.Code.Equals(request.Jurisdiction, StringComparison.OrdinalIgnoreCase)
            || j.JurisdictionId.Equals(request.Jurisdiction, StringComparison.OrdinalIgnoreCase));
        var isValid = passportValid
            && !string.IsNullOrWhiteSpace(request.EntityId)
            && !string.IsNullOrWhiteSpace(request.OperationType)
            && (jurisdictionRecord != null || sovereignEntities.ContainsKey(request.EntityId));

        var response = new SovereigntyValidationResponse
        {
            IsValid = isValid,
            EntityId = request.EntityId,
            Jurisdiction = request.Jurisdiction,
            RegulatoryFrameworksValid = jurisdictionRecord?.ComplianceFrameworks.Count > 0,
            DataProtectionCompliant = jurisdictionRecord?.DataResidencyGuaranteed == true,
            CrossBorderRulesValid = isValid,
            ValidationId = validationId,
            ValidatedAt = validatedAt,
            ErrorMessage = isValid ? "" : "Sovereignty validation failed: passport, entity or jurisdiction could not be verified"
        };
        if (jurisdictionRecord != null)
            response.ComplianceFrameworks.AddRange(jurisdictionRecord.ComplianceFrameworks);
        return response;
    }

    public override async Task<JurisdictionResponse> EstablishJurisdiction(EstablishJurisdictionRequest request, ServerCallContext context)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.JurisdictionCode) || string.IsNullOrWhiteSpace(request.JurisdictionName))
                return JurisdictionError("jurisdiction_code and jurisdiction_name are required");

            var record = new JurisdictionRecord
            {
                JurisdictionId = $"JUR-{request.JurisdictionCode}-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
                Code = request.JurisdictionCode.ToUpperInvariant(),
                Name = request.JurisdictionName,
                CloudProvider = request.CloudProvider,
                DataCenters = request.DataCenters.ToList(),
                ComplianceFrameworks = request.ComplianceFrameworks.ToList(),
                EncryptionStandards = request.EncryptionStandards.ToList(),
                DataResidencyGuaranteed = request.DataResidencyGuaranteed,
                EstablishedAt = UtcNow
            };
            var existing = await _registry.UpdateAsync<JurisdictionRecord, JurisdictionRecord?>(JurisdictionsRegistry, jurisdictions =>
            {
                var current = jurisdictions.Values.FirstOrDefault(j => j.Code.Equals(record.Code, StringComparison.OrdinalIgnoreCase));
                if (current != null)
                    return RegistryMutation<JurisdictionRecord?>.NoChange(current);
                jurisdictions[record.JurisdictionId] = record;
                return RegistryMutation<JurisdictionRecord?>.Save(null);
            }, context.CancellationToken);
            if (existing != null)
                return JurisdictionError($"Jurisdiction {existing.Code} is already established as {existing.JurisdictionId}");

            await _auditTrail.LogAsync("KoreNation.JurisdictionEstablished", new { record.JurisdictionId, record.Code, record.Name });
            return new JurisdictionResponse
            {
                Success = true,
                JurisdictionId = record.JurisdictionId,
                JurisdictionCode = record.Code,
                JurisdictionName = record.Name,
                CloudProvider = record.CloudProvider,
                EstablishedAt = record.EstablishedAt.ToString("O")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "EstablishJurisdiction failed");
            return JurisdictionError($"EstablishJurisdiction failed: {ex.Message}");
        }
    }

    public override async Task<JurisdictionComplianceResponse> GetJurisdictionCompliance(GetJurisdictionComplianceRequest request, ServerCallContext context)
    {
        var jurisdictions = await _registry.LoadAsync<JurisdictionRecord>(JurisdictionsRegistry, context.CancellationToken);
        var record = jurisdictions.Values.FirstOrDefault(j =>
            j.Code.Equals(request.JurisdictionCode, StringComparison.OrdinalIgnoreCase)
            || j.JurisdictionId.Equals(request.JurisdictionCode, StringComparison.OrdinalIgnoreCase));

        if (record == null)
        {
            return new JurisdictionComplianceResponse
            {
                IsCompliant = false,
                JurisdictionCode = request.JurisdictionCode,
                DataResidencyStatus = "UNKNOWN",
                EncryptionLevel = "UNKNOWN",
                ComplianceScore = "0"
            };
        }

        var score = record.ComplianceFrameworks.Count > 0 && record.DataResidencyGuaranteed ? "HIGH" : "PARTIAL";
        var response = new JurisdictionComplianceResponse
        {
            IsCompliant = record.ComplianceFrameworks.Count > 0,
            JurisdictionCode = record.Code,
            DataResidencyStatus = record.DataResidencyGuaranteed ? "GUARANTEED" : "NOT_GUARANTEED",
            EncryptionLevel = record.EncryptionStandards.Count > 0 ? string.Join(",", record.EncryptionStandards) : "UNSPECIFIED",
            ComplianceScore = score
        };
        response.ActiveFrameworks.AddRange(record.ComplianceFrameworks);
        return response;
    }

    public override async Task<SovereignEntityResponse> RegisterSovereignEntity(RegisterSovereignEntityRequest request, ServerCallContext context)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.EntityName) || string.IsNullOrWhiteSpace(request.EntityType))
                return SovereignEntityError("entity_name and entity_type are required");

            PassportRecord? passport = null;
            if (!string.IsNullOrWhiteSpace(request.PassportId))
            {
                var passports = await _registry.LoadAsync<PassportRecord>(PassportsRegistry, context.CancellationToken);
                passports.TryGetValue(request.PassportId, out passport);
                if (!IsPassportActive(passport))
                    return SovereignEntityError("Referenced passport is not valid");
            }

            var entity = new SovereignEntityRecord
            {
                EntityId = $"ENT-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
                KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                Name = request.EntityName,
                Type = request.EntityType,
                Jurisdiction = request.Jurisdiction,
                SovereigntyLevel = "SOVEREIGN",
                PassportId = request.PassportId,
                RegisteredAt = UtcNow
            };
            await _registry.UpdateAsync<SovereignEntityRecord, bool>(SovereignEntitiesRegistry, sovereignEntities =>
            {
                sovereignEntities[entity.EntityId] = entity;
                return RegistryMutation<bool>.Save(true);
            }, context.CancellationToken);

            await _auditTrail.LogAsync("KoreNation.SovereignEntityRegistered", new { entity.EntityId, entity.KoreId, entity.Name });
            return new SovereignEntityResponse
            {
                Success = true,
                EntityId = entity.EntityId,
                KoreId = entity.KoreId,
                EntityName = entity.Name,
                EntityType = entity.Type,
                Jurisdiction = entity.Jurisdiction,
                SovereigntyLevel = entity.SovereigntyLevel,
                RegisteredAt = entity.RegisteredAt.ToString("O")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterSovereignEntity failed");
            return SovereignEntityError($"RegisterSovereignEntity failed: {ex.Message}");
        }
    }

    // ---------- Citizenship ----------

    public override async Task<CitizenResponse> RegisterCitizen(RegisterCitizenRequest request, ServerCallContext context)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.FullName) || string.IsNullOrWhiteSpace(request.Email))
                return CitizenError("full_name and email are required");

            PassportRecord? passport = null;
            if (!string.IsNullOrWhiteSpace(request.PassportId))
            {
                var passports = await _registry.LoadAsync<PassportRecord>(PassportsRegistry, context.CancellationToken);
                passports.TryGetValue(request.PassportId, out passport);
                if (!IsPassportActive(passport))
                    return CitizenError("Referenced passport is not valid");
            }

            var citizen = new CitizenRecord
            {
                CitizenId = $"CIT-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
                KoreId = passport?.KoreId ?? _koreIdService.GenerateKoreId(KoreIdType.Entity),
                FullName = request.FullName,
                Email = request.Email,
                Jurisdiction = request.Jurisdiction,
                ClearanceLevel = request.InitialClearance,
                Roles = request.InitialRoles.ToList(),
                PassportId = request.PassportId,
                RegisteredAt = UtcNow,
                AllowedRails = new List<string>()
            };
            var conflict = await _registry.UpdateAsync<CitizenRecord, string?>(CitizensRegistry, citizens =>
            {
                if (citizens.Values.Any(c => c.Email.Equals(citizen.Email, StringComparison.OrdinalIgnoreCase)))
                    return RegistryMutation<string?>.NoChange("A citizen with this email is already registered");
                if (citizen.PassportId is { Length: > 0 } pid
                    && citizens.Values.Any(c => string.Equals(c.PassportId, pid, StringComparison.OrdinalIgnoreCase)))
                    return RegistryMutation<string?>.NoChange("Passport is already bound to another citizen");
                citizens[citizen.CitizenId] = citizen;
                return RegistryMutation<string?>.Save(null);
            }, context.CancellationToken);
            if (conflict != null)
                return CitizenError(conflict);

            await _auditTrail.LogAsync("KoreNation.CitizenRegistered", new { citizen.CitizenId, citizen.KoreId, citizen.FullName });
            return ToCitizenResponse(citizen);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterCitizen failed");
            return CitizenError($"RegisterCitizen failed: {ex.Message}");
        }
    }

    public override async Task<CitizenshipValidationResponse> ValidateCitizenship(ValidateCitizenshipRequest request, ServerCallContext context)
    {
        var citizens = await _registry.LoadAsync<CitizenRecord>(CitizensRegistry, context.CancellationToken);
        CitizenRecord? citizen = null;
        if (!string.IsNullOrWhiteSpace(request.CitizenId))
        {
            if (!citizens.TryGetValue(request.CitizenId, out citizen))
                citizen = citizens.Values.FirstOrDefault(c => c.KoreId.Equals(request.CitizenId, StringComparison.OrdinalIgnoreCase));
        }

        if (citizen == null)
            return CitizenshipError("Citizen not found");

        if (!string.IsNullOrWhiteSpace(request.PassportId))
        {
            var passports = await _registry.LoadAsync<PassportRecord>(PassportsRegistry, context.CancellationToken);
            if (!passports.TryGetValue(request.PassportId, out var passport) || !IsPassportActive(passport))
                return CitizenshipError("Referenced passport is not valid");
            if (!string.Equals(citizen.PassportId, passport.PassportId, StringComparison.OrdinalIgnoreCase))
                return CitizenshipError("Passport does not belong to this citizen");
        }

        var isValid = citizen.Status == "ACTIVE";
        var response = new CitizenshipValidationResponse
        {
            IsValid = isValid,
            CitizenId = citizen.CitizenId,
            CitizenshipStatus = citizen.Status,
            ClearanceLevel = citizen.ClearanceLevel,
            ErrorMessage = isValid ? "" : $"Citizen status is {citizen.Status}"
        };
        response.ActiveRoles.AddRange(citizen.Roles);
        return response;
    }

    public override async Task<CitizenProfileResponse> GetCitizenProfile(GetCitizenProfileRequest request, ServerCallContext context)
    {
        var citizens = await _registry.LoadAsync<CitizenRecord>(CitizensRegistry, context.CancellationToken);
        CitizenRecord? citizen = null;
        if (!string.IsNullOrWhiteSpace(request.CitizenId))
        {
            if (!citizens.TryGetValue(request.CitizenId, out citizen))
                citizen = citizens.Values.FirstOrDefault(c => c.KoreId.Equals(request.CitizenId, StringComparison.OrdinalIgnoreCase));
        }

        if (citizen == null)
            throw new RpcException(new Status(StatusCode.NotFound, "Citizen not found"));

        var response = new CitizenProfileResponse
        {
            CitizenId = citizen.CitizenId,
            KoreId = citizen.KoreId,
            FullName = citizen.FullName,
            Email = citizen.Email,
            Jurisdiction = citizen.Jurisdiction,
            CitizenshipStatus = citizen.Status,
            ClearanceLevel = citizen.ClearanceLevel,
            PassportId = citizen.PassportId,
            RegisteredAt = citizen.RegisteredAt.ToString("O")
        };
        response.Roles.AddRange(citizen.Roles);
        response.AllowedRails.AddRange(citizen.AllowedRails);
        return response;
    }

    public override async Task<CitizenResponse> UpdateCitizenClearance(UpdateCitizenClearanceRequest request, ServerCallContext context)
    {
        if (request.NewClearanceLevel < 0 || request.NewClearanceLevel > 5)
            return CitizenError("Clearance level must be between 0 and 5");
        if (string.IsNullOrWhiteSpace(request.UpdatedBy))
            return CitizenError("updated_by is required");

        var response = await _registry.UpdateAsync<CitizenRecord, CitizenResponse>(CitizensRegistry, citizens =>
        {
            if (!citizens.TryGetValue(request.CitizenId, out var citizen))
                citizen = citizens.Values.FirstOrDefault(c => c.KoreId.Equals(request.CitizenId, StringComparison.OrdinalIgnoreCase));
            if (citizen == null)
                return RegistryMutation<CitizenResponse>.NoChange(CitizenError("Citizen not found"));

            citizen.ClearanceLevel = request.NewClearanceLevel;
            return RegistryMutation<CitizenResponse>.Save(ToCitizenResponse(citizen));
        }, context.CancellationToken);

        if (response.Success)
            await _auditTrail.LogAsync("KoreNation.CitizenClearanceUpdated", new { response.CitizenId, request.NewClearanceLevel, request.UpdatedBy, request.Reason });
        return response;
    }

    // ---------- Governance ----------

    public override async Task<GovernanceProposalResponse> CreateGovernanceProposal(CreateGovernanceProposalRequest request, ServerCallContext context)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.Title) || string.IsNullOrWhiteSpace(request.ProposerId))
                return ProposalError("title and proposer_id are required");

            DateTime? deadline = null;
            if (!string.IsNullOrWhiteSpace(request.VotingDeadline))
            {
                if (!DateTime.TryParse(request.VotingDeadline, System.Globalization.CultureInfo.InvariantCulture,
                        System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal,
                        out var parsed))
                    return ProposalError("voting_deadline is not a valid ISO-8601 timestamp");
                if (parsed <= UtcNow)
                    return ProposalError("voting_deadline must be in the future");
                deadline = parsed;
            }

            var proposal = new ProposalRecord
            {
                ProposalId = $"PROP-{Guid.NewGuid():N}"[..14].ToUpperInvariant(),
                Title = request.Title,
                Description = request.Description,
                Type = request.ProposalType,
                ProposerId = request.ProposerId,
                PassportId = request.PassportId,
                CreatedAt = UtcNow,
                VotingDeadline = deadline ?? UtcNow.AddDays(7)
            };
            await _registry.UpdateAsync<ProposalRecord, bool>(ProposalsRegistry, proposals =>
            {
                proposals[proposal.ProposalId] = proposal;
                return RegistryMutation<bool>.Save(true);
            }, context.CancellationToken);

            await _auditTrail.LogAsync("KoreNation.ProposalCreated", new { proposal.ProposalId, proposal.Title, proposal.ProposerId });
            return ToProposalResponse(proposal);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateGovernanceProposal failed");
            return ProposalError($"CreateGovernanceProposal failed: {ex.Message}");
        }
    }

    public override async Task<VoteResponse> VoteOnProposal(VoteOnProposalRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request.VoterId))
            return VoteError("voter_id is required");

        var voterId = request.VoterId.Trim();
        var votedAt = UtcNow;
        var response = await _registry.UpdateAsync<ProposalRecord, VoteResponse>(ProposalsRegistry, proposals =>
        {
            if (!proposals.TryGetValue(request.ProposalId, out var proposal))
                return RegistryMutation<VoteResponse>.NoChange(VoteError("Proposal not found"));
            if (proposal.Status != "OPEN")
                return RegistryMutation<VoteResponse>.NoChange(VoteError($"Proposal is {proposal.Status}; voting is closed"));
            if (proposal.VotingDeadline < votedAt)
                return RegistryMutation<VoteResponse>.NoChange(VoteError("Voting deadline has passed"));
            // HashSet comparers are not serialized, so compare explicitly after a registry round-trip.
            if (proposal.Voters.Any(v => string.Equals(v, voterId, StringComparison.OrdinalIgnoreCase)))
                return RegistryMutation<VoteResponse>.NoChange(VoteError("Voter has already voted on this proposal"));

            proposal.Voters.Add(voterId);
            if (request.VoteFor) proposal.VotesFor++; else proposal.VotesAgainst++;
            return RegistryMutation<VoteResponse>.Save(new VoteResponse
            {
                Success = true,
                VoteId = $"VOTE-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
                ProposalId = proposal.ProposalId,
                VoterId = voterId,
                VoteFor = request.VoteFor,
                VotedAt = votedAt.ToString("O")
            });
        }, context.CancellationToken);

        if (response.Success)
            await _auditTrail.LogAsync("KoreNation.VoteCast", new { response.VoteId, request.ProposalId, VoterId = voterId, request.VoteFor });
        return response;
    }

    public override async Task<GovernanceActionResponse> ExecuteGovernanceAction(ExecuteGovernanceActionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request.ExecutorId))
            return ActionError("executor_id is required");

        var now = UtcNow;
        GovernanceActionRecord? action = null;
        var error = await _registry.UpdateAsync<ProposalRecord, string?>(ProposalsRegistry, proposals =>
        {
            if (!proposals.TryGetValue(request.ProposalId, out var proposal))
                return RegistryMutation<string?>.NoChange("Proposal not found");
            if (proposal.Status != "OPEN")
                return RegistryMutation<string?>.NoChange($"Proposal is {proposal.Status}; cannot execute");
            if (proposal.VotingDeadline > now)
                return RegistryMutation<string?>.NoChange($"Voting is open until {proposal.VotingDeadline:O}; cannot execute before the deadline");
            if (proposal.VotesFor <= proposal.VotesAgainst)
                return RegistryMutation<string?>.NoChange("Proposal has not passed (votes_for must exceed votes_against)");

            proposal.Status = "EXECUTED";
            action = new GovernanceActionRecord
            {
                ActionId = $"ACT-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
                ProposalId = proposal.ProposalId,
                ExecutorId = request.ExecutorId,
                ExecutedAt = now
            };
            return RegistryMutation<string?>.Save(null);
        }, context.CancellationToken);

        if (error != null || action == null)
            return ActionError(error ?? "Governance action was not recorded");

        await _registry.UpdateAsync<GovernanceActionRecord, bool>(GovernanceActionsRegistry, actions =>
        {
            actions[action.ActionId] = action;
            return RegistryMutation<bool>.Save(true);
        }, context.CancellationToken);

        await _auditTrail.LogAsync("KoreNation.GovernanceActionExecuted", new { action.ActionId, action.ProposalId, request.ExecutorId });
        return new GovernanceActionResponse
        {
            Success = true,
            ProposalId = action.ProposalId,
            ActionId = action.ActionId,
            ExecutionStatus = action.Status,
            ExecutedAt = action.ExecutedAt.ToString("O")
        };
    }

    // ---------- Cross-module broadcast / sync ----------

    public override Task<BroadcastResponse> BroadcastSovereignEvent(BroadcastSovereignEventRequest request, ServerCallContext context)
    {
        // No module event-routing endpoints are configured in this module, so a
        // broadcast cannot actually reach any target. Fail closed.
        _logger.LogWarning("BroadcastSovereignEvent requested for {EventType} but no module routing is configured", request.EventType);
        return Task.FromResult(new BroadcastResponse
        {
            Success = false,
            BroadcastId = $"BC-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
            ModulesNotified = 0,
            BroadcastAt = UtcNow.ToString("O"),
            ErrorMessage = "No module event-routing endpoints are configured; broadcast was not delivered"
        });
    }

    public override Task<SyncResponse> SyncWithModule(SyncWithModuleRequest request, ServerCallContext context)
    {
        _logger.LogWarning("SyncWithModule requested {Source}->{Target} but no module sync channel is configured", request.SourceModule, request.TargetModule);
        return Task.FromResult(new SyncResponse
        {
            Success = false,
            SyncId = $"SYNC-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
            SourceModule = request.SourceModule,
            TargetModule = request.TargetModule,
            SyncStatus = "FAILED",
            SyncedAt = UtcNow.ToString("O"),
            ErrorMessage = "No module sync channel is configured; sync was not performed"
        });
    }

    // ---------- Omega operations ----------

    public override async Task<OmegaOperationResponse> ExecuteOmegaOperation(ExecuteOmegaOperationRequest request, ServerCallContext context)
    {
        // There is no omega batch executor behind this RPC; record the request
        // and report failure rather than claiming executions that never ran.
        var operationId = $"OMEGA-{Guid.NewGuid():N}"[..16].ToUpperInvariant();
        var record = new OmegaOperationRecord
        {
            OperationId = operationId,
            OperationType = request.OperationType,
            ExecutorId = request.ExecutorId,
            Status = "FAILED",
            ExecutionsFailed = request.ExecutionCount,
            ErrorMessage = "No omega operation executor is wired",
            ExecutedAt = UtcNow
        };
        await _registry.UpdateAsync<OmegaOperationRecord, bool>(OmegaOperationsRegistry, operations =>
        {
            operations[operationId] = record;
            return RegistryMutation<bool>.Save(true);
        }, context.CancellationToken);
        await _auditTrail.LogAsync("KoreNation.OmegaOperationRejected", new { operationId, request.OperationType, request.ExecutorId, record.ErrorMessage });

        return new OmegaOperationResponse
        {
            Success = false,
            OperationId = operationId,
            OperationType = request.OperationType,
            Status = record.Status,
            ExecutionsCompleted = 0,
            ExecutionsFailed = request.ExecutionCount,
            ExecutedAt = record.ExecutedAt.ToString("O"),
            ErrorMessage = record.ErrorMessage
        };
    }

    public override async Task<OmegaStatusResponse> GetOmegaStatus(GetOmegaStatusRequest request, ServerCallContext context)
    {
        var operations = await _registry.LoadAsync<OmegaOperationRecord>(OmegaOperationsRegistry, context.CancellationToken);
        if (!operations.TryGetValue(request.OperationId, out var record))
            throw new RpcException(new Status(StatusCode.NotFound, "Omega operation not found"));

        return new OmegaStatusResponse
        {
            OperationId = record.OperationId,
            OperationType = record.OperationType,
            Status = record.Status,
            TotalExecutions = record.ExecutionsCompleted + record.ExecutionsFailed,
            CompletedExecutions = record.ExecutionsCompleted,
            FailedExecutions = record.ExecutionsFailed,
            ProgressPercentage = 0,
            EstimatedCompletion = ""
        };
    }

    // ---------- Helpers ----------

    private DateTime UtcNow => _clock.GetUtcNow().UtcDateTime;

    private bool IsPassportActive(PassportRecord? passport)
        => passport != null && !passport.Revoked && passport.ExpiresAt >= UtcNow;

    private int GetTokenLifetimeMinutes()
        => int.TryParse(_configuration["JWT:ExpirationMinutes"], out var m) && m > 0 ? m : 1440;

    private string? MintPassportToken(CreateGlobalPassportRequest request)
    {
        var secret = _configuration["JWT:SecretKey"];
        if (string.IsNullOrWhiteSpace(secret) || secret.Contains("${"))
            return null;

        var credentials = new SigningCredentials(
            new SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret)),
            SecurityAlgorithms.HmacSha256);

        var claims = new List<Claim>
        {
            new(JwtRegisteredClaimNames.Sub, request.KoreId),
            new(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
            new("entity_type", request.EntityType ?? ""),
            new("entity_name", request.EntityName ?? ""),
            new("clearance_level", request.ClearanceLevel.ToString())
        };
        claims.AddRange(request.Roles.Select(r => new Claim("role", r)));
        claims.AddRange(request.Jurisdictions.Select(j => new Claim("jurisdiction", j)));

        var token = new JwtSecurityToken(
            issuer: _configuration["JWT:Issuer"] ?? "korenet.cloud",
            audience: _configuration["JWT:Audience"] ?? "api.korenet.cloud",
            claims: claims,
            expires: UtcNow.AddMinutes(GetTokenLifetimeMinutes()),
            signingCredentials: credentials);

        return new JwtSecurityTokenHandler().WriteToken(token);
    }

    private string? MintPassportToken(PassportRecord passport)
    {
        var claims = new List<Claim>
        {
            new(JwtRegisteredClaimNames.Sub, passport.KoreId),
            new(JwtRegisteredClaimNames.Jti, passport.PassportId),
            new("entity_type", passport.EntityType),
            new("entity_name", passport.EntityName),
            new("clearance_level", passport.ClearanceLevel.ToString())
        };
        claims.AddRange(passport.Roles.Select(r => new Claim("role", r)));
        claims.AddRange(passport.Jurisdictions.Select(j => new Claim("jurisdiction", j)));
        claims.AddRange(passport.AdditionalClaims.Select(kv => new Claim(kv.Key, kv.Value)));

        var secret = _configuration["JWT:SecretKey"];
        if (string.IsNullOrWhiteSpace(secret) || secret.Contains("${"))
            return null;

        var credentials = new SigningCredentials(
            new SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret)),
            SecurityAlgorithms.HmacSha256);

        var token = new JwtSecurityToken(
            issuer: _configuration["JWT:Issuer"] ?? "korenet.cloud",
            audience: _configuration["JWT:Audience"] ?? "api.korenet.cloud",
            claims: claims,
            expires: passport.ExpiresAt,
            signingCredentials: credentials);

        return new JwtSecurityTokenHandler().WriteToken(token);
    }

    private static GlobalPassportResponse PassportError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static GlobalPassportValidationResponse PassportValidationError(string message) => new()
    {
        IsValid = false,
        ErrorMessage = message
    };

    private static JurisdictionResponse JurisdictionError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static SovereignEntityResponse SovereignEntityError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static CitizenResponse CitizenError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static CitizenshipValidationResponse CitizenshipError(string message) => new()
    {
        IsValid = false,
        ErrorMessage = message
    };

    private static GovernanceProposalResponse ProposalError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static VoteResponse VoteError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static GovernanceActionResponse ActionError(string message) => new()
    {
        Success = false,
        ErrorMessage = message
    };

    private static GlobalPassportResponse ToPassportResponse(PassportRecord p)
    {
        var response = new GlobalPassportResponse
        {
            Success = true,
            PassportId = p.PassportId,
            KoreId = p.KoreId,
            EntityType = p.EntityType,
            EntityName = p.EntityName,
            ClearanceLevel = p.ClearanceLevel,
            IssuedAt = p.IssuedAt.ToString("O"),
            ExpiresAt = p.ExpiresAt.ToString("O"),
            JwtToken = p.JwtToken,
            QuantumSignature = ""
        };
        response.Roles.AddRange(p.Roles);
        response.Jurisdictions.AddRange(p.Jurisdictions);
        response.AllowedRails.AddRange(p.AllowedRails);
        return response;
    }

    private static CitizenResponse ToCitizenResponse(CitizenRecord c)
    {
        var response = new CitizenResponse
        {
            Success = true,
            CitizenId = c.CitizenId,
            KoreId = c.KoreId,
            FullName = c.FullName,
            CitizenshipStatus = c.Status,
            ClearanceLevel = c.ClearanceLevel,
            PassportId = c.PassportId,
            RegisteredAt = c.RegisteredAt.ToString("O")
        };
        response.Roles.AddRange(c.Roles);
        return response;
    }

    private static GovernanceProposalResponse ToProposalResponse(ProposalRecord p) => new()
    {
        Success = true,
        ProposalId = p.ProposalId,
        Title = p.Title,
        Status = p.Status,
        ProposerId = p.ProposerId,
        CreatedAt = p.CreatedAt.ToString("O"),
        VotingDeadline = p.VotingDeadline.ToString("O"),
        VotesFor = p.VotesFor,
        VotesAgainst = p.VotesAgainst
    };
}
