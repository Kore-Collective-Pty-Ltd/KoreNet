using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Connectors;

public class BankConnectorService : IBankConnectorService
{
    private readonly ILogger<BankConnectorService> _logger;
    private readonly IConfiguration _configuration;
    private readonly BankConnectorRegistry _connectorRegistry;
    private readonly HttpClient _httpClient;
    private readonly SecretClient _secretClient;
    private readonly Dictionary<string, BankConnectorCredentials> _credentialsCache = new();
    private readonly SemaphoreSlim _cacheSemaphore = new(1, 1);

    public BankConnectorService(
        ILogger<BankConnectorService> logger,
        IConfiguration configuration,
        IOptions<BankConnectorRegistry> connectorRegistry,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _connectorRegistry = connectorRegistry.Value;
        _httpClient = httpClientFactory.CreateClient("BankConnector");

        var keyVaultUri = configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
        _secretClient = new SecretClient(new Uri(keyVaultUri), global::Common.Fabric.Security.AzureCredentialFactory.Create());
    }

    public async Task<BankConnectorCredentials> GetCredentialsAsync(string bankName, CancellationToken cancellationToken = default)
    {
        await _cacheSemaphore.WaitAsync(cancellationToken);
        try
        {
            if (_credentialsCache.TryGetValue(bankName, out var cached) && 
                cached.TokenExpiresAt > DateTime.UtcNow.AddMinutes(5))
            {
                return cached;
            }

            var config = _connectorRegistry.Banks.FirstOrDefault(b => 
                b.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));

            if (config == null)
            {
                throw new InvalidOperationException($"No connector configuration found for bank: {bankName}");
            }

            var credentials = new BankConnectorCredentials
            {
                BankName = bankName,
                BaseUrl = await GetSecretValueAsync(config.BaseUrlSecretRef, cancellationToken),
                ClientId = await GetSecretValueAsync(config.Auth.ClientIdSecretRef, cancellationToken),
                ClientSecret = await GetSecretValueAsync(config.Auth.ClientSecretSecretRef, cancellationToken),
                TokenUrl = await GetSecretValueAsync(config.Auth.TokenUrlSecretRef, cancellationToken),
                Scopes = await GetSecretValueAsync(config.Auth.ScopesSecretRef, cancellationToken)
            };

            if (config.Auth.Mtls?.Enabled == true)
            {
                credentials.MtlsCertPem = await GetSecretValueAsync(config.Auth.Mtls.CertSecretRef, cancellationToken);
                credentials.MtlsKeyPem = await GetSecretValueAsync(config.Auth.Mtls.KeySecretRef, cancellationToken);
            }

            _credentialsCache[bankName] = credentials;
            _logger.LogInformation("Loaded credentials for bank {BankName}", bankName);
            return credentials;
        }
        finally
        {
            _cacheSemaphore.Release();
        }
    }

    private async Task<string> GetSecretValueAsync(string secretRef, CancellationToken cancellationToken)
    {
        if (string.IsNullOrEmpty(secretRef))
            return string.Empty; // Production: empty string return

        var secretName = secretRef.Replace("kv:", "");
        
        try
        {
            var secret = await _secretClient.GetSecretAsync(secretName, cancellationToken: cancellationToken);
            return secret.Value.Value;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to retrieve secret {SecretName}", secretName);
            return string.Empty; // Production: empty string return
        }
    }

    public async Task<string> GetAccessTokenAsync(string bankName, CancellationToken cancellationToken = default)
    {
        var credentials = await GetCredentialsAsync(bankName, cancellationToken);

        if (!string.IsNullOrEmpty(credentials.AccessToken) && 
            credentials.TokenExpiresAt > DateTime.UtcNow.AddMinutes(5))
        {
            return credentials.AccessToken;
        }

        _logger.LogInformation("Fetching new access token for bank {BankName}", bankName);

        var tokenRequest = new Dictionary<string, string>
        {
            { "grant_type", "client_credentials" },
            { "client_id", credentials.ClientId },
            { "client_secret", credentials.ClientSecret },
            { "scope", credentials.Scopes }
        };

        var response = await _httpClient.PostAsync(
            credentials.TokenUrl,
            new FormUrlEncodedContent(tokenRequest),
            cancellationToken);

        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(cancellationToken);
        var tokenResponse = JsonDocument.Parse(content);

        credentials.AccessToken = tokenResponse.RootElement.GetProperty("access_token").GetString();
        var expiresIn = tokenResponse.RootElement.GetProperty("expires_in").GetInt32();
        credentials.TokenExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn);

        _credentialsCache[bankName] = credentials;
        return credentials.AccessToken!;
    }

    public async Task<CapabilityProofArtifact> ProbeCapabilitiesAsync(string bankName, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Probing capabilities for bank {BankName}", bankName);

        var config = _connectorRegistry.Banks.FirstOrDefault(b => 
            b.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));

        if (config == null)
        {
            return new CapabilityProofArtifact
            {
                BankName = bankName,
                IsValid = false,
                FailureReason = "No connector configuration found"
            };
        }

        var proof = new CapabilityProofArtifact
        {
            BankName = bankName,
            ConnectorName = config.ConnectorName,
            ProofTimestamp = DateTime.UtcNow
        };

        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var introspection = new IntrospectionResult();

            if (!string.IsNullOrEmpty(config.CapabilityProbe.Whoami))
            {
                var whoamiResponse = await _httpClient.GetAsync(
                    credentials.BaseUrl + config.CapabilityProbe.Whoami, cancellationToken);
                
                if (whoamiResponse.IsSuccessStatusCode)
                {
                    var whoamiContent = await whoamiResponse.Content.ReadAsStringAsync(cancellationToken);
                    var whoami = JsonDocument.Parse(whoamiContent);
                    introspection.Identity = whoami.RootElement.TryGetProperty("identity", out var identity) 
                        ? identity.GetString() 
                        : whoami.RootElement.TryGetProperty("id", out var id) 
                            ? id.GetString() 
                            : null;
                }
            }

            if (!string.IsNullOrEmpty(config.CapabilityProbe.Scopes))
            {
                var scopesResponse = await _httpClient.GetAsync(
                    credentials.BaseUrl + config.CapabilityProbe.Scopes, cancellationToken);
                
                if (scopesResponse.IsSuccessStatusCode)
                {
                    var scopesContent = await scopesResponse.Content.ReadAsStringAsync(cancellationToken);
                    var scopes = JsonDocument.Parse(scopesContent);
                    if (scopes.RootElement.ValueKind == JsonValueKind.Array)
                    {
                        introspection.Scopes = scopes.RootElement.EnumerateArray()
                            .Select(s => s.GetString() ?? string.Empty)
                            .ToList();
                    }
                }
            }

            if (!string.IsNullOrEmpty(config.CapabilityProbe.Endpoints))
            {
                var endpointsResponse = await _httpClient.GetAsync(
                    credentials.BaseUrl + config.CapabilityProbe.Endpoints, cancellationToken);
                
                if (endpointsResponse.IsSuccessStatusCode)
                {
                    var endpointsContent = await endpointsResponse.Content.ReadAsStringAsync(cancellationToken);
                    var endpoints = JsonDocument.Parse(endpointsContent);
                    if (endpoints.RootElement.ValueKind == JsonValueKind.Array)
                    {
                        introspection.AvailableEndpoints = endpoints.RootElement.EnumerateArray()
                            .Select(e => e.GetString() ?? string.Empty)
                            .ToList();
                    }
                }
            }

            introspection.SupportsAccountOpening = introspection.AvailableEndpoints.Any(e => 
                e.Contains("account", StringComparison.OrdinalIgnoreCase) && 
                e.Contains("open", StringComparison.OrdinalIgnoreCase));
            
            introspection.SupportsStatements = introspection.AvailableEndpoints.Any(e => 
                e.Contains("statement", StringComparison.OrdinalIgnoreCase));
            
            introspection.SupportsBeneficiaries = introspection.AvailableEndpoints.Any(e => 
                e.Contains("beneficiar", StringComparison.OrdinalIgnoreCase));
            
            introspection.SupportsMandates = introspection.AvailableEndpoints.Any(e => 
                e.Contains("mandate", StringComparison.OrdinalIgnoreCase));
            
            introspection.SupportsFacilities = introspection.AvailableEndpoints.Any(e => 
                e.Contains("facilit", StringComparison.OrdinalIgnoreCase));

            proof.Introspection = introspection;
            proof.IsValid = true;

            var proofJson = JsonSerializer.Serialize(proof);
            using var sha256 = SHA256.Create();
            proof.Hash = Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(proofJson))).ToLowerInvariant();

            _logger.LogInformation("Capability proof complete for bank {BankName}: Valid={IsValid}", bankName, proof.IsValid);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to probe capabilities for bank {BankName}", bankName);
            proof.IsValid = false;
            proof.FailureReason = ex.Message;
        }

        return proof;
    }

    public async Task<ProfileLinkReport> LinkProfileAsync(string bankName, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Linking profile for bank {BankName}", bankName);

        var report = new ProfileLinkReport();

        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var profileResponse = await _httpClient.GetAsync(
                credentials.BaseUrl + "/customers/search?name=Kore%20Collective", cancellationToken);

            if (profileResponse.IsSuccessStatusCode)
            {
                var content = await profileResponse.Content.ReadAsStringAsync(cancellationToken);
                var profiles = JsonDocument.Parse(content);

                if (profiles.RootElement.ValueKind == JsonValueKind.Array && 
                    profiles.RootElement.GetArrayLength() > 0)
                {
                    var profile = profiles.RootElement[0];
                    report.ProfileFound = true;
                    report.CustomerId = profile.TryGetProperty("customerId", out var customerId) 
                        ? customerId.GetString() 
                        : null;
                    report.CIF = profile.TryGetProperty("cif", out var cif) 
                        ? cif.GetString() 
                        : null;

                    report.ExistingAccounts = await DiscoverAccountsAsync(bankName, cancellationToken);
                }
                else
                {
                    report.ProfileFound = false;
                    report.RequiresProfileCreation = true;
                }
            }
            else
            {
                report.ProfileFound = false;
                report.RequiresProfileCreation = true;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to link profile for bank {BankName}", bankName);
            report.ProfileFound = false;
            report.RequiresProfileCreation = true;
        }

        return report;
    }

    public async Task<List<ExistingAccount>> DiscoverAccountsAsync(string bankName, CancellationToken cancellationToken = default)
    {
        var accounts = new List<ExistingAccount>();

        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var config = _connectorRegistry.Banks.FirstOrDefault(b => 
                b.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));

            var accountsEndpoint = config?.CapabilityProbe.Accounts ?? "/accounts";
            var response = await _httpClient.GetAsync(credentials.BaseUrl + accountsEndpoint, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var accountsJson = JsonDocument.Parse(content);

                if (accountsJson.RootElement.ValueKind == JsonValueKind.Array)
                {
                    foreach (var account in accountsJson.RootElement.EnumerateArray())
                    {
                        accounts.Add(new ExistingAccount
                        {
                            AccountNumber = account.TryGetProperty("accountNumber", out var accNum) 
                                ? accNum.GetString() ?? string.Empty 
                                : string.Empty,
                            IBAN = account.TryGetProperty("iban", out var iban) 
                                ? iban.GetString() 
                                : null,
                            Currency = account.TryGetProperty("currency", out var currency) 
                                ? currency.GetString() ?? string.Empty 
                                : string.Empty,
                            Status = account.TryGetProperty("status", out var status) 
                                ? status.GetString() ?? string.Empty 
                                : string.Empty
                        });
                    }
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to discover accounts for bank {BankName}", bankName);
        }

        return accounts;
    }

    public async Task<BankConfirmation?> FetchStatementsAsync(string bankName, string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default)
    {
        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var config = _connectorRegistry.Banks.FirstOrDefault(b => 
                b.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));

            var statementsEndpoint = config?.CapabilityProbe.Statements ?? "/statements";
            var url = $"{credentials.BaseUrl}{statementsEndpoint}?accountNumber={accountNumber}&fromDate={fromDate:yyyy-MM-dd}&toDate={toDate:yyyy-MM-dd}";
            
            var response = await _httpClient.GetAsync(url, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                
                var confirmation = new BankConfirmation
                {
                    SourceType = EvidenceSourceType.OpenAPI_Response,
                    ReceivedAt = DateTime.UtcNow,
                    Provenance = $"Bank API: {bankName}"
                };

                using var sha256 = SHA256.Create();
                confirmation.RawEvidenceHash = Convert.ToHexString(
                    sha256.ComputeHash(Encoding.UTF8.GetBytes(content))).ToLowerInvariant();

                return confirmation;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fetch statements for bank {BankName}, account {AccountNumber}", 
                bankName, accountNumber);
        }

        return null;
    }

    public async Task<string?> SubmitAccountOpeningRequestAsync(string bankName, AccountOpeningRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var content = new StringContent(
                JsonSerializer.Serialize(request),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(
                credentials.BaseUrl + "/accounts/open",
                content,
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = JsonDocument.Parse(responseContent);
                
                return result.RootElement.TryGetProperty("requestId", out var requestId) 
                    ? requestId.GetString() 
                    : result.RootElement.TryGetProperty("id", out var id) 
                        ? id.GetString() 
                        : null;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to submit account opening request for bank {BankName}", bankName);
        }

        return null;
    }

    public async Task<string?> SubmitBeneficiaryAsync(string bankName, BeneficiarySchedule beneficiary, CancellationToken cancellationToken = default)
    {
        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

            var config = _connectorRegistry.Banks.FirstOrDefault(b => 
                b.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));

            var beneficiariesEndpoint = config?.CapabilityProbe.Beneficiaries ?? "/beneficiaries";

            var content = new StringContent(
                JsonSerializer.Serialize(beneficiary),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(
                credentials.BaseUrl + beneficiariesEndpoint,
                content,
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = JsonDocument.Parse(responseContent);
                
                return result.RootElement.TryGetProperty("beneficiaryId", out var beneficiaryId) 
                    ? beneficiaryId.GetString() 
                    : null;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to submit beneficiary for bank {BankName}", bankName);
        }

        return null;
    }

    public async Task<bool> ValidateConnectorAsync(string bankName, CancellationToken cancellationToken = default)
    {
        try
        {
            var credentials = await GetCredentialsAsync(bankName, cancellationToken);
            var accessToken = await GetAccessTokenAsync(bankName, cancellationToken);
            return !string.IsNullOrEmpty(accessToken);
        }
        catch
        {
            return false;
        }
    }
}
