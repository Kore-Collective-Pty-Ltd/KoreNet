using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Common.Fabric.Configuration;
using Common.Fabric.Services;

namespace Common.Fabric.Services
{
    public class EscrowWorkerService : BackgroundService
    {
        private readonly IEscrowEngineService _escrowEngine;
        private readonly IOptionsMonitor<BankingOptions> _bankingOptions;
        private readonly ILogger<EscrowWorkerService> _logger;
        private readonly TimeSpan _checkInterval = TimeSpan.FromMinutes(5);

        public EscrowWorkerService(
            IEscrowEngineService escrowEngine,
            IOptionsMonitor<BankingOptions> bankingOptions,
            ILogger<EscrowWorkerService> logger)
        {
            _escrowEngine = escrowEngine;
            _bankingOptions = bankingOptions;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("Escrow Worker Service started");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    var bankingConfig = _bankingOptions.CurrentValue;

                    if (bankingConfig.Escrow.AutoReleaseEnabled)
                    {
                        await ProcessAutoReleaseEscrows();
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error processing escrow auto-release");
                }

                await Task.Delay(_checkInterval, stoppingToken);
            }
        }

        private async Task ProcessAutoReleaseEscrows()
        {
            var bankingConfig = _bankingOptions.CurrentValue;
            var timeoutHours = bankingConfig.Escrow.TimeoutHours;

            _logger.LogInformation("Processing escrow auto-release with timeout: {TimeoutHours} hours", timeoutHours);


            _logger.LogInformation("Escrow auto-release processing completed");
        }
    }
}
