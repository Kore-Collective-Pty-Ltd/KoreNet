namespace KoreTunnel.Module.Services;

public interface IKoreTunnelService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Tunnel Management
    Task<Tunnel> CreateTunnelAsync(CreateTunnelRequest request);
    Task<Tunnel> GetTunnelAsync(string tunnelId);
    Task<IEnumerable<Tunnel>> ListTunnelsAsync(TunnelQuery query);
    Task<bool> UpdateTunnelAsync(string tunnelId, TunnelUpdate update);
    Task<bool> DeleteTunnelAsync(string tunnelId);
    Task<bool> StartTunnelAsync(string tunnelId);
    Task<bool> StopTunnelAsync(string tunnelId);
    Task<TunnelStatus> GetTunnelStatusAsync(string tunnelId);
    
    // Connection Management
    Task<Connection> EstablishConnectionAsync(ConnectionRequest request);
    Task<bool> CloseConnectionAsync(string connectionId);
    Task<Connection> GetConnectionAsync(string connectionId);
    Task<IEnumerable<Connection>> GetActiveConnectionsAsync(string? tunnelId = null);
    Task<ConnectionMetrics> GetConnectionMetricsAsync(string connectionId);
    
    // Endpoint Management
    Task<Endpoint> RegisterEndpointAsync(RegisterEndpointRequest request);
    Task<Endpoint> GetEndpointAsync(string endpointId);
    Task<IEnumerable<Endpoint>> ListEndpointsAsync(string? tunnelId = null);
    Task<bool> UpdateEndpointAsync(string endpointId, EndpointUpdate update);
    Task<bool> DeleteEndpointAsync(string endpointId);
    Task<EndpointHealth> CheckEndpointHealthAsync(string endpointId);
    
    // Security
    Task<bool> ConfigureEncryptionAsync(string tunnelId, EncryptionConfig config);
    Task<EncryptionConfig> GetEncryptionConfigAsync(string tunnelId);
    Task<bool> RotateKeysAsync(string tunnelId);
    Task<Certificate> GetCertificateAsync(string tunnelId);
    Task<bool> UpdateCertificateAsync(string tunnelId, CertificateUpdate update);
    Task<IEnumerable<AccessRule>> GetAccessRulesAsync(string tunnelId);
    Task<bool> AddAccessRuleAsync(string tunnelId, AccessRule rule);
    Task<bool> RemoveAccessRuleAsync(string tunnelId, string ruleId);
    
    // Traffic Management
    Task<TrafficStats> GetTrafficStatsAsync(string tunnelId, DateTime from, DateTime to);
    Task<bool> SetBandwidthLimitAsync(string tunnelId, BandwidthLimit limit);
    Task<BandwidthLimit> GetBandwidthLimitAsync(string tunnelId);
    Task<bool> ConfigureQoSAsync(string tunnelId, QoSConfig config);
    Task<QoSConfig> GetQoSConfigAsync(string tunnelId);
    
    // Monitoring & Logging
    Task<IEnumerable<TunnelEvent>> GetTunnelEventsAsync(string tunnelId, EventQuery query);
    Task<IEnumerable<TunnelAlert>> GetActiveAlertsAsync(string? tunnelId = null);
    Task<bool> AcknowledgeAlertAsync(string alertId);
    Task<TunnelMetrics> GetTunnelMetricsAsync(string tunnelId);
    Task<IEnumerable<TunnelMetrics>> GetAllTunnelMetricsAsync();
}

// Tunnel Types
public record CreateTunnelRequest(string Name, string SourceEndpoint, string TargetEndpoint, TunnelProtocol Protocol, bool AutoStart = false);
public record Tunnel(string TunnelId, string Name, string SourceEndpoint, string TargetEndpoint, TunnelProtocol Protocol, TunnelState State, DateTime CreatedAt, DateTime? LastConnected);
public record TunnelQuery(TunnelState? State = null, TunnelProtocol? Protocol = null, int Limit = 100);
public record TunnelUpdate(string? Name = null, string? SourceEndpoint = null, string? TargetEndpoint = null);
public record TunnelStatus(string TunnelId, TunnelState State, TimeSpan Uptime, int ActiveConnections, decimal ThroughputMbps, DateTime LastUpdated);
public enum TunnelProtocol { TCP, UDP, HTTP, HTTPS, WebSocket, gRPC }
public enum TunnelState { Created, Starting, Running, Stopping, Stopped, Error }

// Connection Types
public record ConnectionRequest(string TunnelId, string ClientId, Dictionary<string, string>? Metadata = null);
public record Connection(string ConnectionId, string TunnelId, string ClientId, string SourceAddress, string TargetAddress, DateTime EstablishedAt, ConnectionState State);
public record ConnectionMetrics(string ConnectionId, long BytesSent, long BytesReceived, TimeSpan Duration, int PacketsSent, int PacketsReceived, decimal Latency);
public enum ConnectionState { Connecting, Connected, Disconnecting, Disconnected, Error }

// Endpoint Types
public record RegisterEndpointRequest(string TunnelId, string Address, int Port, EndpointType Type, string? Label = null);
public record Endpoint(string EndpointId, string TunnelId, string Address, int Port, EndpointType Type, string? Label, bool IsActive, DateTime CreatedAt);
public record EndpointUpdate(string? Address = null, int? Port = null, string? Label = null, bool? IsActive = null);
public record EndpointHealth(string EndpointId, bool IsReachable, TimeSpan Latency, DateTime LastChecked, string? ErrorMessage);
public enum EndpointType { Source, Target, Relay }

// Security Types
public record EncryptionConfig(string Algorithm, int KeySize, bool PerfectForwardSecrecy, string? CipherSuite = null);
public record Certificate(string TunnelId, string Subject, string Issuer, DateTime ValidFrom, DateTime ValidTo, string Thumbprint, bool IsValid);
public record CertificateUpdate(string CertificatePem, string PrivateKeyPem, string? CACertificatePem = null);
public record AccessRule(string RuleId, string Type, string Value, AccessAction Action, int Priority);
public enum AccessAction { Allow, Deny }

// Traffic Types
public record TrafficStats(string TunnelId, long TotalBytesSent, long TotalBytesReceived, int TotalConnections, decimal AverageThroughputMbps, DateTime From, DateTime To);
public record BandwidthLimit(decimal MaxUploadMbps, decimal MaxDownloadMbps, bool IsEnabled);
public record QoSConfig(int Priority, decimal MinBandwidthMbps, decimal MaxLatencyMs, bool DropOnCongestion);

// Monitoring Types
public record TunnelEvent(string EventId, string TunnelId, string EventType, string Description, DateTime Timestamp, Dictionary<string, object>? Details = null);
public record EventQuery(string? EventType = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record TunnelAlert(string AlertId, string TunnelId, string Type, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged);
public record TunnelMetrics(string TunnelId, TunnelState State, int ActiveConnections, decimal ThroughputMbps, decimal Latency, decimal PacketLoss, DateTime Timestamp);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveTunnels, int TotalConnections);
