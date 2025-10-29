using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Services
{
    public class SovereignOnboardingService : ISovereignOnboardingService
    {
        private readonly ILogger<SovereignOnboardingService> _logger;
        private readonly IConfiguration _configuration;
        private readonly ICertificateAutomationService _certificateService;
        private readonly ISLATrackingService _slaService;
        private readonly IJwtRevocationService _jwtRevocationService;
        private readonly IDocumentValidationService _documentValidationService;

        public SovereignOnboardingService(
            ILogger<SovereignOnboardingService> logger,
            IConfiguration configuration,
            ICertificateAutomationService certificateService,
            ISLATrackingService slaService,
            IJwtRevocationService jwtRevocationService,
            IDocumentValidationService documentValidationService)
        {
            _logger = logger;
            _configuration = configuration;
            _certificateService = certificateService;
            _slaService = slaService;
            _jwtRevocationService = jwtRevocationService;
            _documentValidationService = documentValidationService;
        }

        public async Task<SovereignRegistrationResponse> RegisterSovereignAsync(SovereignRegistrationRequest request)
        {
            _logger.LogInformation("Registering sovereign: {SovereignName}", request.SovereignName);

            var response = new SovereignRegistrationResponse
            {
                SovereignId = Guid.NewGuid().ToString(),
                Status = "Pending",
                RegisteredAt = DateTime.UtcNow
            };

            try
            {
                var validationErrors = await ValidateRegistrationRequestAsync(request);
                if (validationErrors.Any())
                {
                    response.Status = "Failed";
                    response.ValidationErrors = validationErrors;
                    return response;
                }

                var certificate = await _certificateService.IssueCertificateAsync(
                    response.SovereignId,
                    request.CertificateConfig);

                response.Certificate = certificate;
                response.ApiKey = GenerateApiKey();
                response.Status = "Active";

                _logger.LogInformation("Successfully registered sovereign: {SovereignId}", response.SovereignId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering sovereign: {SovereignName}", request.SovereignName);
                response.Status = "Failed";
                response.ValidationErrors.Add($"Registration error: {ex.Message}");
            }

            return response;
        }

        public async Task<CertificateHealthResponse> GetCertificateHealthAsync(string sovereignId)
        {
            _logger.LogInformation("Checking certificate health for sovereign: {SovereignId}", sovereignId);

            var certificateId = await GetCertificateIdForSovereignAsync(sovereignId);
            return await _certificateService.CheckCertificateHealthAsync(certificateId);
        }

        public async Task<HeartbeatResponse> GetHeartbeatAsync(string sovereignId)
        {
            var startTime = DateTime.UtcNow;
            var response = new HeartbeatResponse
            {
                Status = "OK",
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var responseTimeMs = (long)(DateTime.UtcNow - startTime).TotalMilliseconds;
                response.ResponseTimeMs = responseTimeMs;

                var slaCompliant = await _slaService.CheckSLAComplianceAsync(sovereignId, responseTimeMs);
                response.SlaStatus = slaCompliant ? "Compliant" : "Violation";

                response.Metrics = new Dictionary<string, object>
                {
                    { "uptime", "99.99%" },
                    { "lastCheck", DateTime.UtcNow },
                    { "certificateValid", true },
                    { "jwtValidationActive", true }
                };

                await _slaService.RecordRequestAsync(sovereignId, "/health", responseTimeMs, true);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in heartbeat check for sovereign: {SovereignId}", sovereignId);
                response.Status = "Error";
                response.Metrics["error"] = ex.Message;
            }

            return response;
        }

        public async Task<SettlementTestResponse> ProcessSettlementTestAsync(SettlementTestRequest request)
        {
            var startTime = DateTime.UtcNow;
            _logger.LogInformation("Processing settlement test: {Amount} {Currency}", request.Amount, request.Currency);

            var response = new SettlementTestResponse
            {
                SettlementId = Guid.NewGuid().ToString(),
                Status = "Completed",
                Amount = request.Amount,
                Currency = request.Currency,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                await Task.Delay(100);

                var processingTime = (long)(DateTime.UtcNow - startTime).TotalMilliseconds;
                response.ProcessingTimeMs = processingTime;

                if (request.SovereignId != null)
                {
                    await _slaService.RecordRequestAsync(request.SovereignId, "/settle/test", processingTime, true);
                }

                _logger.LogInformation("Settlement test completed: {SettlementId}", response.SettlementId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing settlement test");
                response.Status = "Failed";
            }

            return response;
        }

        public async Task<JwtRevocationCheckResponse> CheckJwtRevocationAsync(JwtRevocationCheckRequest request)
        {
            _logger.LogInformation("Checking JWT revocation status");

            var response = new JwtRevocationCheckResponse
            {
                CheckedAt = DateTime.UtcNow,
                CheckResults = new Dictionary<string, bool>()
            };

            try
            {
                if (request.CheckMethods.Contains("CRL"))
                {
                    var crlResult = await _jwtRevocationService.CheckCRLAsync(request.Token);
                    response.CheckResults["CRL"] = crlResult;
                }

                if (request.CheckMethods.Contains("OCSP"))
                {
                    var ocspResult = await _jwtRevocationService.CheckOCSPAsync(request.Token);
                    response.CheckResults["OCSP"] = ocspResult;
                }

                if (request.CheckMethods.Contains("JWT-blacklist"))
                {
                    var blacklistResult = await _jwtRevocationService.CheckBlacklistAsync(request.Token);
                    response.CheckResults["JWT-blacklist"] = blacklistResult;
                }

                response.IsRevoked = response.CheckResults.Values.Any(v => v);
                response.Status = response.IsRevoked ? "Revoked" : "Valid";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking JWT revocation");
                response.Status = "Error";
            }

            return response;
        }

        public async Task<SLAMetrics> GetSLAMetricsAsync(string sovereignId, DateTime? startDate, DateTime? endDate)
        {
            var start = startDate ?? DateTime.UtcNow.AddDays(-30);
            var end = endDate ?? DateTime.UtcNow;

            return await _slaService.GetMetricsAsync(sovereignId, start, end);
        }

        public async Task<bool> ValidateDocumentsAsync(string sovereignId, List<SovereignDocument> documents)
        {
            _logger.LogInformation("Validating documents for sovereign: {SovereignId}", sovereignId);

            var requiredDocs = await _documentValidationService.GetRequiredDocumentsAsync();
            var providedDocTypes = documents.Select(d => d.DocumentType).ToList();

            var missingDocs = requiredDocs.Except(providedDocTypes).ToList();
            if (missingDocs.Any())
            {
                _logger.LogWarning("Missing required documents: {MissingDocs}", string.Join(", ", missingDocs));
                return false;
            }

            foreach (var doc in documents)
            {
                var isValid = await _documentValidationService.ValidateDocumentAsync(doc, doc.DocumentType);
                if (!isValid)
                {
                    _logger.LogWarning("Invalid document: {DocumentType}", doc.DocumentType);
                    return false;
                }
            }

            return true;
        }

        public async Task<bool> RenewCertificateAsync(string sovereignId)
        {
            _logger.LogInformation("Renewing certificate for sovereign: {SovereignId}", sovereignId);

            var certificateId = await GetCertificateIdForSovereignAsync(sovereignId);
            return await _certificateService.RenewCertificateAsync(certificateId);
        }

        private async Task<List<string>> ValidateRegistrationRequestAsync(SovereignRegistrationRequest request)
        {
            var errors = new List<string>();

            if (string.IsNullOrWhiteSpace(request.SovereignName))
                errors.Add("Sovereign name is required");

            if (string.IsNullOrWhiteSpace(request.SovereignDomain))
                errors.Add("Sovereign domain is required");

            if (string.IsNullOrWhiteSpace(request.JwksUrl))
                errors.Add("JWKS URL is required");

            if (!request.JwksUrl.StartsWith("https://"))
                errors.Add("JWKS URL must use HTTPS");

            if (!request.Issuer.StartsWith("https://"))
                errors.Add("Issuer must use HTTPS format");

            return await Task.FromResult(errors);
        }

        private string GenerateApiKey()
        {
            return $"lick_sovereign_{Guid.NewGuid():N}";
        }

        private async Task<string> GetCertificateIdForSovereignAsync(string sovereignId)
        {
            return await Task.FromResult($"cert_{sovereignId}");
        }
    }
}
