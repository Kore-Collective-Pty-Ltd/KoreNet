using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.RegulatorHologram.Models;

namespace KoreNet.JPM.RegulatorHologram.Services
{
    public interface IComplianceValidationService
    {
        Task<ComplianceStatus> ValidateAllComplianceAsync(string transactionId, CancellationToken ct = default);
        Task<BaselIIIResult> ValidateBaselIIIAsync(string entityId, CancellationToken ct = default);
        Task<FATFResult> ValidateFATFTravelRuleAsync(string transactionId, CancellationToken ct = default);
        Task<OFACResult> ValidateOFACSanctionsAsync(string transactionId, CancellationToken ct = default);
        Task<AMLResult> ValidateAMLAsync(string transactionId, CancellationToken ct = default);
        Task<KYCResult> ValidateKYCAsync(string entityId, CancellationToken ct = default);
    }

    public class ComplianceValidationService : IComplianceValidationService
    {
        private readonly ILogger<ComplianceValidationService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly ISanctionsScreeningService _sanctionsService;

        public ComplianceValidationService(
            ILogger<ComplianceValidationService> logger,
            IConnectionMultiplexer redis,
            ISanctionsScreeningService sanctionsService)
        {
            _logger = logger;
            _redis = redis;
            _sanctionsService = sanctionsService;
        }

        public async Task<ComplianceStatus> ValidateAllComplianceAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating all compliance for {TransactionId}", transactionId);

            try
            {
                var baselResult = await ValidateBaselIIIAsync(transactionId, ct);
                var fatfResult = await ValidateFATFTravelRuleAsync(transactionId, ct);
                var ofacResult = await ValidateOFACSanctionsAsync(transactionId, ct);
                var amlResult = await ValidateAMLAsync(transactionId, ct);
                var kycResult = await ValidateKYCAsync(transactionId, ct);

                var status = new ComplianceStatus
                {
                    TransactionId = transactionId,
                    BaselIIICompliant = baselResult.Compliant,
                    FATFCompliant = fatfResult.Compliant,
                    OFACCleared = ofacResult.Cleared,
                    AMLVerified = amlResult.Verified,
                    KYCVerified = kycResult.Verified,
                    AllCompliant = baselResult.Compliant && fatfResult.Compliant && ofacResult.Cleared && amlResult.Verified && kycResult.Verified,
                    ComplianceScore = CalculateComplianceScore(baselResult, fatfResult, ofacResult, amlResult, kycResult),
                    ValidatedAt = DateTime.UtcNow,
                    Details = new ComplianceDetails
                    {
                        BaselIII = baselResult,
                        FATF = fatfResult,
                        OFAC = ofacResult,
                        AML = amlResult,
                        KYC = kycResult
                    }
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"compliance:status:{transactionId}",
                    JsonSerializer.Serialize(status),
                    TimeSpan.FromHours(24));

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate compliance for {TransactionId}", transactionId);
                return new ComplianceStatus
                {
                    TransactionId = transactionId,
                    AllCompliant = false,
                    ComplianceScore = 0,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<BaselIIIResult> ValidateBaselIIIAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating Basel III for {EntityId}", entityId);

            try
            {
                var endpoint = Environment.GetEnvironmentVariable("BASEL_III_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/compliance/basel-iii";
                using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{endpoint}/validate/{entityId}", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<BaselIIIResult>(cancellationToken: ct);
                return result ?? new BaselIIIResult { EntityId = entityId, Compliant = false, ErrorMessage = "Failed to deserialize response" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate Basel III for {EntityId}", entityId);
                return new BaselIIIResult
                {
                    EntityId = entityId,
                    Compliant = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<FATFResult> ValidateFATFTravelRuleAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating FATF Travel Rule for {TransactionId}", transactionId);

            try
            {
                var endpoint = Environment.GetEnvironmentVariable("FATF_TRAVEL_RULE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/compliance/fatf-travel-rule";
                using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{endpoint}/validate/{transactionId}", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<FATFResult>(cancellationToken: ct);
                return result ?? new FATFResult { TransactionId = transactionId, Compliant = false, ErrorMessage = "Failed to deserialize response" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate FATF Travel Rule for {TransactionId}", transactionId);
                return new FATFResult
                {
                    TransactionId = transactionId,
                    Compliant = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<OFACResult> ValidateOFACSanctionsAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating OFAC sanctions for {TransactionId}", transactionId);

            try
            {
                var screeningResult = await _sanctionsService.ScreenTransactionAsync(transactionId, ct);

                var result = new OFACResult
                {
                    TransactionId = transactionId,
                    Cleared = screeningResult.Cleared,
                    ScreeningId = screeningResult.ScreeningId,
                    ListsChecked = new[]
                    {
                        "SDN List",
                        "Consolidated Sanctions List",
                        "Non-SDN Lists",
                        "Sectoral Sanctions Identifications List",
                        "Foreign Sanctions Evaders List"
                    },
                    MatchesFound = screeningResult.MatchCount,
                    Matches = screeningResult.Matches,
                    RiskScore = screeningResult.RiskScore,
                    ValidatedAt = DateTime.UtcNow
                };

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate OFAC sanctions for {TransactionId}", transactionId);
                return new OFACResult
                {
                    TransactionId = transactionId,
                    Cleared = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<AMLResult> ValidateAMLAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating AML for {TransactionId}", transactionId);

            try
            {
                var endpoint = Environment.GetEnvironmentVariable("AML_VALIDATION_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/compliance/aml";
                using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{endpoint}/validate/{transactionId}", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<AMLResult>(cancellationToken: ct);
                return result ?? new AMLResult { TransactionId = transactionId, Verified = false, ErrorMessage = "Failed to deserialize response" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate AML for {TransactionId}", transactionId);
                return new AMLResult
                {
                    TransactionId = transactionId,
                    Verified = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<KYCResult> ValidateKYCAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating KYC for {EntityId}", entityId);

            try
            {
                var endpoint = Environment.GetEnvironmentVariable("KYC_VALIDATION_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/compliance/kyc";
                using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{endpoint}/validate/{entityId}", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<KYCResult>(cancellationToken: ct);
                return result ?? new KYCResult { EntityId = entityId, Verified = false, ErrorMessage = "Failed to deserialize response" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate KYC for {EntityId}", entityId);
                return new KYCResult
                {
                    EntityId = entityId,
                    Verified = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private decimal CalculateComplianceScore(BaselIIIResult basel, FATFResult fatf, OFACResult ofac, AMLResult aml, KYCResult kyc)
        {
            var score = 0m;
            var weights = new Dictionary<string, decimal>
            {
                { "BaselIII", 20m },
                { "FATF", 20m },
                { "OFAC", 25m },
                { "AML", 20m },
                { "KYC", 15m }
            };

            if (basel.Compliant) score += weights["BaselIII"];
            if (fatf.Compliant) score += weights["FATF"];
            if (ofac.Cleared) score += weights["OFAC"];
            if (aml.Verified) score += weights["AML"];
            if (kyc.Verified) score += weights["KYC"];

            return score;
        }
    }
}
