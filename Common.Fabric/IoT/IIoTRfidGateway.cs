using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.IoT
{
    /// <summary>
    /// Gateway interface for IoT RFID Commodity Tracking System
    /// Connects to real IoT infrastructure at https://iot-rfid.korenet.cloud
    /// As per U.B.L. Whitepaper V2.0 Layer 0 - Physical Asset Layer
    /// </summary>
    public interface IIoTRfidGateway
    {
        Task<SensorReadingResponse> GetSensorReadingAsync(string sensorId, string assetId, CancellationToken ct = default);
        Task<IReadOnlyList<SensorReadingResponse>> GetVaultSensorReadingsAsync(string vaultId, CancellationToken ct = default);
        Task<RfidTagVerificationResponse> VerifyRfidTagsAsync(IEnumerable<string> tagIds, CancellationToken ct = default);
        Task<TagRegistrationResponse> RegisterTagAsync(TagRegistrationRequest request, CancellationToken ct = default);
        Task<TagLocationResponse> GetTagLocationAsync(string tagId, CancellationToken ct = default);
        Task<TagHistoryResponse> GetTagHistoryAsync(string tagId, CancellationToken ct = default);
        Task<InventoryReconciliationResponse> ReconcileInventoryAsync(string vaultId, CancellationToken ct = default);
    }

    public class SensorReadingResponse
    {
        public bool Success { get; set; }
        public string SensorId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public string SensorType { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
        public string Unit { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public bool IsValid { get; set; }
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class RfidTagVerificationResponse
    {
        public bool Success { get; set; }
        public int TotalTags { get; set; }
        public int VerifiedCount { get; set; }
        public bool AllValid { get; set; }
        public List<RfidTagStatusResponse> TagVerifications { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class RfidTagStatusResponse
    {
        public string TagId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public DateTime LastScanned { get; set; }
        public string Location { get; set; } = string.Empty;
    }

    public class TagRegistrationRequest
    {
        public string RfidId { get; set; } = string.Empty;
        public string CommodityType { get; set; } = string.Empty;
        public decimal Weight { get; set; }
        public decimal Purity { get; set; }
        public DateTime MintDate { get; set; }
        public string GpsLocation { get; set; } = string.Empty;
    }

    public class TagRegistrationResponse
    {
        public bool Success { get; set; }
        public string TagId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TagLocationResponse
    {
        public bool Success { get; set; }
        public string TagId { get; set; } = string.Empty;
        public string GpsCoordinates { get; set; } = string.Empty;
        public string FacilityId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TagHistoryResponse
    {
        public bool Success { get; set; }
        public string TagId { get; set; } = string.Empty;
        public List<TagHistoryEntry> History { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TagHistoryEntry
    {
        public DateTime Timestamp { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string Location { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class InventoryReconciliationResponse
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public int ExpectedCount { get; set; }
        public int ActualCount { get; set; }
        public bool IsReconciled { get; set; }
        public decimal VariancePercent { get; set; }
        public DateTime ReconciliationTimestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
