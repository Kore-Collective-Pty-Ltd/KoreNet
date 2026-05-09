// This file re-exposes the IPasaRailExecutionService interface and associated
// public types from PasaRailExecutionService.cs, which is excluded from the
// Common.Fabric standalone build because its implementation class references
// FabricDbContext (defined in Fabric.Data, which depends on Common.Fabric —
// a circular dependency). KoreOrchestrator.Module references these types
// directly, so they must be exported from Common.Fabric.dll.
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Interface for PASA rail crossing execution.
    /// Implementation lives in PasaRailExecutionService.cs (excluded from
    /// standalone Common.Fabric build; compiled via Fabric.Data reference chain).
    /// </summary>
    public interface IPasaRailExecutionService
    {
        /// <summary>Execute PASA rail crossing — main entry point.</summary>
        Task<PasaRailCrossingResult> ExecuteRailCrossingAsync(
            PasaRailCrossingRequest request,
            CancellationToken ct = default);

        /// <summary>Get crossing status.</summary>
        Task<PasaRailCrossingStatus> GetCrossingStatusAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>Handle callback from PASA rail (webhook endpoint).</summary>
        Task<PasaRailCallbackResult> HandleRailCallbackAsync(
            PasaRailCallback callback,
            CancellationToken ct = default);
    }

    #region Enums

    public enum PasaRailCrossingStatusEnum
    {
        INITIATED = 0,
        SUBMITTED_TO_RAIL = 1,
        AWAITING_ACKNOWLEDGMENT = 2,
        ACKNOWLEDGED = 3,
        CLEARING = 4,
        SETTLING = 5,
        NODE_DESK_CROSSED = 6,
        COMPLETED = 7,
        FAILED = -1,
        REJECTED = -2
    }

    public enum PasaRailCallbackType
    {
        ACKNOWLEDGED,
        CLEARING,
        SETTLED,
        NODE_DESK_CROSSED,
        COMPLETED,
        FAILED,
        REJECTED
    }

    #endregion

    #region Models

    public class PasaRailGatewayConfig
    {
        public PasaRail Rail { get; set; }
        public string GatewayName { get; set; } = string.Empty;
        public string GatewayUrl { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public bool IsRealTime { get; set; }
    }

    public class PasaRailCrossingRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceBank { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class PasaRailCrossingStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? RailReference { get; set; }
    }

    public class PasaRailCrossingState
    {
        public string CrossingId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public PasaRailGatewayConfig Gateway { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public PasaRailCrossingStatusEnum Status { get; set; }
        public string? RailReference { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public List<PasaRailCrossingStep> Steps { get; set; } = new();
    }

    public class PasaRailCrossingResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string CrossingId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public PasaRailCrossingStatusEnum Status { get; set; }
        public string? RailReference { get; set; }
        public bool NodeDeskCrossed { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public List<PasaRailCrossingStep> Steps { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class PasaRailCrossingStatus
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public string CrossingId { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public PasaRailCrossingStatusEnum Status { get; set; }
        public string? RailReference { get; set; }
        public bool NodeDeskCrossed { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public List<PasaRailCrossingStep> Steps { get; set; } = new();
    }

    public class PasaRailCallback
    {
        public string KoreId { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public PasaRailCallbackType CallbackType { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class PasaRailCallbackResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public PasaRailCrossingStatusEnum NewStatus { get; set; }
        public bool NodeDeskCrossed { get; set; }
    }

    public class RailSubmissionResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? RailReference { get; set; }
    }

    #endregion
}
