using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;
using global::Common.Fabric.ULL;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IULLBroadcastService
    {
        Task<ULLBroadcastResponse> BroadcastKYCDataAsync(ULLBroadcastRequest request);
        Task<ULLBroadcastResponse> BroadcastAccountRegistrationAsync(string accountId, string entityName, Dictionary<string, object> kycData);
    }

    public class ULLBroadcastService : IULLBroadcastService
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly ILogger<ULLBroadcastService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryptionService;
        private readonly IKoreIdService _koreIdService;

        public ULLBroadcastService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<ULLBroadcastService> logger,
            IAuditTrail auditTrail,
            IEncryptionService encryptionService,
            IKoreIdService koreIdService)
        {
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _encryptionService = encryptionService;
            _koreIdService = koreIdService;
        }

        public async Task<ULLBroadcastResponse> BroadcastKYCDataAsync(ULLBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Broadcasting KYC data for entity {EntityId} to ULL", request.EntityId);

                var broadcastId = _koreIdService.GenerateBroadcastKoreId();
                var timestamp = DateTimeOffset.UtcNow;

                var ullBroadcast = new ULLComplianceBroadcast
                {
                    BroadcastId = Guid.Empty,
                    Timestamp = timestamp,
                    KYCAMLData = MapToKYCAMLData(request.KYCData),
                    OFACData = new OFACScreeningData
                    {
                        ScreeningStatus = "PENDING",
                        Cleared = false,
                        LastScreeningDate = DateTime.UtcNow,
                        ScreeningResults = new List<string> { "Screening initiated" }
                    },
                    BiometricData = new BiometricVerificationData
                    {
                        BiometricsEnabled = true,
                        VerificationStatus = "PENDING",
                        LastVerificationDate = DateTime.UtcNow
                    },
                    BroadcastStatus = "INITIATED",
                    Recipients = request.Recipients
                };

                var lickSecret = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") 
                    ?? _configuration["KORE_LICK_HMAC_KEY"] 
                    ?? throw new InvalidOperationException("LICK HMAC key not configured"); // Production: operation guard

                var bodyJson = JsonSerializer.Serialize(ullBroadcast, new JsonSerializerOptions 
                { 
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                });

                var timestampStr = timestamp.ToUnixTimeSeconds().ToString();
                var signature = GenerateLICKSignature(bodyJson, timestampStr, lickSecret);

                var successfulRecipients = new List<string>();
                var failedRecipients = new List<string>();

                foreach (var recipient in request.Recipients)
                {
                    try
                    {
                        var success = await BroadcastToRecipient(recipient, ullBroadcast, signature, timestampStr);
                        if (success)
                        {
                            successfulRecipients.Add(recipient);
                        }
                        else
                        {
                            failedRecipients.Add(recipient);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Failed to broadcast to recipient {Recipient}", recipient);
                        failedRecipients.Add(recipient);
                    }
                }

                var anchorData = $"{broadcastId}:{request.EntityId}:{timestamp:O}";
                var blockchainAnchorHash = await _encryptionService.GenerateHashAsync(anchorData);

                await _auditTrail.LogAsync("ULLBroadcast", new
                {
                    broadcastId,
                    entityId = request.EntityId,
                    entityType = request.EntityType,
                    successfulRecipients,
                    failedRecipients,
                    blockchainAnchorHash,
                    idempotencyKey = request.IdempotencyKey
                });

                _logger.LogInformation("ULL broadcast completed: {SuccessCount}/{TotalCount} successful",
                    successfulRecipients.Count, request.Recipients.Count);

                return new ULLBroadcastResponse
                {
                    Success = failedRecipients.Count == 0,
                    BroadcastId = broadcastId,
                    Timestamp = timestamp.DateTime,
                    SuccessfulRecipients = successfulRecipients,
                    FailedRecipients = failedRecipients,
                    BlockchainAnchorHash = blockchainAnchorHash
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting KYC data to ULL");
                return new ULLBroadcastResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<ULLBroadcastResponse> BroadcastAccountRegistrationAsync(
            string accountId, 
            string entityName, 
            Dictionary<string, object> kycData)
        {
            var request = new ULLBroadcastRequest
            {
                EntityId = accountId,
                EntityType = "INVESTEC_ACCOUNT",
                KYCData = kycData,
                IdempotencyKey = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            return await BroadcastKYCDataAsync(request);
        }

        private string GenerateLICKSignature(string body, string timestamp, string secret)
        {
            var message = body + timestamp;
            var keyBytes = Encoding.UTF8.GetBytes(secret);
            var messageBytes = Encoding.UTF8.GetBytes(message);

            using var hmac = new HMACSHA256(keyBytes);
            var hashBytes = hmac.ComputeHash(messageBytes);
            return Convert.ToHexString(hashBytes).ToLower();
        }

        private async Task<bool> BroadcastToRecipient(
            string recipient, 
            ULLComplianceBroadcast broadcast, 
            string signature, 
            string timestamp)
        {
            try
            {
                var ullApiUrl = _configuration["KORE_ULL_API_URL"] ?? "https://api.korenet.cloud/api/ull";
                var client = _httpClientFactory.CreateClient();

                var request = new HttpRequestMessage(HttpMethod.Post, $"{ullApiUrl}/broadcast/{recipient.ToLower()}")
                {
                    Content = new StringContent(
                        JsonSerializer.Serialize(broadcast, new JsonSerializerOptions 
                        { 
                            PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                        }),
                        Encoding.UTF8,
                        "application/json")
                };

                request.Headers.Add("x-lick-ts", timestamp);
                request.Headers.Add("x-lick-sig", signature);
                request.Headers.Add("x-sentinel-trace", $"TRACE-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}");
                request.Headers.Add("x-krpt-route", recipient);

                var response = await client.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Successfully broadcast to {Recipient}", recipient);
                    return true;
                }
                else
                {
                    _logger.LogWarning("Failed to broadcast to {Recipient}: {StatusCode}", 
                        recipient, response.StatusCode);
                    return false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Exception broadcasting to {Recipient}", recipient);
                return false;
            }
        }

        private KYCAMLComplianceData MapToKYCAMLData(Dictionary<string, object> kycData)
        {
            return new KYCAMLComplianceData
            {
                KYCStatus = "PENDING_VERIFICATION",
                AMLStatus = "SCREENING_INITIATED",
                RiskLevel = "MEDIUM",
                LastKYCVerification = DateTime.UtcNow,
                LastAMLScreening = DateTime.UtcNow,
                ComplianceFlags = new List<string>(),
                SARBCompliant = false,
                FICRegistered = false,
                FATFCompliant = false,
                ComplianceScore = 0.0
            };
        }
    }
}
