using System.ComponentModel.DataAnnotations;
using System.Security.Cryptography.X509Certificates;

namespace KoreNet.API.Services.Interfaces;

// ─── Data Models ─────────────────────────────────────────────────────────────

public enum ProfileState { Pending, Downloaded, Enabled, Disabled, Deleted, Error }
public enum ConnectionState { Connected, Disconnected, Roaming, Limited, NoService }
public enum SigningAlgorithm { EcdsaP256, RsaPss, HmacSha256 }

public record eSIMProfile(
    string Id,
    string EID,
    string ICCID,
    string? IMSI,
    string? MSISDN,
    string? CarrierId,
    string? CarrierName,
    ProfileState State,
    DateTime ProvisionedAt,
    DateTime? ActivatedAt,
    DateTime? ExpiresAt,
    string? KoreID,
    Dictionary<string, string>? Metadata);

public record DeviceInfo(string EID, string? Model, string? Manufacturer, string FirmwareVersion, DateTime LastSeen);
public record ConnectivityStatus(string EID, ConnectionState State, string? CurrentCarrier, string? NetworkType,
    int SignalStrengthDbm, string? IPAddress, string? APN, DateTime LastSeen);
public record UsageMetrics(string EID, long DataBytesUsed, long DataBytesAllowed, DateTime PeriodStart, DateTime PeriodEnd);
public record GeoLocation(double Latitude, double Longitude, double? AltitudeMeters, DateTime FixedAt);
public record Carrier(string Id, string Name, string CountryCode, string[] NetworkTypes, bool SupportsPrivateAPN);
public record APNConfig(string APN, string? Username, string IPType, bool MmsTlsEnabled);
public record ProfileResult(bool Success, string? ICCID, string? ErrorCode, string? ErrorMessage);
public record BulkResult(int Requested, int Succeeded, int Failed, List<string> FailedEIDs);
public record ProvisioningRequest(string EID, string ActivationCode, string? KoreID);
public record ProfileUpdate(string? CarrierId, bool? ForceEnabled);
public record CarrierSelectionCriteria(string? PreferredNetworkType, bool PreferLowCost, bool RequirePrivateAPN);
public record UsageAlert(long ThresholdBytes, string? WebhookUrl, string? ServiceBusTopic);
public record DateRange(DateTime From, DateTime To);
public record AuthChallenge(string ChallengeNonce, string Algorithm);
public record AuthResult(bool Authenticated, string? DeviceKoreID, string? SignedChallenge, string? ErrorCode);
public record DeviceCertificateRequest(string CommonName, string? Organization, int ValidityDays);

// ─── Satellite Video Models ───────────────────────────────────────────────────

public record SatelliteVideoStream(
    string StreamId, string EID, GeoLocation Location,
    string SatelliteLink, int BitrateKbps, string Codec,
    string Status, DateTime StartedAt, string? ViewerUrl);

public record SatelliteVideoCallSession(
    string SessionId, string InitiatorEID, string ResponderEID,
    string SignallingState, string MediaState,
    string LickSignatureHash, DateTime CreatedAt);

// ─── Interfaces ───────────────────────────────────────────────────────────────

public interface IeSIMService
{
    Task<ProfileResult> DownloadProfileAsync(string eid, string activationCode, CancellationToken ct = default);
    Task<bool> EnableProfileAsync(string eid, string iccid, CancellationToken ct = default);
    Task<bool> DisableProfileAsync(string eid, string iccid, CancellationToken ct = default);
    Task<bool> DeleteProfileAsync(string eid, string iccid, CancellationToken ct = default);
    Task<List<eSIMProfile>> GetProfilesAsync(string eid, CancellationToken ct = default);
    Task<DeviceInfo> GetDeviceInfoAsync(string eid, CancellationToken ct = default);
    Task<bool> ResetDeviceAsync(string eid, CancellationToken ct = default);
    Task<ConnectivityStatus> GetConnectivityStatusAsync(string eid, CancellationToken ct = default);
    Task<BulkResult> BulkProvisionAsync(List<ProvisioningRequest> requests, CancellationToken ct = default);
    Task<BulkResult> BulkUpdateProfilesAsync(List<string> eids, ProfileUpdate update, CancellationToken ct = default);
}

public interface IConnectivityService
{
    Task<List<Carrier>> GetAvailableCarriersAsync(string countryCode, CancellationToken ct = default);
    Task<Carrier> SelectOptimalCarrierAsync(string eid, CarrierSelectionCriteria criteria, CancellationToken ct = default);
    Task<bool> SwitchCarrierAsync(string eid, string carrierId, CancellationToken ct = default);
    Task<APNConfig> GetAPNConfigAsync(string eid, CancellationToken ct = default);
    Task<bool> UpdateAPNConfigAsync(string eid, APNConfig config, CancellationToken ct = default);
    Task<UsageMetrics> GetUsageMetricsAsync(string eid, DateRange range, CancellationToken ct = default);
    Task<bool> SetUsageAlertAsync(string eid, UsageAlert alert, CancellationToken ct = default);
}

public interface IDeviceAuthService
{
    Task<AuthResult> AuthenticateDeviceAsync(string eid, AuthChallenge challenge, CancellationToken ct = default);
    Task<bool> ValidateDeviceCertificateAsync(string eid, X509Certificate2 cert, CancellationToken ct = default);
    Task<string?> GetDeviceKoreIDAsync(string eid, CancellationToken ct = default);
    Task<X509Certificate2> IssueCertificateAsync(string eid, DeviceCertificateRequest request, CancellationToken ct = default);
    Task<bool> RevokeCertificateAsync(string eid, string serialNumber, CancellationToken ct = default);
    Task<bool> RotateCertificateAsync(string eid, CancellationToken ct = default);
    Task<byte[]> SignDataAsync(string eid, byte[] data, SigningAlgorithm algorithm, CancellationToken ct = default);
    Task<bool> VerifySignatureAsync(string eid, byte[] data, byte[] signature, CancellationToken ct = default);
}

public interface ISatelliteVideoService
{
    Task<SatelliteVideoStream> StartStreamAsync(string eid, GeoLocation location, CancellationToken ct = default);
    Task<bool> StopStreamAsync(string streamId, CancellationToken ct = default);
    Task<List<SatelliteVideoStream>> GetActiveStreamsAsync(CancellationToken ct = default);
    Task<SatelliteVideoCallSession> InitiateCallAsync(string initiatorEID, string responderEID, CancellationToken ct = default);
    Task<bool> EndCallAsync(string sessionId, CancellationToken ct = default);
}

// ── Fleet eSIM ────────────────────────────────────────────────────────────────

public record AgenteSIMStatus(
    string Slug, string ShortName, string? EID, string? ICCID,
    ProfileState ProfileState, ConnectionState ConnectivityState,
    string ConnectivityTier, bool SatelliteVideoEnabled, bool VideoCallsEnabled,
    string? PassportId, bool PassportValid);

public interface IeSIMFleetService
{
    Task<List<AgenteSIMStatus>> GetFleetStatusAsync(CancellationToken ct = default);
    Task<AgenteSIMStatus> GetAgentStatusAsync(string slug, CancellationToken ct = default);
    Task<ProfileResult> ProvisionAgentAsync(string slug, CancellationToken ct = default);
    Task<BulkResult> BulkProvisionFleetAsync(CancellationToken ct = default);
}

// ── Sovereign Passport ────────────────────────────────────────────────────────

public record SovereignPassport(
    string PassportId, string HolderType, string HolderId,
    string EID, string? ICCID, string? KoreId,
    string SovereignTier, string LickKeyRef,
    string? MtlsCertThumbprint,
    SatelliteVideoConfig SatelliteVideo,
    DateTime ActivatedAt, DateTime ExpiresAt,
    string IssuedBy, string LickSignature, bool Revoked);

public record SatelliteVideoConfig(bool Enabled, int Tier, int MaxBitrateKbps);

public record PassportIssueRequest([Required] string HolderType, [Required] string HolderId,
    [Required] string EID, string? KoreId, int ValidityDays = 365);

public record PassportVerifyRequest([Required] string PassportId, [Required] string LickSignature);

public interface ISovereignPassportService
{
    Task<SovereignPassport> IssuePassportAsync(PassportIssueRequest request, CancellationToken ct = default);
    Task<(bool Valid, string? FailReason)> VerifyPassportAsync(string passportId, string lickSignature, CancellationToken ct = default);
    Task<SovereignPassport?> GetPassportAsync(string passportId, CancellationToken ct = default);
    Task<SovereignPassport?> GetAgentPassportAsync(string slug, CancellationToken ct = default);
    Task<SovereignPassport> RenewPassportAsync(string passportId, CancellationToken ct = default);
    Task<bool> RevokePassportAsync(string passportId, string correlationId, CancellationToken ct = default);
    Task<List<SovereignPassport>> GetFleetPassportsAsync(CancellationToken ct = default);
}

// ── Augmented Reality ─────────────────────────────────────────────────────────

public enum ArDeviceType { HoloLens2, MetaQuest, AppleVisionPro, WebXR, Mobile }

public record ArOverlay(
    string OverlayId, string EID, string? KoreId,
    string OverlayType,  // "device-status" | "passport-hud" | "geo-waypoint" | "alert"
    Dictionary<string, string> Fields,
    GeoLocation? AnchorLocation,
    string LickSignature,
    DateTime RenderedAt);

public record ArSession(
    string SessionId, string AgentSlug, ArDeviceType DeviceType,
    string VideoStreamId, List<ArOverlay> ActiveOverlays,
    DateTime StartedAt);

public record ArDeviceScanResult(
    string EID, string? ICCID, string? KoreId,
    ProfileState ProfileState, bool PassportValid, string? SovereignTier,
    bool CertificateValid, DateTime? CertExpiry, string LickSignature);

public interface IArService
{
    /// <summary>Start an AR session overlaid on a satellite video stream.</summary>
    Task<ArSession> StartArSessionAsync(string agentSlug, string videoStreamId, ArDeviceType deviceType, CancellationToken ct = default);

    /// <summary>Stop an AR session and archive the signed overlay log.</summary>
    Task<bool> StopArSessionAsync(string sessionId, CancellationToken ct = default);

    /// <summary>Get the current AR session for an agent.</summary>
    Task<ArSession?> GetArSessionAsync(string sessionId, CancellationToken ct = default);

    /// <summary>Scan a device in the camera view and return its eSIM + passport status as AR data.</summary>
    Task<ArDeviceScanResult> ScanDeviceAsync(string eid, CancellationToken ct = default);

    /// <summary>Add or update an AR overlay on a live session (LICK-signed).</summary>
    Task<ArOverlay> AddOverlayAsync(string sessionId, string overlayType, Dictionary<string, string> fields, GeoLocation? anchor, CancellationToken ct = default);

    /// <summary>Remove an overlay from a live AR session.</summary>
    Task<bool> RemoveOverlayAsync(string sessionId, string overlayId, CancellationToken ct = default);

    /// <summary>Get all active AR sessions across the fleet.</summary>
    Task<List<ArSession>> GetActiveArSessionsAsync(CancellationToken ct = default);
}
