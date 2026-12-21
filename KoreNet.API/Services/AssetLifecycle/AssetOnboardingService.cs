using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public class AssetOnboardingRequest
    {
        public string AssetName { get; set; } = string.Empty;
        public string Symbol { get; set; } = string.Empty;
        public string AssetType { get; set; } = string.Empty;
        public string AssetClass { get; set; } = string.Empty;
        public string IssuerEntityId { get; set; } = string.Empty;
        public List<string> Jurisdictions { get; set; } = new();
        public string CustodyModel { get; set; } = string.Empty;
        public string IssuanceModel { get; set; } = string.Empty;
        public string RedemptionModel { get; set; } = string.Empty;
        public string SupplyPolicy { get; set; } = string.Empty;
        public string TransferRules { get; set; } = string.Empty;
        public string RiskDeclaration { get; set; } = string.Empty;
        public string LegalDocumentation { get; set; } = string.Empty;
        public string ReserveProof { get; set; } = string.Empty;
        public string ComplianceDisclosures { get; set; } = string.Empty;
        public List<string> RequestedCapabilities { get; set; } = new();
        public List<string> TargetPlatforms { get; set; } = new();
    }

    public class OnboardingValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public interface IAssetOnboardingService
    {
        Task<AssetApplicationEntity> SubmitApplicationAsync(AssetOnboardingRequest request, string submittedBy, string ipAddress, string correlationId);
        Task<OnboardingValidationResult> ValidateApplicationAsync(string applicationId);
        Task<AssetApplicationEntity> ReviewApplicationAsync(string applicationId, string reviewer, bool approved, string notes);
    }

    public class AssetOnboardingService : IAssetOnboardingService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly ILogger<AssetOnboardingService> _logger;

        private static readonly HashSet<string> BackedAssetTypes = new()
        {
            AssetTypes.STABLECOIN, AssetTypes.TOKENIZED_DEPOSIT, AssetTypes.COMMODITY_TOKEN,
            AssetTypes.REAL_WORLD_ASSET, AssetTypes.SECURITY_TOKEN
        };

        public AssetOnboardingService(FabricDbContext db, IAssetLifecycleStateMachineService stateMachine, ILogger<AssetOnboardingService> logger)
        {
            _db = db;
            _stateMachine = stateMachine;
            _logger = logger;
        }

        public async Task<AssetApplicationEntity> SubmitApplicationAsync(AssetOnboardingRequest request, string submittedBy, string ipAddress, string correlationId)
        {
            var validation = ValidateSubmission(request);
            if (!validation.IsValid)
                throw new InvalidOperationException($"Submission rejected: {string.Join("; ", validation.Errors)}");

            var assetId = $"KORE-ASR-{Guid.NewGuid():N}".Substring(0, 34);
            var applicationId = $"KORE-APP-{Guid.NewGuid():N}".Substring(0, 34);

            var asset = new AssetEntity
            {
                AssetId = assetId,
                AssetName = request.AssetName,
                Symbol = request.Symbol,
                AssetType = request.AssetType,
                AssetClass = request.AssetClass,
                IssuerEntityId = request.IssuerEntityId,
                Jurisdictions = JsonSerializer.Serialize(request.Jurisdictions),
                CustodyModel = request.CustodyModel,
                IssuanceModel = request.IssuanceModel,
                RedemptionModel = request.RedemptionModel,
                SupplyPolicy = request.SupplyPolicy,
                TransferRules = request.TransferRules,
                LifecycleState = AssetLifecycleStates.DRAFT,
                TotalSupply = 0m,
                CirculatingSupply = 0m,
                FrozenSupply = 0m,
                TargetPlatforms = JsonSerializer.Serialize(request.TargetPlatforms),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            var application = new AssetApplicationEntity
            {
                ApplicationId = applicationId,
                AssetId = assetId,
                AssetName = request.AssetName,
                Symbol = request.Symbol,
                AssetType = request.AssetType,
                AssetClass = request.AssetClass,
                IssuerEntityId = request.IssuerEntityId,
                Jurisdictions = JsonSerializer.Serialize(request.Jurisdictions),
                CustodyModel = request.CustodyModel,
                IssuanceModel = request.IssuanceModel,
                RedemptionModel = request.RedemptionModel,
                SupplyPolicy = request.SupplyPolicy,
                TransferRules = request.TransferRules,
                RiskDeclaration = request.RiskDeclaration,
                LegalDocumentation = request.LegalDocumentation,
                ReserveProof = request.ReserveProof,
                ComplianceDisclosures = request.ComplianceDisclosures,
                RequestedCapabilities = JsonSerializer.Serialize(request.RequestedCapabilities),
                TargetPlatforms = JsonSerializer.Serialize(request.TargetPlatforms),
                ApplicationState = "SUBMITTED",
                SubmittedBy = submittedBy,
                SubmittedAt = DateTime.UtcNow,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.Assets.Add(asset);
            _db.AssetApplications.Add(application);

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = assetId,
                Action = "APPLICATION_SUBMITTED",
                Actor = submittedBy,
                ActorRole = "Issuer",
                FromState = "",
                ToState = AssetLifecycleStates.DRAFT,
                Detail = JsonSerializer.Serialize(new { applicationId, request.AssetName, request.Symbol, request.AssetType }),
                IpAddress = ipAddress,
                CorrelationId = correlationId,
                EvidenceHash = ComputeSha256($"{applicationId}|{assetId}|{submittedBy}|{DateTime.UtcNow:O}"),
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            await _stateMachine.TransitionStateAsync(assetId, AssetLifecycleStates.SUBMITTED, submittedBy, "Issuer", ipAddress, correlationId);

            _logger.LogInformation("Asset application {AppId} submitted for {AssetName} ({Symbol}) by {SubmittedBy}", applicationId, request.AssetName, request.Symbol, submittedBy);

            return application;
        }

        public async Task<OnboardingValidationResult> ValidateApplicationAsync(string applicationId)
        {
            var app = await _db.AssetApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null)
                throw new InvalidOperationException($"Application {applicationId} not found");

            var errors = new List<string>();

            if (!AssetTypes.All.Contains(app.AssetType))
                errors.Add($"Invalid asset type: {app.AssetType}");
            if (!AssetClasses.All.Contains(app.AssetClass))
                errors.Add($"Invalid asset class: {app.AssetClass}");
            if (string.IsNullOrWhiteSpace(app.IssuerEntityId))
                errors.Add("Issuer entity ID is required");
            if (string.IsNullOrWhiteSpace(app.CustodyModel))
                errors.Add("Custody model is required");
            if (string.IsNullOrWhiteSpace(app.IssuanceModel))
                errors.Add("Issuance model is required");
            if (string.IsNullOrWhiteSpace(app.SupplyPolicy))
                errors.Add("Supply policy is required");
            if (string.IsNullOrWhiteSpace(app.LegalDocumentation))
                errors.Add("Legal documentation is required");
            if (string.IsNullOrWhiteSpace(app.ComplianceDisclosures))
                errors.Add("Compliance disclosures are required");

            if (BackedAssetTypes.Contains(app.AssetType) && string.IsNullOrWhiteSpace(app.ReserveProof))
                errors.Add($"Reserve proof required for backed asset type {app.AssetType}");

            var jurisdictions = JsonSerializer.Deserialize<List<string>>(app.Jurisdictions ?? "[]");
            if (jurisdictions == null || jurisdictions.Count == 0)
                errors.Add("At least one jurisdiction is required");

            app.ApplicationState = errors.Count == 0 ? "VALIDATED" : "VALIDATION_FAILED";
            app.ValidationResult = JsonSerializer.Serialize(new { isValid = errors.Count == 0, errors });
            app.ValidatedAt = DateTime.UtcNow;
            app.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            if (errors.Count == 0)
                await _stateMachine.TransitionStateAsync(app.AssetId, AssetLifecycleStates.VALIDATING, "SYSTEM", "Validator", "internal", Guid.NewGuid().ToString());

            return new OnboardingValidationResult { IsValid = errors.Count == 0, Errors = errors };
        }

        public async Task<AssetApplicationEntity> ReviewApplicationAsync(string applicationId, string reviewer, bool approved, string notes)
        {
            var app = await _db.AssetApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null)
                throw new InvalidOperationException($"Application {applicationId} not found");

            app.ReviewedBy = reviewer;
            app.ReviewedAt = DateTime.UtcNow;
            app.ReviewNotes = notes;
            app.ApplicationState = approved ? "APPROVED" : "REJECTED";
            app.UpdatedAt = DateTime.UtcNow;

            var targetState = approved ? AssetLifecycleStates.UNDER_REVIEW : AssetLifecycleStates.REJECTED;
            await _stateMachine.TransitionStateAsync(app.AssetId, targetState, reviewer, "Compliance", "internal", Guid.NewGuid().ToString());

            await _db.SaveChangesAsync();

            _logger.LogInformation("Application {AppId} {Status} by {Reviewer}", applicationId, approved ? "approved" : "rejected", reviewer);
            return app;
        }

        private OnboardingValidationResult ValidateSubmission(AssetOnboardingRequest request)
        {
            var errors = new List<string>();

            if (string.IsNullOrWhiteSpace(request.AssetName)) errors.Add("Asset name is required");
            if (string.IsNullOrWhiteSpace(request.Symbol)) errors.Add("Symbol is required");
            if (string.IsNullOrWhiteSpace(request.AssetType)) errors.Add("Asset type is required");
            if (string.IsNullOrWhiteSpace(request.AssetClass)) errors.Add("Asset class is required");
            if (string.IsNullOrWhiteSpace(request.IssuerEntityId)) errors.Add("Issuer entity ID is required");
            if (request.Jurisdictions == null || request.Jurisdictions.Count == 0) errors.Add("At least one jurisdiction is required");
            if (string.IsNullOrWhiteSpace(request.CustodyModel)) errors.Add("Custody model is required");
            if (string.IsNullOrWhiteSpace(request.IssuanceModel)) errors.Add("Issuance model is required");
            if (string.IsNullOrWhiteSpace(request.RedemptionModel)) errors.Add("Redemption model is required");
            if (string.IsNullOrWhiteSpace(request.SupplyPolicy)) errors.Add("Supply policy is required");
            if (string.IsNullOrWhiteSpace(request.TransferRules)) errors.Add("Transfer rules are required");
            if (string.IsNullOrWhiteSpace(request.RiskDeclaration)) errors.Add("Risk declaration is required");
            if (string.IsNullOrWhiteSpace(request.LegalDocumentation)) errors.Add("Legal documentation is required");
            if (string.IsNullOrWhiteSpace(request.ComplianceDisclosures)) errors.Add("Compliance disclosures are required");
            if (request.RequestedCapabilities == null || request.RequestedCapabilities.Count == 0) errors.Add("At least one capability must be requested");
            if (request.TargetPlatforms == null || request.TargetPlatforms.Count == 0) errors.Add("At least one target platform is required");

            if (!string.IsNullOrWhiteSpace(request.AssetType) && !AssetTypes.All.Contains(request.AssetType))
                errors.Add($"Invalid asset type: {request.AssetType}");
            if (!string.IsNullOrWhiteSpace(request.AssetClass) && !AssetClasses.All.Contains(request.AssetClass))
                errors.Add($"Invalid asset class: {request.AssetClass}");

            if (BackedAssetTypes.Contains(request.AssetType) && string.IsNullOrWhiteSpace(request.ReserveProof))
                errors.Add($"Reserve proof is required for backed asset type {request.AssetType}");

            return new OnboardingValidationResult { IsValid = errors.Count == 0, Errors = errors };
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
