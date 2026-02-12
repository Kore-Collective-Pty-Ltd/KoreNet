using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Service for integrating with Emirates Islamic Bank's CIF (Customer Information File) system
    /// to retrieve and validate Relationship Manager (RM) and Bank Officer (BO) information.
    /// </summary>
    public class EmiratesIslamicBankCifService
    {
        private readonly ILogger<EmiratesIslamicBankCifService> _logger;
        private readonly HttpClient _httpClient;
        private string _cifApiEndpoint = string.Empty;
        private string _cifApiKey = string.Empty;
        private string _flexcubeEndpoint = string.Empty;
        private string _flexcubeApiKey = string.Empty;

        // Known default/placeholder values that indicate incorrect mapping
        private static readonly string[] DefaultBranchCodes = { "999", "101" };
        private static readonly string[] PlaceholderRmNames = { "Digital Banking Team", "Relationship Manager", "RM Team" };
        private static readonly string[] PlaceholderBoNames = { "Branch Operations", "Bank Officer", "BO Team" };

        public EmiratesIslamicBankCifService(
            ILogger<EmiratesIslamicBankCifService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("EmiratesIslamicBank");
            
            // Load configuration from Azure Key Vault
            LoadConfiguration();
        }

        private void LoadConfiguration()
        {
            try
            {
                var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
                var client = new SecretClient(new Uri(keyVaultUrl), new DefaultAzureCredential());

                // Load CIF API configuration
                try
                {
                    var cifEndpointSecret = client.GetSecret("EIB-CIF-API-ENDPOINT");
                    _cifApiEndpoint = cifEndpointSecret.Value.Value;
                    
                    var cifApiKeySecret = client.GetSecret("EIB-CIF-API-KEY");
                    _cifApiKey = cifApiKeySecret.Value.Value;
                    
                    _logger.LogInformation("✓ Loaded Emirates Islamic Bank CIF API configuration from Azure Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning($"⚠ Could not load CIF API configuration from Key Vault: {ex.Message}");
                }

                // Load Flexcube API configuration
                try
                {
                    var flexcubeEndpointSecret = client.GetSecret("EIB-FLEXCUBE-ENDPOINT");
                    _flexcubeEndpoint = flexcubeEndpointSecret.Value.Value;
                    
                    var flexcubeApiKeySecret = client.GetSecret("EIB-FLEXCUBE-API-KEY");
                    _flexcubeApiKey = flexcubeApiKeySecret.Value.Value;
                    
                    _logger.LogInformation("✓ Loaded Emirates Islamic Bank Flexcube API configuration from Azure Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning($"⚠ Could not load Flexcube API configuration from Key Vault: {ex.Message}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError($"✗ Failed to connect to Azure Key Vault: {ex.Message}");
            }
        }

        /// <summary>
        /// Retrieves CIF information including RM/BO assignments for a given account number.
        /// </summary>
        public async Task<CifInformation> GetCifInformationAsync(string accountNumber)
        {
            _logger.LogInformation($"Querying CIF information for account: {accountNumber}");

            try
            {
                // Try Flexcube API first (authoritative source)
                var flexcubeResult = await QueryFlexcubeAsync(accountNumber);
                if (flexcubeResult != null)
                {
                    _logger.LogInformation($"✓ Retrieved CIF information from Flexcube for account {accountNumber}");
                    return flexcubeResult;
                }

                // Fall back to CIF API
                var cifResult = await QueryCifApiAsync(accountNumber);
                if (cifResult != null)
                {
                    _logger.LogInformation($"✓ Retrieved CIF information from CIF API for account {accountNumber}");
                    return cifResult;
                }

                _logger.LogWarning($"⚠ No CIF information found for account {accountNumber}");
                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError($"✗ Error retrieving CIF information for account {accountNumber}: {ex.Message}");
                throw;
            }
        }

        /// <summary>
        /// Queries the Flexcube/ICBS backend system for authoritative RM/BO codes.
        /// </summary>
        private async Task<CifInformation> QueryFlexcubeAsync(string accountNumber)
        {
            if (string.IsNullOrEmpty(_flexcubeEndpoint) || string.IsNullOrEmpty(_flexcubeApiKey))
            {
                _logger.LogWarning("Flexcube API not configured, skipping Flexcube query");
                return null;
            }

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, $"{_flexcubeEndpoint}/api/cif/query");
                request.Headers.Add("X-API-Key", _flexcubeApiKey);
                request.Headers.Add("X-Bank-Code", "MEBLAEADXXX");
                
                var payload = new
                {
                    accountNumber = accountNumber,
                    includeRmMapping = true,
                    includeBoMapping = true,
                    includeBranchDetails = true
                };
                
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var cifData = JsonSerializer.Deserialize<FlexcubeCifResponse>(content);
                    
                    return new CifInformation
                    {
                        AccountNumber = accountNumber,
                        CifNumber = cifData.CifNumber,
                        BranchCode = cifData.BranchCode,
                        BranchName = cifData.BranchName,
                        RmCode = cifData.RmCode,
                        RmName = cifData.RmName,
                        RmEmail = cifData.RmEmail,
                        RmPhone = cifData.RmPhone,
                        RmTitle = cifData.RmTitle,
                        RmDepartment = cifData.RmDepartment,
                        BoCode = cifData.BoCode,
                        BoName = cifData.BoName,
                        BoEmail = cifData.BoEmail,
                        BoPhone = cifData.BoPhone,
                        BoTitle = cifData.BoTitle,
                        BoDepartment = cifData.BoDepartment,
                        Source = "Flexcube/ICBS",
                        QueryTimestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogWarning($"Flexcube API returned status {response.StatusCode} for account {accountNumber}");
                    return null;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error querying Flexcube API: {ex.Message}");
                return null;
            }
        }

        /// <summary>
        /// Queries the CIF API for RM/BO information.
        /// </summary>
        private async Task<CifInformation> QueryCifApiAsync(string accountNumber)
        {
            if (string.IsNullOrEmpty(_cifApiEndpoint) || string.IsNullOrEmpty(_cifApiKey))
            {
                _logger.LogWarning("CIF API not configured, skipping CIF API query");
                return null;
            }

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Get, $"{_cifApiEndpoint}/api/accounts/{accountNumber}/cif");
                request.Headers.Add("Authorization", $"Bearer {_cifApiKey}");
                request.Headers.Add("X-Bank-Code", "MEBLAEADXXX");

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var cifData = JsonSerializer.Deserialize<CifApiResponse>(content);
                    
                    return new CifInformation
                    {
                        AccountNumber = accountNumber,
                        CifNumber = cifData.CifNumber,
                        BranchCode = cifData.BranchCode,
                        BranchName = cifData.BranchName,
                        RmCode = cifData.RelationshipManager?.Code,
                        RmName = cifData.RelationshipManager?.Name,
                        RmEmail = cifData.RelationshipManager?.Email,
                        RmPhone = cifData.RelationshipManager?.Phone,
                        RmTitle = cifData.RelationshipManager?.Title,
                        RmDepartment = cifData.RelationshipManager?.Department,
                        BoCode = cifData.BankOfficer?.Code,
                        BoName = cifData.BankOfficer?.Name,
                        BoEmail = cifData.BankOfficer?.Email,
                        BoPhone = cifData.BankOfficer?.Phone,
                        BoTitle = cifData.BankOfficer?.Title,
                        BoDepartment = cifData.BankOfficer?.Department,
                        Source = "CIF API",
                        QueryTimestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogWarning($"CIF API returned status {response.StatusCode} for account {accountNumber}");
                    return null;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error querying CIF API: {ex.Message}");
                return null;
            }
        }

        /// <summary>
        /// Validates CIF information to detect placeholder/default values that indicate incorrect mapping.
        /// </summary>
        public CifValidationResult ValidateCifInformation(CifInformation cifInfo)
        {
            if (cifInfo == null)
            {
                return new CifValidationResult
                {
                    IsValid = false,
                    ValidationErrors = new[] { "CIF information is null" },
                    RequiresCifRefresh = true
                };
            }

            var errors = new System.Collections.Generic.List<string>();
            var warnings = new System.Collections.Generic.List<string>();

            // Check branch code
            if (string.IsNullOrEmpty(cifInfo.BranchCode))
            {
                errors.Add("Branch code is missing");
            }
            else if (Array.Exists(DefaultBranchCodes, code => code == cifInfo.BranchCode))
            {
                warnings.Add($"Branch code {cifInfo.BranchCode} is a default/digital branch - may need reassignment");
            }

            // Check RM information
            if (string.IsNullOrEmpty(cifInfo.RmCode))
            {
                errors.Add("RM code is missing");
            }
            
            if (string.IsNullOrEmpty(cifInfo.RmName))
            {
                errors.Add("RM name is missing");
            }
            else if (Array.Exists(PlaceholderRmNames, name => cifInfo.RmName.Contains(name, StringComparison.OrdinalIgnoreCase)))
            {
                warnings.Add($"RM name '{cifInfo.RmName}' appears to be a placeholder");
            }

            if (string.IsNullOrEmpty(cifInfo.RmEmail))
            {
                warnings.Add("RM email is missing");
            }
            else if (cifInfo.RmEmail.Contains("@digital.", StringComparison.OrdinalIgnoreCase))
            {
                warnings.Add("RM email is from digital banking domain - may need reassignment");
            }

            // Check BO information
            if (string.IsNullOrEmpty(cifInfo.BoCode))
            {
                errors.Add("BO code is missing");
            }
            
            if (string.IsNullOrEmpty(cifInfo.BoName))
            {
                errors.Add("BO name is missing");
            }
            else if (Array.Exists(PlaceholderBoNames, name => cifInfo.BoName.Contains(name, StringComparison.OrdinalIgnoreCase)))
            {
                warnings.Add($"BO name '{cifInfo.BoName}' appears to be a placeholder");
            }

            bool isValid = errors.Count == 0;
            bool requiresCifRefresh = errors.Count > 0 || warnings.Count > 0;

            var result = new CifValidationResult
            {
                IsValid = isValid,
                ValidationErrors = errors.ToArray(),
                ValidationWarnings = warnings.ToArray(),
                RequiresCifRefresh = requiresCifRefresh,
                CifInformation = cifInfo
            };

            if (!isValid)
            {
                _logger.LogWarning($"CIF validation failed for account {cifInfo.AccountNumber}: {string.Join(", ", errors)}");
            }
            else if (warnings.Count > 0)
            {
                _logger.LogWarning($"CIF validation warnings for account {cifInfo.AccountNumber}: {string.Join(", ", warnings)}");
            }
            else
            {
                _logger.LogInformation($"✓ CIF validation passed for account {cifInfo.AccountNumber}");
            }

            return result;
        }

        /// <summary>
        /// Requests a CIF relationship refresh from the bank's RMS system.
        /// </summary>
        public async Task<CifRefreshResult> RequestCifRefreshAsync(string accountNumber, string cifNumber)
        {
            _logger.LogInformation($"Requesting CIF relationship refresh for account {accountNumber}, CIF {cifNumber}");

            if (string.IsNullOrEmpty(_cifApiEndpoint) || string.IsNullOrEmpty(_cifApiKey))
            {
                _logger.LogWarning("CIF API not configured, cannot request CIF refresh");
                return new CifRefreshResult
                {
                    Success = false,
                    Message = "CIF API not configured"
                };
            }

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, $"{_cifApiEndpoint}/api/cif/refresh");
                request.Headers.Add("Authorization", $"Bearer {_cifApiKey}");
                request.Headers.Add("X-Bank-Code", "MEBLAEADXXX");
                
                var payload = new
                {
                    cifNumber = cifNumber,
                    accountNumber = accountNumber,
                    refreshType = "CIF_LINK_REFRESH",
                    updateRmMapping = true,
                    updateBoMapping = true
                };
                
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var refreshResponse = JsonSerializer.Deserialize<CifRefreshApiResponse>(content);
                    
                    _logger.LogInformation($"✓ CIF refresh request submitted successfully. Ticket: {refreshResponse.TicketNumber}");
                    
                    return new CifRefreshResult
                    {
                        Success = true,
                        TicketNumber = refreshResponse.TicketNumber,
                        Message = refreshResponse.Message,
                        EstimatedCompletionTime = refreshResponse.EstimatedCompletionTime
                    };
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    _logger.LogError($"✗ CIF refresh request failed with status {response.StatusCode}: {errorContent}");
                    
                    return new CifRefreshResult
                    {
                        Success = false,
                        Message = $"API returned status {response.StatusCode}: {errorContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError($"✗ Error requesting CIF refresh: {ex.Message}");
                return new CifRefreshResult
                {
                    Success = false,
                    Message = $"Exception: {ex.Message}"
                };
            }
        }
    }

    #region Data Models

    public class CifInformation
    {
        public string AccountNumber { get; set; }
        public string CifNumber { get; set; }
        public string BranchCode { get; set; }
        public string BranchName { get; set; }
        
        // Relationship Manager
        public string RmCode { get; set; }
        public string RmName { get; set; }
        public string RmEmail { get; set; }
        public string RmPhone { get; set; }
        public string RmTitle { get; set; }
        public string RmDepartment { get; set; }
        
        // Bank Officer
        public string BoCode { get; set; }
        public string BoName { get; set; }
        public string BoEmail { get; set; }
        public string BoPhone { get; set; }
        public string BoTitle { get; set; }
        public string BoDepartment { get; set; }
        
        // Metadata
        public string Source { get; set; }
        public DateTime QueryTimestamp { get; set; }
    }

    public class CifValidationResult
    {
        public bool IsValid { get; set; }
        public string[] ValidationErrors { get; set; }
        public string[] ValidationWarnings { get; set; }
        public bool RequiresCifRefresh { get; set; }
        public CifInformation CifInformation { get; set; }
    }

    public class CifRefreshResult
    {
        public bool Success { get; set; }
        public string TicketNumber { get; set; }
        public string Message { get; set; }
        public DateTime? EstimatedCompletionTime { get; set; }
    }

    // API Response Models
    internal class FlexcubeCifResponse
    {
        public string CifNumber { get; set; }
        public string BranchCode { get; set; }
        public string BranchName { get; set; }
        public string RmCode { get; set; }
        public string RmName { get; set; }
        public string RmEmail { get; set; }
        public string RmPhone { get; set; }
        public string RmTitle { get; set; }
        public string RmDepartment { get; set; }
        public string BoCode { get; set; }
        public string BoName { get; set; }
        public string BoEmail { get; set; }
        public string BoPhone { get; set; }
        public string BoTitle { get; set; }
        public string BoDepartment { get; set; }
    }

    internal class CifApiResponse
    {
        public string CifNumber { get; set; }
        public string BranchCode { get; set; }
        public string BranchName { get; set; }
        public CifContactInfo RelationshipManager { get; set; }
        public CifContactInfo BankOfficer { get; set; }
    }

    internal class CifContactInfo
    {
        public string Code { get; set; }
        public string Name { get; set; }
        public string Email { get; set; }
        public string Phone { get; set; }
        public string Title { get; set; }
        public string Department { get; set; }
    }

    internal class CifRefreshApiResponse
    {
        public string TicketNumber { get; set; }
        public string Message { get; set; }
        public DateTime? EstimatedCompletionTime { get; set; }
    }

    #endregion
}
