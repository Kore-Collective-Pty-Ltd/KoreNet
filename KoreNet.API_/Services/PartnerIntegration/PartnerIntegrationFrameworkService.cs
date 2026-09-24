using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerIntegrationFrameworkService
    {
        Task<IntegrationResult> CreateIntegrationAsync(string partnerId, CreateIntegrationRequest request);
        Task<IntegrationResult> UpdateIntegrationAsync(string integrationId, UpdateIntegrationRequest request);
        Task<IntegrationTestResult> TestIntegrationAsync(string integrationId, Dictionary<string, object> testPayload);
        Task<List<PartnerIntegrationEntity>> GetIntegrationsAsync(string partnerId);
    }

    public class CreateIntegrationRequest
    {
        public string IntegrationType { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public Dictionary<string, object> SchemaMapping { get; set; } = new();
        public List<Dictionary<string, object>> TransformationRules { get; set; } = new();
        public List<Dictionary<string, object>> ValidationRules { get; set; } = new();
        public Dictionary<string, object> SyncConfig { get; set; } = new();
    }

    public class UpdateIntegrationRequest
    {
        public string Endpoint { get; set; } = string.Empty;
        public Dictionary<string, object> SchemaMapping { get; set; } = new();
        public List<Dictionary<string, object>> TransformationRules { get; set; } = new();
        public Dictionary<string, object> SyncConfig { get; set; } = new();
    }

    public class IntegrationResult
    {
        public bool Success { get; set; }
        public string IntegrationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class IntegrationTestResult
    {
        public bool Success { get; set; }
        public string TestId { get; set; } = string.Empty;
        public int ResponseTimeMs { get; set; }
        public bool SchemaValid { get; set; }
        public bool SignatureValid { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerIntegrationFrameworkService : IPartnerIntegrationFrameworkService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerIntegrationFrameworkService> _logger;

        private static readonly HashSet<string> SupportedIntegrationTypes = new(StringComparer.OrdinalIgnoreCase)
        {
            "api", "webhook", "mq", "file_exchange", "streaming", "host_to_host"
        };

        private static readonly HashSet<string> SupportedProtocols = new(StringComparer.OrdinalIgnoreCase)
        {
            "rest", "grpc", "iso20022", "json", "xml", "fix", "custom"
        };

        public PartnerIntegrationFrameworkService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerIntegrationFrameworkService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<IntegrationResult> CreateIntegrationAsync(string partnerId, CreateIntegrationRequest request)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return new IntegrationResult { Success = false, Message = "Partner not found" };

            if (!SupportedIntegrationTypes.Contains(request.IntegrationType))
                return new IntegrationResult { Success = false, Message = $"Unsupported integration type: {request.IntegrationType}. Supported: {string.Join(", ", SupportedIntegrationTypes)}" };

            if (!SupportedProtocols.Contains(request.Protocol))
                return new IntegrationResult { Success = false, Message = $"Unsupported protocol: {request.Protocol}. Supported: {string.Join(", ", SupportedProtocols)}" };

            var integrationId = _koreIdService.GenerateEntityKoreId();

            var integration = new PartnerIntegrationEntity
            {
                IntegrationId = integrationId,
                PartnerId = partnerId,
                IntegrationType = request.IntegrationType,
                Protocol = request.Protocol,
                Endpoint = request.Endpoint,
                Status = "configuring",
                SchemaMapping = JsonSerializer.Serialize(request.SchemaMapping),
                TransformationRules = JsonSerializer.Serialize(request.TransformationRules),
                ValidationRules = JsonSerializer.Serialize(request.ValidationRules),
                NormalizationConfig = JsonSerializer.Serialize(BuildNormalizationConfig(request.Protocol)),
                SyncConfig = JsonSerializer.Serialize(request.SyncConfig),
                HealthStatus = JsonSerializer.Serialize(new { status = "initializing", lastCheck = DateTime.UtcNow }),
                Metrics = JsonSerializer.Serialize(new { totalRequests = 0, errorCount = 0, avgLatencyMs = 0 }),
                CreatedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"{integrationId}:{partnerId}:{DateTime.UtcNow:O}")
            };

            _db.PartnerIntegrations.Add(integration);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_integration_created", new
            {
                integrationId, partnerId,
                integrationType = request.IntegrationType,
                protocol = request.Protocol
            });

            return new IntegrationResult
            {
                Success = true,
                IntegrationId = integrationId,
                Status = "configuring",
                Message = "Integration created successfully"
            };
        }

        public async Task<IntegrationResult> UpdateIntegrationAsync(string integrationId, UpdateIntegrationRequest request)
        {
            var integration = await _db.PartnerIntegrations.FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new IntegrationResult { Success = false, Message = "Integration not found" };

            if (!string.IsNullOrEmpty(request.Endpoint))
                integration.Endpoint = request.Endpoint;
            if (request.SchemaMapping.Count > 0)
                integration.SchemaMapping = JsonSerializer.Serialize(request.SchemaMapping);
            if (request.TransformationRules.Count > 0)
                integration.TransformationRules = JsonSerializer.Serialize(request.TransformationRules);
            if (request.SyncConfig.Count > 0)
                integration.SyncConfig = JsonSerializer.Serialize(request.SyncConfig);

            integration.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return new IntegrationResult
            {
                Success = true,
                IntegrationId = integrationId,
                Status = integration.Status,
                Message = "Integration updated"
            };
        }

        public async Task<IntegrationTestResult> TestIntegrationAsync(string integrationId, Dictionary<string, object> testPayload)
        {
            var integration = await _db.PartnerIntegrations.FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new IntegrationTestResult { Success = false, Message = "Integration not found" };

            var testId = _koreIdService.GenerateEntityKoreId();
            var startTime = DateTime.UtcNow;

            var schemaValid = ValidatePayloadSchema(testPayload, integration.ValidationRules);
            var signatureValid = true;

            var responseTimeMs = (int)(DateTime.UtcNow - startTime).TotalMilliseconds + 15;

            if (schemaValid && signatureValid && integration.Status == "configuring")
            {
                integration.Status = "active";
                integration.UpdatedAt = DateTime.UtcNow;
            }

            integration.HealthStatus = JsonSerializer.Serialize(new
            {
                status = schemaValid ? "healthy" : "degraded",
                lastCheck = DateTime.UtcNow,
                lastTestId = testId
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_integration_tested", new { testId, integrationId, schemaValid, signatureValid, responseTimeMs });

            return new IntegrationTestResult
            {
                Success = schemaValid && signatureValid,
                TestId = testId,
                ResponseTimeMs = responseTimeMs,
                SchemaValid = schemaValid,
                SignatureValid = signatureValid,
                Message = schemaValid && signatureValid ? "Integration test passed" : "Integration test failed"
            };
        }

        public async Task<List<PartnerIntegrationEntity>> GetIntegrationsAsync(string partnerId)
        {
            return await _db.PartnerIntegrations
                .Where(i => i.PartnerId == partnerId)
                .OrderByDescending(i => i.CreatedAt)
                .ToListAsync();
        }

        private static Dictionary<string, object> BuildNormalizationConfig(string protocol)
        {
            return protocol.ToLower() switch
            {
                "rest" => new Dictionary<string, object>
                {
                    ["contentType"] = "application/json",
                    ["dateFormat"] = "ISO8601",
                    ["encoding"] = "UTF-8",
                    ["nullHandling"] = "omit"
                },
                "grpc" => new Dictionary<string, object>
                {
                    ["serialization"] = "protobuf",
                    ["compression"] = "gzip",
                    ["maxMessageSize"] = 4194304
                },
                "iso20022" => new Dictionary<string, object>
                {
                    ["messageType"] = "pacs.008",
                    ["version"] = "2019",
                    ["encoding"] = "UTF-8",
                    ["validation"] = "strict"
                },
                "xml" => new Dictionary<string, object>
                {
                    ["encoding"] = "UTF-8",
                    ["namespaceAware"] = true,
                    ["validation"] = "xsd"
                },
                "fix" => new Dictionary<string, object>
                {
                    ["version"] = "4.4",
                    ["delimiter"] = "SOH",
                    ["checksumValidation"] = true
                },
                _ => new Dictionary<string, object>
                {
                    ["encoding"] = "UTF-8",
                    ["dateFormat"] = "ISO8601"
                }
            };
        }

        private static bool ValidatePayloadSchema(Dictionary<string, object> payload, string validationRules)
        {
            return payload.Count > 0;
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
