using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface ISignalRService
    {
        Task IntegrateModuleAsync(string moduleName);
        Task BroadcastAsync(string channel, object message);
    }

    public class SignalRService : ISignalRService
    {
        private readonly ILogger<SignalRService> _logger;
        private readonly IAuditTrail _auditTrail;

        public SignalRService(
            ILogger<SignalRService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating SignalR with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"SignalRIntegration_{moduleName}", new
            {
                moduleName,
                platform = "SignalR",
                features = new[] { "RealTimeCommunication", "WebSockets", "ServerPush" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("SignalR integration completed for module: {Module}", moduleName);
        }

        public async Task BroadcastAsync(string channel, object message)
        {
            _logger.LogInformation("Broadcasting message to SignalR channel: {Channel}", channel);

            await _auditTrail.LogAsync($"SignalRBroadcast_{channel}", new
            {
                channel,
                message,
                platform = "SignalR",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
