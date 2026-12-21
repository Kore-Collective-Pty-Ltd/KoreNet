using KoreNet.API.Services.Interfaces;

namespace KoreNet.API.Services.Interfaces;

// ─── Voice Service Models ─────────────────────────────────────────────────────

public enum VoiceCallState { Idle, Ringing, Connected, OnHold, Ended, Failed }
public enum VoiceCodec { G711, G722, OPUS, AMR_WB, EVS }
public enum VoiceQuality { Excellent, Good, Fair, Poor }

public record VoiceCall(
    string CallId,
    string FromEID,
    string ToEID,
    string? ToMSISDN,
    VoiceCallState State,
    VoiceCodec Codec,
    VoiceQuality Quality,
    int Jitter_ms,
    int PacketLoss_pct,
    int MOS,                     // Mean Opinion Score 1-5
    DateTime StartedAt,
    DateTime? ConnectedAt,
    DateTime? EndedAt,
    string LickSignatureHash);

public record VoiceCallRequest(string FromEID, string ToEID, string? ToMSISDN, VoiceCodec PreferredCodec = VoiceCodec.OPUS);
public record VoiceCallResult(bool Success, string? CallId, string? ErrorCode, string? ErrorMessage);
public record VoiceCallStats(string CallId, int DurationSeconds, int MOS, decimal DataMB, string? TerminationReason);

public record VoiceRoamingConfig(
    string EID,
    bool RoamingEnabled,
    string[] AllowedCountryCodes,
    bool VoiceOverLteEnabled,
    bool VoiceOverWifiEnabled);

// ─── Data Service Models ──────────────────────────────────────────────────────

public enum DataSessionState { Active, Suspended, Terminated }
public enum DataNetworkType { LTE, LTE_M, NB_IoT, FiveG, FiveG_SA, Satellite }
public enum QoSClass { QCI1_VoIP, QCI4_Video, QCI6_TCP_Data, QCI9_Default }

public record DataSession(
    string SessionId,
    string EID,
    DataSessionState State,
    DataNetworkType NetworkType,
    QoSClass QoS,
    long UplinkBytes,
    long DownlinkBytes,
    string IPAddress,
    string? IPv6Address,
    int Throughput_kbps,
    int Latency_ms,
    DateTime StartedAt,
    GeoLocation Location);

public record DataPlan(
    string PlanId,
    string CarrierId,
    string Name,
    long AllowanceBytes,
    long UsedBytes,
    decimal CostPerMB,
    string Currency,
    DateTime ExpiresAt,
    bool IsUnlimited,
    bool SupportsRoaming);

public record DataThrottlePolicy(
    string EID,
    int? MaxThroughput_kbps,
    QoSClass? MinQoS,
    bool ThrottleAfterQuota,
    int ThrottledThroughput_kbps);

// ─── VPN Service Models ───────────────────────────────────────────────────────

public enum VPNProtocol { WireGuard, IKEv2, OpenVPN, IPsec }
public enum VPNState { Disconnected, Connecting, Connected, Reconnecting, Error }
public enum VPNTunnelMode { FullTunnel, SplitTunnel, PrivateAPNOnly }

public record VPNTunnel(
    string TunnelId,
    string EID,
    VPNProtocol Protocol,
    VPNState State,
    string? RemoteEndpoint,
    string? AssignedIP,
    VPNTunnelMode Mode,
    long BytesSent,
    long BytesReceived,
    int LatencyOverhead_ms,
    DateTime EstablishedAt,
    string LickSignatureHash);

public record VPNConfig(
    VPNProtocol Protocol,
    VPNTunnelMode Mode,
    string GatewayEndpoint,
    string PreSharedKeyRef,    // Key Vault reference — never inline
    string[]? SplitTunnelCIDRs,
    bool DnsLeakProtection,
    bool KillSwitch,
    bool PerfectForwardSecrecy);

public record VPNGateway(
    string GatewayId,
    string Region,
    string Endpoint,
    VPNProtocol[] SupportedProtocols,
    bool IsPrivateAPN,
    int ActiveTunnels,
    int MaxTunnels);

// ─── Interfaces ───────────────────────────────────────────────────────────────

public interface IVoiceService
{
    Task<VoiceCallResult> InitiateCallAsync(VoiceCallRequest request, CancellationToken ct = default);
    Task<bool> AnswerCallAsync(string callId, CancellationToken ct = default);
    Task<bool> EndCallAsync(string callId, CancellationToken ct = default);
    Task<bool> HoldCallAsync(string callId, CancellationToken ct = default);
    Task<bool> ResumeCallAsync(string callId, CancellationToken ct = default);
    Task<VoiceCall?> GetCallAsync(string callId, CancellationToken ct = default);
    Task<List<VoiceCall>> GetActiveCallsAsync(string? eid = null, CancellationToken ct = default);
    Task<VoiceCallStats> GetCallStatsAsync(string callId, CancellationToken ct = default);
    Task<VoiceRoamingConfig> GetRoamingConfigAsync(string eid, CancellationToken ct = default);
    Task<bool> UpdateRoamingConfigAsync(string eid, VoiceRoamingConfig config, CancellationToken ct = default);
}

public interface IDataService
{
    Task<DataSession> StartSessionAsync(string eid, QoSClass qos = QoSClass.QCI9_Default, CancellationToken ct = default);
    Task<bool> SuspendSessionAsync(string sessionId, CancellationToken ct = default);
    Task<bool> ResumeSessionAsync(string sessionId, CancellationToken ct = default);
    Task<bool> TerminateSessionAsync(string sessionId, CancellationToken ct = default);
    Task<DataSession?> GetSessionAsync(string sessionId, CancellationToken ct = default);
    Task<List<DataSession>> GetActiveSessionsAsync(string? eid = null, CancellationToken ct = default);
    Task<List<DataPlan>> GetDataPlansAsync(string eid, CancellationToken ct = default);
    Task<DataPlan> GetActivePlanAsync(string eid, CancellationToken ct = default);
    Task<bool> ApplyThrottlePolicyAsync(string eid, DataThrottlePolicy policy, CancellationToken ct = default);
    Task<DataThrottlePolicy?> GetThrottlePolicyAsync(string eid, CancellationToken ct = default);
}

public interface IVPNService
{
    Task<VPNTunnel> EstablishTunnelAsync(string eid, VPNConfig config, CancellationToken ct = default);
    Task<bool> TerminateTunnelAsync(string tunnelId, CancellationToken ct = default);
    Task<bool> ReconnectTunnelAsync(string tunnelId, CancellationToken ct = default);
    Task<VPNTunnel?> GetTunnelAsync(string tunnelId, CancellationToken ct = default);
    Task<List<VPNTunnel>> GetActiveTunnelsAsync(string? eid = null, CancellationToken ct = default);
    Task<List<VPNGateway>> GetAvailableGatewaysAsync(string? regionPreference = null, CancellationToken ct = default);
    Task<VPNConfig?> GetTunnelConfigAsync(string eid, CancellationToken ct = default);
    Task<bool> UpdateTunnelConfigAsync(string eid, VPNConfig config, CancellationToken ct = default);
    Task<VPNTunnel> RotateTunnelKeyAsync(string tunnelId, CancellationToken ct = default);
}
