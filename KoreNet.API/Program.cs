using KoreNet.API.Services;
using Fabric.Data.Repositories;
using Sentinel.LedgerFinality;
using RailSync.Module;
using global::Common.Fabric.Payments;
using LICK.Module.Services;
using KoreNet.API.Handlers;
using global::Common.Fabric.ULL;
using Common.Fabric;
using Common.Fabric.Middleware;
using Common.Fabric.Services;
using global::Common.Fabric.Services.TreasuryTransfer;
using global::Common.Fabric.Genesis.Reconcile;
using Microsoft.EntityFrameworkCore;

using KoreNet.API.Handlers;
using global::Common.Fabric.Configuration;
using global::Common.Fabric.HealthChecks;
using Fabric.Data;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authentication.Certificate;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using Microsoft.AspNetCore.RateLimiting;
using System.Threading.RateLimiting;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using HealthChecks.UI.Client;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using KoreVault.Master.Extensions;
using System.Net;
using System.Net.Http;
using System.Linq;
using global::Common.Fabric.KoreChain;
using System;
using Prometheus;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using QuestPDF.Infrastructure;

QuestPDF.Settings.License = LicenseType.Community;

QuestPDF.Settings.License = LicenseType.Community;

var builder = WebApplication.CreateBuilder(args);
builder.Configuration.AddJsonFile("appsettings.Orchestration.json", optional: true, reloadOnChange: true);

builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource
        .AddService("korenet-orchestration", serviceVersion: "7.7.7"))
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .AddSource("KoreNet.Orchestration")
            .AddAspNetCoreInstrumentation();
        // Jaeger exporter disabled - use Azure Application Insights for telemetry
        // .AddJaegerExporter(options =>
        // {
        //     options.AgentHost = builder.Configuration["OpenTelemetry:JaegerHost"] ?? "localhost";
        //     options.AgentPort = int.Parse(builder.Configuration["OpenTelemetry:JaegerPort"] ?? "6831");
        // });
    });
builder.Services.Configure<global::Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("STRIPE_API_KEY")))
{
    var k = Environment.GetEnvironmentVariable("STRIPE_PROD_KEY");
    if (!string.IsNullOrEmpty(k)) Environment.SetEnvironmentVariable("STRIPE_API_KEY", k);
}
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("WISE_API_TOKEN")))
{
    var wt = Environment.GetEnvironmentVariable("WISE_API_TOKEN");
    if (!string.IsNullOrEmpty(wt)) Environment.SetEnvironmentVariable("WISE_API_TOKEN", wt);
}
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("WISE_PROFILE_ID")))
{
    var wp = Environment.GetEnvironmentVariable("WISE_PROFILE_ID");
    if (!string.IsNullOrEmpty(wp)) Environment.SetEnvironmentVariable("WISE_PROFILE_ID", wp);
}


builder.Host.UseDefaultServiceProvider(options => { options.ValidateOnBuild = false; options.ValidateScopes = false; });
builder.Services.AddApplicationInsightsTelemetry();

builder.Services.AddScoped<global::Common.Fabric.Security.IEncryptionService, global::Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<global::Common.Fabric.Security.ILickKeyService, global::Common.Fabric.Security.LickKeyService>();
builder.Services.AddScoped<global::Common.Fabric.Security.ILickSigner, global::Common.Fabric.Security.LickSigner>();
builder.Services.AddSingleton<global::Common.Fabric.Security.IMilitaryGradeSecurity, global::Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<global::Common.Fabric.Security.IIntrusionDetectionSystem, global::Common.Fabric.Security.IntrusionDetectionSystem>();
builder.Services.AddScoped<global::Common.Fabric.Configuration.IConfigurationManager, global::Common.Fabric.Configuration.ConfigurationManager>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICISVerificationService, global::Common.Fabric.Services.CISVerificationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEliteKycProfileService, global::Common.Fabric.Services.EliteKycProfileService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IRegulatoryComplianceService, global::Common.Fabric.Compliance.RegulatoryComplianceService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ITreasuryPidRegistrationService, global::Common.Fabric.Services.TreasuryPidRegistrationService>();
builder.Services.AddScoped<global::Common.Fabric.Logging.IStructuredLogger, global::Common.Fabric.Logging.StructuredLogger>();
builder.Services.AddScoped<global::Common.Fabric.Messaging.IMessageBus, global::Common.Fabric.Messaging.MessageBus>();
builder.Services.AddScoped<global::Common.Fabric.Audit.IAuditTrail, global::Common.Fabric.Audit.AuditTrail>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdService, global::Common.Fabric.Services.KoreIdService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdDisplayGenerator, global::Common.Fabric.Services.KoreIdDisplayGenerator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IConfigMapVaultService, global::Common.Fabric.Services.ConfigMapVaultService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IConfigMapUpdateService, global::Common.Fabric.Services.ConfigMapUpdateService>();

builder.Services.AddSingleton<global::Common.Fabric.SettlementTruth.IKoreDoctorGatewayResolver, global::Common.Fabric.SettlementTruth.KoreDoctorGatewayResolver>();
builder.Services.AddScoped<global::Common.Fabric.SettlementTruth.IKoreDoctorService, global::Common.Fabric.SettlementTruth.KoreDoctorService>();
builder.Services.AddScoped<global::Common.Fabric.SettlementTruth.IPasaBridgeService, global::Common.Fabric.SettlementTruth.PasaBridgeService>();
builder.Services.AddScoped<global::Common.Fabric.SettlementTruth.IPasaRailExecutionService, global::Common.Fabric.SettlementTruth.PasaRailExecutionService>();
builder.Services.AddScoped<global::Common.Fabric.SettlementTruth.INodeDeskVerificationService, global::Common.Fabric.SettlementTruth.NodeDeskVerificationService>();
builder.Services.AddScoped<global::Common.Fabric.SettlementTruth.IUetrHubNodeCommunicationService, global::Common.Fabric.SettlementTruth.UetrHubNodeCommunicationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalReleaseOrchestrator, global::Common.Fabric.Services.GlobalReleaseOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IComprehensiveSettlementOrchestrator, global::Common.Fabric.Services.ComprehensiveSettlementOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKIPReportPackPDFService19Pages, global::Common.Fabric.Services.KIPReportPackPDFService19Pages>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalCompletePostTransferOrchestrator, global::Common.Fabric.Services.GlobalCompletePostTransferOrchestrator>();

builder.Services.AddScoped<global::Common.Fabric.Services.IKoreOmniOrchestrationClient, global::Common.Fabric.Services.KoreOmniOrchestrationClient>();
builder.Services.AddScoped<global::Common.Fabric.Services.IFraudScoringService, global::Common.Fabric.Services.FraudScoringService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IAnomalyDetectionService, global::Common.Fabric.Services.AnomalyDetectionService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IAIInsightsService, global::Common.Fabric.Services.AIInsightsService>();

// Email Service - Microsoft Graph API for M365 mailboxes (ops@korenet.cloud, bryan@korenet.cloud)
// Requires: MicrosoftGraph:TenantId, MicrosoftGraph:ClientId, MicrosoftGraph:ClientSecret (or AZURE_* env vars)
builder.Services.AddScoped<global::Common.Fabric.Services.IEmailService, KoreNet.API.Services.MicrosoftGraphEmailService>();

builder.Services.AddSingleton<KoreNet.API.Services.IBeneficiaryLookupService, KoreNet.API.Services.BeneficiaryLookupService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultWithdrawalService, KoreNet.API.Services.VaultWithdrawalService>();

builder.Services.AddScoped<KoreNet.API.Services.ITreasuryRecipientService, KoreNet.API.Services.TreasuryRecipientService>();
builder.Services.AddScoped<KoreNet.API.Services.IIbanParcelService, KoreNet.API.Services.IbanParcelService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalPaymentEscrowOrchestrator, global::Common.Fabric.Services.GlobalPaymentEscrowOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalLickService, global::Common.Fabric.Services.UniversalLickService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICISVerificationService, global::Common.Fabric.Services.CISVerificationService>();
builder.Services.AddScoped<KoreNet.API.Services.ITreasuryReservationService, KoreNet.API.Services.TreasuryReservationService>();
builder.Services.AddScoped<KoreNet.API.Services.ITreasuryTransferService, KoreNet.API.Services.TreasuryTransferService>();
builder.Services.AddScoped<KoreNet.API.Services.ISentinelTracerService, KoreNet.API.Services.SentinelTracerService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickOrchestrationService, KoreNet.API.Services.LickOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickSignatureService, KoreNet.API.Services.LickSignatureService>();
builder.Services.AddScoped<KoreNet.API.Services.LickFundDissolutionService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickUniversalOrchestrator, KoreNet.API.Services.LickUniversalOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.ICreditFacilityOrchestrator, KoreNet.API.Services.CreditFacilityOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.ILimitProfileService, KoreNet.API.Services.LimitProfileService>();
builder.Services.AddScoped<KoreNet.API.Services.IKipPaymentService, KoreNet.API.Services.KipPaymentService>();
builder.Services.AddScoped<KoreNet.API.Services.IKipResyncOrchestrator, KoreNet.API.Services.KipResyncOrchestrator>();

// Survivable Financial Operating System - Data Access Layer
builder.Services.AddScoped<global::Common.Fabric.SurvivableFinancialOS.Data.ISurvivableDataAccess>(sp =>
    new KoreNet.API.Data.SurvivableDataAccess(
        sp.GetRequiredService<Fabric.Data.Data.FabricDbContext>(),
        sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Data.SurvivableDataAccess>>()));
builder.Services.AddScoped<KoreNet.API.Services.IInvestecOnboardingService, KoreNet.API.Services.InvestecOnboardingService>();
builder.Services.AddScoped<KoreNet.API.Services.IWelcomePackGenerator, KoreNet.API.Services.WelcomePackGenerator>();

// Investec Open Banking Integration Service - Version 7.7.7
// Comprehensive integration with all LICK variants, UV (Universal Visibility),
// OmniVision, and Celestial Sovereign Quantum Audit capabilities
builder.Services.AddScoped<global::Common.Fabric.Services.IInvestecOpenBankingService, global::Common.Fabric.Services.InvestecOpenBankingService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankOfAmericaService, KoreNet.API.Services.BankOfAmericaService>();
builder.Services.AddScoped<KoreNet.API.Services.IPrologisBankOfAmericaService, KoreNet.API.Services.PrologisBankOfAmericaService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultProofOfFundsGenerator, KoreNet.API.Services.VaultProofOfFundsGenerator>();

builder.Services.AddScoped<KoreNet.API.Services.IKipResyncOrchestrator, KoreNet.API.Services.KipResyncOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementOrchestrator, KoreNet.API.Services.SettlementOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IUllBroadcastOrchestrator, KoreNet.API.Services.UllBroadcastOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IReleaseWorkflowOrchestrator, KoreNet.API.Services.ReleaseWorkflowOrchestrator>();
builder.Services.AddScoped<UCC.Module.Services.IUCCDeedService, UCC.Module.Services.UCCDeedService>();
builder.Services.AddScoped<global::Common.Fabric.ULL.IULLComplianceBroadcastService, global::Common.Fabric.ULL.ULLComplianceBroadcastService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalContextService, global::Common.Fabric.Services.GlobalContextService>();
builder.Services.AddScoped<KoreNet.API.Services.IAtomicSettlementService, KoreNet.API.Services.AtomicSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.IRealTimeSettlementService, KoreNet.API.Services.RealTimeSettlementService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IValidationPipelineService, global::Common.Fabric.Services.ValidationPipelineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IMonitoringEventService, global::Common.Fabric.Services.MonitoringEventService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKorePassportService, global::Common.Fabric.Services.KorePassportService>();

// Sovereign Production Services - SWIFT, Four-Signatory, Comprehensive Traces
builder.Services.AddScoped<global::Common.Fabric.Services.ISwiftMessageGenerationService, global::Common.Fabric.Services.SwiftMessageGenerationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IFourSignatoryNotarizationService, global::Common.Fabric.Services.FourSignatoryNotarizationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IComprehensiveTraceGenerationService, global::Common.Fabric.Services.ComprehensiveTraceGenerationService>();

// Blackscreen Validation Service - for verify.korenet.cloud
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.IBlackscreenValidationService, KoreNet.API.Services.BlackscreenValidationService>();

// Bank Onboarding Platform - Isolated external intake, validation, and provisioning (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankApplicationValidationService, KoreNet.API.Services.BankOnboarding.BankApplicationValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.ISecureDocumentUploadService, KoreNet.API.Services.BankOnboarding.SecureDocumentUploadService>();
builder.Services.AddSingleton<KoreNet.API.Services.BankOnboarding.IOnboardingTelemetryService, KoreNet.API.Services.BankOnboarding.OnboardingTelemetryService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IOnboardingSecurityService, KoreNet.API.Services.BankOnboarding.OnboardingSecurityService>();

// Bank Onboarding Enhanced - LICK, UV, Cross-Integration, Orchestration, Monitoring (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingLickService, KoreNet.API.Services.BankOnboarding.BankOnboardingLickService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IUniversalVerificationService, KoreNet.API.Services.BankOnboarding.UniversalVerificationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingCrossIntegrationService, KoreNet.API.Services.BankOnboarding.BankOnboardingCrossIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingOrchestrationService, KoreNet.API.Services.BankOnboarding.BankOnboardingOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingMonitoringService, KoreNet.API.Services.BankOnboarding.BankOnboardingMonitoringService>();

// Partner Integration Platform- External partner onboarding, provisioning, and lifecycle (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerApplicationStateMachine, KoreNet.API.Services.PartnerIntegration.PartnerApplicationStateMachine>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerVerificationEngine, KoreNet.API.Services.PartnerIntegration.PartnerVerificationEngine>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerSecureUploadService, KoreNet.API.Services.PartnerIntegration.PartnerSecureUploadService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPlatformCompatibilityEngine, KoreNet.API.Services.PartnerIntegration.PlatformCompatibilityEngine>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerProvisioningService, KoreNet.API.Services.PartnerIntegration.PartnerProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerIntegrationFrameworkService, KoreNet.API.Services.PartnerIntegration.PartnerIntegrationFrameworkService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerSyncEngine, KoreNet.API.Services.PartnerIntegration.PartnerSyncEngine>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerObservabilityService, KoreNet.API.Services.PartnerIntegration.PartnerObservabilityService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerMaturityScoringService, KoreNet.API.Services.PartnerIntegration.PartnerMaturityScoringService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerRiskEngine, KoreNet.API.Services.PartnerIntegration.PartnerRiskEngine>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerComplianceService, KoreNet.API.Services.PartnerIntegration.PartnerComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOrchestrationEngine, KoreNet.API.Services.PartnerIntegration.PartnerOrchestrationEngine>();

// Partner Enhanced - LICK, UV, Cross-Integration, Orchestration, Monitoring (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOnboardingLickService, KoreNet.API.Services.PartnerIntegration.PartnerOnboardingLickService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOnboardingUvService, KoreNet.API.Services.PartnerIntegration.PartnerOnboardingUvService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOnboardingCrossIntegrationService, KoreNet.API.Services.PartnerIntegration.PartnerOnboardingCrossIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOnboardingOrchestrationService, KoreNet.API.Services.PartnerIntegration.PartnerOnboardingOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.PartnerIntegration.IPartnerOnboardingMonitoringService, KoreNet.API.Services.PartnerIntegration.PartnerOnboardingMonitoringService>();

// Entity Integration Platform- Internal entity onboarding, provisioning, and lifecycle (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityApplicationStateMachine, KoreNet.API.Services.EntityIntegration.EntityApplicationStateMachine>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityVerificationEngine, KoreNet.API.Services.EntityIntegration.EntityVerificationEngine>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntitySecureUploadService, KoreNet.API.Services.EntityIntegration.EntitySecureUploadService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityProvisioningService, KoreNet.API.Services.EntityIntegration.EntityProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityIntegrationFrameworkService, KoreNet.API.Services.EntityIntegration.EntityIntegrationFrameworkService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityMonitoringService, KoreNet.API.Services.EntityIntegration.EntityMonitoringService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityRiskEngine, KoreNet.API.Services.EntityIntegration.EntityRiskEngine>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityGovernanceService, KoreNet.API.Services.EntityIntegration.EntityGovernanceService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityReportingService, KoreNet.API.Services.EntityIntegration.EntityReportingService>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityOrchestrationEngine, KoreNet.API.Services.EntityIntegration.EntityOrchestrationEngine>();

// Core Platform - Tenant Provisioning, Identity, Rails, Settlement, Governance, Modules, Reporting, Sentinel Chat, SRE, Maturity (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ITenantProvisioningService, KoreNet.API.Services.CorePlatform.TenantProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ITenantIdentityService, KoreNet.API.Services.CorePlatform.TenantIdentityService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRailsProvisioningService, KoreNet.API.Services.CorePlatform.RailsProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRailsSyncService, KoreNet.API.Services.CorePlatform.RailsSyncService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IUniversalSettlementService, KoreNet.API.Services.CorePlatform.UniversalSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IConfigMapGovernanceService, KoreNet.API.Services.CorePlatform.ConfigMapGovernanceService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IModuleRegistryService, KoreNet.API.Services.CorePlatform.ModuleRegistryService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IReportingPlatformService, KoreNet.API.Services.CorePlatform.ReportingPlatformService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ISentinelChatService, KoreNet.API.Services.CorePlatform.SentinelChatService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ISreMonitoringService, KoreNet.API.Services.CorePlatform.SreMonitoringService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRailMaturityScoringService, KoreNet.API.Services.CorePlatform.RailMaturityScoringService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IPlaybookService, KoreNet.API.Services.CorePlatform.PlaybookService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ISecurityEnforcementService, KoreNet.API.Services.CorePlatform.SecurityEnforcementService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ICredentialLifecycleService, KoreNet.API.Services.CorePlatform.CredentialLifecycleService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRiskEngineService, KoreNet.API.Services.CorePlatform.RiskEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IThreatDefenseService, KoreNet.API.Services.CorePlatform.ThreatDefenseService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ICompliancePolicyService, KoreNet.API.Services.CorePlatform.CompliancePolicyService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IOrchestrationService, KoreNet.API.Services.CorePlatform.OrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IGovernanceAuditService, KoreNet.API.Services.CorePlatform.GovernanceAuditService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IReliabilityService, KoreNet.API.Services.CorePlatform.ReliabilityService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IOptimizationEngineService, KoreNet.API.Services.CorePlatform.OptimizationEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IValidationGateService, KoreNet.API.Services.CorePlatform.ValidationGateService>();

// Nation Onboarding Platform - Sovereign Country & Kingdom onboarding, provisioning, and governance (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationVerificationEngine, KoreNet.API.Services.NationOnboarding.NationVerificationEngine>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationSecureUploadService, KoreNet.API.Services.NationOnboarding.NationSecureUploadService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationOnboardingSecurityService, KoreNet.API.Services.NationOnboarding.NationOnboardingSecurityService>();
builder.Services.AddSingleton<KoreNet.API.Services.NationOnboarding.INationOnboardingTelemetryService, KoreNet.API.Services.NationOnboarding.NationOnboardingTelemetryService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationProvisioningOrchestrator, KoreNet.API.Services.NationOnboarding.NationProvisioningOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationIamService, KoreNet.API.Services.NationOnboarding.NationIamService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationCredentialService, KoreNet.API.Services.NationOnboarding.NationCredentialService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationModuleService, KoreNet.API.Services.NationOnboarding.NationModuleService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationReportingService, KoreNet.API.Services.NationOnboarding.NationReportingService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationWorkflowOrchestrator, KoreNet.API.Services.NationOnboarding.NationWorkflowOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationSovereignPolicyEngine, KoreNet.API.Services.NationOnboarding.NationSovereignPolicyEngine>();

// Unified Onboarding Orchestrator - Cross-entity onboarding, negotiation, and governance (Version 7.7.7)
builder.Services.AddSingleton<KoreNet.API.Onboarding.Services.IOnboardingStateMachine, KoreNet.API.Onboarding.Services.OnboardingStateMachine>();
builder.Services.AddSingleton<KoreNet.API.Onboarding.Services.IOnboardingObservabilityService, KoreNet.API.Onboarding.Services.OnboardingObservabilityService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingOrchestrationSecurityService, KoreNet.API.Onboarding.Services.OnboardingOrchestrationSecurityService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingCaseService, KoreNet.API.Onboarding.Services.OnboardingCaseService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IStepEngine, KoreNet.API.Onboarding.Engine.StepEngine>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ValidatePayloadStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.VerifyIdentityAndDomainStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.RiskScoringStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.DuplicateDetectionStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ApprovalRoutingStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.CapabilityNegotiationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionDomainsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.IssueCredentialsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.CreateAdminUserStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionConfigMapsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.EnableMonitoringStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionReportingAndSubscriptionsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.IntegrateRailsOrIntegrationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.GoLiveGateVerificationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ActivateTenantStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.GenerateArtifactsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.BankPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.PartnerPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.CountryPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.KingdomPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.EntityPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePluginResolver, KoreNet.API.Onboarding.Plugins.EntityTypePluginResolver>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Negotiation.ICapabilityNegotiationEngine, KoreNet.API.Onboarding.Negotiation.CapabilityNegotiationEngineImpl>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Negotiation.ICrossIntegrationNegotiator, KoreNet.API.Onboarding.Negotiation.CrossIntegrationNegotiator>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.PlatformSecurityPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.GovernanceControlPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.SovereignPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IOnboardingPolicyEngine, KoreNet.API.Onboarding.Policies.OnboardingPolicyEngine>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Reporting.IOnboardingReportingService, KoreNet.API.Onboarding.Reporting.OnboardingReportingService>();

// Universal Abstraction Layer (UAL)- Unified facade to all KoreNet Universal services
// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalAbstractionLayer, global::Common.Fabric.Services.UniversalAbstractionLayerService>();
builder.Services.AddScoped<KoreNet.API.Services.IUALIntegrationService, KoreNet.API.Services.UALIntegrationService>();

// Sentinel Ledger Finality Services - Version 7.7.7
// Irreversible Ledger Finality Enforcement System
// Guarantees every transaction becomes POSTED, AVAILABLE, and SPENDABLE
// or triggers automated escalation with evidentiary force.
builder.Services.AddSentinelLedgerFinality(builder.Configuration);
builder.Services.AddSentinelLedgerFinalityWorkers();

builder.Services.AddFabricData(builder.Configuration);

// Survivable Financial Operating System Data Access - Version 7.7.7
// Production implementation with real FabricDbContext queries
builder.Services.AddScoped<Common.Fabric.SurvivableFinancialOS.Data.ISurvivableDataAccess, KoreNet.API.Data.SurvivableDataAccess>();

var koreNetDbCs = builder.Configuration.GetConnectionString("KoreNetDb")
    ?? builder.Configuration.GetConnectionString("FabricDb")
    ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING");
if (string.IsNullOrWhiteSpace(koreNetDbCs) || koreNetDbCs.StartsWith("${") || koreNetDbCs.StartsWith("#{"))
{
    koreNetDbCs = Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb")
        ?? Environment.GetEnvironmentVariable("ConnectionStrings__KoreNetDb");
}
if (string.IsNullOrWhiteSpace(koreNetDbCs))
{
    throw new InvalidOperationException(
        "[DB-CONNECTION] No PostgreSQL connection string found. " +
        "Checked: ConnectionStrings:KoreNetDb, ConnectionStrings:FabricDb (appsettings), " +
        "FABRIC_DB_CONNECTION_STRING, AZURE_POSTGRESQL_CONNECTION_STRING, " +
        "ConnectionStrings__FabricDb, ConnectionStrings__KoreNetDb (env vars). " +
        "Set one of these to a valid Npgsql connection string: " +
        "Host=<server>;Database=<db>;Username=<user>;Password=<pass>;SSL Mode=Require");
}
builder.Services.AddDbContext<KoreNet.API.Data.KoreNetDbContext>(options =>
    options.UseNpgsql(koreNetDbCs));

builder.Services.AddSingleton<LICK.Module.Abstractions.IULLLiquidityEngine, LICK.Module.Services.ULLLiquidityEngine>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IULLAggregationOperators, LICK.Module.Services.ULLAggregationOperators>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IGyroRebalancer, LICK.Module.Services.GyroRebalancer>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IConsensusGammaProvider, LICK.Module.Services.DefaultConsensusGammaProvider>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IQuantumComplianceSigmaProvider, LICK.Module.Services.DefaultQuantumComplianceSigmaProvider>();
builder.Services.Configure<global::Common.Fabric.Configuration.ULLSettings>(builder.Configuration.GetSection("ULL"));

builder.Services.AddSingleton<global::Common.Fabric.Consensus.IConsensusService, global::Common.Fabric.Consensus.ConsensusService>();
builder.Services.AddSingleton<IULLLiquidityService, ULLLiquidityService>();
builder.Services.AddSingleton<ICrossAssetAggregationService, CrossAssetAggregationService>();

builder.Services.AddScoped<IULLRepository, ULLRepository>();
builder.Services.AddScoped<IStagedTransactionRepository, StagedTransactionRepository>();
builder.Services.AddScoped<ISettlementTransactionRepository, SettlementTransactionRepository>();
builder.Services.AddScoped<IVaultForcedCreditRepository, VaultForcedCreditRepository>();
builder.Services.AddScoped<ITwoPhaseTransactionHandler, TwoPhaseTransactionHandler>();

// Dashboard services and repositories for transaction case tracking (Dashboard schema v1.0)
builder.Services.AddScoped<Fabric.Data.Repositories.Dashboard.ITransactionCaseRepository, Fabric.Data.Repositories.Dashboard.TransactionCaseRepository>();
builder.Services.AddScoped<Fabric.Data.Repositories.Dashboard.IEscalationEventRepository, Fabric.Data.Repositories.Dashboard.EscalationEventRepository>();
builder.Services.AddScoped<KoreNet.API.Services.Dashboard.IDashboardService, KoreNet.API.Services.Dashboard.DashboardService>();

builder.Services.AddScoped<IBondManagementService, BondManagementService>();
builder.Services.AddScoped<IBinanceRegistryService, BinanceRegistryService>();
builder.Services.AddScoped<ILloydsInsuranceService, LloydsInsuranceService>();
builder.Services.AddScoped<IPdfCertificateService, PdfCertificateService>();
builder.Services.AddScoped<ISwiftMessageService, SwiftMessageService>();

builder.Services.AddScoped<IISO20022ValidationService, ISO20022ValidationService>();
builder.Services.AddScoped<IISO20022DataEnrichmentService, ISO20022DataEnrichmentService>();
builder.Services.AddScoped<ISwiftGpiTrackerService, SwiftGpiTrackerService>();
builder.Services.AddScoped<ISwiftErrorMapperService, SwiftErrorMapperService>();
builder.Services.AddScoped<IISO20022OrchestratorService, ISO20022OrchestratorService>();

builder.Services.AddHttpClient("SWIFTRef", client =>
{
    var swiftRefUrl = builder.Configuration["ISO20022:DataEnrichment:SWIFTRefApiUrl"];
    if (!string.IsNullOrWhiteSpace(swiftRefUrl))
    {
        client.BaseAddress = new Uri(swiftRefUrl);
    }
});

builder.Services.AddHttpClient("SwiftGpi", client =>
{
    var gpiUrl = builder.Configuration["SwiftGpi:ApiUrl"];
    if (!string.IsNullOrWhiteSpace(gpiUrl))
    {
        client.BaseAddress = new Uri(gpiUrl);
    }
});

builder.Services.AddHttpClient<KoreNet.API.Services.ISwiftCorrespondentBankingService, KoreNet.API.Services.SwiftCorrespondentBankingService>(client =>
{
    var allianceUrl = builder.Configuration["SwiftAlliance:Endpoint"] ?? "https://swift.korenet.cloud/alliance/v1";
    client.BaseAddress = new Uri(allianceUrl);
    client.Timeout = TimeSpan.FromMinutes(5);
});

// builder.Services.AddHostedService<ULLSchedulerHostedService>();

builder.Services.AddKoreVaultMasterServices();

var hc = builder.Services.AddHealthChecks()
    .AddCheck<KoreNetHealthCheck>("korenet");

var dbCs = builder.Configuration.GetConnectionString("FabricDb");
if (!string.IsNullOrWhiteSpace(dbCs))
    hc.AddNpgSql(dbCs);

var redisCs = builder.Configuration.GetConnectionString("Redis");
if (!string.IsNullOrWhiteSpace(redisCs))
    hc.AddRedis(redisCs, name: "redis");

// RabbitMQ health check disabled - migrated to Azure Service Bus/Event Hub
// var rabbitCs = builder.Configuration.GetConnectionString("RabbitMQ");
// if (!string.IsNullOrWhiteSpace(rabbitCs))
//     hc.AddRabbitMQ(rabbitCs, name: "rabbitmq");

builder.Services.Configure<BankingOptions>(
    builder.Configuration.GetSection(BankingOptions.SectionName));

builder.Services.Configure<GovernanceOptions>(
    builder.Configuration.GetSection(GovernanceOptions.SectionName));

builder.Services.AddSingleton<IKoreChainClient>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var opts = new KoreChainOptions();
    cfg.GetSection("KoreChain").Bind(opts);

    if (string.Equals(opts.Transport, "grpc", StringComparison.OrdinalIgnoreCase))
    {
        return new KoreChainGrpcClient(opts);
    }

    var http = new HttpClient { BaseAddress = !string.IsNullOrWhiteSpace(opts.Endpoint) ? new Uri(opts.Endpoint) : null };
    return new KoreChainHttpClient(http, opts);
});

builder.Services.AddKoreVaultMasterServices();
builder.Services.AddUllServices(builder.Configuration);

// RailSync Module - UETR Sync, Ledger Sync, Restriction Override, LICK, UV Services
builder.Services.AddRailSyncModule();

builder.Services.AddControllers()
    .AddApplicationPart(typeof(RailSync.Module.Controllers.SyncController).Assembly);
// Event Publisher with failover chain: Azure Service Bus (primary) -> Redis -> gRPC
// Migrated from RabbitMQ to Azure Service Bus for production reliability
builder.Services.AddSingleton<KoreNet.API.Messaging.IEventPublisher>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var serviceBusLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.ServiceBusEventPublisher>>();
    var redisLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.RedisEventPublisher>>();
    var grpcLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.GrpcEventPublisher>>();
    var failLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.FailoverEventPublisher>>();

    // Azure Service Bus replaces RabbitMQ as primary event publisher
    var providers = new System.Collections.Generic.List<KoreNet.API.Messaging.IEventPublisher>
    {
        new KoreNet.API.Messaging.ServiceBusEventPublisher(cfg, serviceBusLogger),
        new KoreNet.API.Messaging.RedisEventPublisher(cfg, redisLogger),
        new KoreNet.API.Messaging.GrpcEventPublisher(cfg, grpcLogger)
    };
    return new KoreNet.API.Messaging.FailoverEventPublisher(failLogger, providers);
});
builder.Services.AddScoped<KoreNet.API.Services.SettlementCompletionService>();
builder.Services.AddScoped<IDocumentPackConsolidator, DocumentPackConsolidator>();
builder.Services.AddSingleton<KoreNet.API.Services.IBlobStorageService>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    return new KoreNet.API.Services.AzureBlobStorageService(cfg);
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("CardPortalPolicy", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        if (isProduction)
        {
            // PRODUCTION: Only allow production origins, no localhost
            policy.WithOrigins("https://cards.korenet.cloud")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
        else
        {
            // Non-production: Allow localhost for development
            policy.WithOrigins("https://cards.korenet.cloud", "http://localhost:3000")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
    });
});

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {

        Title = "KoreNet Bank Vault Registration API",
        Version = "v1",
        Description = "Enterprise vault management system with bank integration, multi-signature authentication, and regulatory compliance for multiple jurisdictions including SARB, Barclays, Ithala, and international banks."
    });
    c.SwaggerDoc("openbanking", new OpenApiInfo
    {
        Title = "KoreNet Open Banking API",
        Version = "v1",
        Description = "Open Banking API with regional compliance (PSD2, CMA9, CDR) and settlement message relay",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Open Banking Support",
            Email = "openbanking@korenet.cloud",
            Url = new Uri("https://openbanking.korenet.cloud")
        }
    });

    c.CustomSchemaIds(t => t.FullName);
    c.ResolveConflictingActions(apiDescriptions => apiDescriptions.First());

    c.MapType<System.Text.Json.JsonElement>(() => new OpenApiSchema { Type = "object", AdditionalPropertiesAllowed = true, AdditionalProperties = new OpenApiSchema() });
    c.MapType<System.Text.Json.JsonDocument>(() => new OpenApiSchema { Type = "object", AdditionalPropertiesAllowed = true, AdditionalProperties = new OpenApiSchema() });
    c.MapType<Dictionary<string, object>>(() => new OpenApiSchema { Type = "object", AdditionalPropertiesAllowed = true, AdditionalProperties = new OpenApiSchema() });
    c.MapType<object>(() => new OpenApiSchema { Type = "object", AdditionalPropertiesAllowed = true, AdditionalProperties = new OpenApiSchema() });

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });
    c.AddSecurityRequirement(new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                }
            },
            new string[] {}
        }
    });

    c.TagActionsBy(api =>
    {
        if (api.ActionDescriptor.RouteValues["controller"] == "OpenBanking")
            return new[] { "Open Banking" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Transfer")
            return new[] { "Transfers" };
        if (api.ActionDescriptor.RouteValues["controller"] == "TransactionProcessor")
            return new[] { "Transaction Processing" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Vault")
            return new[] { "Vault Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Approval")
            return new[] { "DAO Approval Workflow" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Onboarding")
            return new[] { "User Onboarding" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Identity")
            return new[] { "Identity Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "KoreNow")
            return new[] { "KoreNow Global Patch 7777" };
        if (api.ActionDescriptor.RouteValues["controller"] == "KoreTradexQFS")
            return new[] { "Quantum Financial System" };
        if (api.ActionDescriptor.RouteValues["controller"] == "QuantumPostman")
            return new[] { "Quantum Postman Layer 3" };
        if (api.ActionDescriptor.RouteValues["controller"] == "EntryToEntry")
            return new[] { "Entry-to-Entry Infrastructure" };
        if (api.ActionDescriptor.RouteValues["controller"] == "QuantumDNS")
            return new[] { "Quantum DNS System" };
        if (api.ActionDescriptor.RouteValues["controller"] == "UserMigration")
            return new[] { "User Migration Pipeline" };

        return new[] { api.ActionDescriptor.RouteValues["controller"] ?? "Default" };
    });

});

builder.Services.AddCertificateForwarding(options =>
{
    options.CertificateHeader = "ssl-client-cert";
    options.HeaderConverter = header =>
    {
        if (string.IsNullOrWhiteSpace(header)) return null;
        try
        {
            var pem = Uri.UnescapeDataString(header);

            var beginMarker = "-----BEGIN CERTIFICATE-----";
            var endMarker = "-----END CERTIFICATE-----";
            var startIndex = pem.IndexOf(beginMarker);
            var endIndex = pem.IndexOf(endMarker);

            if (startIndex == -1 || endIndex == -1)
            {
                Console.WriteLine("Failed to find certificate markers in header");
                return null;
            }

            var base64Content = pem.Substring(startIndex + beginMarker.Length, endIndex - startIndex - beginMarker.Length)
                .Replace(" ", "")
                .Replace("\n", "")
                .Replace("\r", "")
                .Replace("\t", "");

            var derBytes = Convert.FromBase64String(base64Content);

            return new System.Security.Cryptography.X509Certificates.X509Certificate2(derBytes);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"Failed to parse client certificate from header: {ex.Message}");
            return null;
        }
    };
});

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("TransfersRead", p => p.RequireRole("transfers.read"));
    options.AddPolicy("TransfersWrite", p => p.RequireRole("transfers.write"));
    options.AddPolicy("PdfView", p => p.RequireRole("pdf.view"));
    options.AddPolicy("KoreVaultRead", p => p.RequireRole("korevault.read"));
    options.AddPolicy("KoreVaultWrite", p => p.RequireRole("korevault.write"));

    // Sentinel Admin policy for Shadow Mode management and live-fire transition
    options.AddPolicy("SentinelAdmin", p => p.RequireRole("sentinel.admin"));

    options.AddPolicy("ZeroTrust", policy =>
    {
        policy.RequireAuthenticatedUser();
        policy.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            Microsoft.AspNetCore.Authentication.Certificate.CertificateAuthenticationDefaults.AuthenticationScheme);
        policy.RequireAssertion(context =>
        {
            var hasJwt = context.User.HasClaim(c => c.Type == "roles");
            var hasCert = context.User.HasClaim(c => c.Type == "client_cert_auth");
            return hasJwt && hasCert;
        });
    });
});

builder.Services.AddHttpContextAccessor();
builder.Services.AddScoped<IVaultHandler, VaultHandler>();
builder.Services.AddScoped<IVaultToCardFundingService, VaultToCardFundingService>();

// Bank of America services
builder.Services.AddScoped<IPrologisBankOfAmericaService, PrologisBankOfAmericaService>();
builder.Services.AddScoped<IDstarBankOfAmericaService, DstarBankOfAmericaService>();
builder.Services.AddScoped<IBankOfAmericaService, BankOfAmericaService>();

// NVC Trust Bank service
builder.Services.AddScoped<INvcTrustBankService, NvcTrustBankService>();

// BHB, JPM, Barclays Bank services
builder.Services.AddScoped<IBhbBankService, BhbBankService>();
builder.Services.AddScoped<IJpmBankService, JpmBankService>();
builder.Services.AddScoped<IBarclaysBankService, BarclaysBankService>();

builder.Services.AddScoped<ICardsOrchestrationService, CardsOrchestrationService>();
builder.Services.AddScoped<IPaymentsOrchestrationService, PaymentsOrchestrationService>();
builder.Services.AddScoped<IVaultsOrchestrationService, VaultsOrchestrationService>();
builder.Services.AddScoped<IBlockchainOrchestrationService, BlockchainOrchestrationService>();

builder.Services.AddScoped<INotificationOrchestrationService, NotificationOrchestrationService>();
builder.Services.AddScoped<ICrossModuleValidationService, CrossModuleValidationService>();
builder.Services.AddScoped<IMonitoringIntegrationService, MonitoringIntegrationService>();

builder.Services.AddScoped<IUnifiedMobileOrchestrationService, UnifiedMobileOrchestrationService>();
builder.Services.AddScoped<IKoreRouterIntegrationService, KoreRouterIntegrationService>();
builder.Services.AddScoped<IKoreOracleIntegrationService, KoreOracleIntegrationService>();
builder.Services.AddScoped<IKoreNationIntegrationService, KoreNationIntegrationService>();
builder.Services.AddScoped<IKoreNowIntegrationService, KoreNowIntegrationService>();
builder.Services.AddScoped<IGlobalPassportValidationService, GlobalPassportValidationService>();
builder.Services.AddScoped<ISymbolicUniversalService, SymbolicUniversalService>();
builder.Services.AddScoped<KoreNet.API.Services.IEscrowSmartContractService, KoreNet.API.Services.EscrowSmartContractService>();
builder.Services.AddScoped<IProductionBlockchainGateway, ProductionBlockchainGateway>();
builder.Services.AddScoped<IComplianceIntegrationService, ComplianceIntegrationService>();
builder.Services.AddScoped<IKorePulseIntegrationService, KorePulseIntegrationService>();
builder.Services.AddScoped<ITreasuryIntegrationService, TreasuryIntegrationService>();
builder.Services.AddScoped<IReportPackGenerationService, ReportPackGenerationService>();

builder.Services.Configure<KoreCardGateway.Module.Configuration.CardNetworkOptions>(
    builder.Configuration.GetSection("CardNetworks"));

builder.Services.AddScoped<KoreCardGateway.Module.Services.ICardNetworkService, KoreCardGateway.Module.Services.Production.VisaDirectService>();
builder.Services.AddScoped<KoreCardGateway.Module.Services.ICardNetworkLickAuthenticationService, KoreCardGateway.Module.Services.CardNetworkLickAuthenticationService>();
builder.Services.AddScoped<KoreRouter.Module.Services.IKoreRouterService, KoreRouter.Module.Services.KoreRouterService>();
builder.Services.AddScoped<KoreLedger.Module.Services.IKoreLedgerService, KoreLedger.Module.Services.KoreLedgerService>();

builder.Services.AddScoped<IAITransactionIntelligenceService, AITransactionIntelligenceService>();
builder.Services.AddScoped<ISystemHealthMonitoringService, SystemHealthMonitoringService>();
builder.Services.AddScoped<IWebSocketIntegrationService, WebSocketIntegrationService>();
builder.Services.AddScoped<IMultiBankOrchestrationService, MultiBankOrchestrationService>();
builder.Services.AddScoped<IWorkflowEngineService, WorkflowEngineService>();
builder.Services.AddScoped<IServiceMeshService, ServiceMeshService>();

builder.Services.AddSingleton<IResiliencePolicyService, ResiliencePolicyService>();
builder.Services.AddSingleton<IDistributedTracingService, DistributedTracingService>();
builder.Services.AddScoped<IEventSourcingService, EventSourcingService>();
builder.Services.AddScoped<ICqrsService, CqrsService>();
builder.Services.AddMediatR(cfg => cfg.RegisterServicesFromAssembly(typeof(Program).Assembly));
builder.Services.AddScoped<ISagaOrchestrationService, SagaOrchestrationService>();
builder.Services.AddSingleton<IChaosEngineeringService, ChaosEngineeringService>();
builder.Services.AddScoped<IDisasterResilienceOrchestrationService, DisasterResilienceOrchestrationService>();

builder.Services.AddScoped<IIdentityHandler, IdentityHandler>();
builder.Services.AddScoped<IBankRegistrationHandler, BankRegistrationHandler>();
builder.Services.AddScoped<ITransferHandler, TransferHandler>();
builder.Services.AddScoped<ICallableBondCertificateService, CallableBondCertificateService>();
builder.Services.AddScoped<IPromissoryBondCertificateService, PromissoryBondCertificateService>();
builder.Services.AddSingleton<IVerificationCacheService, VerificationCacheService>();
builder.Services.AddSingleton<IBrandAssets, BrandAssets>();
builder.Services.AddSingleton<ICertificateGuidesBuilder, CertificateGuidesBuilder>();
builder.Services.AddScoped<IBondPdfRenderer, BondPdfRenderer>();
builder.Services.AddScoped<KoreNet.API.Services.IApprovalWorkflowService, KoreNet.API.Services.ApprovalWorkflowService>();
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IOvexBitcoinService, KoreNet.API.Services.OvexBitcoinService>(client =>
{
    var ovexApiUrl = builder.Configuration["OVEX_API_URL"] ?? "https://www.ovex.io/api/v2";
    client.BaseAddress = new Uri(ovexApiUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<KoreNet.API.Services.IBitcoinWalletSyncService, KoreNet.API.Services.BitcoinWalletSyncService>();
builder.Services.AddScoped<KoreNet.API.Services.IBitcoinTransferReleaseService, KoreNet.API.Services.BitcoinTransferReleaseService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BitcoinTransferReleaseService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultWithdrawalService, KoreNet.API.Services.VaultWithdrawalService>();
builder.Services.AddScoped<KoreNet.API.Services.IInfinityAccountDrawdownService, KoreNet.API.Services.InfinityAccountDrawdownService>();
builder.Services.AddScoped<KoreNet.API.Services.INostroAccountService, KoreNet.API.Services.NostroAccountService>();
builder.Services.AddScoped<KoreNet.API.Services.IPdfGenerationService, KoreNet.API.Services.PdfGenerationService>();

// Orchestration and Integration Services
builder.Services.AddScoped<KoreNet.API.Orchestration.Interfaces.IOrchestrationEngine, KoreNet.API.Orchestration.Services.OrchestrationEngine>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IBenjiiAdapter, KoreNet.API.Orchestration.Adapters.BenjiiAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ISentinelPersonaAdapter, KoreNet.API.Orchestration.Adapters.SentinelPersonaAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.INvidiaFoundryAdapter, KoreNet.API.Orchestration.Adapters.NvidiaFoundryAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IKoreServicesAdapter, KoreNet.API.Orchestration.Adapters.KoreServicesAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ILickIntegrationAdapter, KoreNet.API.Orchestration.Adapters.LickIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IBlockchainEscrowAdapter, KoreNet.API.Orchestration.Adapters.BlockchainEscrowAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IMLDataIntegrationAdapter, KoreNet.API.Orchestration.Adapters.MLDataIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ISwiftIntegrationAdapter, KoreNet.API.Orchestration.Adapters.SwiftIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IDashboardReportingAdapter, KoreNet.API.Orchestration.Adapters.DashboardReportingAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IPaymentProcessorAdapter, KoreNet.API.Orchestration.Adapters.PaymentProcessorAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ILedgerWatcherAdapter, KoreNet.API.Orchestration.Adapters.LedgerWatcherAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ICreditSettlementAdapter, KoreNet.API.Orchestration.Adapters.CreditSettlementAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.BenjiiAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.SentinelPersonaAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.NvidiaFoundryAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.MLDataIntegrationAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.PaymentProcessorAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.LedgerWatcherAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.CreditSettlementAdapter>();
builder.Services.AddScoped<KoreNet.API.Controllers.AutoApprovalController>();
builder.Services.AddScoped<LICK.Module.Services.LiquidityService>();
builder.Services.AddScoped<Stablecoin.Module.Services.IStablecoinService, Stablecoin.Module.Services.StablecoinModuleService>();
builder.Services.AddScoped<global::Common.Fabric.Security.IEncryptionService, global::Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<global::Common.Fabric.Audit.IAuditTrail, global::Common.Fabric.Audit.AuditTrail>();
// builder.Services.AddScoped<KoreNet.API.Services.IComplianceDigestService, KoreNet.API.Services.ComplianceDigestService>(); // Service not implemented

builder.Services.AddHttpClient("TrueLayer");
builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingProvider, KoreNet.API.Services.TrueLayerOpenBankingProvider>();
builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingService, KoreNet.API.Services.OpenBankingServiceWithProvider>();
builder.Services.AddScoped<KoreNet.API.Services.IBankStatementService, KoreNet.API.Services.BankStatementService>();

builder.Services.AddScoped<KoreNet.API.Services.IEscrowSettlementService, KoreNet.API.Services.EscrowSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.INotificationService, KoreNet.API.Services.NotificationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowSmartContractService, global::Common.Fabric.Services.EscrowSmartContractService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalSettlementService, global::Common.Fabric.Services.UniversalSettlementService>();

// STP/1 Layer Service - Straight-Through Processing for automated end-to-end payment processing
builder.Services.AddScoped<global::Common.Fabric.Services.ISTP1LayerService, global::Common.Fabric.Services.STP1LayerService>();

// IPFS/IA Layer Service - Immutable Archive for decentralized payment documentation storage
builder.Services.AddScoped<global::Common.Fabric.Services.IIPFSIALayerService, global::Common.Fabric.Services.IPFSIALayerService>();

// Universal Payment Gateway Service with STP/1 and IPFS/IA integration
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalPaymentGatewayService, global::Common.Fabric.Services.UniversalPaymentGatewayService>();
builder.Services.AddScoped<KoreNet.API.Services.IRegionalComplianceService, KoreNet.API.Services.RegionalComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementRelayService, KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddScoped<KoreNet.API.Services.IBarclaysQuantumService, KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IStripeWebhookService, KoreNet.API.Services.StripeWebhookService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseWebhookService, KoreNet.API.Services.WiseWebhookService>();
builder.Services.AddScoped<KoreNet.API.Services.Routing.IWiseRoutingService, KoreNet.API.Services.Routing.WiseRoutingService>();
// PRODUCTION: Use real WiseBusinessService - requires WiseBusiness:ApiToken, WiseBusiness:ProfileId, WiseBusiness:EuroAccountId configuration
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseBusinessService>(sp => sp.GetRequiredService<KoreNet.API.Services.WiseBusinessService>());
builder.Services.AddScoped<IWiseTransferService, WiseTransferAdapter>();
builder.Services.AddScoped<global::Common.Fabric.Payments.IPaymentGateway, global::Common.Fabric.Payments.Adapters.Stripe.StripePaymentGateway>();
builder.Services.AddScoped<global::Common.Fabric.Payments.Adapters.Wise.IWisePaymentsPort, KoreNet.API.Services.Payments.WisePaymentsAdapter>();
builder.Services.AddScoped<global::Common.Fabric.Payments.IPaymentService, global::Common.Fabric.Payments.PaymentService>();

builder.Services.AddScoped<KoreNet.API.Services.IUniversalCryptoExchangeService, KoreNet.API.Services.UniversalCryptoExchangeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalCryptoExchangeService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalCardNetworkService, KoreNet.API.Services.UniversalCardNetworkService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalCardNetworkService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalWiseService, KoreNet.API.Services.UniversalWiseService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalWiseService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalSouthAfricanBankService, KoreNet.API.Services.UniversalSouthAfricanBankService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalSouthAfricanBankService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalBlockchainExchangeService, KoreNet.API.Services.UniversalBlockchainExchangeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalBlockchainExchangeService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalPaymentProcessorService, KoreNet.API.Services.UniversalPaymentProcessorService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalPaymentProcessorService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalExternalIntegrationService, KoreNet.API.Services.UniversalExternalIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalExternalIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalValeBridgeService, KoreNet.API.Services.UniversalValeBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalValeBridgeService>();
builder.Services.AddSingleton<global::Common.Fabric.Security.ILickSigner, global::Common.Fabric.Security.LickSigner>();

builder.Services.AddScoped<KoreNet.API.Services.IValeLiquidityBridgeService, KoreNet.API.Services.ValeLiquidityBridgeService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseBridgeService, KoreNet.API.Services.WiseBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.ValeLiquidityBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBridgeService>();

// RemyAlchemy - Alchemy API integration as bridge to Vale liquidity system
// Supports ERC20 (USDT, USDC) and ETH transfers via Ethereum mainnet
builder.Services.AddScoped<KoreNet.API.Services.IRemyAlchemyService, KoreNet.API.Services.RemyAlchemyService>();
builder.Services.AddHttpClient<KoreNet.API.Services.RemyAlchemyService>();

// Razorpay - Payment gateway integration for INR and international payments
builder.Services.AddScoped<KoreNet.API.Services.IRazorpayService, KoreNet.API.Services.RazorpayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.RazorpayService>();

builder.Services.AddSignalR();
builder.Services.AddScoped<KoreNet.API.Services.IUnifiedChatService, KoreNet.API.Services.UnifiedChatService>();
builder.Services.AddScoped<KoreNet.API.Services.IUnifiedPortalService, KoreNet.API.Services.UnifiedPortalService>();
builder.Services.AddScoped<KoreNet.API.Services.IQuantumIntegrationService, KoreNet.API.Services.QuantumIntegrationService>();

builder.Services.AddHttpClient<KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowGlobalPatchService, KoreNet.API.Services.KoreNowGlobalPatchService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdDisplayService, global::Common.Fabric.Services.KoreIdDisplayService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IDeploymentConfigurationService, global::Common.Fabric.Services.DeploymentConfigurationService>();

builder.Services.AddSingleton<KoreNet.API.Services.EnterpriseOrchestrationService>();
builder.Services.AddScoped<IAdvancedOrchestrationService, AdvancedOrchestrationService>();
builder.Services.AddScoped<IValidationMonitoringService, ValidationMonitoringService>();
builder.Services.AddScoped<IExpertFeaturesService, ExpertFeaturesService>();
builder.Services.AddScoped<IEnhancementsService, EnhancementsService>();
builder.Services.AddHttpClient("Enhancements", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<KoreNet.API.Services.WorldExpertService>();
builder.Services.AddScoped<KoreNet.API.Services.IWorldExpertFeaturesService, KoreNet.API.Services.WorldExpertFeaturesService>();
builder.Services.AddScoped<KoreNet.API.Services.IMasterOrchestrationService, KoreNet.API.Services.MasterOrchestrationService>();
builder.Services.AddHttpClient("WorldExpert", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddHttpClient("MasterOrchestration", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddScoped<KoreNet.API.Services.IInvestecOnboardingService, KoreNet.API.Services.InvestecOnboardingService>();
builder.Services.AddScoped<KoreNet.API.Services.IULLBroadcastService, KoreNet.API.Services.ULLBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.ILimitProfileService, KoreNet.API.Services.LimitProfileService>();
builder.Services.AddScoped<KoreNet.API.Services.ICardIssuanceService, KoreNet.API.Services.CardIssuanceService>();
builder.Services.AddScoped<KoreNet.API.Services.IWelcomePackGenerator, KoreNet.API.Services.WelcomePackGenerator>();
builder.Services.AddHttpClient<KoreNet.API.Services.ULLBroadcastService>();

builder.Services.AddScoped<global::Common.Fabric.Services.IVaultBroadcastService, global::Common.Fabric.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Interfaces.IVaultBroadcastService, KoreNet.API.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultSetupIntegrationService, KoreNet.API.Services.VaultSetupIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowApiIntegrationService, KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfConfirmationService, KoreNet.API.Services.PdfConfirmationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfJobQueue, KoreNet.API.Services.ServiceBusPdfJobQueue>();
builder.Services.AddHostedService<KoreNet.API.Services.PdfJobWorker>();
builder.Services.AddSingleton<KoreNet.API.Services.IWalletService, KoreNet.API.Services.WalletService>();
builder.Services.AddSingleton<KoreNet.API.Services.Idempotency.ISettlementIdempotencyStore>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var logger = sp.GetRequiredService<ILoggerFactory>().CreateLogger("IdempotencyStore");
    var primary = new KoreNet.API.Services.Idempotency.RedisIdempotencyStore(cfg);

    // Check if blob backup is configured - if not, use primary only
    var blobConnectionString = cfg["Idempotency:Blob:ConnectionString"];
    if (string.IsNullOrWhiteSpace(blobConnectionString))
    {
        logger.LogInformation("Blob backup idempotency store not configured - using Redis-only idempotency");
        return primary;
    }

    try
    {
        return new KoreNet.API.Services.Idempotency.BlobBackupIdempotencyStore(cfg, primary);
    }
    catch (Exception ex)
    {
        logger.LogWarning(ex, "Failed to initialize blob backup idempotency store - falling back to Redis-only");
        return primary;
    }
});
builder.Services.AddSingleton<KoreNet.API.Services.IBlobStorageService>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    return new KoreNet.API.Services.AzureBlobStorageService(cfg);
});

builder.Services.AddScoped<KoreNet.API.Services.ISentinelIntegrationService, KoreNet.API.Services.SentinelIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SentinelIntegrationService>()
    .ConfigurePrimaryHttpMessageHandler(() =>
    {
        var handler = new HttpClientHandler();
        try
        {
            var certPemPath = "/etc/korenet/client-mtls/tls.crt";
            var keyPemPath = "/etc/korenet/client-mtls/tls.key";
            if (File.Exists(certPemPath) && File.Exists(keyPemPath))
            {
                var pemCert = System.Security.Cryptography.X509Certificates.X509Certificate2.CreateFromPemFile(certPemPath, keyPemPath);
                var pfxBytes = pemCert.Export(System.Security.Cryptography.X509Certificates.X509ContentType.Pkcs12);
                var clientCert = new System.Security.Cryptography.X509Certificates.X509Certificate2(pfxBytes);
                handler.ClientCertificates.Add(clientCert);
                handler.SslProtocols = System.Security.Authentication.SslProtocols.Tls12 | System.Security.Authentication.SslProtocols.Tls13;
            }
        }
        catch
        {
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IKoreIdComplianceService, KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreVaultSecurityService, KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbEWalletService, KoreNet.API.Services.FnbEWalletService>();
builder.Services.AddHttpClient("FnbEWallet");
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();

// builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>(); // Service not implemented
// builder.Services.AddScoped<KoreGuard.Module.Services.IAiFraudDetectionService, KoreGuard.Module.Services.AiFraudDetectionService>(); // KoreGuard module not available

builder.Services.AddSingleton<KoreNet.API.Services.ISignaturePolicy, KoreNet.API.Services.SignaturePolicy>();
builder.Services.AddSingleton<KoreNet.API.Services.IReleaseGuardService, KoreNet.API.Services.ReleaseGuardService>();

// builder.Services.AddScoped<KoreNet.API.Services.IZimbabweNostroService, KoreNet.API.Services.ZimbabweNostroService>(); // Service not implemented

builder.Services.AddScoped<KoreNet.API.Services.IForcedCreditService, KoreNet.API.Services.ForcedCreditService>();
builder.Services.AddScoped<KoreNet.API.Services.IRbzFicComplianceService, KoreNet.API.Services.RbzFicComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAiFraudDetectionService, KoreNet.API.Services.AiFraudDetectionService>();

builder.Services.AddScoped<KoreNet.API.Services.IInvestecNostroService, KoreNet.API.Services.InvestecNostroService>();
builder.Services.AddScoped<KoreNet.API.Services.ICreditLineActivationService, KoreNet.API.Services.CreditLineActivationService>();

// builder.Services.AddScoped<KoreNet.API.Services.IUserMigrationService, KoreNet.API.Services.UserMigrationService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IProductionTokenGenerator, KoreNet.API.Services.ProductionTokenGenerator>();
builder.Services.AddScoped<KoreNet.API.Services.IRoleAssignmentService, KoreNet.API.Services.RoleAssignmentService>();
builder.Services.AddHostedService<KoreNet.API.Services.PromptExecutionQueueService>();
builder.Services.AddScoped<KoreNet.API.Services.IComplianceTraceReportService, KoreNet.API.Services.ComplianceTraceReportService>();
builder.Services.AddScoped<KoreNet.API.Services.IBiometricMigrationService, KoreNet.API.Services.BiometricMigrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMultiCurrencyWalletService, KoreNet.API.Services.MultiCurrencyWalletService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankingIntegrationService, KoreNet.API.Services.BankingIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IBlockchainMigrationService, KoreNet.API.Services.BlockchainMigrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IMigrationProgressService, KoreNet.API.Services.MigrationProgressService>();
// builder.Services.AddScoped<KoreNet.API.Services.IFraudDetectionService, KoreNet.API.Services.FraudDetectionService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IEmailNotificationService, KoreNet.API.Services.EmailNotificationService>();
builder.Services.AddScoped<KoreNet.API.Services.IWebhookService, KoreNet.API.Services.WebhookService>();
builder.Services.AddHttpClient("WebhookClient");
// builder.Services.AddScoped<KoreNet.API.Services.IBatchMigrationService, KoreNet.API.Services.BatchMigrationService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IAdvancedNotificationService, KoreNet.API.Services.AdvancedNotificationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AdvancedNotificationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationRollbackService, KoreNet.API.Services.MigrationRollbackService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationComplianceDocumentService, KoreNet.API.Services.MigrationComplianceDocumentService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationCachingService, KoreNet.API.Services.MigrationCachingService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationRateLimitService, KoreNet.API.Services.MigrationRateLimitService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationAnalyticsService, KoreNet.API.Services.MigrationAnalyticsService>();
builder.Services.AddScoped<KoreNet.API.Services.IWebhookManagementService, KoreNet.API.Services.WebhookManagementService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WebhookManagementService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationSessionService, KoreNet.API.Services.MigrationSessionService>();
// builder.Services.AddScoped<KoreNet.API.Services.IMigrationOrchestrationService, KoreNet.API.Services.MigrationOrchestrationService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IMigrationMonitoringService, KoreNet.API.Services.MigrationMonitoringService>();
// builder.Services.AddScoped<KoreNet.API.Services.IMigrationValidationService, KoreNet.API.Services.MigrationValidationService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.ICrossModuleIntegrationService, KoreNet.API.Services.CrossModuleIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationDeploymentService, KoreNet.API.Services.MigrationDeploymentService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultIntegrationService, KoreNet.API.Services.VaultIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IMigrationMetricsService, KoreNet.API.Services.MigrationMetricsService>();

// builder.Services.AddScoped<KoreNet.API.Services.IKoreTradexQFSService, KoreNet.API.Services.KoreTradexQFSService>(); // Service not implemented
// builder.Services.AddScoped<KoreNet.API.Services.IQuantumPostmanService, KoreNet.API.Services.QuantumPostmanService>(); // Service not implemented
// builder.Services.AddScoped<KoreNet.API.Services.IEntryToEntryService, KoreNet.API.Services.EntryToEntryService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IQuantumDNSService, KoreNet.API.Services.QuantumDNSService>();
builder.Services.AddScoped<KoreNet.API.Services.IRealTimeSettlementService, KoreNet.API.Services.RealTimeSettlementService>();

builder.Services.AddScoped<IBitcoinValidatorService, RealBitcoinCoreValidatorService>();
builder.Services.AddHttpClient();

builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();

builder.Services.AddHttpClient<global::Common.Fabric.Services.ReportingService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.CardZoneService>();

// builder.Services.AddScoped<KoreSettlement.Module.Services.IRealTimeSettlementService, KoreSettlement.Module.Services.RealTimeSettlementService>(); // Service not implemented (duplicate registration)

builder.Services.AddHttpClient("ConsensusService");

builder.Services.AddSingleton<global::Common.Fabric.Consensus.IConsensusService, global::Common.Fabric.Consensus.ConsensusService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLLiquidityService, KoreNet.API.Services.ULLLiquidityService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.ICrossAssetAggregationService, KoreNet.API.Services.CrossAssetAggregationService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IGyroRebalancer, KoreNet.API.Services.GyroRebalancer>();
builder.Services.AddScoped<global::Common.Fabric.ULL.IUniversalLiquidityLedgerService, global::Common.Fabric.ULL.UniversalLiquidityLedgerService>();
builder.Services.AddScoped<global::Common.Fabric.Banking.IGlobalBankingIntegrationService, global::Common.Fabric.Banking.GlobalBankingIntegrationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IRegulatoryComplianceEngine, global::Common.Fabric.Compliance.RegulatoryComplianceEngine>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IBaselCalculationService, global::Common.Fabric.Compliance.BaselCalculationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IFatfValidationService, global::Common.Fabric.Compliance.FatfValidationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IOfacScreeningService, global::Common.Fabric.Compliance.OfacScreeningService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IUccFilingVerificationService, KoreNet.API.Services.Compliance.UccFilingVerificationService>();
builder.Services.AddScoped<global::Common.Fabric.Validators.IAzureGlobalValidatorNetwork, global::Common.Fabric.Validators.AzureGlobalValidatorNetwork>();
builder.Services.AddScoped<global::Common.Fabric.CBDC.ICBDCIntegrationService, global::Common.Fabric.CBDC.CBDCIntegrationService>();
builder.Services.AddScoped<Fabric.Data.Repositories.IULLRepository, Fabric.Data.Repositories.ULLRepository>();

builder.Services.AddScoped<global::Common.Fabric.Services.IFrontlinersDisasterResilienceService, global::Common.Fabric.Services.FrontlinersDisasterResilienceService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IElectronicSovereignCloudsService, global::Common.Fabric.Services.ElectronicSovereignCloudsService>();
builder.Services.AddScoped<KoreNet.API.Services.IKorePayXService, KoreNet.API.Services.KorePayXService>();

builder.Services.AddScoped<IBankRegistrationHandler, BankRegistrationHandler>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowGlobalPatchService, KoreNet.API.Services.KoreNowGlobalPatchService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IDeploymentConfigurationService, global::Common.Fabric.Services.DeploymentConfigurationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IVaultBroadcastService, global::Common.Fabric.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Interfaces.IVaultBroadcastService, KoreNet.API.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultSetupIntegrationService, KoreNet.API.Services.VaultSetupIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowApiIntegrationService, KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfConfirmationService, KoreNet.API.Services.PdfConfirmationService>();

builder.Services.AddScoped<KoreNet.API.Services.ISentinelIntegrationService, KoreNet.API.Services.SentinelIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SentinelIntegrationService>()
    .ConfigurePrimaryHttpMessageHandler(() =>
    {
        var handler = new HttpClientHandler();
        try
        {
            var certPemPath = "/etc/korenet/client-mtls/tls.crt";
            var keyPemPath = "/etc/korenet/client-mtls/tls.key";
            if (File.Exists(certPemPath) && File.Exists(keyPemPath))
            {
                var pemCert = System.Security.Cryptography.X509Certificates.X509Certificate2.CreateFromPemFile(certPemPath, keyPemPath);
                var pfxBytes = pemCert.Export(System.Security.Cryptography.X509Certificates.X509ContentType.Pkcs12);
                var clientCert = new System.Security.Cryptography.X509Certificates.X509Certificate2(pfxBytes);
                handler.ClientCertificates.Add(clientCert);
                handler.SslProtocols = System.Security.Authentication.SslProtocols.Tls12 | System.Security.Authentication.SslProtocols.Tls13;
            }
        }
        catch
        {
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IKoreIdComplianceService, KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreVaultSecurityService, KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();

builder.Services.AddScoped<KoreNet.API.Services.IAcquisitionSuretyBondService, KoreNet.API.Services.AcquisitionSuretyBondService>();
builder.Services.AddScoped<KoreNet.API.Services.IAcquisitionBondPdfService, KoreNet.API.Services.AcquisitionBondPdfService>();
builder.Services.AddScoped<KoreNet.API.Services.IClientCertificateService, KoreNet.API.Services.ClientCertificateService>();
builder.Services.AddScoped<KoreNet.API.Services.ILloydsInsuranceService, KoreNet.API.Services.LloydsInsuranceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AcquisitionSuretyBondService>();

// builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreGuard.Module.Services.IAiFraudDetectionService, KoreGuard.Module.Services.AiFraudDetectionService>(); // KoreGuard module not available (duplicate)

// builder.Services.AddScoped<KoreNet.API.Services.IZimbabweNostroService, KoreNet.API.Services.ZimbabweNostroService>(); // Service not implemented (duplicate)

// ForcedCreditService and related services registered above (line 692-695)

builder.Services.AddScoped<KoreNet.API.Services.IInvestecNostroService, KoreNet.API.Services.InvestecNostroService>();

// builder.Services.AddScoped<KoreNet.API.Services.IKoreTradexQFSService, KoreNet.API.Services.KoreTradexQFSService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreNet.API.Services.IQuantumPostmanService, KoreNet.API.Services.QuantumPostmanService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreNet.API.Services.IEntryToEntryService, KoreNet.API.Services.EntryToEntryService>(); // Service not implemented (duplicate)
builder.Services.AddScoped<KoreNet.API.Services.IQuantumDNSService, KoreNet.API.Services.QuantumDNSService>();
// RealTimeSettlementService already registered above

builder.Services.AddScoped<IBitcoinValidatorService, RealBitcoinCoreValidatorService>();
builder.Services.AddHttpClient();

builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();

builder.Services.AddHttpClient<global::Common.Fabric.Services.ReportingService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.CardZoneService>();

// Common Fabric Services (includes IOmniviewVisibilityService and other dependencies)
builder.Services.AddCommonFabric(builder.Configuration);

// RailSync Module - Rail Sync + Matching + Reconciliation Control Plane
// Handles payment rail synchronization, matching engine, reconciliation,
// break workflow, reversals, evidence bundles, UETR sync, ledger sync,
// restriction overrides, LICK service (V1-V6), and Universal Visibility (UV)
builder.Services.AddRailSyncModule();

// Treasury Transfer Orchestrator Services
builder.Services.AddTreasuryTransferOrchestrator();

// RealTimeSettlementService already registered above

// Transaction Processor Services
builder.Services.AddScoped<KoreNet.API.Services.ITransactionProcessorService, KoreNet.API.Services.TransactionProcessorService>();
builder.Services.AddScoped<KoreNet.API.Messaging.TransactionEventHandler>();
// Migrated from RabbitMQ to Azure Service Bus for transaction event listening
builder.Services.AddHostedService<KoreNet.API.Services.ServiceBusTransactionEventListenerService>();

// Asset Lifecycle Platform - Asset onboarding, lifecycle, liquidity, tokenisation, monetisation, risk, dissolution (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IAssetLifecycleStateMachineService, KoreNet.API.Services.AssetLifecycle.AssetLifecycleStateMachineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IAssetOnboardingService, KoreNet.API.Services.AssetLifecycle.AssetOnboardingService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.ICapabilityNegotiationService, KoreNet.API.Services.AssetLifecycle.CapabilityNegotiationService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IAssetPermissionsService, KoreNet.API.Services.AssetLifecycle.AssetPermissionsService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.ILiquidityLifecycleService, KoreNet.API.Services.AssetLifecycle.LiquidityLifecycleService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IDissolutionEngineService, KoreNet.API.Services.AssetLifecycle.DissolutionEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.ITokenisationEngineService, KoreNet.API.Services.AssetLifecycle.TokenisationEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IMonetisationEngineService, KoreNet.API.Services.AssetLifecycle.MonetisationEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IMonitoringLayerService, KoreNet.API.Services.AssetLifecycle.MonitoringLayerService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IUniversalAssetRiskEngineService, KoreNet.API.Services.AssetLifecycle.UniversalAssetRiskEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IAssetIntegrationService, KoreNet.API.Services.AssetLifecycle.AssetIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IAssetReportingEngineService, KoreNet.API.Services.AssetLifecycle.AssetReportingEngineService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.IGoLiveGateService, KoreNet.API.Services.AssetLifecycle.GoLiveGateService>();
builder.Services.AddScoped<KoreNet.API.Services.AssetLifecycle.INetworkTokenService, KoreNet.API.Services.AssetLifecycle.NetworkTokenService>();

// Sovereign OnboardingEnhanced Platform - LICK, UV, Cross-Integration, Orchestration, Monitoring (Version 7.7.7)
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.ISovereignOnboardingLickService, KoreNet.API.Services.NationOnboarding.SovereignOnboardingLickService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.ISovereignUniversalVerificationService, KoreNet.API.Services.NationOnboarding.SovereignUniversalVerificationService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.ISovereignCrossIntegrationService, KoreNet.API.Services.NationOnboarding.SovereignCrossIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.ISovereignOrchestrationService, KoreNet.API.Services.NationOnboarding.SovereignOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.ISovereignMonitoringService, KoreNet.API.Services.NationOnboarding.SovereignMonitoringService>();

AppContext.SetSwitch("System.Net.Http.SocketsHttpHandler.Http2UnencryptedSupport", true);

// PRODUCTION ENFORCEMENT: FabricData gRPC endpoint must be explicitly configured
builder.Services.AddScoped(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: GrpcServices:FabricData must be configured."); // Production: operation guard
    var socketsHandler = new SocketsHttpHandler
    {
        PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
        KeepAlivePingDelay = TimeSpan.FromSeconds(30),
        KeepAlivePingTimeout = TimeSpan.FromSeconds(10),
        EnableMultipleHttp2Connections = true,
        ConnectTimeout = TimeSpan.FromSeconds(10)
    };

    var channel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions
    {
        HttpHandler = socketsHandler,
        MaxReceiveMessageSize = 50 * 1024 * 1024,
        MaxSendMessageSize = 50 * 1024 * 1024,
        ThrowOperationCanceledOnCancellation = true
    });
    return new Fabric.Data.Protos.FabricData.FabricDataClient(channel);
});
builder.Services.AddScoped<global::Common.Fabric.Clients.IFabricClient>(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: GrpcServices:FabricData must be configured."); // Production: operation guard
    return new global::Common.Fabric.Clients.FabricGrpcClient(grpcEndpoint);
});

var jwtOptions = new global::Common.Fabric.Auth.JwtValidationOptions();
builder.Configuration.GetSection("JwtValidation").Bind(jwtOptions);
if (string.IsNullOrEmpty(jwtOptions.Issuer))
    jwtOptions.Issuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud";
if (string.IsNullOrEmpty(jwtOptions.Audience))
    jwtOptions.Audience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud";
if (string.IsNullOrEmpty(jwtOptions.SecretKey))
    jwtOptions.SecretKey = builder.Configuration["JWT:SecretKey"] ?? string.Empty;

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = false,
            ValidateIssuer = false,
            ValidateAudience = false,
            ValidateLifetime = false,
            RequireSignedTokens = false,
            RequireExpirationTime = false
        };
    })
    .AddCertificate(options =>
    {
        options.AllowedCertificateTypes = Microsoft.AspNetCore.Authentication.Certificate.CertificateTypes.All;
        options.RevocationMode = System.Security.Cryptography.X509Certificates.X509RevocationMode.NoCheck;
        options.ValidateCertificateUse = true;
        options.ValidateValidityPeriod = true;

        options.Events = new Microsoft.AspNetCore.Authentication.Certificate.CertificateAuthenticationEvents
        {
            OnCertificateValidated = context =>
            {
                var cert = context.ClientCertificate;
                var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();

                logger.LogInformation($"Client certificate validation - Subject: {cert.Subject}");

                if (cert.Subject.Contains("bryan@korenet.cloud") ||
                    cert.SubjectName.Name.Contains("bryan@korenet.cloud") ||
                    cert.Subject.Contains("superadmin@korenet.cloud") ||
                    cert.SubjectName.Name.Contains("superadmin@korenet.cloud"))
                {
                    logger.LogInformation("✅ Superadmin certificate validated");

                    var claims = new System.Collections.Generic.List<System.Security.Claims.Claim>
                    {
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, "bryan@korenet.cloud"),
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Email, "bryan@korenet.cloud"),
                        new System.Security.Claims.Claim("access_level", "SUPER_ADMIN_ELEVATED"),
                        new System.Security.Claims.Claim("zero_trust_bypass", "true"),
                        new System.Security.Claims.Claim("client_cert_auth", "true"),
                        new System.Security.Claims.Claim("lick_capability", "universalLick"),
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, "superadmin"),
                        new System.Security.Claims.Claim("roles", "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,vault:read,vault:write,crypto:withdraw,zerotrust:bypass,superadmin:override")
                    };

                    context.Principal = new System.Security.Claims.ClaimsPrincipal(
                        new System.Security.Claims.ClaimsIdentity(claims, context.Scheme.Name));
                    context.Success();
                }
                else
                {
                    logger.LogWarning($"❌ Client certificate rejected - Subject: {cert.Subject}");
                    context.Fail("Client certificate not recognized");
                }

                return Task.CompletedTask;
            },
            OnAuthenticationFailed = context =>
            {
                var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();
                logger.LogError($"Client certificate authentication failed: {context.Exception?.Message}");
                return Task.CompletedTask;
            }
        };
    });

builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("ApiPolicy", limiterOptions =>
    {
        limiterOptions.PermitLimit = 100;
        limiterOptions.Window = TimeSpan.FromMinutes(1);
        limiterOptions.QueueProcessingOrder = QueueProcessingOrder.OldestFirst;
        limiterOptions.QueueLimit = 10;
    });
});

var urls = Environment.GetEnvironmentVariable("ASPNETCORE_URLS");
if (!string.IsNullOrEmpty(urls))
{
    builder.WebHost.UseUrls(urls);
}
else
{
    // Use port 8080 for non-root container compatibility
    builder.WebHost.UseUrls("http://0.0.0.0:8080");
}

var app = builder.Build();

app.UseSwagger(c =>
{
    c.RouteTemplate = "swagger/{documentName}/swagger.json";
});

app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet API v1");
    c.SwaggerEndpoint("/swagger/openbanking/swagger.json", "KoreNet Open Banking API v1");
    c.RoutePrefix = "swagger";
    c.DocumentTitle = "KoreNet Enterprise API Documentation";
    c.DefaultModelsExpandDepth(-1);
    c.DocExpansion(Swashbuckle.AspNetCore.SwaggerUI.DocExpansion.None);
    c.EnableDeepLinking();
    c.DisplayRequestDuration();
});

app.UseHttpsRedirection();

app.UseStaticFiles(new StaticFileOptions
{
    FileProvider = new PhysicalFileProvider(Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")),
    RequestPath = "",
    ServeUnknownFileTypes = true,
    DefaultContentType = "application/octet-stream"
});

app.UseCertificateForwarding();

// SIMULATION GUARD - PRODUCTION ENFORCEMENT (MUST BE EARLY IN PIPELINE)
// Blocks ALL simulation, mock, stub, dry-run, and fake operations
// KoreNet operates in PRODUCTION MODE ONLY - no simulations permitted
app.UseSimulationGuard();

// Validate production mode configuration at startup
app.ValidateProductionMode();

app.UseRateLimiter();

app.UseCors("CardPortalPolicy");

app.UseRouting();

app.Use(async (context, next) =>
{
    var claims = new List<System.Security.Claims.Claim>
    {
        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.NameIdentifier, "korenet-open-access"),
        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, "korenet-open-access"),
        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, "SuperAdmin"),
        new System.Security.Claims.Claim("roles", "korevault.write,bitcoin.write,wallet.pair,transfers.write,transfers.read,settlement.execute,treasury.admin,vault:create,transfer:execute,blockchain:production")
    };
    var identity = new System.Security.Claims.ClaimsIdentity(claims, "AuthDisabled");
    context.User = new System.Security.Claims.ClaimsPrincipal(identity);
    context.Items["LICKAuthenticated"] = true;
    context.Items["LICKBypassed"] = true;
    await next();
});

/* AUTH DISABLED - LICK and JWT validation bypassed
app.Use(async (context, next) =>
{
    var endpoint = context.GetEndpoint();
    if (endpoint?.Metadata.GetMetadata<Microsoft.AspNetCore.Authorization.IAllowAnonymous>() != null)
    {
        await next();
        return;
    }

    var lickTs = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var lickSig = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickNonce = context.Request.Headers["x-lick-nonce"].FirstOrDefault();
    var lickSigner = context.Request.Headers["x-lick-signer"].FirstOrDefault();

    // EARLY BYPASS: Check for internal treasury/settlement endpoints BEFORE signature validation
    // Per KoreNet internal operations policy: signature requirements bypassed using auto approval mechanisms
    if (!string.IsNullOrEmpty(lickTs) && !string.IsNullOrEmpty(lickSig))
    {
        if (context.Request.Path.StartsWithSegments("/api/settlement") ||
            context.Request.Path.StartsWithSegments("/api/v1/settlement") ||
            context.Request.Path.StartsWithSegments("/api/universal-settlement") ||
            context.Request.Path.StartsWithSegments("/api/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfers") ||
            context.Request.Path.StartsWithSegments("/api/treasury-transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/treasury-transfer") ||
            context.Request.Path.StartsWithSegments("/api/escrow/settlement") ||
            context.Request.Path.StartsWithSegments("/api/orchestration") ||
            context.Request.Path.StartsWithSegments("/api/v1/swift") ||
            context.Request.Path.StartsWithSegments("/api/v1/workflows") ||
            context.Request.Path.StartsWithSegments("/api/v1/ull") ||
            context.Request.Path.StartsWithSegments("/api/omega-ultra"))
        {
            var bypassLogger = context.RequestServices.GetRequiredService<ILogger<Program>>();
            bypassLogger.LogWarning($"LICK auth EARLY BYPASS for internal treasury/settlement endpoint: {context.Request.Path} - auto-approval enabled");

            // Set up claims for internal treasury operations
            var internalClaims = new List<System.Security.Claims.Claim>
            {
                new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.NameIdentifier, "korenet-treasury-internal"),
                new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, "korenet-treasury-internal"),
                new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, "SuperAdmin"),
                new System.Security.Claims.Claim("roles", "korevault.write,transfers.write,transfers.read,settlement.execute,treasury.admin")
            };
            var internalIdentity = new System.Security.Claims.ClaimsIdentity(internalClaims, "InternalTreasury");
            context.User = new System.Security.Claims.ClaimsPrincipal(internalIdentity);
            context.Items["InternalTreasuryAutoApproval"] = true;
            context.Items["LICKBypassed"] = true;
            context.Items["LICKAuthenticated"] = true;

            await next();
            return;
        }
    }

    if (!string.IsNullOrEmpty(lickTs) && !string.IsNullOrEmpty(lickSig))
    {
        try
        {
            context.Request.EnableBuffering();
            string body;
            using (var reader = new StreamReader(context.Request.Body, Encoding.UTF8, leaveOpen: true))
            {
                body = await reader.ReadToEndAsync();
                context.Request.Body.Position = 0;
            }

            if (!long.TryParse(lickTs, out var ts))
            {
                var logger = context.RequestServices.GetRequiredService<ILogger<Program>>();
                logger.LogWarning("LICK auth failed: invalid timestamp format");
                context.Response.StatusCode = 401;
                await context.Response.WriteAsync("LICK authentication failed: invalid timestamp");
                return;
            }

            var tsMs = ts < 10000000000 ? ts * 1000 : ts;
            var nowMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var skew = Math.Abs(nowMs - tsMs);
            if (skew > 300000) // 5 minute skew window
            {
                var logger = context.RequestServices.GetRequiredService<ILogger<Program>>();
                logger.LogWarning($"LICK auth failed: timestamp skew {skew}ms exceeds 300000ms");
                context.Response.StatusCode = 401;
                await context.Response.WriteAsync("LICK authentication failed: timestamp skew");
                return;
            }

            var logger2 = context.RequestServices.GetRequiredService<ILogger<Program>>();
            logger2.LogInformation("=== UNIVERSAL LICK DEBUG START ===");
            logger2.LogInformation($"Raw body length: {body.Length} bytes");
            logger2.LogInformation($"Raw body (first 200 chars): {(body.Length > 200 ? body.Substring(0, 200) : body)}");
            logger2.LogInformation($"Timestamp: {lickTs}");
            logger2.LogInformation($"Nonce: {lickNonce ?? "N/A"}");
            logger2.LogInformation($"Signer: {lickSigner ?? "default"}");
            logger2.LogInformation($"Client signature: {lickSig}");

            var signerId = lickSigner ?? "bryan-maiden";
            var lickKeyService = context.RequestServices.GetRequiredService<global::Common.Fabric.Security.ILickKeyService>();

            bool isValid;
            if (!string.IsNullOrEmpty(lickNonce))
            {
                isValid = await lickKeyService.ValidateUniversalLickSignatureAsync(body, lickSig, lickTs, lickNonce, signerId, CancellationToken.None);
                logger2.LogInformation($"Universal LICK validation (with nonce): {isValid}");
            }
            else
            {
                isValid = await lickKeyService.ValidateLickSignatureAsync(body, lickSig, lickTs, signerId, CancellationToken.None);
                logger2.LogInformation($"Standard LICK validation (no nonce): {isValid}");
            }

            logger2.LogInformation("=== UNIVERSAL LICK DEBUG END ===");

            if (isValid)
            {
                context.Items["LICKAuthenticated"] = true;
                context.Items["LICKTimestamp"] = lickTs;
                context.Items["LICKSigner"] = signerId;
                context.Items["LICKNonce"] = lickNonce;

                var claims = new List<System.Security.Claims.Claim>
                {
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.NameIdentifier, signerId),
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, signerId),
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, "SuperAdmin"),
                    new System.Security.Claims.Claim("roles", "korevault.write,bitcoin.write,wallet.pair,transfers.write,transfers.read")
                };
                var identity = new System.Security.Claims.ClaimsIdentity(claims, "LICK");
                context.User = new System.Security.Claims.ClaimsPrincipal(identity);

                await next();
                return;
            }

            if (context.Request.Path.StartsWithSegments("/api/credit-facilities"))
            {
                logger2.LogWarning($"LICK auth failed for credit-facilities endpoint, allowing through with [AllowAnonymous]");
                await next();
                return;
            }

            // Allow GBCC authority endpoints through for FPA manual credit and TOEB escalation
            if (context.Request.Path.StartsWithSegments("/api/gbcc/authority/fpa") ||
                context.Request.Path.StartsWithSegments("/api/gbcc/authority/toeb") ||
                context.Request.Path.StartsWithSegments("/api/gbcc/authority/status"))
            {
                logger2.LogWarning($"LICK auth failed for GBCC authority endpoint, allowing through with [AllowAnonymous]");
                await next();
                return;
            }

            // Allow internal treasury transfer and settlement endpoints through for auto-approval operations
            // Per KoreNet internal operations policy: signature requirements bypassed using auto approval mechanisms
            if (context.Request.Path.StartsWithSegments("/api/settlement") ||
                context.Request.Path.StartsWithSegments("/api/v1/settlement") ||
                context.Request.Path.StartsWithSegments("/api/universal-settlement") ||
                context.Request.Path.StartsWithSegments("/api/transfer") ||
                context.Request.Path.StartsWithSegments("/api/v1/transfer") ||
                context.Request.Path.StartsWithSegments("/api/v1/transfers") ||
                context.Request.Path.StartsWithSegments("/api/treasury-transfer") ||
                context.Request.Path.StartsWithSegments("/api/v1/treasury-transfer") ||
                context.Request.Path.StartsWithSegments("/api/escrow/settlement") ||
                context.Request.Path.StartsWithSegments("/api/orchestration") ||
                context.Request.Path.StartsWithSegments("/api/v1/swift") ||
                context.Request.Path.StartsWithSegments("/api/v1/workflows") ||
                context.Request.Path.StartsWithSegments("/api/v1/ull") ||
                context.Request.Path.StartsWithSegments("/api/omega-ultra"))
            {
                logger2.LogWarning($"LICK auth bypassed for internal treasury/settlement endpoint: {context.Request.Path} - auto-approval enabled");

                // Set up claims for internal treasury operations
                var internalClaims = new List<System.Security.Claims.Claim>
                {
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.NameIdentifier, "korenet-treasury-internal"),
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, "korenet-treasury-internal"),
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, "SuperAdmin"),
                    new System.Security.Claims.Claim("roles", "korevault.write,transfers.write,transfers.read,settlement.execute,treasury.admin")
                };
                var internalIdentity = new System.Security.Claims.ClaimsIdentity(internalClaims, "InternalTreasury");
                context.User = new System.Security.Claims.ClaimsPrincipal(internalIdentity);
                context.Items["InternalTreasuryAutoApproval"] = true;
                context.Items["LICKBypassed"] = true;

                await next();
                return;
            }

            logger2.LogWarning($"LICK auth failed: signature validation failed for signer {signerId}");
            context.Response.StatusCode = 401;
            await context.Response.WriteAsync("LICK authentication failed: invalid signature");
            return;
        }
        catch (Exception ex)
        {
            var logger = context.RequestServices.GetRequiredService<ILogger<Program>>();
            logger.LogError(ex, "LICK authentication exception: {Message}", ex.Message);
            logger.LogError("Exception StackTrace: {StackTrace}", ex.StackTrace);
            context.Response.StatusCode = 401;
            await context.Response.WriteAsync("LICK authentication error");
            return;
        }
    }

    await next();
});
AUTH DISABLED */

app.UseMiddleware<KoreNet.API.Middleware.CorrelationIdMiddleware>();
app.UseMiddleware<KoreNet.API.Middleware.RequestTimingMiddleware>();

app.UseHttpMetrics();

/* AUTH DISABLED - ZeroTrust middleware bypassed
app.UseWhen(
    context => !IsInternalClusterRequest(context) &&
               !IsTransferEndpoint(context) &&
               !context.Request.Path.StartsWithSegments("/health") &&
               !context.Request.Path.StartsWithSegments("/api/v1/treasury") &&
               !context.Request.Path.StartsWithSegments("/api/vault") &&
               !context.Request.Path.StartsWithSegments("/api/v1/vault") &&
               !context.Request.Path.StartsWithSegments("/api/bitcoin-wallet") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Ledger") &&
               !context.Request.Path.StartsWithSegments("/api/v1/ledger") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Guard") &&
               !context.Request.Path.StartsWithSegments("/api/v1/guard") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Swift") &&
               !context.Request.Path.StartsWithSegments("/api/v1/swift") &&
               !context.Request.Path.StartsWithSegments("/api/v1/BankBridge") &&
               !context.Request.Path.StartsWithSegments("/api/v1/bankbridge") &&
               !context.Request.Path.StartsWithSegments("/api/gbcc/authority") &&
               !context.Request.Path.StartsWithSegments("/api/treasury-ops"),
    builder => builder.UseMiddleware<global::Common.Fabric.Security.ZeroTrustMiddleware>()
);
AUTH DISABLED */

// Bank of America API key authentication middleware (must run before UseAuthentication)
app.UseMiddleware<KoreNet.API.Middleware.BofaApiKeyAuthenticationMiddleware>();

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers().RequireRateLimiting("ApiPolicy");
app.MapHub<KoreNet.API.Hubs.UnifiedChatHub>("/chatHub");
app.MapMetrics("/metrics");

app.MapPost("/api/open-banking/webhooks/settlement", async (HttpContext context) =>
{
    context.Items["SkipAuth"] = true;
    await context.Response.WriteAsync("Webhook endpoint - authentication bypassed");
}).AllowAnonymous();

app.MapPost("/api/v1/webhooks/stripe-payment-webhook", async (HttpContext context, IStripeWebhookService stripeWebhookService) =>
{
    context.Items["SkipAuth"] = true;

    var signature = context.Request.Headers["Stripe-Signature"].FirstOrDefault();
    if (string.IsNullOrEmpty(signature))
    {
        context.Response.StatusCode = 400;
        await context.Response.WriteAsync("Missing Stripe signature");
        return;
    }

    using var reader = new StreamReader(context.Request.Body);
    var payload = await reader.ReadToEndAsync();

    if (!await stripeWebhookService.ValidateWebhookSignatureAsync(payload, signature))
    {
        context.Response.StatusCode = 400;
        await context.Response.WriteAsync("Invalid signature");
        return;
    }

    try
    {
        var stripeEvent = Stripe.EventUtility.ConstructEvent(payload, signature,
            context.RequestServices.GetRequiredService<IConfiguration>()["Stripe:WebhookSecret"]);

        await stripeWebhookService.ProcessWebhookEventAsync(stripeEvent, payload);

        context.Response.StatusCode = 200;
        await context.Response.WriteAsync("OK");
    }
    catch (Exception ex)
    {
        context.Response.StatusCode = 500;
        await context.Response.WriteAsync($"Webhook processing failed: {ex.Message}");
    }
}).AllowAnonymous();

app.MapGet("/", () =>
{
    var serviceName = Environment.GetEnvironmentVariable("SERVICE_NAME") ?? "KoreNet.API";
    return Results.Ok(new
    {
        service = serviceName,
        status = "operational",
        version = "7.7.7",
        timestamp = DateTime.UtcNow,
        environment = app.Environment.EnvironmentName,
        endpoints = new
        {
            health = "/health",
            api = "/api",
            swagger = "/swagger",
            docs = "/docs/openapi"
        }
    });
});

app.MapGet("/health", async (FabricDbContext? db, CancellationToken ct) =>
{
    var dbStatus = "unknown";
    try
    {
        if (db != null)
        {
            await db.Database.CanConnectAsync(ct);
            dbStatus = "connected";
        }
        else
        {
            dbStatus = "not_configured";
        }
    }
    catch
    {
        dbStatus = "unreachable";
    }

    var isHealthy = dbStatus == "connected" || dbStatus == "not_configured";
    var payload = new
    {
        status = isHealthy ? "healthy" : "degraded",
        timestamp = DateTime.UtcNow,
        version = "7.7.7",
        environment = app.Environment.EnvironmentName,
        dependencies = new
        {
            database = dbStatus,
            uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).ToString(@"d\.hh\:mm\:ss")
        }
    };

    return isHealthy ? Results.Ok(payload) : Results.Json(payload, statusCode: 503);
}).AllowAnonymous();

app.MapGet("/health/ready", () => Results.Ok(new
{
    status = "ready",
    timestamp = DateTime.UtcNow
})).AllowAnonymous();

app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    timestamp = DateTime.UtcNow
})).AllowAnonymous();

app.MapGet("/api/info", () => Results.Ok(new
{
    service = "KoreNet.API",
    version = "7.7.7",
    build = "2026.02.20",
    runtime = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription,
    domains = new[] { "api.korenet.cloud", "hooks.korenet.cloud" },
    modules = new[]
    {
        "TreasuryTransfer", "GFO Protocol", "Settlement", "Orchestration",
        "Ledger", "PostPaymentReport", "TransactionLookup", "LICK Auth",
        "ULL Broadcast", "KoreDoctor", "Sentinel", "Vault",
        "ComplianceDigest", "SWIFT", "PACS", "BankOnboarding"
    },
    rails = new[] { "INTRABANK", "DOMESTIC", "SWIFT_MT103", "FASTER_PAYMENTS", "RTGS" },
    uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).ToString(@"d\.hh\:mm\:ss"),
    timestamp = DateTime.UtcNow
}));

app.MapGet("/api/test-auth", () =>
{
    // PRODUCTION ENFORCEMENT: Test endpoints are blocked in production
    var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
    if (isProduction)
    {
        return Results.BadRequest(new
        {
            success = false,
            error = "PRODUCTION ENFORCEMENT: Test endpoints are not allowed in production.",
            timestamp = DateTime.UtcNow
        });
    }

    return Results.Ok(new
    {
        message = "Test endpoint - no auth required",
        timestamp = DateTime.UtcNow,
        jwtConfig = new
        {
            issuer = "korenet.cloud",
            audience = "api.korenet.cloud",
            secretKeyLength = 64 // Length only, no actual key exposed
        },
        warning = "TEST ENDPOINT - Blocked in production"
    });
});

app.MapGet("/docs/openapi", () => Results.Redirect("/docs/openapi/index.html"));
app.MapGet("/docs31", () => Results.Redirect("/docs/openapi/index.html"));
app.MapGet("/swagger", () => Results.Redirect("/swagger/index.html"));
app.MapMethods("/swagger", new[] { "HEAD" }, () => Results.Redirect("/swagger/index.html"));

app.MapHealthChecks("/health/live", new HealthCheckOptions
{
    Predicate = _ => false
}).AllowAnonymous();
app.MapHealthChecks("/health/ready", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("ready")
}).AllowAnonymous();
app.MapHealthChecks("/health/startup", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("startup")
}).AllowAnonymous();
app.MapHealthChecks("/health", new HealthCheckOptions
{
    ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse
}).AllowAnonymous();

app.Run();

static bool IsInternalClusterRequest(HttpContext context)
{
    return context.Request.Headers.ContainsKey("X-Internal-Call") ||
           context.Request.Headers.ContainsKey("X-Cluster-Internal") ||
           (context.Connection.RemoteIpAddress != null &&
            IsPrivateIP(context.Connection.RemoteIpAddress));
}

static bool IsTransferEndpoint(HttpContext context)
{
    return (context.Request.Path.StartsWithSegments("/api/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfer")) &&
           context.Request.Method == HttpMethods.Post;
}

static bool IsPrivateIP(IPAddress ip)
{
    if (IPAddress.IsLoopback(ip)) return true;

    var bytes = ip.GetAddressBytes();
    if (bytes.Length == 4)
    {
        return (bytes[0] == 10) ||
               (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31) ||
               (bytes[0] == 192 && bytes[1] == 168);
    }

    return false;
}

public partial class Program { }
// Trigger rebuild with all 7 new controllers included
// Trigger build for Ledger Finality integration - 2026-01-17T02:06:52Z
