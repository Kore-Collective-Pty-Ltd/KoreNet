using System;
using System.Threading.Tasks;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreChain.Validators.Services
{
    public class KoreConsensusMechanism : IConsensusMechanism
    {
        private readonly ILogger<KoreConsensusMechanism> _logger;
        private readonly IAuditTrail _auditTrail;

        public KoreConsensusMechanism(ILogger<KoreConsensusMechanism> logger, IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<bool> CheckConsensusAsync(Block block)
        {
            _logger.LogInformation("Checking consensus for block {BlockHash}", block.BlockHash);

            await _auditTrail.LogAsync("ConsensusCheckStarted", new 
            { 
                BlockHash = block.BlockHash,
                ValidatorKoreId = block.Header.ValidatorKoreId,
                TransactionCount = block.Transactions.Count
            });

            var consensusResult = await ValidateHybridConsensus(block);

            await _auditTrail.LogAsync("ConsensusCheckCompleted", new 
            { 
                BlockHash = block.BlockHash,
                ConsensusResult = consensusResult
            });

            return consensusResult;
        }

        public async Task<ValidationResult> ValidateConsensusAsync(Block block)
        {
            var result = new ValidationResult();
            
            try
            {
                var consensusValid = await CheckConsensusAsync(block);
                
                if (!consensusValid)
                {
                    result.Errors.Add("Block failed consensus validation");
                    result.ConfidenceScore = 0.0;
                }
                else
                {
                    result.ConfidenceScore = await CalculateConsensusConfidence(block);
                }

                result.Success = consensusValid;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Consensus validation failed for block {BlockHash}", block.BlockHash);
                throw;
            }
        }

        private async Task<bool> ValidateHybridConsensus(Block block)
        {
            // Hybrid consensus validation - calls real validation methods
            var proofOfStakeValid = await ValidateProofOfStake(block);
            var proofOfAuthorityValid = await ValidateProofOfAuthority(block);
            var quantumProofValid = await ValidateQuantumProof(block);

            return proofOfStakeValid && proofOfAuthorityValid && quantumProofValid;
        }

        private async Task<bool> ValidateProofOfStake(Block block)
        {
            if (string.IsNullOrWhiteSpace(block.Header.ValidatorKoreId))
                return false;

            var validatorStake = await GetValidatorStake(block.Header.ValidatorKoreId);
            var minimumStake = 1000000; // 1M minimum stake

            return validatorStake >= minimumStake;
        }

        private async Task<bool> ValidateProofOfAuthority(Block block)
        {
            var authorizedValidators = await GetAuthorizedValidators();
            return authorizedValidators.Contains(block.Header.ValidatorKoreId);
        }

        private async Task<bool> ValidateQuantumProof(Block block)
        {
            if (string.IsNullOrWhiteSpace(block.ValidatorSignature))
                return false;

            return await VerifyQuantumSignature(block.ValidatorSignature, block.BlockHash);
        }

        private async Task<double?> CalculateConsensusConfidence(Block block)
        {
            // The stake and authority weights that this score was meant to combine are not
            // measured anywhere, so any number produced here would be invented. Returning null
            // reports "not scored" instead of a constant dressed up as a confidence.
            await Task.CompletedTask;
            _logger.LogInformation(
                "Consensus confidence not scored for block {BlockHash}: no stake or authority weighting source configured",
                block.BlockHash);
            return null;
        }

        private async Task<double> GetValidatorStake(string validatorKoreId)
        {
            var stakeRegistryEndpoint = Environment.GetEnvironmentVariable("KORECHAIN_STAKE_REGISTRY_ENDPOINT");
            var stakeRegistryApiKey = Environment.GetEnvironmentVariable("KORECHAIN_STAKE_REGISTRY_API_KEY");
            
            if (string.IsNullOrEmpty(stakeRegistryEndpoint) || string.IsNullOrEmpty(stakeRegistryApiKey))
            {
                _logger.LogError("Production stake registry configuration required for validator stake lookup");
                throw new InvalidOperationException(
                    "Production stake registry configuration required for validator stake lookup. " +
                    "Configure KORECHAIN_STAKE_REGISTRY_ENDPOINT and KORECHAIN_STAKE_REGISTRY_API_KEY environment variables.");
            }

            try
            {
                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {stakeRegistryApiKey}");
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.GetAsync($"{stakeRegistryEndpoint}/validators/{validatorKoreId}/stake");
                response.EnsureSuccessStatusCode();
                
                var content = await response.Content.ReadAsStringAsync();
                var stakeData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
                var stake = stakeData.GetProperty("stake").GetDouble();
                
                await _auditTrail.LogAsync("ValidatorStakeLookup", new
                {
                    validatorKoreId,
                    stake,
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation("Validator {ValidatorKoreId} stake: {Stake}", validatorKoreId, stake);
                return stake;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to lookup validator stake for {ValidatorKoreId}", validatorKoreId);
                throw new InvalidOperationException($"Failed to lookup validator stake for {validatorKoreId}. Production requires real stake registry connectivity.", ex);
            }
        }

        private async Task<string[]> GetAuthorizedValidators()
        {
            var registryEndpoint = Environment.GetEnvironmentVariable("KORECHAIN_AUTHORITY_REGISTRY_ENDPOINT");
            var registryApiKey = Environment.GetEnvironmentVariable("KORECHAIN_AUTHORITY_REGISTRY_API_KEY");

            if (string.IsNullOrEmpty(registryEndpoint) || string.IsNullOrEmpty(registryApiKey))
            {
                _logger.LogError("Production authority registry configuration required for proof-of-authority validation");
                throw new InvalidOperationException(
                    "Production authority registry configuration required for proof-of-authority validation. " +
                    "Configure KORECHAIN_AUTHORITY_REGISTRY_ENDPOINT and KORECHAIN_AUTHORITY_REGISTRY_API_KEY environment variables.");
            }

            try
            {
                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {registryApiKey}");
                httpClient.Timeout = TimeSpan.FromSeconds(30);

                var response = await httpClient.GetAsync($"{registryEndpoint}/validators/authorized");
                response.EnsureSuccessStatusCode();

                var content = await response.Content.ReadAsStringAsync();
                var registry = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
                var authorized = registry.TryGetProperty("validators", out var list) && list.ValueKind == System.Text.Json.JsonValueKind.Array
                    ? list.EnumerateArray().Select(v => v.GetString() ?? string.Empty).Where(v => v.Length > 0).ToArray()
                    : Array.Empty<string>();

                await _auditTrail.LogAsync("AuthorizedValidatorLookup", new
                {
                    authorizedCount = authorized.Length,
                    timestamp = DateTime.UtcNow
                });

                return authorized;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load the authorized validator set");
                throw new InvalidOperationException(
                    "Failed to load the authorized validator set. Production requires real authority registry connectivity.", ex);
            }
        }

        private async Task<bool> VerifyQuantumSignature(string signature, string blockHash)
        {
            var quantumVerifierEndpoint = Environment.GetEnvironmentVariable("KORECHAIN_QUANTUM_VERIFIER_ENDPOINT");
            var quantumVerifierApiKey = Environment.GetEnvironmentVariable("KORECHAIN_QUANTUM_VERIFIER_API_KEY");
            
            if (string.IsNullOrEmpty(quantumVerifierEndpoint) || string.IsNullOrEmpty(quantumVerifierApiKey))
            {
                _logger.LogError("Production quantum verifier configuration required for signature verification");
                throw new InvalidOperationException(
                    "Production quantum verifier configuration required for signature verification. " +
                    "Configure KORECHAIN_QUANTUM_VERIFIER_ENDPOINT and KORECHAIN_QUANTUM_VERIFIER_API_KEY environment variables.");
            }

            try
            {
                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {quantumVerifierApiKey}");
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var verificationRequest = new
                {
                    signature,
                    blockHash,
                    algorithm = "NTRU-HRSS-701"
                };
                
                var response = await httpClient.PostAsJsonAsync($"{quantumVerifierEndpoint}/verify", verificationRequest);
                response.EnsureSuccessStatusCode();
                
                var content = await response.Content.ReadAsStringAsync();
                var verificationResult = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
                var isValid = verificationResult.GetProperty("isValid").GetBoolean();
                
                await _auditTrail.LogAsync("QuantumSignatureVerification", new
                {
                    blockHash,
                    isValid,
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation("Quantum signature verification for block {BlockHash}: {IsValid}", blockHash, isValid);
                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify quantum signature for block {BlockHash}", blockHash);
                throw new InvalidOperationException($"Failed to verify quantum signature for block {blockHash}. Production requires real quantum verifier connectivity.", ex);
            }
        }
    }
}
