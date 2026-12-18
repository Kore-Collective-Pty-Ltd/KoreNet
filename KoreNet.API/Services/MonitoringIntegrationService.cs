using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IMonitoringIntegrationService
    {
        Task RecordVaultMetricAsync(string metricName, decimal value, object labels);
        Task RecordCardMetricAsync(string metricName, decimal value, object labels);
        Task RecordPaymentMetricAsync(string metricName, decimal value, object labels);
        Task RecordBlockchainMetricAsync(string metricName, decimal value, object labels);
    }

    public class MonitoringIntegrationService : IMonitoringIntegrationService
    {
        private readonly ILogger<MonitoringIntegrationService> _logger;
        private readonly IAuditTrail _auditTrail;

        public MonitoringIntegrationService(
            ILogger<MonitoringIntegrationService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task RecordVaultMetricAsync(string metricName, decimal value, object labels)
        {
            _logger.LogInformation("Recording vault metric: {MetricName} = {Value}, labels: {@Labels}", metricName, value, labels);

            await _auditTrail.LogAsync($"Metric:{metricName}", new { value, labels, timestamp = DateTime.UtcNow, module = "vaults" });
        }

        public async Task RecordCardMetricAsync(string metricName, decimal value, object labels)
        {
            _logger.LogInformation("Recording card metric: {MetricName} = {Value}, labels: {@Labels}", metricName, value, labels);

            await _auditTrail.LogAsync($"Metric:{metricName}", new { value, labels, timestamp = DateTime.UtcNow, module = "cards" });
        }

        public async Task RecordPaymentMetricAsync(string metricName, decimal value, object labels)
        {
            _logger.LogInformation("Recording payment metric: {MetricName} = {Value}, labels: {@Labels}", metricName, value, labels);

            await _auditTrail.LogAsync($"Metric:{metricName}", new { value, labels, timestamp = DateTime.UtcNow, module = "payments" });
        }

        public async Task RecordBlockchainMetricAsync(string metricName, decimal value, object labels)
        {
            _logger.LogInformation("Recording blockchain metric: {MetricName} = {Value}, labels: {@Labels}", metricName, value, labels);

            await _auditTrail.LogAsync($"Metric:{metricName}", new { value, labels, timestamp = DateTime.UtcNow, module = "blockchain" });
        }
    }
}
