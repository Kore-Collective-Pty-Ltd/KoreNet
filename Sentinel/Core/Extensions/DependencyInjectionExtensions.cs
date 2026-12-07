using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Biometric = Sentinel.Core.Services.Biometric;
using Compliance = Sentinel.Core.Services.Compliance;
using Integration = Sentinel.Core.Services.Integration;
using Security = Sentinel.Core.Services.Security;
using Blockchain = Sentinel.Core.Services.Blockchain;
using SmartContract = Sentinel.Core.Services.SmartContract;
using Orchestration = Sentinel.Core.Services.Orchestration;
using Monitoring = Sentinel.Core.Services.Monitoring;
using Validation = Sentinel.Core.Services.Validation;
using Deployment = Sentinel.Core.Services.Deployment;
using OmniView = Sentinel.Core.Services.OmniView;
using WorldExpert = Sentinel.Core.Services.WorldExpert;
using Sovereign = Sentinel.Core.Services.Sovereign;
using Omega = Sentinel.Core.Services.Omega;
using Infinity = Sentinel.Core.Services.Infinity;

namespace Sentinel.Core.Extensions;

public static class DependencyInjectionExtensions
{
    public static IServiceCollection AddSentinelCore(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<SentinelConfig>(configuration.GetSection("Sentinel"));
        services.AddSingleton(provider => 
            configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig());

        services.AddHttpClient<SentinelTriggerProcessor>(client =>
        {
            var config = configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig();
            var endpoint = config.KoreNetApiEndpoint;
            if (!Uri.TryCreate(endpoint, UriKind.Absolute, out var uri))
                uri = new Uri("https://webhooksapi.azurewebsites.net");
            client.BaseAddress = uri;
            client.Timeout = TimeSpan.FromMinutes(2);
        });
        services.AddHttpClient<LICKValidationService>(client =>
        {
            var config = configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig();
            var lickUrl = config.LICKVerifyUrl;
            if (!Uri.TryCreate(lickUrl, UriKind.Absolute, out var lickUri))
                lickUri = new Uri("https://lick.korenet.cloud/verify");
            client.BaseAddress = lickUri;
        });

        services.AddScoped<SentinelTriggerProcessor>();
        services.AddScoped<ScriptRunnerService>();
        services.AddScoped<IVaultManagementService, VaultManagementService>();
        // Resolve the AddHttpClient-configured instance; a plain AddScoped here would
        // rebuild it with the default HttpClient, losing the LICK BaseAddress.
        services.AddScoped<ILICKValidationService>(sp => sp.GetRequiredService<LICKValidationService>());
        services.AddScoped<IKeyVaultService, KeyVaultService>();
        services.AddScoped<IHSMVaultService, HSMVaultService>();
        services.AddSingleton<IAuditLogService, AuditLogService>();
        services.AddScoped<IForceAccessService, ForceAccessService>();
        services.AddScoped<IInvisibleHandService, InvisibleHandService>();
        services.AddScoped<IMultiAgentOrchestrator, MultiAgentOrchestrator>();
        
        services.AddScoped<KoreAIChecker, KoreAICheckerImpl>();
        services.AddHttpClient<ISniffSniffDetector, SniffSniffDetector>(client =>
        {
            var config = configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig();
            var sniffEndpoint = !string.IsNullOrEmpty(config.SniffSniffEndpoint) ? config.SniffSniffEndpoint : Environment.GetEnvironmentVariable("SNIFF_SNIFF_ENDPOINT");
            if (!Uri.TryCreate(sniffEndpoint, UriKind.Absolute, out var sniffUri))
                sniffUri = new Uri("https://watchdog.korenet.cloud/sniff");
            client.BaseAddress = sniffUri;
        });
        
        services.AddScoped<IQuantumBarclaysService, QuantumBarclaysService>();
        services.AddScoped<IBarclaysQuantumService, BarclaysQuantumService>();
        services.AddScoped<ISmartContractBridgeService, SmartContractBridgeService>();
        services.AddScoped<IFamilyDirectorMonitoringService, FamilyDirectorMonitoringService>();
        services.AddScoped<IAlertTriggerMonitoringService, AlertTriggerMonitoringService>();
        services.AddScoped<IEmergencyPaymentService, EmergencyPaymentService>();
        services.AddScoped<IBondCallService, BondCallService>();
        services.AddScoped<ICardIssuanceService, CardIssuanceService>();
        services.AddScoped<IBondIssuanceService, BondIssuanceService>();
        services.AddScoped<IChainLaunchService, ChainLaunchService>();
        services.AddScoped<INowPaymentsService, NowPaymentsService>();
        services.AddScoped<IBlockchainFundingService, BlockchainFundingService>();
        services.AddScoped<IKCSASasginService, KCSASasginService>();
        services.AddScoped<IApiKeyManagementService, ApiKeyManagementService>();
        services.AddScoped<IIdentityManagementService, IdentityManagementService>();
        services.AddScoped<IBankOfAmericaService, BankOfAmericaService>();
        services.AddScoped<ICapitecService, CapitecService>();
        services.AddScoped<IPaymentRoutingService, PaymentRoutingService>();
        
        services.AddHttpClient<NowPaymentsService>(client =>
        {
            client.BaseAddress = new Uri("https://api.nowpayments.io");
        });
        services.AddHttpClient<BlockchainFundingService>();
        services.AddHttpClient<QuantumBarclaysService>(client =>
        {
            client.BaseAddress = new Uri("https://quantum-api.barclays.com");
        });
        services.AddHttpClient<BarclaysQuantumService>();
        services.AddHttpClient<SmartContractBridgeService>(client =>
        {
            client.BaseAddress = new Uri(Environment.GetEnvironmentVariable("BRIDGE_API_ENDPOINT") ?? "https://bridge-api.korenet.cloud");
        });
        services.AddHttpClient<KCSASasginService>();
        services.AddHttpClient<BankOfAmericaService>();
        services.AddHttpClient<CapitecService>();
        
        services.AddSingleton<IEnhancedKeyVaultMonitoringService, EnhancedKeyVaultMonitoringService>();
        services.TryAddSingleton<TokenCredential>(_ => new DefaultAzureCredential(
            new DefaultAzureCredentialOptions
            {
                ExcludeEnvironmentCredential = true,
                ExcludeSharedTokenCacheCredential = true,
                ExcludeVisualStudioCredential = true,
                ExcludeVisualStudioCodeCredential = true,
                ExcludeAzureCliCredential = true,
                ExcludeAzurePowerShellCredential = true,
                ExcludeAzureDeveloperCliCredential = true,
                ExcludeInteractiveBrowserCredential = true
            }));
        services.TryAddSingleton(provider =>
        {
            var keyVaultUrl = configuration["KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
            return new SecretClient(new Uri(keyVaultUrl), provider.GetRequiredService<TokenCredential>());
        });
        services.AddHttpClient<IDatabaseCredentialRotationProvider, ManagedIdentityDatabaseCredentialRotationProvider>();
        services.TryAddSingleton<AutomatedSecretRotationService>();
        services.TryAddSingleton<IAutomatedSecretRotationService>(provider =>
            provider.GetRequiredService<AutomatedSecretRotationService>());
        if (!string.IsNullOrWhiteSpace(configuration["DatabaseRotation:Endpoint"]) &&
            !string.IsNullOrWhiteSpace(configuration["DatabaseRotation:Audience"]))
        {
            services.AddHostedService(provider => provider.GetRequiredService<AutomatedSecretRotationService>());
        }
        
        services.AddScoped<IKeyVaultService, KeyVaultService>();
        services.AddScoped<IBarclaysPdfService, BarclaysPdfService>();

        services.AddScoped<IUserAccountService, UserAccountService>();
        services.AddScoped<IOvexApiService, OvexApiService>();
        services.AddHttpClient<OvexApiService>(client =>
        {
            client.BaseAddress = new Uri("https://www.ovex.io/api/v2");
            client.Timeout = TimeSpan.FromSeconds(30);
        });
        services.AddScoped<IBlockchainTransactionService, BlockchainTransactionService>();
        services.AddScoped<IVaultBankWithdrawalService, VaultBankWithdrawalService>();
        services.AddScoped<ILegalComplianceValidator, LegalComplianceValidator>();
        services.AddScoped<ICallableVaultService, CallableVaultService>();
        services.AddScoped<IHSBCDissolvedFundsService, HSBCDissolvedFundsService>();
        services.AddScoped<IPACSProcessingService, PACSProcessingService>();
        services.AddScoped<IKoreIDValidationService, KoreIDValidationService>();
        
        services.AddScoped<IKoreConXService, KoreConXService>();
        services.AddSingleton<DefraudSniffAI>();

        services.AddScoped<MASSOrchestrationService>();
        services.AddHttpClient<MASSOrchestrationService>();
        
        services.AddScoped<QuantumIntegrationService>();
        services.AddScoped<MASSAIDEService>();
        services.AddScoped<MASSSATService>();
        services.AddScoped<MASSKOREMUXService>();
        services.AddScoped<MASSFIATBRIDGEService>();
        services.AddHttpClient<QuantumIntegrationService>();
        services.AddHttpClient<MASSAIDEService>();
        services.AddHttpClient<MASSSATService>();
        services.AddHttpClient<MASSKOREMUXService>();
        services.AddHttpClient<MASSFIATBRIDGEService>();

        services.Configure<MASSConfiguration>(configuration.GetSection("MASS"));
        
        services.AddScoped<ISovereignBiometricService, SovereignBiometricService>();
        
        services.AddScoped<Biometric.IMultiModalBiometricService, Biometric.MultiModalBiometricService>();
        services.AddHttpClient<Biometric.MultiModalBiometricService>();
        
        services.AddScoped<Compliance.IComplianceIntegrationService, Compliance.ComplianceIntegrationService>();
        services.AddHttpClient<Compliance.ComplianceIntegrationService>();
        
        services.AddScoped<Integration.IKoreNetEcosystemService, Integration.KoreNetEcosystemService>();
        services.AddHttpClient<Integration.KoreNetEcosystemService>();
        
        services.AddScoped<Integration.IBankingIntegrationService, Integration.BankingIntegrationService>();
        services.AddHttpClient<Integration.BankingIntegrationService>();
        
        services.AddScoped<Sentinel.Core.Services.Security.IPrivacyPreservingService, Sentinel.Core.Services.Security.PrivacyPreservingService>();
        
        services.AddScoped<Blockchain.IBlockchainIntegrationService, Blockchain.BlockchainIntegrationService>();
        services.AddHttpClient<Blockchain.BlockchainIntegrationService>();
        
        services.AddScoped<SmartContract.ISmartContractComplianceService, SmartContract.SmartContractComplianceService>();
        services.AddHttpClient<SmartContract.SmartContractComplianceService>();
        
        services.AddScoped<Orchestration.IOrchestrationService, Orchestration.OrchestrationService>();
        services.AddScoped<Monitoring.IMonitoringService, Monitoring.MonitoringService>();
        services.AddScoped<Validation.IValidationService, Validation.ValidationService>();
        services.AddScoped<Integration.IMessageBrokerService, Integration.MessageBrokerService>();
        services.AddScoped<Integration.IEventStreamingService, Integration.EventStreamingService>();
        services.AddScoped<Integration.IServiceMeshService, Integration.ServiceMeshService>();
        services.AddScoped<Deployment.IDeploymentService, Deployment.DeploymentService>();

        // OmniView + GlobalAudit
        services.AddScoped<OmniView.IUniversalOmniViewService, OmniView.UniversalOmniViewService>();
        services.AddHttpClient<OmniView.UniversalOmniViewService>();
        services.AddScoped<OmniView.IGlobalAuditService, OmniView.GlobalAuditService>();
        services.AddHttpClient<OmniView.GlobalAuditService>();

        // WorldExpert + Fleet
        services.AddScoped<WorldExpert.IWorldExpertGrandmasterService, WorldExpert.WorldExpertGrandmasterService>();
        services.AddHttpClient<WorldExpert.WorldExpertGrandmasterService>();
        services.AddScoped<WorldExpert.IGrandmasterFleetService, WorldExpert.GrandmasterFleetService>();
        services.AddHttpClient<WorldExpert.GrandmasterFleetService>();

        // Quantum Passport + Sovereign Symbolic Engine
        services.AddScoped<Sovereign.IQuantumPassportService, Sovereign.QuantumPassportService>();
        services.AddHttpClient<Sovereign.QuantumPassportService>();
        services.AddScoped<Sovereign.ISovereignSymbolicEngine, Sovereign.SovereignSymbolicEngine>();
        services.AddHttpClient<Sovereign.SovereignSymbolicEngine>();

        // Omega Orchestrator + Infinity Engine + Prime + Ultra
        services.AddScoped<Omega.IOmegaOrchestratorService, Omega.OmegaOrchestratorService>();
        services.AddHttpClient<Omega.OmegaOrchestratorService>();
        services.AddScoped<Omega.IInfinityExecutionEngine, Omega.InfinityExecutionEngine>();
        services.AddHttpClient<Omega.InfinityExecutionEngine>();
        services.AddScoped<Omega.IPrimeSovereignAuthorityService, Omega.PrimeSovereignAuthorityService>();
        services.AddHttpClient<Omega.PrimeSovereignAuthorityService>();
        services.AddScoped<Omega.IUltraExecutionService, Omega.UltraExecutionService>();
        services.AddHttpClient<Omega.UltraExecutionService>();

        // Infinity Ledger + Oracle + Router
        services.AddScoped<Infinity.IInfinityLedgerService, Infinity.InfinityLedgerService>();
        services.AddHttpClient<Infinity.InfinityLedgerService>();
        services.AddScoped<Infinity.IUniversalOracleNetworkService, Infinity.UniversalOracleNetworkService>();
        services.AddHttpClient<Infinity.UniversalOracleNetworkService>();
        services.AddScoped<Infinity.IInfinityPaymentRouterService, Infinity.InfinityPaymentRouterService>();
        services.AddHttpClient<Infinity.InfinityPaymentRouterService>();

        return services;
    }
}

public class KoreAICheckerImpl : KoreAIChecker
{
    private readonly HttpClient _httpClient;
    private readonly SentinelConfig _config;

    public KoreAICheckerImpl(HttpClient httpClient, SentinelConfig config)
    {
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger)
    {
        var riskAssessment = await _httpClient.PostAsJsonAsync(
            $"{_config.WatchdogEndpoint}/assess", 
            new {
                trigger.Type,
                trigger.SignerId,
                PayloadType = trigger.Payload.ValueKind.ToString()
            });
        
        if (riskAssessment.IsSuccessStatusCode)
        {
            return await riskAssessment.Content.ReadFromJsonAsync<ApprovalResult>() 
                ?? new ApprovalResult { IsApproved = false, Reason = "Invalid response" };
        }

        return new ApprovalResult 
        { 
            IsApproved = false, 
            Reason = "Watchdog service unavailable",
            RiskScore = 1.0
        };
    }
}
