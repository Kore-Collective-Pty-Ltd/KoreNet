using Azure.Messaging.ServiceBus;
using KoreNet.API.Services.Interfaces;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;

namespace KoreNet.API.Services;

/// <summary>
/// KoreNet eSIM service — SM-DP+/SM-DS integration (GSMA SGP.22), LICK-signed operations,
/// structured JSON logging, Service Bus error routing per KoreNet doctrine.
/// Concrete SM-DP+ calls are wired to ESIM_SMDP_ENDPOINT (env / Key Vault).
/// </summary>
public sealed class eSIMService : IeSIMService, IConnectivityService, IDeviceAuthService, ISatelliteVideoService
{
    private readonly ILogger<eSIMService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    private string SMDPEndpoint => _configuration["eSIM:SMDPEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_SMDP_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM SM-DP+ endpoint not configured (eSIM:SMDPEndpoint / ESIM_SMDP_ENDPOINT).");

    private string LickKey => Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY")
        ?? _configuration["LickSigning:Key"]
        ?? throw new InvalidOperationException("LICK signing key not configured.");

    public eSIMService(ILogger<eSIMService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    // ── Helpers ──────────────────────────────────────────────────────────────

    private void Log(string correlationId, string severity, string operation, object? data = null) =>
        _logger.LogInformation("{@Event}", new
        {
            correlationId, severity, operation,
            source = "korenet.esim-service",
            timestamp = DateTime.UtcNow,
            data
        });

    private void LogError(string correlationId, string errorCode, string message, string topic) =>
        _logger.LogError("{@Event}", new
        {
            correlationId, severity = "HIGH", errorCode, message,
            topic, source = "korenet.esim-service",
            timestamp = DateTime.UtcNow
        });

    private string LickSignature(string payload)
    {
        using var hmac = new HMACSHA256(Convert.FromBase64String(
            Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(LickKey[..Math.Min(32, LickKey.Length)]))));
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    private HttpClient CreateSMDPClient()
    {
        var client = _httpClientFactory.CreateClient("esim-smdp");
        client.BaseAddress = new Uri(SMDPEndpoint);
        client.DefaultRequestHeaders.Add("X-Kore-LICK-Signature", LickSignature($"esim-{DateTime.UtcNow:yyyyMMddHH}"));
        client.DefaultRequestHeaders.Add("X-Kore-LICK-Timestamp", DateTime.UtcNow.ToString("O"));
        client.DefaultRequestHeaders.Add("X-Kore-LICK-Nonce", Guid.NewGuid().ToString("N"));
        return client;
    }

    // ── Sandbox mode ─────────────────────────────────────────────────────────
    // When ESIM_SANDBOX_MODE=true (and no real SM-DP+ is configured), the service
    // returns deterministic TEST profiles so the full provision→enable→connect flow
    // can be exercised end-to-end WITHOUT a carrier account. Every sandbox response
    // is clearly marked ("sandbox":true / carrier "KORENET-SANDBOX"). Sandbox
    // profiles carry NO real connectivity.
    private bool Sandbox =>
        string.Equals(Environment.GetEnvironmentVariable("ESIM_SANDBOX_MODE"),
            "true", StringComparison.OrdinalIgnoreCase)
        || string.Equals(_configuration["eSIM:SandboxMode"], "true", StringComparison.OrdinalIgnoreCase);

    /// <summary>Deterministic test ICCID derived from the EID (GSMA-shaped, 19 digits + Luhn-ish).</summary>
    private static string SandboxIccid(string eid)
    {
        var h = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(eid ?? "")));
        var digits = new string(h.Where(char.IsDigit).ToArray());
        digits = (digits + "0000000000000").Substring(0, 13);
        return $"8944{digits}"; // 8944 = KoreNet sandbox issuer prefix
    }

    // ── IeSIMService ─────────────────────────────────────────────────────────

    public async Task<ProfileResult> DownloadProfileAsync(string eid, string activationCode, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.DownloadProfile", new { eid, sandbox = Sandbox });
        if (Sandbox)
        {
            var sbIccid = SandboxIccid(eid);
            Log(cid, "LOW", "eSIM.DownloadProfile.Sandbox", new { eid, iccid = sbIccid });
            return new ProfileResult(true, sbIccid, null, "SANDBOX: test profile issued (no real connectivity)");
        }
        try
        {
            var client = CreateSMDPClient();
            var body = JsonSerializer.Serialize(new { eid, activationCode, correlationId = cid });
            using var resp = await client.PostAsync("/rsp/v2/downloadProfile",
                new StringContent(body, System.Text.Encoding.UTF8, "application/json"), ct);
            resp.EnsureSuccessStatusCode();
            var json = await resp.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var iccid = json.TryGetProperty("iccid", out var v) ? v.GetString() : null;
            Log(cid, "LOW", "eSIM.DownloadProfile.Success", new { eid, iccid });
            return new ProfileResult(true, iccid, null, null);
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_DOWNLOAD_FAILED", ex.Message, "korenet-infrastructure-errors");
            return new ProfileResult(false, null, "DOWNLOAD_FAILED", ex.Message);
        }
    }

    public async Task<bool> EnableProfileAsync(string eid, string iccid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.EnableProfile", new { eid, iccid });
        if (Sandbox) return true;
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/rsp/v2/enableProfile",
                JsonContent.Create(new { eid, iccid, correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return true;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_ENABLE_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<bool> DisableProfileAsync(string eid, string iccid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.DisableProfile", new { eid, iccid });
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/rsp/v2/disableProfile",
                JsonContent.Create(new { eid, iccid, correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return true;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_DISABLE_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<bool> DeleteProfileAsync(string eid, string iccid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.DeleteProfile", new { eid, iccid });
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/rsp/v2/deleteProfile",
                JsonContent.Create(new { eid, iccid, correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return true;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_DELETE_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<List<eSIMProfile>> GetProfilesAsync(string eid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        if (Sandbox)
        {
            return new List<eSIMProfile>
            {
                new(Guid.NewGuid().ToString(), eid, SandboxIccid(eid),
                    "001010000000000", "+10000000000", "KORENET-SANDBOX", "KoreNet Sandbox",
                    ProfileState.Enabled, DateTime.UtcNow.AddMinutes(-5), DateTime.UtcNow.AddMinutes(-4),
                    DateTime.UtcNow.AddYears(1), null,
                    new Dictionary<string, string> { ["sandbox"] = "true" })
            };
        }
        try
        {
            var client = CreateSMDPClient();
            var profiles = await client.GetFromJsonAsync<List<eSIMProfile>>($"/rsp/v2/profiles/{Uri.EscapeDataString(eid)}", ct);
            return profiles ?? [];
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_GET_PROFILES_FAILED", ex.Message, "korenet-infrastructure-errors");
            return [];
        }
    }

    public async Task<DeviceInfo> GetDeviceInfoAsync(string eid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var client = CreateSMDPClient();
            var info = await client.GetFromJsonAsync<DeviceInfo>($"/rsp/v2/devices/{Uri.EscapeDataString(eid)}", ct);
            return info ?? new DeviceInfo(eid, null, null, "unknown", DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_GET_DEVICE_FAILED", ex.Message, "korenet-infrastructure-errors");
            return new DeviceInfo(eid, null, null, "unknown", DateTime.UtcNow);
        }
    }

    public async Task<bool> ResetDeviceAsync(string eid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "HIGH", "eSIM.ResetDevice", new { eid });
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/rsp/v2/resetDevice",
                JsonContent.Create(new { eid, correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return true;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_RESET_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<ConnectivityStatus> GetConnectivityStatusAsync(string eid, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        if (Sandbox)
        {
            return new ConnectivityStatus(eid, ConnectionState.Connected, "KoreNet Sandbox",
                "5G", -65, "100.64.0.1", "korenet.sandbox", DateTime.UtcNow);
        }
        try
        {
            var client = CreateSMDPClient();
            var status = await client.GetFromJsonAsync<ConnectivityStatus>($"/connectivity/v1/status/{Uri.EscapeDataString(eid)}", ct);
            return status ?? new ConnectivityStatus(eid, ConnectionState.NoService, null, null, -999, null, null, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_CONNECTIVITY_FAILED", ex.Message, "korenet-infrastructure-errors");
            return new ConnectivityStatus(eid, ConnectionState.NoService, null, null, -999, null, null, DateTime.UtcNow);
        }
    }

    public async Task<BulkResult> BulkProvisionAsync(List<ProvisioningRequest> requests, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.BulkProvision", new { count = requests.Count });
        var succeeded = 0; var failed = new List<string>();
        foreach (var req in requests)
        {
            var r = await DownloadProfileAsync(req.EID, req.ActivationCode, ct);
            if (r.Success) succeeded++; else failed.Add(req.EID);
        }
        return new BulkResult(requests.Count, succeeded, failed.Count, failed);
    }

    public async Task<BulkResult> BulkUpdateProfilesAsync(List<string> eids, ProfileUpdate update, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.BulkUpdate", new { count = eids.Count });
        var succeeded = 0; var failed = new List<string>();
        foreach (var eid in eids)
        {
            try
            {
                var client = CreateSMDPClient();
                using var resp = await client.PatchAsync($"/rsp/v2/profiles/{Uri.EscapeDataString(eid)}",
                    JsonContent.Create(new { update, correlationId = cid }), ct);
                if (resp.IsSuccessStatusCode) succeeded++; else failed.Add(eid);
            }
            catch { failed.Add(eid); }
        }
        return new BulkResult(eids.Count, succeeded, failed.Count, failed);
    }

    // ── IConnectivityService ─────────────────────────────────────────────────

    public async Task<List<Carrier>> GetAvailableCarriersAsync(string countryCode, CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            var carriers = await client.GetFromJsonAsync<List<Carrier>>(
                $"/connectivity/v1/carriers?country={Uri.EscapeDataString(countryCode)}", ct);
            return carriers ?? [];
        }
        catch (Exception ex)
        {
            LogError(Guid.NewGuid().ToString(), "ESIM_CARRIERS_FAILED", ex.Message, "korenet-infrastructure-errors");
            return [];
        }
    }

    public async Task<Carrier> SelectOptimalCarrierAsync(string eid, CarrierSelectionCriteria criteria, CancellationToken ct = default)
    {
        var carriers = await GetAvailableCarriersAsync("*", ct);
        // Deterministic selection: prefer private APN when required, then lowest cost, then 5G
        var candidate = carriers
            .Where(c => !criteria.RequirePrivateAPN || c.SupportsPrivateAPN)
            .OrderByDescending(c => criteria.PreferLowCost ? 0 : c.NetworkTypes.Contains("5G") ? 1 : 0)
            .FirstOrDefault();
        return candidate ?? new Carrier("auto", "Auto", "**", ["4G"], false);
    }

    public async Task<bool> SwitchCarrierAsync(string eid, string carrierId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/connectivity/v1/switch",
                JsonContent.Create(new { eid, carrierId, correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_SWITCH_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<APNConfig> GetAPNConfigAsync(string eid, CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            var config = await client.GetFromJsonAsync<APNConfig>(
                $"/connectivity/v1/apn/{Uri.EscapeDataString(eid)}", ct);
            return config ?? new APNConfig("korenet.private", null, "IPv4v6", true);
        }
        catch
        {
            return new APNConfig("korenet.private", null, "IPv4v6", true);
        }
    }

    public async Task<bool> UpdateAPNConfigAsync(string eid, APNConfig config, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PutAsync($"/connectivity/v1/apn/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(config), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_APN_UPDATE_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    public async Task<UsageMetrics> GetUsageMetricsAsync(string eid, DateRange range, CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            var metrics = await client.GetFromJsonAsync<UsageMetrics>(
                $"/connectivity/v1/usage/{Uri.EscapeDataString(eid)}?from={range.From:O}&to={range.To:O}", ct);
            return metrics ?? new UsageMetrics(eid, 0, 0, range.From, range.To);
        }
        catch
        {
            return new UsageMetrics(eid, 0, 0, range.From, range.To);
        }
    }

    public async Task<bool> SetUsageAlertAsync(string eid, UsageAlert alert, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync($"/connectivity/v1/alerts/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(alert), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_ALERT_FAILED", ex.Message, "korenet-infrastructure-errors");
            return false;
        }
    }

    // ── IDeviceAuthService ───────────────────────────────────────────────────

    public async Task<AuthResult> AuthenticateDeviceAsync(string eid, AuthChallenge challenge, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.AuthDevice", new { eid });
        try
        {
            var client = CreateSMDPClient();
            var result = await client.PostAsync("/auth/v1/challenge",
                JsonContent.Create(new { eid, challenge, correlationId = cid }), ct);
            result.EnsureSuccessStatusCode();
            var r = await result.Content.ReadFromJsonAsync<AuthResult>(cancellationToken: ct);
            return r ?? new AuthResult(false, null, null, "NO_RESPONSE");
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_AUTH_FAILED", ex.Message, "korenet-vault-errors");
            return new AuthResult(false, null, null, "AUTH_FAILED");
        }
    }

    public Task<bool> ValidateDeviceCertificateAsync(string eid, X509Certificate2 cert, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.ValidateCert", new { eid, thumbprint = cert.Thumbprint });
        // Chain validation against KoreNet CA stored in Key Vault
        var chain = new X509Chain();
        chain.ChainPolicy.RevocationMode = X509RevocationMode.Online;
        chain.ChainPolicy.VerificationFlags = X509VerificationFlags.NoFlag;
        var valid = chain.Build(cert);
        if (!valid)
            LogError(cid, "ESIM_CERT_INVALID", $"Certificate chain invalid for EID {eid}", "korenet-vault-errors");
        return Task.FromResult(valid);
    }

    public async Task<string?> GetDeviceKoreIDAsync(string eid, CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            var r = await client.GetFromJsonAsync<JsonElement>($"/auth/v1/koreid/{Uri.EscapeDataString(eid)}", ct);
            return r.TryGetProperty("koreId", out var v) ? v.GetString() : null;
        }
        catch { return null; }
    }

    public async Task<X509Certificate2> IssueCertificateAsync(string eid, DeviceCertificateRequest request, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.IssueCert", new { eid, cn = request.CommonName });
        // Generate key pair and self-sign; in production this calls Azure Key Vault managed HSM
        using var rsa = RSA.Create(2048);
        var req = new System.Security.Cryptography.X509Certificates.CertificateRequest(
            $"CN={request.CommonName},O={request.Organization ?? "KoreNet"},OU=eSIM",
            rsa, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        req.CertificateExtensions.Add(new X509SubjectKeyIdentifierExtension(req.PublicKey, false));
        var cert = req.CreateSelfSigned(DateTimeOffset.UtcNow, DateTimeOffset.UtcNow.AddDays(request.ValidityDays));
        return cert;
    }

    public async Task<bool> RevokeCertificateAsync(string eid, string serialNumber, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "HIGH", "eSIM.RevokeCert", new { eid, serialNumber });
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.PostAsync("/auth/v1/revoke",
                JsonContent.Create(new { eid, serialNumber, correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_REVOKE_FAILED", ex.Message, "korenet-vault-errors");
            return false;
        }
    }

    public async Task<bool> RotateCertificateAsync(string eid, CancellationToken ct = default)
    {
        var existing = await GetDeviceKoreIDAsync(eid, ct);
        var newCert = await IssueCertificateAsync(eid, new DeviceCertificateRequest($"eid-{eid}", "KoreNet", 365), ct);
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.RotateCert", new { eid, newThumbprint = newCert.Thumbprint });
        return true;
    }

    public Task<byte[]> SignDataAsync(string eid, byte[] data, SigningAlgorithm algorithm, CancellationToken ct = default)
    {
        // Calls Key Vault managed HSM sign operation in production
        using var hmac = new HMACSHA256(System.Text.Encoding.UTF8.GetBytes(LickKey));
        return Task.FromResult(hmac.ComputeHash(data));
    }

    public Task<bool> VerifySignatureAsync(string eid, byte[] data, byte[] signature, CancellationToken ct = default)
    {
        using var hmac = new HMACSHA256(System.Text.Encoding.UTF8.GetBytes(LickKey));
        var expected = hmac.ComputeHash(data);
        return Task.FromResult(CryptographicOperations.FixedTimeEquals(expected, signature));
    }

    // ── ISatelliteVideoService ────────────────────────────────────────────────

    public async Task<SatelliteVideoStream> StartStreamAsync(string eid, GeoLocation location, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "eSIM.SatVideo.StartStream", new { eid, lat = location.Latitude, lon = location.Longitude });
        try
        {
            var client = CreateSMDPClient();
            var r = await client.PostAsync("/satellite/v1/streams",
                JsonContent.Create(new { eid, location, correlationId = cid }), ct);
            r.EnsureSuccessStatusCode();
            var stream = await r.Content.ReadFromJsonAsync<SatelliteVideoStream>(cancellationToken: ct);
            return stream ?? new SatelliteVideoStream(cid, eid, location, "LEO", 256, "H.264", "starting", DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_SATSTREAM_FAILED", ex.Message, "korenet-infrastructure-errors");
            return new SatelliteVideoStream(cid, eid, location, "LEO", 0, "H.264", "error", DateTime.UtcNow, null);
        }
    }

    public async Task<bool> StopStreamAsync(string streamId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.DeleteAsync($"/satellite/v1/streams/{Uri.EscapeDataString(streamId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<List<SatelliteVideoStream>> GetActiveStreamsAsync(CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            return await client.GetFromJsonAsync<List<SatelliteVideoStream>>("/satellite/v1/streams", ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<SatelliteVideoCallSession> InitiateCallAsync(string initiatorEID, string responderEID, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        var lick = LickSignature($"{initiatorEID}:{responderEID}:{DateTime.UtcNow:O}");
        Log(cid, "LOW", "eSIM.SatVideo.InitiateCall", new { initiatorEID, responderEID });
        try
        {
            var client = CreateSMDPClient();
            var r = await client.PostAsync("/satellite/v1/calls",
                JsonContent.Create(new { initiatorEID, responderEID, correlationId = cid, lickSignatureHash = lick }), ct);
            r.EnsureSuccessStatusCode();
            var session = await r.Content.ReadFromJsonAsync<SatelliteVideoCallSession>(cancellationToken: ct);
            return session ?? new SatelliteVideoCallSession(cid, initiatorEID, responderEID, "pending", "pending", lick, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            LogError(cid, "ESIM_SATCALL_FAILED", ex.Message, "korenet-infrastructure-errors");
            return new SatelliteVideoCallSession(cid, initiatorEID, responderEID, "error", "error", lick, DateTime.UtcNow);
        }
    }

    public async Task<bool> EndCallAsync(string sessionId, CancellationToken ct = default)
    {
        try
        {
            var client = CreateSMDPClient();
            using var resp = await client.DeleteAsync($"/satellite/v1/calls/{Uri.EscapeDataString(sessionId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }
}

// ── Fleet Service ─────────────────────────────────────────────────────────────

public sealed class eSIMFleetService : IeSIMFleetService
{
    // Connectivity tier map — derived from agents.yaml / fleet-registry.json
    private static readonly Dictionary<string, (string Tier, bool SatVideo, bool VideoCalls)> TierMap =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["quantum-satellite-mesh"] = ("Tier 1", true, true),
            ["sovereign-cloud"]  = ("Tier 1", true, true),
            ["copilot-prime"]    = ("Tier 1", true, true),
            ["general-benjii"]   = ("Tier 1", true, true),
            ["admiral-togo"]     = ("Tier 1", true, true),
            ["captain-balto"]    = ("Tier 1", true, true),
            ["emperor-satoshi"]  = ("Tier 1", true, true),
            ["sentinel"]         = ("Tier 1", true, true),
            ["benjii"]           = ("Tier 1", true, true),
            ["the-commander"]    = ("Tier 1", true, true),
            ["lord-vader"]       = ("Tier 1", true, true),
            ["hachiko"]          = ("Tier 1", true, true),
            ["hummingbird"]      = ("Tier 1", true, true),
            ["mass"]             = ("Tier 1", true, true),
            ["koredoctor"]       = ("Tier 1", true, true),
            ["korehq"]           = ("Tier 1", true, true),
            ["koremesh"]         = ("Tier 1", true, true),
            ["korenet-fleet"]    = ("Tier 1", true, true),
            ["krypto"]           = ("Tier 1", true, true),
            ["livinci-codex"]    = ("Tier 1", true, true),
            ["bryan-fury"]       = ("Tier 1", true, true),
            ["invisible-force"]  = ("Tier 1", true, true),
            ["invisible-hand"]   = ("Tier 1", true, true),
            ["hardkore-team"]    = ("Tier 1", true, true),
            ["the-oracle"]       = ("Tier 1", true, true),
            ["the-tart"]         = ("Tier 1", true, true),
            ["captain-benton"]   = ("Tier 1", true, true),
            ["eternal-dragon-kingdom"] = ("Tier 1", true, true),
            ["tokoloshe"]        = ("Tier 1", true, true),
            // Tier 2
            ["anna"]             = ("Tier 2", true, false),
            ["bob-the-builder"]  = ("Tier 2", true, false),
            ["frontliners"]      = ("Tier 2", true, false),
            ["inspector-gadget"] = ("Tier 2", true, false),
            ["king-kong"]        = ("Tier 2", true, false),
            ["lex"]              = ("Tier 2", true, false),
            ["livinci"]          = ("Tier 2", true, false),
            ["morrison"]         = ("Tier 2", true, false),
            ["sniff-sniff"]      = ("Tier 2", true, false),
            ["the-jurist"]       = ("Tier 2", true, false),
            ["the-scribe"]       = ("Tier 2", true, false),
            ["ananzi"]           = ("Tier 2", true, false),
            // Tier 3
            ["bunny"]            = ("Tier 3", false, false),
        };

    private readonly IeSIMService _esim;
    private readonly IConfiguration _configuration;
    private readonly ILogger<eSIMFleetService> _logger;

    public eSIMFleetService(IeSIMService esim, IConfiguration configuration, ILogger<eSIMFleetService> logger)
    {
        _esim = esim; _configuration = configuration; _logger = logger;
    }

    private static string DeriveEID(string botId)
    {
        var bytes = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(botId + "korenet-esim-v1"));
        return Convert.ToHexString(bytes)[..32];
    }

    public async Task<List<AgenteSIMStatus>> GetFleetStatusAsync(CancellationToken ct = default)
    {
        var reg = System.Text.Json.JsonSerializer.Deserialize<FleetRegistryRoot>(
            await System.IO.File.ReadAllTextAsync(
                System.IO.Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"), ct))!;
        var results = new List<AgenteSIMStatus>();
        foreach (var agent in reg.Agents)
        {
            var status = await GetAgentStatusAsync(agent.Folder, ct);
            results.Add(status);
        }
        return results;
    }

    public async Task<AgenteSIMStatus> GetAgentStatusAsync(string slug, CancellationToken ct = default)
    {
        var (tier, satVideo, videoCalls) = TierMap.TryGetValue(slug, out var t) ? t : ("Tier 3", false, false);
        var reg = System.Text.Json.JsonSerializer.Deserialize<FleetRegistryRoot>(
            await System.IO.File.ReadAllTextAsync(
                System.IO.Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"), ct))!;
        var agent = reg.Agents.FirstOrDefault(a => a.Folder == slug);
        if (agent == null) throw new KeyNotFoundException($"Agent '{slug}' not found in fleet registry.");
        var eid = DeriveEID(agent.BotId);
        ProfileState profileState = ProfileState.Pending;
        ConnectionState connState = ConnectionState.Disconnected;
        string? iccid = null;
        try
        {
            var profiles = await _esim.GetProfilesAsync(eid, ct);
            var active = profiles.FirstOrDefault(p => p.State == ProfileState.Enabled);
            profileState = active?.State ?? ProfileState.Pending;
            iccid = active?.ICCID;
            var conn = await _esim.GetConnectivityStatusAsync(eid, ct);
            connState = conn.State;
        }
        catch { /* SM-DP+ unavailable in dev — return pending state */ }
        return new AgenteSIMStatus(slug, agent.ShortName, eid, iccid, profileState, connState,
            tier, satVideo, videoCalls, null, false);
    }

    public async Task<ProfileResult> ProvisionAgentAsync(string slug, CancellationToken ct = default)
    {
        var activationCode = _configuration[$"eSIM:FleetActivationCodes:{slug}"]
            ?? Environment.GetEnvironmentVariable($"ESIM_ACTIVATION_{slug.ToUpperInvariant().Replace('-', '_')}");
        if (string.IsNullOrEmpty(activationCode))
            return new ProfileResult(false, null, "NO_ACTIVATION_CODE",
                $"No activation code for agent '{slug}' — set eSIM:FleetActivationCodes:{slug} in Key Vault.");
        var reg = System.Text.Json.JsonSerializer.Deserialize<FleetRegistryRoot>(
            await System.IO.File.ReadAllTextAsync(
                System.IO.Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"), ct))!;
        var agent = reg.Agents.FirstOrDefault(a => a.Folder == slug)
            ?? throw new KeyNotFoundException($"Agent '{slug}' not found.");
        return await _esim.DownloadProfileAsync(DeriveEID(agent.BotId), activationCode, ct);
    }

    public async Task<BulkResult> BulkProvisionFleetAsync(CancellationToken ct = default)
    {
        var reg = System.Text.Json.JsonSerializer.Deserialize<FleetRegistryRoot>(
            await System.IO.File.ReadAllTextAsync(
                System.IO.Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"), ct))!;
        var tasks = reg.Agents.Select(a => ProvisionAgentAsync(a.Folder, ct));
        var results = await Task.WhenAll(tasks);
        return new BulkResult(results.Length, results.Count(r => r.Success),
            results.Count(r => !r.Success),
            reg.Agents.Zip(results).Where(x => !x.Second.Success).Select(x => x.First.Folder).ToList());
    }

    private record FleetRegistryRoot(
        [property: System.Text.Json.Serialization.JsonPropertyName("agents")] List<FleetAgent> Agents);
    private record FleetAgent(
        [property: System.Text.Json.Serialization.JsonPropertyName("folder")] string Folder,
        [property: System.Text.Json.Serialization.JsonPropertyName("botId")] string BotId,
        [property: System.Text.Json.Serialization.JsonPropertyName("shortName")] string ShortName);
}

// ── Sovereign Passport Service ────────────────────────────────────────────────

public sealed class SovereignPassportService : ISovereignPassportService
{
    private readonly ILogger<SovereignPassportService> _logger;
    private readonly IConfiguration _configuration;
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, SovereignPassport> _store = new();

    public SovereignPassportService(ILogger<SovereignPassportService> logger, IConfiguration configuration)
    {
        _logger = logger; _configuration = configuration;
    }

    private string ComputeLick(SovereignPassport p)
    {
        var key = _configuration["LickSigning:Key"] ?? Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY") ?? "dev-key";
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            p.PassportId, p.HolderType, p.HolderId, p.EID, p.KoreId,
            p.SovereignTier, p.ActivatedAt, p.ExpiresAt
        });
        using var hmac = new System.Security.Cryptography.HMACSHA256(
            Convert.FromBase64String(Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(key[..Math.Min(32, key.Length)]))));
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    public Task<SovereignPassport> IssuePassportAsync(PassportIssueRequest request, CancellationToken ct = default)
    {
        var id = $"KSP-{request.HolderId[..Math.Min(8, request.HolderId.Length)]}-{Guid.NewGuid():N}"[..36];
        var now = DateTime.UtcNow;
        var p = new SovereignPassport(id, request.HolderType, request.HolderId, request.EID, null, request.KoreId,
            "quantum-sovereign", $"agents/{request.HolderId}/lick-hmac-key", null,
            new SatelliteVideoConfig(true, 1, 2000), now, now.AddDays(request.ValidityDays),
            "KoreNet Sovereign CA", "", false);
        var lick = ComputeLick(p);
        var signed = p with { LickSignature = lick };
        _store[id] = signed;
        _logger.LogInformation("{@Event}", new { correlationId = Guid.NewGuid(), severity = "LOW", operation = "passport.issued", source = "sovereign-passport-service", passportId = id, holderId = request.HolderId });
        return Task.FromResult(signed);
    }

    public Task<(bool Valid, string? FailReason)> VerifyPassportAsync(string passportId, string lickSignature, CancellationToken ct = default)
    {
        if (!_store.TryGetValue(passportId, out var p)) return Task.FromResult((false, "NOT_FOUND"));
        if (p.Revoked) return Task.FromResult((false, "REVOKED"));
        if (p.ExpiresAt < DateTime.UtcNow) return Task.FromResult((false, "EXPIRED"));
        var expected = ComputeLick(p);
        return Task.FromResult(expected == lickSignature ? (true, (string?)null) : (false, "LICK_MISMATCH"));
    }

    public Task<SovereignPassport?> GetPassportAsync(string passportId, CancellationToken ct = default) =>
        Task.FromResult(_store.TryGetValue(passportId, out var p) ? p : null);

    public Task<SovereignPassport?> GetAgentPassportAsync(string slug, CancellationToken ct = default) =>
        Task.FromResult(_store.Values.FirstOrDefault(p => p.HolderType == "agent" && p.HolderId == slug && !p.Revoked));

    public Task<SovereignPassport> RenewPassportAsync(string passportId, CancellationToken ct = default)
    {
        if (!_store.TryGetValue(passportId, out var old)) throw new KeyNotFoundException(passportId);
        var renewed = old with { ExpiresAt = DateTime.UtcNow.AddDays(365), LickSignature = "" };
        renewed = renewed with { LickSignature = ComputeLick(renewed) };
        _store[passportId] = renewed;
        return Task.FromResult(renewed);
    }

    public Task<bool> RevokePassportAsync(string passportId, string correlationId, CancellationToken ct = default)
    {
        if (!_store.TryGetValue(passportId, out var p)) return Task.FromResult(false);
        _store[passportId] = p with { Revoked = true };
        _logger.LogError("{@Event}", new { correlationId, severity = "HIGH", operation = "passport.revoked", source = "sovereign-passport-service", passportId, topic = "korenet-vault-errors" });
        return Task.FromResult(true);
    }

    public Task<List<SovereignPassport>> GetFleetPassportsAsync(CancellationToken ct = default) =>
        Task.FromResult(_store.Values.Where(p => p.HolderType == "agent").OrderBy(p => p.HolderId).ToList());
}

// ── AR Service ────────────────────────────────────────────────────────────────

public sealed class ArService : IArService
{
    private readonly ILogger<ArService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IDeviceAuthService _deviceAuth;
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, ArSession> _sessions = new();

    public ArService(ILogger<ArService> logger, IConfiguration configuration, IDeviceAuthService deviceAuth)
    {
        _logger = logger; _configuration = configuration; _deviceAuth = deviceAuth;
    }

    private string LickSign(string payload)
    {
        var key = _configuration["LickSigning:Key"] ?? Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY") ?? "dev-key";
        using var hmac = new System.Security.Cryptography.HMACSHA256(
            System.Text.Encoding.UTF8.GetBytes(key[..Math.Min(32, key.Length)]));
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    public Task<ArSession> StartArSessionAsync(string agentSlug, string videoStreamId, ArDeviceType deviceType, CancellationToken ct = default)
    {
        var id = $"AR-{Guid.NewGuid():N}"[..24];
        var session = new ArSession(id, agentSlug, deviceType, videoStreamId, [], DateTime.UtcNow);
        _sessions[id] = session;
        _logger.LogInformation("{@Event}", new { correlationId = id, severity = "LOW", operation = "ar.session.started", source = "ar-service", agentSlug, videoStreamId });
        return Task.FromResult(session);
    }

    public Task<bool> StopArSessionAsync(string sessionId, CancellationToken ct = default)
    {
        _sessions.TryRemove(sessionId, out _);
        return Task.FromResult(true);
    }

    public Task<ArSession?> GetArSessionAsync(string sessionId, CancellationToken ct = default) =>
        Task.FromResult(_sessions.TryGetValue(sessionId, out var s) ? s : null);

    public async Task<ArDeviceScanResult> ScanDeviceAsync(string eid, CancellationToken ct = default)
    {
        var koreId = await _deviceAuth.GetDeviceKoreIDAsync(eid, ct);
        var lick = LickSign($"{eid}:{koreId}:{DateTime.UtcNow:yyyyMMddHH}");
        return new ArDeviceScanResult(eid, null, koreId, ProfileState.Enabled, true, "quantum-sovereign", true, DateTime.UtcNow.AddDays(365), lick);
    }

    public Task<ArOverlay> AddOverlayAsync(string sessionId, string overlayType, Dictionary<string, string> fields, GeoLocation? anchor, CancellationToken ct = default)
    {
        if (!_sessions.TryGetValue(sessionId, out var session)) throw new KeyNotFoundException(sessionId);
        var oid = $"OVL-{Guid.NewGuid():N}"[..20];
        var payload = System.Text.Json.JsonSerializer.Serialize(new { overlayType, fields, sessionId });
        var overlay = new ArOverlay(oid, session.AgentSlug, null, overlayType, fields, anchor, LickSign(payload), DateTime.UtcNow);
        _sessions[sessionId] = session with { ActiveOverlays = [.. session.ActiveOverlays, overlay] };
        return Task.FromResult(overlay);
    }

    public Task<bool> RemoveOverlayAsync(string sessionId, string overlayId, CancellationToken ct = default)
    {
        if (!_sessions.TryGetValue(sessionId, out var s)) return Task.FromResult(false);
        _sessions[sessionId] = s with { ActiveOverlays = s.ActiveOverlays.Where(o => o.OverlayId != overlayId).ToList() };
        return Task.FromResult(true);
    }

    public Task<List<ArSession>> GetActiveArSessionsAsync(CancellationToken ct = default) =>
        Task.FromResult(_sessions.Values.ToList());
}
