using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Sovereign;

namespace Sentinel.API.Controllers;

[ApiController]
[Route("api/quantum-passport")]
public class QuantumPassportController : ControllerBase
{
    private readonly IQuantumPassportService _passportService;
    private readonly ISovereignSymbolicEngine _symbolicEngine;

    public QuantumPassportController(IQuantumPassportService passportService, ISovereignSymbolicEngine symbolicEngine)
    {
        _passportService = passportService;
        _symbolicEngine = symbolicEngine;
    }

    [HttpPost("issue")]
    public async Task<IActionResult> IssuePassport([FromBody] QuantumPassportIssuanceRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.IssueQuantumPassportAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/verify")]
    public async Task<IActionResult> VerifyPassport(string passportId, [FromBody] QuantumPassportVerificationProof proof, CancellationToken ct = default)
    {
        var result = await _passportService.VerifyQuantumPassportAsync(passportId, proof, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/renew")]
    public async Task<IActionResult> RenewPassport(string passportId, [FromBody] PassportRenewalRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.RenewQuantumPassportAsync(passportId, req, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/revoke")]
    public async Task<IActionResult> RevokePassport(string passportId, [FromBody] RevokePassportRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.RevokeQuantumPassportAsync(passportId, req.Reason, req.SovereignAuth, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/cross-border-auth")]
    public async Task<IActionResult> CrossBorderAuth(string passportId, [FromQuery] string jurisdictionCode, [FromBody] CrossBorderAuthRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.AuthenticateCrossBorderAsync(passportId, jurisdictionCode, req, ct);
        return Ok(result);
    }

    [HttpPost("biometric-hash")]
    public async Task<IActionResult> ComputeBiometricHash([FromBody] BiometricFusionData data, CancellationToken ct = default)
    {
        var result = await _passportService.ComputeSovereignBiometricHashAsync(data, ct);
        return Ok(result);
    }

    [HttpGet("{passportId}/status")]
    public async Task<IActionResult> GetPassportStatus(string passportId, CancellationToken ct = default)
    {
        var result = await _passportService.GetPassportStatusAsync(passportId, ct);
        return Ok(result);
    }

    [HttpGet("sovereign-identity/{koreId}")]
    public async Task<IActionResult> GetSovereignIdentity(string koreId, CancellationToken ct = default)
    {
        var result = await _passportService.BuildSovereignIdentityRecordAsync(koreId, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/usage")]
    public async Task<IActionResult> RecordUsage(string passportId, [FromBody] PassportUsageEvent evt, CancellationToken ct = default)
    {
        var result = await _passportService.RecordPassportUsageAsync(passportId, evt, ct);
        return Ok(result);
    }

    [HttpGet("{passportId}/proof/{proofType}")]
    public async Task<IActionResult> GenerateProof(string passportId, string proofType, CancellationToken ct = default)
    {
        var result = await _passportService.GenerateQuantumProofAsync(passportId, proofType, ct);
        return Ok(result);
    }

    [HttpGet("{passportId}/jurisdictional-status")]
    public async Task<IActionResult> GetJurisdictionalStatus(string passportId, [FromQuery] string[] jurisdictions, CancellationToken ct = default)
    {
        var result = await _passportService.GetJurisdictionalStatusAsync(passportId, jurisdictions, ct);
        return Ok(result);
    }

    [HttpPut("{passportId}/biometrics")]
    public async Task<IActionResult> UpdateBiometrics(string passportId, [FromBody] BiometricFusionData data, CancellationToken ct = default)
    {
        var result = await _passportService.UpdateBiometricDataAsync(passportId, data, ct);
        return Ok(result);
    }

    [HttpGet("{passportId}/audit")]
    public async Task<IActionResult> AuditPassport(string passportId, [FromQuery] DateTime? from, [FromQuery] DateTime? to, CancellationToken ct = default)
    {
        var result = await _passportService.AuditPassportUsageAsync(passportId, from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow, ct);
        return Ok(result);
    }

    [HttpPost("multi-jurisdiction/issue")]
    public async Task<IActionResult> IssueMultiJurisdictionPassport([FromBody] MultiJurisdictionPassportRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.IssueMultiJurisdictionPassportAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("{passportId}/link-sovereign-chain")]
    public async Task<IActionResult> LinkSovereignChain(string passportId, [FromBody] LinkSovereignChainRequest req, CancellationToken ct = default)
    {
        var result = await _passportService.LinkToSovereignChainAsync(passportId, req.SovereignChainId, ct);
        return Ok(result);
    }

    // Sovereign Symbolic Engine endpoints
    [HttpGet("symbolic/{symbolicId}/identity")]
    public async Task<IActionResult> ResolveSymbolicIdentity(string symbolicId, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.ResolveSymbolicIdentityAsync(symbolicId, ct);
        return Ok(result);
    }

    [HttpPost("symbolic/compliance")]
    public async Task<IActionResult> ValidateSymbolicCompliance([FromBody] SymbolicComplianceRequest req, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.ValidateSymbolicComplianceAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("symbolic/issue")]
    public async Task<IActionResult> IssueSovereignSymbol([FromBody] SovereignSymbolRequest req, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.IssueNewSovereignSymbolAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("symbolic/event")]
    public async Task<IActionResult> RecordSymbolicEvent([FromBody] SymbolicEvent evt, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.RecordSymbolicEventAsync(evt, ct);
        return Ok(result);
    }

    [HttpGet("symbolic/{symbolicId}/graph")]
    public async Task<IActionResult> GetSymbolicGraph(string symbolicId, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.GetSymbolicEntityGraphAsync(symbolicId, ct);
        return Ok(result);
    }

    [HttpGet("symbolic/{symbolId}/verify")]
    public async Task<IActionResult> VerifySymbol(string symbolId, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.VerifySovereignSymbolAsync(symbolId, ct);
        return Ok(result);
    }

    [HttpGet("symbolic/{symbolicId}/audit-chain")]
    public async Task<IActionResult> GetSymbolicAuditChain(string symbolicId, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.GetSymbolicAuditChainAsync(symbolicId, ct);
        return Ok(result);
    }

    [HttpGet("symbolic/{entityId}/omega-report")]
    public async Task<IActionResult> GetOmegaSymbolicReport(string entityId, CancellationToken ct = default)
    {
        var result = await _symbolicEngine.GenerateOmegaSymbolicReportAsync(entityId, ct);
        return Ok(result);
    }
}

public class RevokePassportRequest
{
    public string Reason { get; set; } = string.Empty;
    public string SovereignAuth { get; set; } = string.Empty;
}

public class LinkSovereignChainRequest
{
    public string SovereignChainId { get; set; } = string.Empty;
}
