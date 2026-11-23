using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using System.Security.Cryptography;
using System.Text;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class KoreNetRegistrationController : ControllerBase
{
    private readonly ILogger<KoreNetRegistrationController> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly IKoreIDValidationService _koreIDValidation;

    public KoreNetRegistrationController(
        ILogger<KoreNetRegistrationController> logger,
        IAuditLogService auditLogService,
        IKoreIDValidationService koreIDValidation)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _koreIDValidation = koreIDValidation;
    }

    /// <summary>
    /// Register VIP.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("register-vip")]
    public async Task<IActionResult> RegisterVIP([FromBody] VIPRegistrationRequest request)
    {
        try
        {
            var koreId = await _koreIDValidation.GenerateKoreIDAsync();
            var vipAddress = GenerateVIPAddress(request.Username);
            var signature = await GenerateSignature(koreId, request.Username);

            var registration = new VIPRegistration
            {
                Id = Guid.Empty,
                Username = request.Username,
                Email = request.Email,
                FullName = request.FullName,
                KoreId = koreId,
                VipAddress = vipAddress,
                Signature = signature,
                RegistrationDate = DateTime.UtcNow,
                KYCStatus = "pending",
                IsActive = false
            };

            await _auditLogService.LogAsync("VIP_REGISTRATION", $"VIP registration initiated for {request.Username}", "system");

            return Ok(new
            {
                success = true,
                koreId = koreId,
                vipAddress = vipAddress,
                signature = Convert.ToBase64String(signature),
                message = "VIP registration initiated. KYC verification required."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during VIP registration");
            return StatusCode(500, new { error = "Registration failed" });
        }
    }

    /// <summary>
    /// Submit KYC.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("kyc-verification")]
    public async Task<IActionResult> SubmitKYC([FromBody] KYCSubmissionRequest request)
    {
        try
        {
            var kycResult = await ProcessKYCVerification(request);

            await _auditLogService.LogAsync("KYC_SUBMISSION", $"KYC submitted for KoreID: {request.KoreId}", "system");

            return Ok(new
            {
                success = true,
                kycId = kycResult.Id,
                status = kycResult.Status,
                estimatedProcessingTime = "24-48 hours",
                message = "KYC documentation submitted successfully"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KYC submission");
            return StatusCode(500, new { error = "KYC submission failed" });
        }
    }

    /// <summary>
    /// Get Signature Requirements.
    /// </summary>
    /// <param name="koreId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("signature-requirements/{koreId}")]
    public async Task<IActionResult> GetSignatureRequirements(string koreId)
    {
        try
        {
            var requirements = new
            {
                koreId = koreId,
                signatureRequired = true,
                signatureType = "ECDSA_P256",
                hashAlgorithm = "SHA256",
                keyDerivation = "PBKDF2",
                minimumKeyLength = 256,
                requiredPersonas = new[] { "Bryan Fury", "The Dominatrix", "Oracle" },
                multiSignatureThreshold = 2,
                expirationTime = DateTime.UtcNow.AddHours(24)
            };

            return Ok(requirements);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving signature requirements");
            return StatusCode(500, new { error = "Failed to retrieve signature requirements" });
        }
    }

    /// <summary>
    /// Generate Persona Signature.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-signature")]
    [Authorize]
    public async Task<IActionResult> GeneratePersonaSignature([FromBody] SignatureGenerationRequest request)
    {
        try
        {
            var signature = await GeneratePersonaSpecificSignature(request.KoreId, request.PersonaName, request.Operation);

            await _auditLogService.LogAsync("SIGNATURE_GENERATED", 
                $"Signature generated for {request.PersonaName} - Operation: {request.Operation}", 
                User.Identity?.Name ?? "system");

            return Ok(new
            {
                success = true,
                signature = Convert.ToBase64String(signature),
                personaName = request.PersonaName,
                operation = request.Operation,
                timestamp = DateTime.UtcNow,
                expiresAt = DateTime.UtcNow.AddMinutes(15)
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating persona signature");
            return StatusCode(500, new { error = "Signature generation failed" });
        }
    }


    private string GenerateVIPAddress(string username)
    {
        return $"{username.ToLowerInvariant()}.korenet.vip";
    }

    private async Task<byte[]> GenerateSignature(string koreId, string username)
    {
        using var rsa = RSA.Create(2048);
        var data = Encoding.UTF8.GetBytes($"{koreId}:{username}:{DateTime.UtcNow:yyyy-MM-dd}");
        return rsa.SignData(data, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
    }

    private async Task<byte[]> GeneratePersonaSpecificSignature(string koreId, string personaName, string operation)
    {
        using var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var data = Encoding.UTF8.GetBytes($"{koreId}:{personaName}:{operation}:{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}");
        return ecdsa.SignData(data, HashAlgorithmName.SHA256);
    }

    private async Task<KYCResult> ProcessKYCVerification(KYCSubmissionRequest request)
    {
        return new KYCResult
        {
            Id = Guid.Empty,
            KoreId = request.KoreId,
            Status = "submitted",
            SubmissionDate = DateTime.UtcNow,
            DocumentsReceived = request.Documents?.Length ?? 0
        };
    }

    public class VIPRegistrationRequest
    {
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string PhoneNumber { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
    }

    public class KYCSubmissionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string DocumentType { get; set; } = string.Empty;
        public string[] Documents { get; set; } = Array.Empty<string>();
        public string AdditionalInfo { get; set; } = string.Empty;
    }

    public class SignatureGenerationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string PersonaName { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
    }

    public class VIPRegistration
    {
        public Guid Id { get; set; }
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string VipAddress { get; set; } = string.Empty;
        public byte[] Signature { get; set; } = Array.Empty<byte>();
        public DateTime RegistrationDate { get; set; }
        public string KYCStatus { get; set; } = string.Empty;
        public bool IsActive { get; set; }
    }

    public class KYCResult
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime SubmissionDate { get; set; }
        public int DocumentsReceived { get; set; }
    }
}
