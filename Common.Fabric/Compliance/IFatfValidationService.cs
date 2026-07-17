using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IFatfValidationService
    {
        Task<ThresholdCheckResult> CheckThresholdRequirementAsync(decimal amount, string currency, CancellationToken ct = default);
        Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default);
        Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default);
        Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default);
    }

    public class FatfValidationService : IFatfValidationService
    {
        private readonly ILogger<FatfValidationService> _logger;
        private readonly HttpClient _httpClient;

        public FatfValidationService(ILogger<FatfValidationService> logger, HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
        }

        public async Task<ThresholdCheckResult> CheckThresholdRequirementAsync(decimal amount, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking FATF threshold requirement for {Amount} {Currency}", amount, currency);
            
            var fatfEndpoint = Environment.GetEnvironmentVariable("FATF_COMPLIANCE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "FatfValidationService");
                
                var payload = new { amount, currency };
                var response = await _httpClient.PostAsJsonAsync($"{fatfEndpoint}/compliance/fatf/threshold-check", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ThresholdCheckResult>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogError("FATF threshold check returned {StatusCode} - compliance check cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"FATF threshold check failed with status {response.StatusCode}. Compliance checks must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "FATF threshold check failed - compliance check cannot be bypassed");
                throw new InvalidOperationException("FATF threshold check unavailable. Compliance checks must not be bypassed on failure.", ex);
            }
        }

        public async Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating FATF beneficiary data for {BeneficiaryName}", info?.Name);
            
            var fatfEndpoint = Environment.GetEnvironmentVariable("FATF_COMPLIANCE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "FatfValidationService");
                
                var response = await _httpClient.PostAsJsonAsync($"{fatfEndpoint}/compliance/fatf/beneficiary-validate", info, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<BeneficiaryValidationResult>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogError("FATF beneficiary validation returned {StatusCode} - validation cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"FATF beneficiary validation failed with status {response.StatusCode}. Validation must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "FATF beneficiary validation failed - validation cannot be bypassed");
                throw new InvalidOperationException("FATF beneficiary validation unavailable. Validation must not be bypassed on failure.", ex);
            }
        }

        public async Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating FATF originator data for {OriginatorName}", info?.Name);
            
            var fatfEndpoint = Environment.GetEnvironmentVariable("FATF_COMPLIANCE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "FatfValidationService");
                
                var response = await _httpClient.PostAsJsonAsync($"{fatfEndpoint}/compliance/fatf/originator-validate", info, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<OriginatorValidationResult>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogError("FATF originator validation returned {StatusCode} - validation cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"FATF originator validation failed with status {response.StatusCode}. Validation must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "FATF originator validation failed - validation cannot be bypassed");
                throw new InvalidOperationException("FATF originator validation unavailable. Validation must not be bypassed on failure.", ex);
            }
        }

        public async Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating zero-knowledge proof");
            
            var zkpEndpoint = Environment.GetEnvironmentVariable("ZKP_VALIDATION_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "FatfValidationService");
                
                var response = await _httpClient.PostAsJsonAsync($"{zkpEndpoint}/compliance/zkp/validate", data, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EncryptionValidationResult>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogError("ZKP validation returned {StatusCode} - validation cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"ZKP validation failed with status {response.StatusCode}. Validation must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "ZKP validation failed - validation cannot be bypassed");
                throw new InvalidOperationException("ZKP validation unavailable. Validation must not be bypassed on failure.", ex);
            }
        }
    }
}
