using KoreNet.API.Services;
using KoreNet.API.Services.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Controllers;

/// <summary>
/// eSIM Management API — profile lifecycle, connectivity, device auth, and satellite video.
/// All operations are LICK-signed. Errors routed to korenet-infrastructure-errors /
/// korenet-vault-errors per KoreNet doctrine. State-changing operations are idempotent.
/// </summary>
[ApiController]
[Route("api/v1/esim")]
[Authorize]
[Produces("application/json")]
public sealed class eSIMController : ControllerBase
{
    private readonly IeSIMService _esim;
    private readonly IConnectivityService _connectivity;
    private readonly IDeviceAuthService _deviceAuth;
    private readonly ISatelliteVideoService _satVideo;
    private readonly ILogger<eSIMController> _logger;

    public eSIMController(
        IeSIMService esim,
        IConnectivityService connectivity,
        IDeviceAuthService deviceAuth,
        ISatelliteVideoService satVideo,
        ILogger<eSIMController> logger)
    {
        _esim = esim;
        _connectivity = connectivity;
        _deviceAuth = deviceAuth;
        _satVideo = satVideo;
        _logger = logger;
    }

    // ── Profile Management ───────────────────────────────────────────────────

    /// <summary>Download and install a profile onto a device via activation code.</summary>
    [HttpPost("profiles")]
    public async Task<IActionResult> DownloadProfile(
        [FromBody, Required] DownloadProfileRequest req, CancellationToken ct)
    {
        var result = await _esim.DownloadProfileAsync(req.EID, req.ActivationCode, ct);
        return result.Success ? Ok(result) : StatusCode(502, result);
    }

    /// <summary>Enable an installed profile on a device.</summary>
    [HttpPost("profiles/{eid}/{iccid}/enable")]
    public async Task<IActionResult> EnableProfile(
        [FromRoute] string eid, [FromRoute] string iccid, CancellationToken ct) =>
        await _esim.EnableProfileAsync(eid, iccid, ct) ? Ok() : StatusCode(502);

    /// <summary>Disable an active profile (device goes offline on that profile).</summary>
    [HttpPost("profiles/{eid}/{iccid}/disable")]
    public async Task<IActionResult> DisableProfile(
        [FromRoute] string eid, [FromRoute] string iccid, CancellationToken ct) =>
        await _esim.DisableProfileAsync(eid, iccid, ct) ? Ok() : StatusCode(502);

    /// <summary>Permanently delete a profile from a device.</summary>
    [HttpDelete("profiles/{eid}/{iccid}")]
    public async Task<IActionResult> DeleteProfile(
        [FromRoute] string eid, [FromRoute] string iccid, CancellationToken ct) =>
        await _esim.DeleteProfileAsync(eid, iccid, ct) ? NoContent() : StatusCode(502);

    /// <summary>List all profiles installed on a device.</summary>
    [HttpGet("profiles/{eid}")]
    public async Task<IActionResult> GetProfiles([FromRoute] string eid, CancellationToken ct) =>
        Ok(await _esim.GetProfilesAsync(eid, ct));

    /// <summary>Get device hardware and firmware info.</summary>
    [HttpGet("devices/{eid}")]
    public async Task<IActionResult> GetDeviceInfo([FromRoute] string eid, CancellationToken ct) =>
        Ok(await _esim.GetDeviceInfoAsync(eid, ct));

    /// <summary>Factory-reset a device's eUICC (removes all profiles). Requires superadmin.</summary>
    [HttpPost("devices/{eid}/reset")]
    [Authorize(Roles = "superadmin")]
    public async Task<IActionResult> ResetDevice([FromRoute] string eid, CancellationToken ct) =>
        await _esim.ResetDeviceAsync(eid, ct) ? Ok() : StatusCode(502);

    /// <summary>Bulk provision multiple devices from a list of activation codes.</summary>
    [HttpPost("profiles/bulk")]
    public async Task<IActionResult> BulkProvision(
        [FromBody, Required] List<ProvisioningRequest> requests, CancellationToken ct) =>
        Ok(await _esim.BulkProvisionAsync(requests, ct));

    // ── Connectivity ─────────────────────────────────────────────────────────

    /// <summary>Get current connectivity status for a device.</summary>
    [HttpGet("connectivity/{eid}")]
    public async Task<IActionResult> GetConnectivityStatus([FromRoute] string eid, CancellationToken ct) =>
        Ok(await _esim.GetConnectivityStatusAsync(eid, ct));

    /// <summary>List available carriers in a country (ISO 3166-1 alpha-2).</summary>
    [HttpGet("connectivity/carriers")]
    [AllowAnonymous] // Carrier list is public info
    public async Task<IActionResult> GetCarriers([FromQuery, Required] string countryCode, CancellationToken ct) =>
        Ok(await _connectivity.GetAvailableCarriersAsync(countryCode, ct));

    /// <summary>Switch a device to a specific carrier.</summary>
    [HttpPost("connectivity/{eid}/switch")]
    public async Task<IActionResult> SwitchCarrier(
        [FromRoute] string eid, [FromBody, Required] SwitchCarrierRequest req, CancellationToken ct) =>
        await _connectivity.SwitchCarrierAsync(eid, req.CarrierId, ct) ? Ok() : StatusCode(502);

    /// <summary>Get the private APN configuration for a device.</summary>
    [HttpGet("connectivity/{eid}/apn")]
    public async Task<IActionResult> GetAPN([FromRoute] string eid, CancellationToken ct) =>
        Ok(await _connectivity.GetAPNConfigAsync(eid, ct));

    /// <summary>Update the private APN configuration for a device.</summary>
    [HttpPut("connectivity/{eid}/apn")]
    public async Task<IActionResult> UpdateAPN(
        [FromRoute] string eid, [FromBody, Required] APNConfig config, CancellationToken ct) =>
        await _connectivity.UpdateAPNConfigAsync(eid, config, ct) ? Ok() : StatusCode(502);

    /// <summary>Get data usage metrics for a device within a date range.</summary>
    [HttpGet("connectivity/{eid}/usage")]
    public async Task<IActionResult> GetUsage(
        [FromRoute] string eid,
        [FromQuery] DateTime? from, [FromQuery] DateTime? to,
        CancellationToken ct)
    {
        var range = new DateRange(from ?? DateTime.UtcNow.AddDays(-30), to ?? DateTime.UtcNow);
        return Ok(await _connectivity.GetUsageMetricsAsync(eid, range, ct));
    }

    /// <summary>Set a data usage alert threshold for a device.</summary>
    [HttpPost("connectivity/{eid}/alerts")]
    public async Task<IActionResult> SetUsageAlert(
        [FromRoute] string eid, [FromBody, Required] UsageAlert alert, CancellationToken ct) =>
        await _connectivity.SetUsageAlertAsync(eid, alert, ct) ? Ok() : StatusCode(502);

    // ── Device Authentication ────────────────────────────────────────────────

    /// <summary>Authenticate a device via challenge-response against its secure element.</summary>
    [HttpPost("auth/{eid}/challenge")]
    public async Task<IActionResult> AuthenticateDevice(
        [FromRoute] string eid, [FromBody, Required] AuthChallenge challenge, CancellationToken ct) =>
        Ok(await _deviceAuth.AuthenticateDeviceAsync(eid, challenge, ct));

    /// <summary>Get the KoreID linked to a device's EID.</summary>
    [HttpGet("auth/{eid}/koreid")]
    public async Task<IActionResult> GetKoreID([FromRoute] string eid, CancellationToken ct)
    {
        var koreId = await _deviceAuth.GetDeviceKoreIDAsync(eid, ct);
        return koreId != null ? Ok(new { eid, koreId }) : NotFound(new { eid });
    }

    /// <summary>Issue a device certificate signed by the KoreNet CA (via Key Vault HSM).</summary>
    [HttpPost("auth/{eid}/certificate")]
    public async Task<IActionResult> IssueCertificate(
        [FromRoute] string eid, [FromBody, Required] DeviceCertificateRequest request, CancellationToken ct)
    {
        var cert = await _deviceAuth.IssueCertificateAsync(eid, request, ct);
        var pem = "-----BEGIN CERTIFICATE-----\n"
            + Convert.ToBase64String(cert.RawData, Base64FormattingOptions.InsertLineBreaks)
            + "\n-----END CERTIFICATE-----";
        return Ok(new { eid, thumbprint = cert.Thumbprint, subject = cert.Subject, pem });
    }

    /// <summary>Revoke a device certificate by serial number.</summary>
    [HttpPost("auth/{eid}/certificate/{serialNumber}/revoke")]
    [Authorize(Roles = "superadmin,admin")]
    public async Task<IActionResult> RevokeCertificate(
        [FromRoute] string eid, [FromRoute] string serialNumber, CancellationToken ct) =>
        await _deviceAuth.RevokeCertificateAsync(eid, serialNumber, ct) ? Ok() : StatusCode(502);

    /// <summary>Rotate a device certificate (issue new, schedule revocation of old).</summary>
    [HttpPost("auth/{eid}/certificate/rotate")]
    public async Task<IActionResult> RotateCertificate([FromRoute] string eid, CancellationToken ct) =>
        await _deviceAuth.RotateCertificateAsync(eid, ct) ? Ok() : StatusCode(502);

    // ── Satellite Video ──────────────────────────────────────────────────────

    /// <summary>Start a geo-positioned satellite video stream from a field device.</summary>
    [HttpPost("satellite/streams")]
    public async Task<IActionResult> StartStream(
        [FromBody, Required] StartStreamRequest req, CancellationToken ct) =>
        Ok(await _satVideo.StartStreamAsync(req.EID, req.Location, ct));

    /// <summary>Stop a satellite video stream.</summary>
    [HttpDelete("satellite/streams/{streamId}")]
    public async Task<IActionResult> StopStream([FromRoute] string streamId, CancellationToken ct) =>
        await _satVideo.StopStreamAsync(streamId, ct) ? NoContent() : StatusCode(502);

    /// <summary>List all active satellite video streams across the fleet.</summary>
    [HttpGet("satellite/streams")]
    public async Task<IActionResult> GetActiveStreams(CancellationToken ct) =>
        Ok(await _satVideo.GetActiveStreamsAsync(ct));

    /// <summary>Initiate an encrypted satellite video call between two field devices.</summary>
    [HttpPost("satellite/calls")]
    public async Task<IActionResult> InitiateCall(
        [FromBody, Required] InitiateCallRequest req, CancellationToken ct) =>
        Ok(await _satVideo.InitiateCallAsync(req.InitiatorEID, req.ResponderEID, ct));

    /// <summary>End a satellite video call session.</summary>
    [HttpDelete("satellite/calls/{sessionId}")]
    public async Task<IActionResult> EndCall([FromRoute] string sessionId, CancellationToken ct) =>
        await _satVideo.EndCallAsync(sessionId, ct) ? NoContent() : StatusCode(502);

    /// <summary>eSIM module health check.</summary>
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        status = "healthy",
        module = "eSIM",
        version = "1.0.0",
        endpoints = new[] { "profiles", "connectivity", "auth", "satellite" },
        timestamp = DateTime.UtcNow
    });
}

// ── Request DTOs ──────────────────────────────────────────────────────────────

public record DownloadProfileRequest([Required] string EID, [Required] string ActivationCode, string? KoreID);
public record SwitchCarrierRequest([Required] string CarrierId);
public record StartStreamRequest([Required] string EID, [Required] GeoLocation Location);
public record InitiateCallRequest([Required] string InitiatorEID, [Required] string ResponderEID);
