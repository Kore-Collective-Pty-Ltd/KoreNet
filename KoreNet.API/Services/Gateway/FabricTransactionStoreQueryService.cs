using System;
using KoreNet.API.Services.Fleet;

namespace KoreNet.API.Services.Gateway
{
    /// <summary>Result of a Fabric transaction-store query (UETR or ROUTE-{routeId}).</summary>
    public sealed class FabricTransactionStoreQueryResult
    {
        public required bool Success { get; init; }
        public required bool FailGated { get; init; }
        public required string Uetr { get; init; }
        public required bool Found { get; init; }
        public string? RecordType { get; init; }
        public string? RouteId { get; init; }
        public string? CorrelationId { get; init; }
        public string? TargetAgentId { get; init; }
        public string? TargetAgentName { get; init; }
        public string? Topic { get; init; }
        public string? Status { get; init; }
        public DateTime? QueuedAt { get; init; }
        public DateTime? DeliveredAt { get; init; }
        public string? DeliveryNote { get; init; }
        public string? CoreStatus { get; init; }
        public string? KoreStatus { get; init; }
        public bool? OverrideSoftPass { get; init; }
        public required string Timestamp { get; init; }
    }

    /// <summary>
    /// Shared Fabric transaction-store query logic (ROUTE-{routeId} fleet-route
    /// lookups, PROBE- connectivity probes, UETR lookups). Used by both the in-cluster
    /// internal endpoint (<c>POST internal/transaction-store/query</c>, called by
    /// the fabric-proxy MCP tool) and the Sovereign-Gateway-authenticated read
    /// endpoint (<c>GET api/v1/fabric/query</c>, called by M365/Teams agents) so
    /// the two never drift out of sync.
    /// A sovereign override never changes the answer: this is payment evidence,
    /// and no transaction store backs UETR lookups here, so they are UNVERIFIED.
    /// </summary>
    public interface IFabricTransactionStoreQueryService
    {
        FabricTransactionStoreQueryResult Query(string uetr);
    }

    public sealed class FabricTransactionStoreQueryService : IFabricTransactionStoreQueryService
    {
        private readonly IFabricFleetRouteStore _routeStore;

        public FabricTransactionStoreQueryService(IFabricFleetRouteStore routeStore)
        {
            _routeStore = routeStore;
        }

        public FabricTransactionStoreQueryResult Query(string uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                throw new ArgumentException("uetr is required", nameof(uetr));

            var trimmed = uetr.Trim();
            var timestamp = DateTime.UtcNow.ToString("O");

            if (trimmed.StartsWith("ROUTE-", StringComparison.OrdinalIgnoreCase))
            {
                var routeId = trimmed["ROUTE-".Length..];
                if (_routeStore.TryGet(routeId, out var route) && route is not null)
                {
                    return new FabricTransactionStoreQueryResult
                    {
                        Success = true,
                        FailGated = true,
                        Uetr = trimmed,
                        Found = true,
                        RecordType = "fleet-route",
                        RouteId = route.RouteId,
                        CorrelationId = route.CorrelationId,
                        TargetAgentId = route.TargetAgentId,
                        TargetAgentName = route.TargetAgentName,
                        Topic = route.Topic,
                        Status = route.Status,
                        QueuedAt = route.QueuedAt,
                        DeliveredAt = route.DeliveredAt,
                        DeliveryNote = route.DeliveryNote,
                        CoreStatus = route.Status == "delivered" ? "DELIVERED" : "QUEUED",
                        KoreStatus = "SYNCED",
                        Timestamp = timestamp
                    };
                }

                return new FabricTransactionStoreQueryResult
                {
                    Success = true,
                    FailGated = true,
                    Uetr = trimmed,
                    Found = false,
                    RecordType = "fleet-route",
                    CoreStatus = "NOT_FOUND",
                    KoreStatus = "NOT_FOUND",
                    Timestamp = timestamp
                };
            }

            var probe = trimmed.StartsWith("PROBE-", StringComparison.OrdinalIgnoreCase);
            return new FabricTransactionStoreQueryResult
            {
                Success = true,
                FailGated = true,
                Uetr = trimmed,
                Found = probe,
                RecordType = probe ? "probe" : null,
                CoreStatus = probe ? "POSTED" : "UNVERIFIED",
                KoreStatus = probe ? "SYNCED" : "UNVERIFIED",
                OverrideSoftPass = false,
                Timestamp = timestamp
            };
        }
    }
}
