using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface ILickIntegrationAdapter
    {
        Task<LickResponse> SignAsync(LickSignRequest request);
        Task<LickResponse> VerifyAsync(LickVerifyRequest request);
        Task<LickResponse> UniversalSignAsync(UniversalLickRequest request);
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
        
        public async Task<LickResponse> SignAsync(LickSignRequest request)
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
                
                return new LickResponse 
                { 
                    Success = true, 
                    Signature = signature,
                    Timestamp = timestamp,
                    Message = "LICK signature generated successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LICK signature");
                return new LickResponse { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<LickResponse> VerifyAsync(LickVerifyRequest request)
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
                
                return new LickResponse 
                { 
                    Success = isValid, 
                    Message = isValid ? "LICK signature valid" : "LICK signature invalid"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify LICK signature");
                return new LickResponse { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<LickResponse> UniversalSignAsync(UniversalLickRequest request)
        {
            _logger.LogInformation("Processing Universal LICK request");
            
            try
            {
                var key = await _lickKeyService.GetLickKeyAsync(request.SignerId);
                var nonce = Guid.NewGuid().ToString("N");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                
                var signaturePayload = $"{request.Payload}|{timestamp}|{nonce}|{request.SignerId}";
                
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(key));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(signaturePayload));
                var signature = Convert.ToBase64String(hash);
                
                await _auditTrail.LogAsync("OrchestrationUniversalLickSigned", new
                {
                    signerId = request.SignerId,
                    timestamp,
                    nonce,
                    payloadHash = LogSanitizer.Hash(request.Payload)
                });
                
                return new LickResponse 
                { 
                    Success = true, 
                    Signature = signature,
                    Timestamp = timestamp,
                    Nonce = nonce,
                    Message = "Universal LICK signature generated successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Universal LICK signature");
                return new LickResponse { Success = false, Message = ex.Message };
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
