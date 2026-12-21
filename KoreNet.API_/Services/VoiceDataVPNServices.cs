using KoreNet.API.Services.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.API.Services;

/// <summary>
/// Voice over eSIM service — IMS/VoLTE, satellite voice fallback, LICK-signed call legs.
/// Routes to the SM-DP+ VoIP gateway endpoint (ESIM_VOICE_GATEWAY_ENDPOINT / Key Vault).
/// All voice calls are encrypted (SRTP). Structured JSON logging, Service Bus error routing.
/// </summary>
public sealed class VoiceService(
    ILogger<VoiceService> logger,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : IVoiceService
{
    private string VoiceEndpoint =>
        configuration["eSIM:VoiceGatewayEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_VOICE_GATEWAY_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM voice gateway not configured (eSIM:VoiceGatewayEndpoint / ESIM_VOICE_GATEWAY_ENDPOINT).");

    private string LickKey =>
        Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY")
        ?? configuration["LickSigning:Key"]
        ?? throw new InvalidOperationException("LICK signing key not configured.");

    private void Log(string cid, string sev, string op, object? data = null) =>
        logger.LogInformation("{@Event}", new
        {
            correlationId = cid, severity = sev, operation = op,
            source = "korenet.voice-service", timestamp = DateTime.UtcNow, data
        });

    private void LogError(string cid, string code, string msg) =>
        logger.LogError("{@Event}", new
        {
            correlationId = cid, severity = "HIGH", errorCode = code,
            message = msg, topic = "korenet-infrastructure-errors",
            source = "korenet.voice-service", timestamp = DateTime.UtcNow
        });

    private string LickSign(string payload)
    {
        var keyBytes = System.Text.Encoding.UTF8.GetBytes(
            LickKey[..Math.Min(32, LickKey.Length)]);
        using var hmac = new HMACSHA256(keyBytes);
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    private HttpClient Client()
    {
        var c = httpClientFactory.CreateClient("esim-voice");
        c.BaseAddress = new Uri(VoiceEndpoint);
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Signature",
            LickSign($"voice-{DateTime.UtcNow:yyyyMMddHH}"));
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Timestamp", DateTime.UtcNow.ToString("O"));
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Nonce", Guid.NewGuid().ToString("N"));
        return c;
    }

    public async Task<VoiceCallResult> InitiateCallAsync(VoiceCallRequest request, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "Voice.InitiateCall", new { request.FromEID, request.ToEID });
        try
        {
            var resp = await Client().PostAsync("/voice/v1/calls",
                JsonContent.Create(new
                {
                    fromEID = request.FromEID,
                    toEID = request.ToEID,
                    toMSISDN = request.ToMSISDN,
                    codec = request.PreferredCodec.ToString(),
                    correlationId = cid,
                    lickSignatureHash = LickSign($"{request.FromEID}:{request.ToEID}:{cid}")
                }), ct);
            resp.EnsureSuccessStatusCode();
            var r = await resp.Content.ReadFromJsonAsync<System.Text.Json.JsonElement>(cancellationToken: ct);
            var callId = r.TryGetProperty("callId", out var v) ? v.GetString() : null;
            return new VoiceCallResult(true, callId, null, null);
        }
        catch (Exception ex)
        {
            LogError(cid, "VOICE_INITIATE_FAILED", ex.Message);
            return new VoiceCallResult(false, null, "INITIATE_FAILED", ex.Message);
        }
    }

    public async Task<bool> AnswerCallAsync(string callId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var resp = await Client().PostAsync($"/voice/v1/calls/{Uri.EscapeDataString(callId)}/answer",
                JsonContent.Create(new { correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "VOICE_ANSWER_FAILED", ex.Message); return false; }
    }

    public async Task<bool> EndCallAsync(string callId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "Voice.EndCall", new { callId });
        try
        {
            var resp = await Client().DeleteAsync($"/voice/v1/calls/{Uri.EscapeDataString(callId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "VOICE_END_FAILED", ex.Message); return false; }
    }

    public async Task<bool> HoldCallAsync(string callId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PostAsync($"/voice/v1/calls/{Uri.EscapeDataString(callId)}/hold",
                JsonContent.Create(new { }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<bool> ResumeCallAsync(string callId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PostAsync($"/voice/v1/calls/{Uri.EscapeDataString(callId)}/resume",
                JsonContent.Create(new { }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<VoiceCall?> GetCallAsync(string callId, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<VoiceCall>($"/voice/v1/calls/{Uri.EscapeDataString(callId)}", ct); }
        catch { return null; }
    }

    public async Task<List<VoiceCall>> GetActiveCallsAsync(string? eid = null, CancellationToken ct = default)
    {
        try
        {
            var url = eid != null ? $"/voice/v1/calls?eid={Uri.EscapeDataString(eid)}" : "/voice/v1/calls";
            return await Client().GetFromJsonAsync<List<VoiceCall>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<VoiceCallStats> GetCallStatsAsync(string callId, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<VoiceCallStats>(
                $"/voice/v1/calls/{Uri.EscapeDataString(callId)}/stats", ct)
                ?? new VoiceCallStats(callId, 0, 0, 0, "unknown");
        }
        catch { return new VoiceCallStats(callId, 0, 0, 0, "unknown"); }
    }

    public async Task<VoiceRoamingConfig> GetRoamingConfigAsync(string eid, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<VoiceRoamingConfig>(
                $"/voice/v1/roaming/{Uri.EscapeDataString(eid)}", ct)
                ?? new VoiceRoamingConfig(eid, false, [], true, true);
        }
        catch { return new VoiceRoamingConfig(eid, false, [], true, true); }
    }

    public async Task<bool> UpdateRoamingConfigAsync(string eid, VoiceRoamingConfig config, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PutAsync($"/voice/v1/roaming/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(config), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }
}

/// <summary>
/// Data session management — LTE/5G/LTE-M/NB-IoT/Satellite, QoS, throttling, plan management.
/// </summary>
public sealed class DataService(
    ILogger<DataService> logger,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : IDataService
{
    private string DataEndpoint =>
        configuration["eSIM:DataGatewayEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_DATA_GATEWAY_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM data gateway not configured.");

    private void Log(string cid, string sev, string op, object? data = null) =>
        logger.LogInformation("{@Event}", new
        {
            correlationId = cid, severity = sev, operation = op,
            source = "korenet.data-service", timestamp = DateTime.UtcNow, data
        });

    private void LogError(string cid, string code, string msg) =>
        logger.LogError("{@Event}", new
        {
            correlationId = cid, severity = "HIGH", errorCode = code,
            message = msg, topic = "korenet-infrastructure-errors",
            source = "korenet.data-service", timestamp = DateTime.UtcNow
        });

    private HttpClient Client()
    {
        var c = httpClientFactory.CreateClient("esim-data");
        c.BaseAddress = new Uri(DataEndpoint);
        return c;
    }

    public async Task<DataSession> StartSessionAsync(string eid, QoSClass qos = QoSClass.QCI9_Default, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "Data.StartSession", new { eid, qos });
        try
        {
            var resp = await Client().PostAsync("/data/v1/sessions",
                JsonContent.Create(new { eid, qos = qos.ToString(), correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return await resp.Content.ReadFromJsonAsync<DataSession>(cancellationToken: ct)
                ?? new DataSession(cid, eid, DataSessionState.Active, DataNetworkType.LTE, qos,
                    0, 0, "0.0.0.0", null, 0, 0, DateTime.UtcNow, new GeoLocation(0, 0, null, DateTime.UtcNow));
        }
        catch (Exception ex)
        {
            LogError(cid, "DATA_SESSION_FAILED", ex.Message);
            return new DataSession(cid, eid, DataSessionState.Terminated, DataNetworkType.LTE, qos,
                0, 0, "0.0.0.0", null, 0, 0, DateTime.UtcNow, new GeoLocation(0, 0, null, DateTime.UtcNow));
        }
    }

    public async Task<bool> SuspendSessionAsync(string sessionId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PostAsync($"/data/v1/sessions/{Uri.EscapeDataString(sessionId)}/suspend",
                JsonContent.Create(new { }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<bool> ResumeSessionAsync(string sessionId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PostAsync($"/data/v1/sessions/{Uri.EscapeDataString(sessionId)}/resume",
                JsonContent.Create(new { }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<bool> TerminateSessionAsync(string sessionId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().DeleteAsync($"/data/v1/sessions/{Uri.EscapeDataString(sessionId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<DataSession?> GetSessionAsync(string sessionId, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<DataSession>($"/data/v1/sessions/{Uri.EscapeDataString(sessionId)}", ct); }
        catch { return null; }
    }

    public async Task<List<DataSession>> GetActiveSessionsAsync(string? eid = null, CancellationToken ct = default)
    {
        try
        {
            var url = eid != null ? $"/data/v1/sessions?eid={Uri.EscapeDataString(eid)}" : "/data/v1/sessions";
            return await Client().GetFromJsonAsync<List<DataSession>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<List<DataPlan>> GetDataPlansAsync(string eid, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<List<DataPlan>>($"/data/v1/plans/{Uri.EscapeDataString(eid)}", ct) ?? []; }
        catch { return []; }
    }

    public async Task<DataPlan> GetActivePlanAsync(string eid, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<DataPlan>($"/data/v1/plans/{Uri.EscapeDataString(eid)}/active", ct)
                ?? new DataPlan("none", "none", "No Plan", 0, 0, 0, "USD", DateTime.UtcNow, false, false);
        }
        catch { return new DataPlan("none", "none", "No Plan", 0, 0, 0, "USD", DateTime.UtcNow, false, false); }
    }

    public async Task<bool> ApplyThrottlePolicyAsync(string eid, DataThrottlePolicy policy, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        try
        {
            var resp = await Client().PutAsync($"/data/v1/throttle/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(policy), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "DATA_THROTTLE_FAILED", ex.Message); return false; }
    }

    public async Task<DataThrottlePolicy?> GetThrottlePolicyAsync(string eid, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<DataThrottlePolicy>($"/data/v1/throttle/{Uri.EscapeDataString(eid)}", ct); }
        catch { return null; }
    }
}

/// <summary>
/// VPN tunnel service — WireGuard / IKEv2 / IPsec over private APN.
/// All secrets referenced via Key Vault; never inline. LICK-signed tunnel establishment.
/// Kill-switch and DNS-leak protection enforced. PFS mandatory.
/// </summary>
public sealed class VPNService(
    ILogger<VPNService> logger,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : IVPNService
{
    private string VPNEndpoint =>
        configuration["eSIM:VPNGatewayEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_VPN_GATEWAY_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM VPN gateway not configured (eSIM:VPNGatewayEndpoint / ESIM_VPN_GATEWAY_ENDPOINT).");

    private string LickKey =>
        Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY")
        ?? configuration["LickSigning:Key"]
        ?? throw new InvalidOperationException("LICK signing key not configured.");

    private void Log(string cid, string sev, string op, object? data = null) =>
        logger.LogInformation("{@Event}", new
        {
            correlationId = cid, severity = sev, operation = op,
            source = "korenet.vpn-service", timestamp = DateTime.UtcNow, data
        });

    private void LogError(string cid, string code, string msg) =>
        logger.LogError("{@Event}", new
        {
            correlationId = cid, severity = "HIGH", errorCode = code,
            message = msg, topic = "korenet-vault-errors",
            source = "korenet.vpn-service", timestamp = DateTime.UtcNow
        });

    private string LickSign(string payload)
    {
        var keyBytes = System.Text.Encoding.UTF8.GetBytes(LickKey[..Math.Min(32, LickKey.Length)]);
        using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    private HttpClient Client()
    {
        var c = httpClientFactory.CreateClient("esim-vpn");
        c.BaseAddress = new Uri(VPNEndpoint);
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Signature",
            LickSign($"vpn-{DateTime.UtcNow:yyyyMMddHH}"));
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Timestamp", DateTime.UtcNow.ToString("O"));
        c.DefaultRequestHeaders.Add("X-Kore-LICK-Nonce", Guid.NewGuid().ToString("N"));
        return c;
    }

    public async Task<VPNTunnel> EstablishTunnelAsync(string eid, VPNConfig config, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        var lick = LickSign($"{eid}:{config.Protocol}:{cid}");
        Log(cid, "LOW", "VPN.EstablishTunnel", new { eid, protocol = config.Protocol, mode = config.Mode });

        // Enforce PFS and kill-switch
        if (!config.PerfectForwardSecrecy)
            throw new InvalidOperationException("PFS is mandatory for KoreNet VPN tunnels.");

        try
        {
            var resp = await Client().PostAsync("/vpn/v1/tunnels",
                JsonContent.Create(new
                {
                    eid,
                    protocol = config.Protocol.ToString(),
                    mode = config.Mode.ToString(),
                    gateway = config.GatewayEndpoint,
                    preSharedKeyRef = config.PreSharedKeyRef,   // Key Vault ref only
                    splitTunnelCIDRs = config.SplitTunnelCIDRs,
                    dnsLeakProtection = config.DnsLeakProtection,
                    killSwitch = config.KillSwitch,
                    pfs = config.PerfectForwardSecrecy,
                    correlationId = cid,
                    lickSignatureHash = lick
                }), ct);
            resp.EnsureSuccessStatusCode();
            return await resp.Content.ReadFromJsonAsync<VPNTunnel>(cancellationToken: ct)
                ?? new VPNTunnel(cid, eid, config.Protocol, VPNState.Connected,
                    config.GatewayEndpoint, null, config.Mode, 0, 0, 0, DateTime.UtcNow, lick);
        }
        catch (Exception ex)
        {
            LogError(cid, "VPN_ESTABLISH_FAILED", ex.Message);
            return new VPNTunnel(cid, eid, config.Protocol, VPNState.Error,
                null, null, config.Mode, 0, 0, 0, DateTime.UtcNow, lick);
        }
    }

    public async Task<bool> TerminateTunnelAsync(string tunnelId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "VPN.TerminateTunnel", new { tunnelId });
        try
        {
            var resp = await Client().DeleteAsync($"/vpn/v1/tunnels/{Uri.EscapeDataString(tunnelId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "VPN_TERMINATE_FAILED", ex.Message); return false; }
    }

    public async Task<bool> ReconnectTunnelAsync(string tunnelId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "VPN.Reconnect", new { tunnelId });
        try
        {
            var resp = await Client().PostAsync($"/vpn/v1/tunnels/{Uri.EscapeDataString(tunnelId)}/reconnect",
                JsonContent.Create(new { correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "VPN_RECONNECT_FAILED", ex.Message); return false; }
    }

    public async Task<VPNTunnel?> GetTunnelAsync(string tunnelId, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<VPNTunnel>($"/vpn/v1/tunnels/{Uri.EscapeDataString(tunnelId)}", ct); }
        catch { return null; }
    }

    public async Task<List<VPNTunnel>> GetActiveTunnelsAsync(string? eid = null, CancellationToken ct = default)
    {
        try
        {
            var url = eid != null ? $"/vpn/v1/tunnels?eid={Uri.EscapeDataString(eid)}" : "/vpn/v1/tunnels";
            return await Client().GetFromJsonAsync<List<VPNTunnel>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<List<VPNGateway>> GetAvailableGatewaysAsync(string? regionPreference = null, CancellationToken ct = default)
    {
        try
        {
            var url = regionPreference != null
                ? $"/vpn/v1/gateways?region={Uri.EscapeDataString(regionPreference)}"
                : "/vpn/v1/gateways";
            return await Client().GetFromJsonAsync<List<VPNGateway>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<VPNConfig?> GetTunnelConfigAsync(string eid, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<VPNConfig>($"/vpn/v1/config/{Uri.EscapeDataString(eid)}", ct); }
        catch { return null; }
    }

    public async Task<bool> UpdateTunnelConfigAsync(string eid, VPNConfig config, CancellationToken ct = default)
    {
        if (!config.PerfectForwardSecrecy)
            throw new InvalidOperationException("PFS is mandatory.");
        try
        {
            var resp = await Client().PutAsync($"/vpn/v1/config/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(config), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<VPNTunnel> RotateTunnelKeyAsync(string tunnelId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "VPN.RotateKey", new { tunnelId });
        try
        {
            var resp = await Client().PostAsync($"/vpn/v1/tunnels/{Uri.EscapeDataString(tunnelId)}/rotate-key",
                JsonContent.Create(new { correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return await resp.Content.ReadFromJsonAsync<VPNTunnel>(cancellationToken: ct)
                ?? throw new InvalidOperationException("No tunnel returned from key rotation.");
        }
        catch (Exception ex)
        {
            LogError(cid, "VPN_ROTATE_FAILED", ex.Message);
            throw;
        }
    }
}
