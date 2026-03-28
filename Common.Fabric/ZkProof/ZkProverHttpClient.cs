using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.ZkProof
{
    /// <summary>
    /// HTTP client implementation for external ZK-SNARK prover service
    /// Connects to production ZK prover infrastructure for Groth16 proof generation
    /// Uses arkworks/gnark-compatible proof format on BN254 curve
    /// </summary>
    public class ZkProverHttpClient : IZkProverClient
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<ZkProverHttpClient> _logger;
        private readonly string _baseUrl;
        private readonly string _apiKey;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            PropertyNameCaseInsensitive = true
        };

        public ZkProverHttpClient(
            HttpClient httpClient,
            ILogger<ZkProverHttpClient> logger,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _baseUrl = configuration["ZkProver:BaseUrl"] ?? "https://zkprover.korenet.cloud";
            _apiKey = configuration["ZkProver:ApiKey"] ?? string.Empty;

            _httpClient.BaseAddress = new Uri(_baseUrl);
            if (!string.IsNullOrEmpty(_apiKey))
            {
                _httpClient.DefaultRequestHeaders.Add("X-API-Key", _apiKey);
            }
            _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Client", "zk-snark-proof/v77777.7.7");
            _httpClient.Timeout = TimeSpan.FromMinutes(5); // ZK proofs can take time
        }

        public async Task<ZkProverProofResult> GenerateGroth16ProofAsync(ZkProverRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating Groth16 proof for circuit {CircuitType}", request.CircuitType);
                var startTime = DateTime.UtcNow;

                var response = await _httpClient.PostAsJsonAsync("/api/v1/proofs/generate", request, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("ZK Prover API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new ZkProverProofResult
                    {
                        Success = false,
                        ErrorMessage = $"ZK Prover API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<ZkProverProofResult>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.GenerationTimeMs = (long)(DateTime.UtcNow - startTime).TotalMilliseconds;
                }
                
                _logger.LogInformation("Groth16 proof generated in {TimeMs}ms", result?.GenerationTimeMs);
                return result ?? new ZkProverProofResult { Success = false, ErrorMessage = "Empty response from ZK Prover" };
            }
            catch (TaskCanceledException ex) when (ex.InnerException is TimeoutException)
            {
                _logger.LogError(ex, "Timeout generating Groth16 proof for circuit {CircuitType}", request.CircuitType);
                return new ZkProverProofResult
                {
                    Success = false,
                    ErrorMessage = "Proof generation timed out"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating Groth16 proof for circuit {CircuitType}", request.CircuitType);
                return new ZkProverProofResult
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<ZkProverVerificationResult> VerifyGroth16ProofAsync(ZkProverVerificationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying Groth16 proof with protocol {Protocol}", request.Protocol);
                var startTime = DateTime.UtcNow;

                var response = await _httpClient.PostAsJsonAsync("/api/v1/proofs/verify", request, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("ZK Prover API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new ZkProverVerificationResult
                    {
                        Success = false,
                        ErrorMessage = $"ZK Prover API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<ZkProverVerificationResult>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                    result.VerificationTimeMs = (long)(DateTime.UtcNow - startTime).TotalMilliseconds;
                }
                
                _logger.LogInformation("Groth16 proof verification completed: {IsValid}", result?.IsValid);
                return result ?? new ZkProverVerificationResult { Success = false, ErrorMessage = "Empty response from ZK Prover" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying Groth16 proof");
                return new ZkProverVerificationResult
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<ZkProverProofResult> GenerateComplianceProofAsync(ZkComplianceProverRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating compliance proof for jurisdiction {JurisdictionCode}", request.JurisdictionCode);

                var proverRequest = new ZkProverRequest
                {
                    CircuitType = "compliance_v1",
                    PublicInputs = new Dictionary<string, string>
                    {
                        ["jurisdiction_code"] = request.JurisdictionCode,
                        ["compliance_rules_hash"] = request.ComplianceRulesHash
                    },
                    PrivateInputs = new Dictionary<string, string>
                    {
                        ["transaction_hash"] = request.TransactionHash,
                        ["compliance_checks"] = string.Join(",", request.ComplianceChecks),
                        ["all_checks_passed"] = request.AllChecksPassed.ToString()
                    }
                };

                return await GenerateGroth16ProofAsync(proverRequest, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating compliance proof for jurisdiction {JurisdictionCode}", request.JurisdictionCode);
                return new ZkProverProofResult
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<ZkProverProofResult> GenerateReserveProofAsync(ZkReserveProverRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating reserve proof for custodian {CustodianId}", request.CustodianId);

                var proverRequest = new ZkProverRequest
                {
                    CircuitType = "reserve_v1",
                    PublicInputs = new Dictionary<string, string>
                    {
                        ["reserve_balance_hash"] = request.ReserveBalanceHash,
                        ["threshold_hash"] = request.ThresholdHash,
                        ["asset_type"] = request.AssetType
                    },
                    PrivateInputs = new Dictionary<string, string>
                    {
                        ["custodian_id"] = request.CustodianId,
                        ["meets_threshold"] = request.MeetsThreshold.ToString()
                    }
                };

                return await GenerateGroth16ProofAsync(proverRequest, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating reserve proof for custodian {CustodianId}", request.CustodianId);
                return new ZkProverProofResult
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<ZkProverProofResult> AggregateProofsAsync(ZkAggregationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Aggregating {Count} proofs", request.ProofIds.Count);

                var response = await _httpClient.PostAsJsonAsync("/api/v1/proofs/aggregate", request, JsonOptions, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("ZK Prover API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new ZkProverProofResult
                    {
                        Success = false,
                        ErrorMessage = $"ZK Prover API returned {response.StatusCode}: {errorContent}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<ZkProverProofResult>(JsonOptions, ct);
                if (result != null)
                {
                    result.Success = true;
                }
                return result ?? new ZkProverProofResult { Success = false, ErrorMessage = "Empty response from ZK Prover" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error aggregating proofs");
                return new ZkProverProofResult
                {
                    Success = false,
                    ErrorMessage = $"Error: {ex.Message}"
                };
            }
        }

        public async Task<ZkProverHealthResult> CheckHealthAsync(CancellationToken ct = default)
        {
            try
            {
                var response = await _httpClient.GetAsync("/health", ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    return new ZkProverHealthResult
                    {
                        IsHealthy = false,
                        Status = $"Unhealthy: {response.StatusCode}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<ZkProverHealthResult>(JsonOptions, ct);
                return result ?? new ZkProverHealthResult { IsHealthy = false, Status = "Empty response" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking ZK Prover health");
                return new ZkProverHealthResult
                {
                    IsHealthy = false,
                    Status = $"Error: {ex.Message}"
                };
            }
        }
    }
}
