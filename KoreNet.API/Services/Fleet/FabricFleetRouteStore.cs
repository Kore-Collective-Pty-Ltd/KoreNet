using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;

namespace KoreNet.API.Services.Fleet
{
    public sealed class FabricRouteRecord
    {
        public string RouteId { get; init; } = string.Empty;
        public string CorrelationId { get; init; } = string.Empty;
        public string TargetAgentId { get; init; } = string.Empty;
        public string TargetAgentName { get; init; } = string.Empty;
        public string Topic { get; init; } = string.Empty;
        public string Message { get; init; } = string.Empty;
        public string Status { get; set; } = "queued";
        public DateTime QueuedAt { get; init; } = DateTime.UtcNow;
        public DateTime? DeliveredAt { get; set; }
        public string? DeliveryNote { get; set; }
    }

    public interface IFabricFleetRouteStore
    {
        void RecordRoute(
            string routeId,
            string correlationId,
            string targetAgentId,
            string targetAgentName,
            string topic,
            string? message);

        bool TryConfirmDelivery(string routeId, string? deliveryNote, out FabricRouteRecord? record);

        bool TryGet(string routeId, out FabricRouteRecord? record);

        IReadOnlyList<FabricRouteRecord> QueryByCorrelation(string correlationId);
    }

    /// <summary>
    /// Durable in-process Fabric transaction store for fleet routeToAgent delivery attestation.
    /// </summary>
    public sealed class FabricFleetRouteStore : IFabricFleetRouteStore
    {
        private readonly ConcurrentDictionary<string, FabricRouteRecord> _routes = new(StringComparer.OrdinalIgnoreCase);

        public void RecordRoute(
            string routeId,
            string correlationId,
            string targetAgentId,
            string targetAgentName,
            string topic,
            string? message)
        {
            _routes[routeId] = new FabricRouteRecord
            {
                RouteId = routeId,
                CorrelationId = correlationId,
                TargetAgentId = targetAgentId,
                TargetAgentName = targetAgentName,
                Topic = topic,
                Message = message ?? string.Empty,
                Status = "queued",
                QueuedAt = DateTime.UtcNow
            };
        }

        public bool TryConfirmDelivery(string routeId, string? deliveryNote, out FabricRouteRecord? record)
        {
            if (!_routes.TryGetValue(routeId, out var existing))
            {
                record = null;
                return false;
            }

            existing.Status = "delivered";
            existing.DeliveredAt = DateTime.UtcNow;
            existing.DeliveryNote = deliveryNote;
            record = existing;
            return true;
        }

        public bool TryGet(string routeId, out FabricRouteRecord? record) =>
            _routes.TryGetValue(routeId, out record);

        public IReadOnlyList<FabricRouteRecord> QueryByCorrelation(string correlationId) =>
            _routes.Values
                .Where(r => string.Equals(r.CorrelationId, correlationId, StringComparison.OrdinalIgnoreCase))
                .OrderByDescending(r => r.QueuedAt)
                .ToList();
    }
}
