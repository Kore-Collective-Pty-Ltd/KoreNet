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
using Microsoft.EntityFrameworkCore;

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
            client.BaseAddress = new Uri(config.KoreNetApiEndpoint ?? "https://webhooksapi.azurewebsites.net");
            client.Timeout = TimeSpan.FromMinutes(2);
        });
        services.AddHttpClient<LICKValidationService>(client =>
        {
            var config = configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig();
            client.BaseAddress = new Uri(config.LICKVerifyUrl);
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
            client.BaseAddress = new Uri(config.SniffSniffEndpoint ?? Environment.GetEnvironmentVariable("SNIFF_SNIFF_ENDPOINT") ?? "https://watchdog.korenet.cloud/sniff");
        });
        services.AddSingleton<ISniffSniffDetector, SniffSniffDetector>();
        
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
        services.AddScoped<ISentinelOperatorPruningService, SentinelOperatorPruningService>();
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
        // Rotation provider + service only resolve when DatabaseRotation is configured —
        // the provider constructor validates Endpoint/Audience eagerly and would otherwise
        // crash any host that resolves the service graph (typed HttpClient factory).
        if (!string.IsNullOrWhiteSpace(configuration["DatabaseRotation:Endpoint"]) &&
            !string.IsNullOrWhiteSpace(configuration["DatabaseRotation:Audience"]))
        {
            services.AddHttpClient<IDatabaseCredentialRotationProvider, ManagedIdentityDatabaseCredentialRotationProvider>();
            services.TryAddSingleton<AutomatedSecretRotationService>();
            services.TryAddSingleton<IAutomatedSecretRotationService>(provider =>
                provider.GetRequiredService<AutomatedSecretRotationService>());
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

        // Sentinel Live Monitor Services (per 06_Sentinel_Live_Monitor.txt blueprint)
        services.Configure<SentinelLiveMonitorConfig>(configuration.GetSection("SentinelLiveMonitor"));
        services.AddSingleton(provider =>
            configuration.GetSection("SentinelLiveMonitor").Get<SentinelLiveMonitorConfig>() ?? new SentinelLiveMonitorConfig());

        services.AddHttpClient<ISentinelLiveMonitorService, SentinelLiveMonitorService>(client =>
        {
            var config = configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig();
            client.BaseAddress = new Uri(config.LICKVerifyUrl ?? "https://watchdog.korenet.cloud/verify");
            client.Timeout = TimeSpan.FromSeconds(30);
        });

        services.AddScoped<ISentinelLiveMonitorService, SentinelLiveMonitorService>();
        services.AddScoped<ISentinelLiveMonitorPersistenceService, SentinelLiveMonitorPersistenceService>();
        services.AddHostedService<SentinelLiveMonitorBackgroundService>();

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
