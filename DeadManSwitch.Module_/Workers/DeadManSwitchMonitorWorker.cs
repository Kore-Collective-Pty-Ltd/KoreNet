using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.DeadManSwitch.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.DeadManSwitch.Workers
{
    /// <summary>
    /// Background worker that monitors check-in status and triggers emergency withdrawals
    /// Runs every 15 minutes to check for missed check-ins
    /// </summary>
    public class DeadManSwitchMonitorWorker : BackgroundService
    {
        private readonly ILogger<DeadManSwitchMonitorWorker> _logger;
        private readonly IServiceProvider _serviceProvider;
        private readonly TimeSpan _checkInterval = TimeSpan.FromMinutes(15);
        private readonly bool _executionEnabled;

        public DeadManSwitchMonitorWorker(
            ILogger<DeadManSwitchMonitorWorker> logger,
            IServiceProvider serviceProvider)
        {
            _logger = logger;
            _serviceProvider = serviceProvider;
            _executionEnabled = string.Equals(
                Environment.GetEnvironmentVariable("DEADMAN_SWITCH_EXECUTION_ENABLED"),
                "true",
                StringComparison.OrdinalIgnoreCase);
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("🔐 Dead Man Switch Monitor Worker starting...");
            _logger.LogInformation("Check interval: {Interval} minutes", _checkInterval.TotalMinutes);
            _logger.LogWarning("Emergency withdrawal execution enabled: {Enabled}", _executionEnabled);

            // Initial delay to allow services to start
            await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await CheckDeadManSwitchStatusAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in Dead Man Switch monitor cycle");
                }

                await Task.Delay(_checkInterval, stoppingToken);
            }

            _logger.LogInformation("Dead Man Switch Monitor Worker stopping...");
        }

        private async Task CheckDeadManSwitchStatusAsync(CancellationToken ct)
        {
            try
            {
                using var scope = _serviceProvider.CreateScope();
                var deadManSwitchService = scope.ServiceProvider.GetRequiredService<IDeadManSwitchService>();
                var withdrawalService = scope.ServiceProvider.GetRequiredService<IDeadManSwitchWithdrawalService>();

                // Check for all configured users (in this case, just bryan-maiden)
                var userId = "bryan-maiden";

                var status = await deadManSwitchService.GetStatusAsync(userId, ct);

                if (!status.Enabled)
                {
                    _logger.LogDebug("Dead Man Switch not enabled for user: {UserId}", userId);
                    return;
                }

                if (!_executionEnabled)
                {
                    _logger.LogWarning("Dead Man Switch is configured but emergency execution is globally disabled.");
                    return;
                }

                _logger.LogInformation("Dead Man Switch Status: User={UserId}, LastCheckIn={LastCheckIn}, Hours={Hours}, Warning={Warning}, Trigger={Trigger}",
                    userId,
                    status.LastCheckInTime?.ToString("yyyy-MM-dd HH:mm:ss") ?? "NEVER",
                    status.HoursSinceLastCheckIn,
                    status.IsWarningThresholdExceeded,
                    status.IsTriggerThresholdExceeded);

                // Check if we should send a warning
                if (status.IsWarningThresholdExceeded && !status.IsTriggerThresholdExceeded)
                {
                    _logger.LogWarning("⚠️ WARNING: User {UserId} has not checked in for {Hours} hours. Approaching trigger threshold.",
                        userId, status.HoursSinceLastCheckIn);
                    
                    // In production, send warning notifications
                    await SendWarningNotificationAsync(userId, status, ct);
                }

                // Check if we should trigger emergency withdrawals
                if (status.IsTriggerThresholdExceeded)
                {
                    _logger.LogCritical("🚨 TRIGGER THRESHOLD EXCEEDED for user {UserId}! Hours since last check-in: {Hours}",
                        userId, status.HoursSinceLastCheckIn);

                    var missedWindows = await deadManSwitchService.GetMissedWindowsAsync(userId, ct);
                    _logger.LogCritical("Missed check-in windows: {Count}", missedWindows.Count);

                    foreach (var window in missedWindows)
                    {
                        _logger.LogCritical("Missed window: ID={WindowId}, Time={Time}",
                            window.WindowId, window.ScheduledTime);
                    }

                    // Execute emergency withdrawals
                    var triggerReason = $"No check-in for {status.HoursSinceLastCheckIn} hours. Missed windows: {missedWindows.Count}. Last check-in: {status.LastCheckInTime?.ToString("yyyy-MM-dd HH:mm:ss") ?? "NEVER"}";

                    _logger.LogCritical("🚨 INITIATING EMERGENCY WITHDRAWALS FOR USER: {UserId}", userId);
                    _logger.LogCritical("Reason: {Reason}", triggerReason);

                    var triggerEvent = await withdrawalService.ExecuteEmergencyWithdrawalsAsync(userId, triggerReason, ct);

                    _logger.LogCritical("Emergency withdrawal execution {Status}: EventId={EventId}, Withdrawals={Count}",
                        triggerEvent.Status, triggerEvent.EventId, triggerEvent.Withdrawals.Count);

                    foreach (var withdrawal in triggerEvent.Withdrawals)
                    {
                        if (withdrawal.Status == "COMPLETED")
                        {
                            _logger.LogCritical("✅ Withdrawal COMPLETED: {Amount} {Currency} from {Vault} to {Beneficiary} (KoreId: {KoreId})",
                                withdrawal.Amount, withdrawal.Currency, withdrawal.SourceVaultId, withdrawal.BeneficiaryName, withdrawal.KoreId);
                        }
                        else
                        {
                            _logger.LogError("❌ Withdrawal FAILED: {Amount} {Currency} from {Vault} - Error: {Error}",
                                withdrawal.Amount, withdrawal.Currency, withdrawal.SourceVaultId, withdrawal.ErrorMessage);
                        }
                    }
                }
                else
                {
                    _logger.LogInformation("✅ Dead Man Switch status OK. Next check-in due: {NextCheckIn}",
                        status.NextCheckInDue?.ToString("yyyy-MM-dd HH:mm:ss") ?? "N/A");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking Dead Man Switch status");
            }
        }

        private async Task SendWarningNotificationAsync(string userId, Models.DeadManSwitchStatus status, CancellationToken ct)
        {
            _logger.LogWarning("Sending warning notification to user: {UserId}", userId);
            _logger.LogWarning("Hours since last check-in: {Hours}", status.HoursSinceLastCheckIn);
            _logger.LogWarning("Next check-in due: {NextCheckIn}", status.NextCheckInDue?.ToString("yyyy-MM-dd HH:mm:ss") ?? "N/A");

            // In production, integrate with notification service (email, SMS, push)
            await Task.CompletedTask;
        }
    }
}
