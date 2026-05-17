using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.Inbound.Module.Config;

/// <summary>
/// Configuration for Sentinel Inbound Non-Posted module.
/// All secrets loaded from Azure Key Vault: koreconfigsa
/// </summary>
public class SentinelInboundConfig
{
    public string KeyVaultUri { get; set; } = "https://koreconfigsa.vault.azure.net/";
    public string ServiceBusNamespace { get; set; } = "korenet";
    public string ServiceBusConnectionString { get; set; } = string.Empty;
    public string ConnectionString { get; set; } = string.Empty;
    public string StorageConnectionString { get; set; } = string.Empty;
    public string StorageContainerName { get; set; } = "sentinel-submissions";
    public string AppInsightsConnectionString { get; set; } = string.Empty;

    public SlaConfig Sla { get; set; } = new();
    public RoutingConfig Routing { get; set; } = new();
    public RegulatorConfig Regulator { get; set; } = new();
    public SubmissionConfig Submission { get; set; } = new();
    public EmailConfig Email { get; set; } = new();
}

public class SlaConfig
{
    public int TreasuryLargeValueMinutes { get; set; } = 60;
    public int SameBankTreasuryMinutes { get; set; } = 15;
    public int DefaultMinutes { get; set; } = 120;
    public int L2GracePeriodMinutes { get; set; } = 45;
}

public class RoutingConfig
{
    public string FnbPrimaryName { get; set; } = string.Empty;
    public string FnbPrimaryEmail { get; set; } = string.Empty;
    public string AbsaPrimaryName { get; set; } = string.Empty;
    public string AbsaPrimaryEmail { get; set; } = string.Empty;
    public string StandardBankPrimaryName { get; set; } = string.Empty;
    public string StandardBankPrimaryEmail { get; set; } = string.Empty;
    public string NedbankPrimaryName { get; set; } = string.Empty;
    public string NedbankPrimaryEmail { get; set; } = string.Empty;
    public string CapitecPrimaryName { get; set; } = string.Empty;
    public string CapitecPrimaryEmail { get; set; } = string.Empty;
    public string InvestecPrimaryName { get; set; } = string.Empty;
    public string InvestecPrimaryEmail { get; set; } = string.Empty;
    public string HsbcPrimaryName { get; set; } = string.Empty;
    public string HsbcPrimaryEmail { get; set; } = string.Empty;
    public string BarclaysPrimaryName { get; set; } = string.Empty;
    public string BarclaysPrimaryEmail { get; set; } = string.Empty;
    public string WellsFargoPrimaryName { get; set; } = string.Empty;
    public string WellsFargoPrimaryEmail { get; set; } = string.Empty;
    public string BoaPrimaryName { get; set; } = string.Empty;
    public string BoaPrimaryEmail { get; set; } = string.Empty;
    public string BnpParibasPrimaryName { get; set; } = string.Empty;
    public string BnpParibasPrimaryEmail { get; set; } = string.Empty;
    public string UbsPrimaryName { get; set; } = string.Empty;
    public string UbsPrimaryEmail { get; set; } = string.Empty;
    public string IngPrimaryName { get; set; } = string.Empty;
    public string IngPrimaryEmail { get; set; } = string.Empty;
    public string DeutschePrimaryName { get; set; } = string.Empty;
    public string DeutschePrimaryEmail { get; set; } = string.Empty;
    public string AbnAmroPrimaryName { get; set; } = string.Empty;
    public string AbnAmroPrimaryEmail { get; set; } = string.Empty;
    public string JpmPrimaryName { get; set; } = string.Empty;
    public string JpmPrimaryEmail { get; set; } = string.Empty;
    public string CitiPrimaryName { get; set; } = string.Empty;
    public string CitiPrimaryEmail { get; set; } = string.Empty;
    public string BniPrimaryName { get; set; } = string.Empty;
    public string BniPrimaryEmail { get; set; } = string.Empty;
    public string DefaultOpsEmail { get; set; } = string.Empty;
    public string DefaultComplianceEmail { get; set; } = string.Empty;
}

public class RegulatorConfig
{
    public string FnbRegulatorName { get; set; } = "South African Reserve Bank – Prudential Authority";
    public string FnbRegulatorFrameworks { get; set; } = "National Payment System Act; SARB Directives; PA Standards";
    public string AbsaRegulatorName { get; set; } = "South African Reserve Bank – Prudential Authority";
    public string AbsaRegulatorFrameworks { get; set; } = "National Payment System Act; SARB Directives; PA Standards";

    public string FnbRegulatorEmailTo { get; set; } = string.Empty;
    public string FnbRegulatorEmailCc { get; set; } = string.Empty;
    public string FnbRegulatorWebhookUrl { get; set; } = string.Empty;
    public string FnbRegulatorTicketUrl { get; set; } = string.Empty;

    public string AbsaRegulatorEmailTo { get; set; } = string.Empty;
    public string AbsaRegulatorEmailCc { get; set; } = string.Empty;
    public string AbsaRegulatorWebhookUrl { get; set; } = string.Empty;
    public string AbsaRegulatorTicketUrl { get; set; } = string.Empty;
}

public class SubmissionConfig
{
    public bool AutoSubmitEnabled { get; set; } = false;
    public string AutoSubmitMode { get; set; } = "PREPARE_ONLY";
    public bool RequireHumanAck { get; set; } = true;
    public string InternalOpsEmailTo { get; set; } = string.Empty;
    public string InternalComplianceEmailTo { get; set; } = string.Empty;
}

public class EmailConfig
{
    public string TenantId { get; set; } = string.Empty;
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string FromAddress { get; set; } = "acbops@korenet.cloud";
    public string FromName { get; set; } = "KoreNet Sentinel";
}

/// <summary>
/// Service to load configuration from Azure Key Vault.
/// </summary>
public interface ISentinelConfigService
{
    Task<SentinelInboundConfig> LoadConfigAsync();
    Task<string> GetSecretAsync(string secretName);
    Task RefreshConfigAsync();
    SentinelInboundConfig CurrentConfig { get; }
}

public class SentinelConfigService : ISentinelConfigService
{
    private readonly ILogger<SentinelConfigService> _logger;
    private readonly IConfiguration _configuration;
    private readonly SecretClient _secretClient;
    private SentinelInboundConfig _currentConfig;
    private DateTime _lastRefresh;
    private readonly TimeSpan _refreshInterval = TimeSpan.FromMinutes(5);

    private static readonly Dictionary<string, string> SecretMappings = new()
    {
        { "Sentinel_Routing_FNB_Name", nameof(RoutingConfig.FnbPrimaryName) },
        { "Sentinel_Routing_FNB_Email", nameof(RoutingConfig.FnbPrimaryEmail) },
        { "Sentinel_Routing_ABSA_Name", nameof(RoutingConfig.AbsaPrimaryName) },
        { "Sentinel_Routing_ABSA_Email", nameof(RoutingConfig.AbsaPrimaryEmail) },
        { "Sentinel_Routing_BNI_Name", nameof(RoutingConfig.BniPrimaryName) },
        { "Sentinel_Routing_BNI_Email", nameof(RoutingConfig.BniPrimaryEmail) },
        { "Sentinel_Routing_DefaultOps_Email", nameof(RoutingConfig.DefaultOpsEmail) },
        { "Sentinel_Routing_DefaultCompliance_Email", nameof(RoutingConfig.DefaultComplianceEmail) },
        { "Sentinel_Regulator_FNB_Name", nameof(RegulatorConfig.FnbRegulatorName) },
        { "Sentinel_Regulator_FNB_Frameworks", nameof(RegulatorConfig.FnbRegulatorFrameworks) },
        { "Sentinel_Regulator_ABSA_Name", nameof(RegulatorConfig.AbsaRegulatorName) },
        { "Sentinel_Regulator_ABSA_Frameworks", nameof(RegulatorConfig.AbsaRegulatorFrameworks) },
        { "Sentinel_Submit_FNB_RegulatorEmail_To", nameof(RegulatorConfig.FnbRegulatorEmailTo) },
        { "Sentinel_Submit_FNB_RegulatorEmail_Cc", nameof(RegulatorConfig.FnbRegulatorEmailCc) },
        { "Sentinel_Submit_FNB_RegulatorWebhook_Url", nameof(RegulatorConfig.FnbRegulatorWebhookUrl) },
        { "Sentinel_Submit_FNB_RegulatorTicket_Url", nameof(RegulatorConfig.FnbRegulatorTicketUrl) },
        { "Sentinel_Submit_ABSA_RegulatorEmail_To", nameof(RegulatorConfig.AbsaRegulatorEmailTo) },
        { "Sentinel_Submit_ABSA_RegulatorEmail_Cc", nameof(RegulatorConfig.AbsaRegulatorEmailCc) },
        { "Sentinel_Submit_ABSA_RegulatorWebhook_Url", nameof(RegulatorConfig.AbsaRegulatorWebhookUrl) },
        { "Sentinel_Submit_ABSA_RegulatorTicket_Url", nameof(RegulatorConfig.AbsaRegulatorTicketUrl) },
        { "Sentinel_AutoSubmit_Enabled", "AutoSubmitEnabled" },
        { "Sentinel_AutoSubmit_Mode", nameof(SubmissionConfig.AutoSubmitMode) },
        { "Sentinel_AutoSubmit_RequireHumanAck", "RequireHumanAck" },
        { "Sentinel_Submit_InternalOpsEmail_To", nameof(SubmissionConfig.InternalOpsEmailTo) },
        { "Sentinel_Submit_InternalComplianceEmail_To", nameof(SubmissionConfig.InternalComplianceEmailTo) },
    };

    public SentinelConfigService(ILogger<SentinelConfigService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        _currentConfig = new SentinelInboundConfig();

        var keyVaultUri = _configuration["KeyVault:Uri"] ?? "https://koreconfigsa.vault.azure.net/";
        _secretClient = new SecretClient(new Uri(keyVaultUri), new DefaultAzureCredential());
        _lastRefresh = DateTime.MinValue;
    }

    public SentinelInboundConfig CurrentConfig => _currentConfig;

    public async Task<SentinelInboundConfig> LoadConfigAsync()
    {
        if (DateTime.UtcNow - _lastRefresh < _refreshInterval && _lastRefresh != DateTime.MinValue)
        {
            return _currentConfig;
        }

        await RefreshConfigAsync();
        return _currentConfig;
    }

    public async Task RefreshConfigAsync()
    {
        _logger.LogInformation("Refreshing Sentinel configuration from Key Vault");

        try
        {
            var config = new SentinelInboundConfig
            {
                ServiceBusConnectionString = await GetSecretSafeAsync("ServiceBusConnectionString"),
                ConnectionString = await GetConnectionStringSecretAsync(),
                StorageConnectionString = await GetSecretSafeAsync("StorageConnectionString"),
                AppInsightsConnectionString = await GetSecretSafeAsync("AppInsightsConnectionString"),
            };

            config.Routing.FnbPrimaryName = await GetSecretSafeAsync("Sentinel_Routing_FNB_Name");
            config.Routing.FnbPrimaryEmail = await GetSecretSafeAsync("Sentinel_Routing_FNB_Email");
            config.Routing.AbsaPrimaryName = await GetSecretSafeAsync("Sentinel_Routing_ABSA_Name");
            config.Routing.AbsaPrimaryEmail = await GetSecretSafeAsync("Sentinel_Routing_ABSA_Email");
            config.Routing.BniPrimaryName = await GetSecretSafeAsync("Sentinel_Routing_BNI_Name");
            config.Routing.BniPrimaryEmail = await GetSecretSafeAsync("Sentinel_Routing_BNI_Email");
            config.Routing.DefaultOpsEmail = await GetSecretSafeAsync("Sentinel_Routing_DefaultOps_Email");
            config.Routing.DefaultComplianceEmail = await GetSecretSafeAsync("Sentinel_Routing_DefaultCompliance_Email");

            config.Regulator.FnbRegulatorName = await GetSecretSafeAsync("Sentinel_Regulator_FNB_Name") ?? config.Regulator.FnbRegulatorName;
            config.Regulator.FnbRegulatorFrameworks = await GetSecretSafeAsync("Sentinel_Regulator_FNB_Frameworks") ?? config.Regulator.FnbRegulatorFrameworks;
            config.Regulator.AbsaRegulatorName = await GetSecretSafeAsync("Sentinel_Regulator_ABSA_Name") ?? config.Regulator.AbsaRegulatorName;
            config.Regulator.AbsaRegulatorFrameworks = await GetSecretSafeAsync("Sentinel_Regulator_ABSA_Frameworks") ?? config.Regulator.AbsaRegulatorFrameworks;
            config.Regulator.FnbRegulatorEmailTo = await GetSecretSafeAsync("Sentinel_Submit_FNB_RegulatorEmail_To");
            config.Regulator.FnbRegulatorEmailCc = await GetSecretSafeAsync("Sentinel_Submit_FNB_RegulatorEmail_Cc");
            config.Regulator.FnbRegulatorWebhookUrl = await GetSecretSafeAsync("Sentinel_Submit_FNB_RegulatorWebhook_Url");
            config.Regulator.FnbRegulatorTicketUrl = await GetSecretSafeAsync("Sentinel_Submit_FNB_RegulatorTicket_Url");
            config.Regulator.AbsaRegulatorEmailTo = await GetSecretSafeAsync("Sentinel_Submit_ABSA_RegulatorEmail_To");
            config.Regulator.AbsaRegulatorEmailCc = await GetSecretSafeAsync("Sentinel_Submit_ABSA_RegulatorEmail_Cc");
            config.Regulator.AbsaRegulatorWebhookUrl = await GetSecretSafeAsync("Sentinel_Submit_ABSA_RegulatorWebhook_Url");
            config.Regulator.AbsaRegulatorTicketUrl = await GetSecretSafeAsync("Sentinel_Submit_ABSA_RegulatorTicket_Url");

            var autoSubmitEnabled = await GetSecretSafeAsync("Sentinel_AutoSubmit_Enabled");
            config.Submission.AutoSubmitEnabled = bool.TryParse(autoSubmitEnabled, out var enabled) && enabled;
            config.Submission.AutoSubmitMode = await GetSecretSafeAsync("Sentinel_AutoSubmit_Mode") ?? "PREPARE_ONLY";
            var requireHumanAck = await GetSecretSafeAsync("Sentinel_AutoSubmit_RequireHumanAck");
            config.Submission.RequireHumanAck = !bool.TryParse(requireHumanAck, out var ack) || ack;
            config.Submission.InternalOpsEmailTo = await GetSecretSafeAsync("Sentinel_Submit_InternalOpsEmail_To");
            config.Submission.InternalComplianceEmailTo = await GetSecretSafeAsync("Sentinel_Submit_InternalComplianceEmail_To");

            config.Email.TenantId = await GetSecretSafeFirstAsync("MicrosoftGraph-TenantId", "M365_TenantId");
            config.Email.ClientId = await GetSecretSafeFirstAsync("MicrosoftGraph-ClientId", "M365_ClientId");
            config.Email.ClientSecret = await GetSecretSafeFirstAsync("MicrosoftGraph-ClientSecret", "M365_ClientSecret");

            _currentConfig = config;
            _lastRefresh = DateTime.UtcNow;

            _logger.LogInformation("Sentinel configuration refreshed successfully");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to refresh Sentinel configuration from Key Vault");
            throw;
        }
    }

    public async Task<string> GetSecretAsync(string secretName)
    {
        try
        {
            var response = await _secretClient.GetSecretAsync(secretName);
            return response.Value.Value;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to get secret {SecretName}", secretName);
            throw;
        }
    }

    private async Task<string> GetSecretSafeAsync(string secretName)
    {
        try
        {
            var response = await _secretClient.GetSecretAsync(secretName);
            return response.Value.Value;
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Secret {SecretName} not found or inaccessible", secretName);
            return string.Empty;
        }
    }

    private async Task<string> GetSecretSafeFirstAsync(params string[] secretNames)
    {
        foreach (var secretName in secretNames)
        {
            var value = await GetSecretSafeAsync(secretName);
            if (!string.IsNullOrWhiteSpace(value))
                return value;
        }

        return string.Empty;
    }

    private async Task<string> GetConnectionStringSecretAsync()
    {
        var value = await GetSecretSafeAsync("ConnectionString");
        if (!string.IsNullOrEmpty(value))
            return value;

        return await GetSecretSafeAsync("SqlConnectionString");
    }
}
