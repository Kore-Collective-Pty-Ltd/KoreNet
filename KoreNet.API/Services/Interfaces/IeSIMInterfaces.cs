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
