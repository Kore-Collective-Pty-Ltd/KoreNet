using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.Security;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class QuantumSecurityController : ControllerBase
{
    private readonly IQuantumSecurityService _quantumSecurity;
    private readonly IZeroTrustService _zeroTrust;

    public QuantumSecurityController(IQuantumSecurityService quantumSecurity, IZeroTrustService zeroTrust)
    {
        _quantumSecurity = quantumSecurity;
        _zeroTrust = zeroTrust;
    }

    // ════════ Quantum Security ════════

    /// <summary>Encrypt data using quantum-resistant algorithm (CRYSTALS-Kyber).</summary>
    [HttpPost("encrypt")]
    public async Task<IActionResult> EncryptQuantumResistant([FromBody] byte[] data, CancellationToken ct)
    {
        if (data == null || data.Length == 0)
            return BadRequest(new { error = "data payload is required" });
        try
        {
            var result = await _quantumSecurity.EncryptQuantumResistantAsync(data, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Decrypt quantum-resistant encrypted data.</summary>
    [HttpPost("decrypt")]
    public async Task<IActionResult> DecryptQuantumResistant([FromBody] QuantumEncryptionResult encryptedData, CancellationToken ct)
    {
        if (encryptedData?.CipherText == null || encryptedData.CipherText.Length == 0)
            return BadRequest(new { error = "CipherText is required" });
        if (encryptedData.QuantumKey == null || encryptedData.QuantumKey.Length == 0)
            return BadRequest(new { error = "QuantumKey is required" });
        try
        {
            var result = await _quantumSecurity.DecryptQuantumResistantAsync(encryptedData, ct);
            return Ok(new { decryptedData = Convert.ToBase64String(result) });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Sign data using quantum-resistant algorithm (CRYSTALS-Dilithium).</summary>
    [HttpPost("sign")]
    public async Task<IActionResult> SignQuantumResistant([FromBody] byte[] data, CancellationToken ct)
    {
        if (data == null || data.Length == 0)
            return BadRequest(new { error = "data payload is required" });
        try
        {
            var result = await _quantumSecurity.SignQuantumResistantAsync(data, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Verify a quantum-resistant signature.</summary>
    [HttpPost("verify-signature")]
    public async Task<IActionResult> VerifyQuantumSignature([FromBody] VerifySignatureRequest request, CancellationToken ct)
    {
        if (request?.Data == null || request.Data.Length == 0)
            return BadRequest(new { error = "Data is required" });
        if (request.Signature == null)
            return BadRequest(new { error = "Signature is required" });
        try
        {
            var result = await _quantumSecurity.VerifyQuantumSignatureAsync(request.Data, request.Signature, ct);
            return Ok(new { isValid = result });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform quantum key exchange with a participant.</summary>
    [HttpPost("key-exchange/{participantId}")]
    public async Task<IActionResult> PerformQuantumKeyExchange(string participantId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(participantId))
            return BadRequest(new { error = "participantId is required" });
        try
        {
            var result = await _quantumSecurity.PerformQuantumKeyExchangeAsync(participantId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Zero Trust ════════

    /// <summary>Verify user identity using zero trust model.</summary>
    [HttpPost("zero-trust/verify")]
    public async Task<IActionResult> VerifyIdentity([FromBody] ZeroTrustVerifyRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.UserId))
            return BadRequest(new { error = "UserId is required" });
        if (string.IsNullOrEmpty(request.DeviceId))
            return BadRequest(new { error = "DeviceId is required" });
        if (string.IsNullOrEmpty(request.Location))
            return BadRequest(new { error = "Location is required" });
        try
        {
            var result = await _zeroTrust.VerifyIdentityAsync(request.UserId, request.DeviceId, request.Location, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Evaluate an access request under zero trust policy.</summary>
    [HttpPost("zero-trust/access")]
    public async Task<IActionResult> EvaluateAccessRequest([FromBody] AccessRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.UserId))
            return BadRequest(new { error = "UserId is required" });
        if (string.IsNullOrEmpty(request.ResourceId))
            return BadRequest(new { error = "ResourceId is required" });
        if (string.IsNullOrEmpty(request.Action))
            return BadRequest(new { error = "Action is required" });
        try
        {
            var result = await _zeroTrust.EvaluateAccessRequestAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform continuous authentication for a session.</summary>
    [HttpPost("zero-trust/continuous-auth/{sessionId}")]
    public async Task<IActionResult> PerformContinuousAuthentication(string sessionId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(sessionId))
            return BadRequest(new { error = "sessionId is required" });
        try
        {
            var result = await _zeroTrust.PerformContinuousAuthenticationAsync(sessionId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Check threat intelligence for an IP address.</summary>
    [HttpGet("zero-trust/threat/{ipAddress}")]
    public async Task<IActionResult> CheckThreatIntelligence(string ipAddress, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(ipAddress))
            return BadRequest(new { error = "ipAddress is required" });
        try
        {
            var result = await _zeroTrust.CheckThreatIntelligenceAsync(ipAddress, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class VerifySignatureRequest { public byte[] Data { get; set; } = Array.Empty<byte>(); public QuantumSignatureResult? Signature { get; set; } }
public class ZeroTrustVerifyRequest { public string UserId { get; set; } = string.Empty; public string DeviceId { get; set; } = string.Empty; public string Location { get; set; } = string.Empty; }
