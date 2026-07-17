using KoreNet.API.Services;
using KoreNet.API.Services.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Controllers;

/// <summary>Voice over eSIM — IMS/VoLTE, roaming config, real-time call stats.</summary>
[ApiController]
[Route("api/v1/esim/voice")]
[Authorize]
[Produces("application/json")]
public sealed class VoiceController(IVoiceService voice) : ControllerBase
{
    /// <summary>Initiate a voice call between two eSIM devices.</summary>
    [HttpPost("calls")]
    public async Task<IActionResult> InitiateCall(
        [FromBody, Required] VoiceCallRequest request, CancellationToken ct)
    {
        var result = await voice.InitiateCallAsync(request, ct);
        return result.Success ? Ok(result) : StatusCode(502, result);
    }

    /// <summary>Answer an incoming call.</summary>
    [HttpPost("calls/{callId}/answer")]
    public async Task<IActionResult> AnswerCall([FromRoute] string callId, CancellationToken ct) =>
        await voice.AnswerCallAsync(callId, ct) ? Ok() : StatusCode(502);

    /// <summary>End a call.</summary>
    [HttpDelete("calls/{callId}")]
    public async Task<IActionResult> EndCall([FromRoute] string callId, CancellationToken ct) =>
        await voice.EndCallAsync(callId, ct) ? NoContent() : StatusCode(502);

    /// <summary>Put a call on hold.</summary>
    [HttpPost("calls/{callId}/hold")]
    public async Task<IActionResult> HoldCall([FromRoute] string callId, CancellationToken ct) =>
        await voice.HoldCallAsync(callId, ct) ? Ok() : StatusCode(502);

    /// <summary>Resume a held call.</summary>
    [HttpPost("calls/{callId}/resume")]
    public async Task<IActionResult> ResumeCall([FromRoute] string callId, CancellationToken ct) =>
        await voice.ResumeCallAsync(callId, ct) ? Ok() : StatusCode(502);

    /// <summary>Get details of a specific call.</summary>
    [HttpGet("calls/{callId}")]
    public async Task<IActionResult> GetCall([FromRoute] string callId, CancellationToken ct)
    {
        var call = await voice.GetCallAsync(callId, ct);
        return call != null ? Ok(call) : NotFound();
    }

    /// <summary>List active calls, optionally filtered by EID.</summary>
    [HttpGet("calls")]
    public async Task<IActionResult> GetActiveCalls([FromQuery] string? eid, CancellationToken ct) =>
        Ok(await voice.GetActiveCallsAsync(eid, ct));

    /// <summary>Get QoS statistics (MOS, jitter, packet loss) for a completed or active call.</summary>
    [HttpGet("calls/{callId}/stats")]
    public async Task<IActionResult> GetCallStats([FromRoute] string callId, CancellationToken ct) =>
        Ok(await voice.GetCallStatsAsync(callId, ct));

    /// <summary>Get voice roaming configuration for a device.</summary>
    [HttpGet("roaming/{eid}")]
    public async Task<IActionResult> GetRoamingConfig([FromRoute] string eid, CancellationToken ct) =>
        Ok(await voice.GetRoamingConfigAsync(eid, ct));

    /// <summary>Update voice roaming configuration (VoLTE, VoWiFi, country allow-list).</summary>
    [HttpPut("roaming/{eid}")]
    public async Task<IActionResult> UpdateRoamingConfig(
        [FromRoute] string eid, [FromBody, Required] VoiceRoamingConfig config, CancellationToken ct) =>
        await voice.UpdateRoamingConfigAsync(eid, config, ct) ? Ok() : StatusCode(502);

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new { status = "healthy", module = "eSIM.Voice", version = "1.0.0" });
}

/// <summary>Data session management — LTE/5G/NB-IoT, QoS, throttling, plan info.</summary>
[ApiController]
[Route("api/v1/esim/data")]
[Authorize]
[Produces("application/json")]
public sealed class DataController(IDataService data) : ControllerBase
{
    /// <summary>Start a data session for a device with specified QoS class.</summary>
    [HttpPost("sessions")]
    public async Task<IActionResult> StartSession(
        [FromBody, Required] StartDataSessionRequest req, CancellationToken ct) =>
        Ok(await data.StartSessionAsync(req.EID, req.QoS, ct));

    /// <summary>Suspend a data session (device goes offline).</summary>
    [HttpPost("sessions/{sessionId}/suspend")]
    public async Task<IActionResult> SuspendSession([FromRoute] string sessionId, CancellationToken ct) =>
        await data.SuspendSessionAsync(sessionId, ct) ? Ok() : StatusCode(502);

    /// <summary>Resume a suspended data session.</summary>
    [HttpPost("sessions/{sessionId}/resume")]
    public async Task<IActionResult> ResumeSession([FromRoute] string sessionId, CancellationToken ct) =>
        await data.ResumeSessionAsync(sessionId, ct) ? Ok() : StatusCode(502);

    /// <summary>Terminate a data session.</summary>
    [HttpDelete("sessions/{sessionId}")]
    public async Task<IActionResult> TerminateSession([FromRoute] string sessionId, CancellationToken ct) =>
        await data.TerminateSessionAsync(sessionId, ct) ? NoContent() : StatusCode(502);

    /// <summary>Get a data session by ID.</summary>
    [HttpGet("sessions/{sessionId}")]
    public async Task<IActionResult> GetSession([FromRoute] string sessionId, CancellationToken ct)
    {
        var session = await data.GetSessionAsync(sessionId, ct);
        return session != null ? Ok(session) : NotFound();
    }

    /// <summary>List active data sessions, optionally filtered by EID.</summary>
    [HttpGet("sessions")]
    public async Task<IActionResult> GetActiveSessions([FromQuery] string? eid, CancellationToken ct) =>
        Ok(await data.GetActiveSessionsAsync(eid, ct));

    /// <summary>List all data plans available for a device.</summary>
    [HttpGet("plans/{eid}")]
    public async Task<IActionResult> GetDataPlans([FromRoute] string eid, CancellationToken ct) =>
        Ok(await data.GetDataPlansAsync(eid, ct));

    /// <summary>Get the currently active data plan for a device.</summary>
    [HttpGet("plans/{eid}/active")]
    public async Task<IActionResult> GetActivePlan([FromRoute] string eid, CancellationToken ct) =>
        Ok(await data.GetActivePlanAsync(eid, ct));

    /// <summary>Apply a traffic throttle policy to a device.</summary>
    [HttpPut("throttle/{eid}")]
    [Authorize(Roles = "admin,superadmin")]
    public async Task<IActionResult> ApplyThrottle(
        [FromRoute] string eid, [FromBody, Required] DataThrottlePolicy policy, CancellationToken ct) =>
        await data.ApplyThrottlePolicyAsync(eid, policy, ct) ? Ok() : StatusCode(502);

    /// <summary>Get current throttle policy for a device.</summary>
    [HttpGet("throttle/{eid}")]
    public async Task<IActionResult> GetThrottle([FromRoute] string eid, CancellationToken ct)
    {
        var policy = await data.GetThrottlePolicyAsync(eid, ct);
        return policy != null ? Ok(policy) : NotFound();
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new { status = "healthy", module = "eSIM.Data", version = "1.0.0" });
}

/// <summary>
/// VPN tunnel management — WireGuard/IKEv2/IPsec, split tunnel, kill-switch, PFS mandatory.
/// All PSK references are Key Vault URIs — never inline. LICK-signed tunnel establishment.
/// </summary>
[ApiController]
[Route("api/v1/esim/vpn")]
[Authorize]
[Produces("application/json")]
public sealed class VPNController(IVPNService vpn) : ControllerBase
{
    /// <summary>
    /// Establish a VPN tunnel for a device. PerfectForwardSecrecy must be true.
    /// PreSharedKeyRef must be a Key Vault URI (kv://...) — plain-text secrets rejected.
    /// </summary>
    [HttpPost("tunnels")]
    public async Task<IActionResult> EstablishTunnel(
        [FromBody, Required] EstablishTunnelRequest req, CancellationToken ct)
    {
        if (!req.Config.PerfectForwardSecrecy)
            return BadRequest(new { error = "pfs_required", detail = "PerfectForwardSecrecy must be true for all KoreNet VPN tunnels." });
        if (!req.Config.PreSharedKeyRef.StartsWith("kv://", StringComparison.OrdinalIgnoreCase) &&
            !req.Config.PreSharedKeyRef.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
            return BadRequest(new { error = "invalid_psk_ref", detail = "PreSharedKeyRef must be a Key Vault URI (kv:// or https://vault...)." });
        var tunnel = await vpn.EstablishTunnelAsync(req.EID, req.Config, ct);
        return tunnel.State == VPNState.Error ? StatusCode(502, tunnel) : Ok(tunnel);
    }

    /// <summary>Terminate a VPN tunnel.</summary>
    [HttpDelete("tunnels/{tunnelId}")]
    public async Task<IActionResult> TerminateTunnel([FromRoute] string tunnelId, CancellationToken ct) =>
        await vpn.TerminateTunnelAsync(tunnelId, ct) ? NoContent() : StatusCode(502);

    /// <summary>Reconnect a dropped or failed VPN tunnel.</summary>
    [HttpPost("tunnels/{tunnelId}/reconnect")]
    public async Task<IActionResult> ReconnectTunnel([FromRoute] string tunnelId, CancellationToken ct) =>
        await vpn.ReconnectTunnelAsync(tunnelId, ct) ? Ok() : StatusCode(502);

    /// <summary>Get details of a specific tunnel.</summary>
    [HttpGet("tunnels/{tunnelId}")]
    public async Task<IActionResult> GetTunnel([FromRoute] string tunnelId, CancellationToken ct)
    {
        var tunnel = await vpn.GetTunnelAsync(tunnelId, ct);
        return tunnel != null ? Ok(tunnel) : NotFound();
    }

    /// <summary>List active VPN tunnels, optionally filtered by EID.</summary>
    [HttpGet("tunnels")]
    public async Task<IActionResult> GetActiveTunnels([FromQuery] string? eid, CancellationToken ct) =>
        Ok(await vpn.GetActiveTunnelsAsync(eid, ct));

    /// <summary>List available VPN gateways, optionally filtered by region preference.</summary>
    [HttpGet("gateways")]
    public async Task<IActionResult> GetGateways([FromQuery] string? region, CancellationToken ct) =>
        Ok(await vpn.GetAvailableGatewaysAsync(region, ct));

    /// <summary>Get current VPN configuration for a device.</summary>
    [HttpGet("config/{eid}")]
    public async Task<IActionResult> GetConfig([FromRoute] string eid, CancellationToken ct)
    {
        var config = await vpn.GetTunnelConfigAsync(eid, ct);
        return config != null ? Ok(config) : NotFound();
    }

    /// <summary>Update VPN configuration for a device. PFS mandatory.</summary>
    [HttpPut("config/{eid}")]
    public async Task<IActionResult> UpdateConfig(
        [FromRoute] string eid, [FromBody, Required] VPNConfig config, CancellationToken ct)
    {
        if (!config.PerfectForwardSecrecy)
            return BadRequest(new { error = "pfs_required" });
        return await vpn.UpdateTunnelConfigAsync(eid, config, ct) ? Ok() : StatusCode(502);
    }

    /// <summary>Rotate the encryption key for an active tunnel (zero-downtime re-key).</summary>
    [HttpPost("tunnels/{tunnelId}/rotate-key")]
    public async Task<IActionResult> RotateTunnelKey([FromRoute] string tunnelId, CancellationToken ct)
    {
        var tunnel = await vpn.RotateTunnelKeyAsync(tunnelId, ct);
        return Ok(tunnel);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        status = "healthy",
        module = "eSIM.VPN",
        version = "1.0.0",
        protocols = new[] { "WireGuard", "IKEv2", "IPsec", "OpenVPN" }
    });
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record StartDataSessionRequest([Required] string EID, QoSClass QoS = QoSClass.QCI9_Default);
public record EstablishTunnelRequest([Required] string EID, [Required] VPNConfig Config);
