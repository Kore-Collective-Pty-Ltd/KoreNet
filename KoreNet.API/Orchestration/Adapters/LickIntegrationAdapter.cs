using KoreNet.API.Utilities;
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface ILickIntegrationAdapter
    {
        Task<OrchestrationResult> SignAsync(LickSignRequest request);
        Task<OrchestrationResult> VerifyAsync(LickVerifyRequest request);
        Task<OrchestrationResult> UniversalSignAsync(UniversalLickRequest request);
    }
    
    public class LickIntegrationAdapter : ILickIntegrationAdapter
    {
        private readonly ILogger<LickIntegrationAdapter> _logger;
        private readonly ILickKeyService _lickKeyService;
        private readonly IAuditTrail _auditTrail;
        
        public LickIntegrationAdapter(
            ILogger<LickIntegrationAdapter> logger,
            ILickKeyService lickKeyService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _lickKeyService = lickKeyService;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> SignAsync(LickSignRequest request)
        {
            _logger.LogInformation("Processing LICK signature request");
            
            try
            {
                var key = await _lickKeyService.GetLickKeyAsync(request.SignerId);
                var keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
                
                var canonical = LickHmac.Canonicalize(request.Payload);
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var signature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
                
                await _auditTrail.LogAsync("OrchestrationLickSigned", new
                {
                    signerId = request.SignerId,
                    timestamp,
                    payloadHash = LogSanitizer.Hash(request.Payload)
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "LICK signature generated successfully",
                    Result = new { Signature = signature, Timestamp = timestamp }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LICK signature");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> VerifyAsync(LickVerifyRequest request)
        {
            _logger.LogInformation("Processing LICK verification request");
            
            try
            {
                var isValid = await _lickKeyService.ValidateLickSignatureAsync(
                    request.Payload,
                    request.Signature,
                    request.Timestamp,
                    request.SignerId
                );
                
                await _auditTrail.LogAsync("OrchestrationLickVerified", new
                {
                    signerId = request.SignerId,
                    isValid,
                    payloadHash = LogSanitizer.Hash(request.Payload)
                });
                
                return new OrchestrationResult 
                { 
                    Success = isValid, 
                    Message = isValid ? "LICK signature valid" : "LICK signature invalid"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify LICK signature");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> UniversalSignAsync(UniversalLickRequest request)
        {
            _logger.LogInformation("Processing Universal LICK request");
            
            try
            {
                var key = await _lickKeyService.GetLickKeyAsync(request.SignerId);
                var keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                
                // Use canonical LICK format: body + newline + timestamp, hex output
                // This matches LickSigner, LickHmac, and Fabric gRPC requirements
                var canonical = LickHmac.Canonicalize(request.Payload);
                var signature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
                
                await _auditTrail.LogAsync("OrchestrationUniversalLickSigned", new
                {
                    signerId = request.SignerId,
                    timestamp,
                    nonce,
                    payloadHash = LogSanitizer.Hash(request.Payload),
                    signatureFormat = "canonical-hex"
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Universal LICK signature generated successfully",
                    Result = new { Signature = signature, Timestamp = timestamp, Nonce = nonce }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Universal LICK signature");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class LickSignRequest
    {
        public string Payload { get; set; }
        public string SignerId { get; set; }
    }
    
    public class LickVerifyRequest
    {
        public string Payload { get; set; }
        public string Signature { get; set; }
        public string Timestamp { get; set; }
        public string SignerId { get; set; }
    }
    
    public class UniversalLickRequest
    {
        public string Payload { get; set; }
        public string SignerId { get; set; }
    }
    
    public class LickResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public string Signature { get; set; }
        public string Timestamp { get; set; }
        public string Nonce { get; set; }
    }
}
