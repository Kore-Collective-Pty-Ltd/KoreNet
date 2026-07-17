using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IDisasterResilienceOrchestrationService
    {
        Task<string> TriggerEmergencyProtocolAsync(string disasterType, string jurisdiction);
        Task<string> InitiateArbitrationAsync(string disputeType, string[] parties, decimal assetValue);
        Task ActivateCrisisManagementAsync(string crisisType, string affectedRegion);
    }

    public class DisasterResilienceOrchestrationService : IDisasterResilienceOrchestrationService
    {
        private static readonly Counter EmergencyProtocolsTriggered = Metrics
            .CreateCounter("korenet_emergency_protocols_triggered_total",
                "Total emergency protocols triggered",
                new CounterConfiguration { LabelNames = new[] { "disaster_type" } });

        private readonly ILogger<DisasterResilienceOrchestrationService> _logger;
        private readonly IFrontlinersDisasterResilienceService _disasterService;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IAuditTrail _auditTrail;

        public DisasterResilienceOrchestrationService(
            ILogger<DisasterResilienceOrchestrationService> logger,
            IFrontlinersDisasterResilienceService disasterService,
            INotificationOrchestrationService notificationService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _disasterService = disasterService;
            _notificationService = notificationService;
            _auditTrail = auditTrail;
        }

        public async Task<string> TriggerEmergencyProtocolAsync(string disasterType, string jurisdiction)
        {
            _logger.LogCritical("Triggering emergency protocol: {DisasterType} in {Jurisdiction}",
                disasterType, jurisdiction);

            var disasterTypeEnum = Enum.Parse<DisasterType>(disasterType);
            var result = await _disasterService.TriggerEmergencyProtocolAsync(disasterTypeEnum, jurisdiction);

            EmergencyProtocolsTriggered.WithLabels(disasterType).Inc();

            await _notificationService.NotifyCriticalAlertAsync(
                $"Emergency protocol activated: {disasterType} in {jurisdiction}",
                new { incidentId = result.IncidentId, disasterType, jurisdiction });

            await _auditTrail.LogAsync("DisasterResilience:EmergencyProtocolTriggered", new
            {
                incidentId = result.IncidentId,
                disasterType,
                jurisdiction,
                emergencyActions = result.EmergencyActions,
                timestamp = DateTime.UtcNow
            });

            return result.IncidentId;
        }

        public async Task<string> InitiateArbitrationAsync(string disputeType, string[] parties, decimal assetValue)
        {
            _logger.LogWarning("Initiating arbitration: {DisputeType}, Asset Value: {AssetValue}",
                disputeType, assetValue);

            var request = new ArbitrationRequest
            {
                DisputeType = disputeType,
                Parties = new System.Collections.Generic.List<string>(parties),
                Jurisdiction = "INTERNATIONAL",
                AssetValue = assetValue
            };

            var result = await _disasterService.InitiateGeopoliticalArbitrationAsync(request);

            await _notificationService.NotifySystemAlertAsync(
                "ARBITRATION_INITIATED",
                $"Arbitration {result.ArbitrationId} initiated for {disputeType}");

            return result.ArbitrationId;
        }

        public async Task ActivateCrisisManagementAsync(string crisisType, string affectedRegion)
        {
            _logger.LogCritical("Activating crisis management: {CrisisType} in {AffectedRegion}",
                crisisType, affectedRegion);

            var crisisTypeEnum = Enum.Parse<CrisisType>(crisisType);
            var result = await _disasterService.ActivateCrisisManagementAsync(crisisTypeEnum, affectedRegion);

            await _notificationService.NotifyCriticalAlertAsync(
                $"Crisis management activated: {crisisType} in {affectedRegion}",
                new { crisisId = result.CrisisId, crisisType, affectedRegion });
        }
    }
}
