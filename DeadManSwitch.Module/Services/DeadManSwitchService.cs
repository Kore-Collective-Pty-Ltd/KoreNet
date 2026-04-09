using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.DeadManSwitch.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.DeadManSwitch.Services
{
    public interface IDeadManSwitchService
    {
        Task<CheckInRecord> RecordCheckInAsync(string userId, string codeword, string sourceIp, string userAgent, CancellationToken ct = default);
        Task<DeadManSwitchStatus> GetStatusAsync(string userId, CancellationToken ct = default);
        Task<DeadManSwitchConfig> GetConfigAsync(string userId, CancellationToken ct = default);
        Task<DeadManSwitchConfig> UpdateConfigAsync(DeadManSwitchConfig config, CancellationToken ct = default);
        Task<bool> ShouldTriggerWithdrawalAsync(string userId, CancellationToken ct = default);
        Task<List<CheckInWindow>> GetMissedWindowsAsync(string userId, CancellationToken ct = default);
    }

    public class DeadManSwitchService : IDeadManSwitchService
    {
        private readonly ILogger<DeadManSwitchService> _logger;
        private readonly Dictionary<string, DeadManSwitchConfig> _configs = new();
        private readonly Dictionary<string, List<CheckInRecord>> _checkInHistory = new();
        private static readonly object _lock = new object();

        public DeadManSwitchService(ILogger<DeadManSwitchService> logger)
        {
            _logger = logger;
            InitializeDefaultConfig();
        }

        private void InitializeDefaultConfig()
        {
            var defaultConfig = new DeadManSwitchConfig
            {
                UserId = "bryan-maiden",
                Enabled = false,
                Codeword = "H@ppyB!tch1975",
                MissedCheckInThresholdHours = 24,
                WarningThresholdHours = 12,
                CheckInWindows = new List<CheckInWindow>
                {
                    new CheckInWindow
                    {
                        WindowId = 1,
                        ScheduledTime = new TimeSpan(12, 0, 0), // 12:00 PM SA Time
                        TimeZone = "South Africa Standard Time",
                        GracePeriodMinutes = 60,
                        Enabled = true
                    },
                    new CheckInWindow
                    {
                        WindowId = 2,
                        ScheduledTime = new TimeSpan(21, 0, 0), // 9:00 PM SA Time
                        TimeZone = "South Africa Standard Time",
                        GracePeriodMinutes = 60,
                        Enabled = true
                    }
                },
                Destinations = new List<WithdrawalDestination>
                {
                    // EUR Wise Account
                    new WithdrawalDestination
                    {
                        Priority = 1,
                        DestinationType = "WISE_VIA_VALE",
                        Currency = "EUR",
                        BeneficiaryName = "Bryan Maiden",
                        WiseTag = "@bryanm925",
                        Iban = "BE55905050026644",
                        SourceFilter = "ZA",
                        FixedAmount = null, // ALL funds
                        Enabled = true
                    },
                    // GBP Wise Account
                    new WithdrawalDestination
                    {
                        Priority = 2,
                        DestinationType = "WISE_VIA_VALE",
                        Currency = "GBP",
                        BeneficiaryName = "Bryan Maiden",
                        WiseTag = "@bryanm925",
                        AccountNumber = "50928568",
                        SortCode = "231470",
                        Iban = "GB77TRWI23147050928568",
                        SourceFilter = "ZA",
                        FixedAmount = null,
                        Enabled = true
                    },
                    // ZAR Wise Account
                    new WithdrawalDestination
                    {
                        Priority = 3,
                        DestinationType = "WISE_VIA_VALE",
                        Currency = "ZAR",
                        BeneficiaryName = "Bryan Maiden",
                        WiseTag = "@bryanm925",
                        Iban = "GB77TRWI23147050928568",
                        SourceFilter = "ZA",
                        FixedAmount = null,
                        Enabled = true
                    }
                },
                NotificationContacts = new List<string>
                {
                    "bryan@korenet.cloud",
                    "+27-emergency-contact"
                },
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                CreatedBy = "system-init"
            };

            lock (_lock)
            {
                _configs["bryan-maiden"] = defaultConfig;
                _checkInHistory["bryan-maiden"] = new List<CheckInRecord>();
            }

            _logger.LogInformation("Dead Man Switch initialized for user: {UserId}", defaultConfig.UserId);
            _logger.LogWarning("Dead Man Switch default state is DISABLED for user: {UserId}", defaultConfig.UserId);
            _logger.LogInformation("Check-in windows: 12:00 PM and 9:00 PM SA Time");
            _logger.LogInformation("Destinations configured: {Count}", defaultConfig.Destinations.Count);
        }

        public async Task<CheckInRecord> RecordCheckInAsync(string userId, string codeword, string sourceIp, string userAgent, CancellationToken ct = default)
        {
            await Task.CompletedTask; // Async signature for future persistence

            var config = GetConfigAsync(userId, ct).Result;
            if (config == null || !config.Enabled)
            {
                _logger.LogWarning("Dead Man Switch not enabled for user: {UserId}", userId);
                return new CheckInRecord
                {
                    UserId = userId,
                    CheckInTime = DateTime.UtcNow,
                    Status = "FAILED",
                    CodewordVerified = false,
                    Metadata = new Dictionary<string, object> { ["error"] = "Dead Man Switch not enabled" }
                };
            }

            // Verify codeword
            bool codewordValid = codeword == config.Codeword;

            // Determine which window this check-in is for
            var saTime = TimeZoneInfo.ConvertTimeFromUtc(DateTime.UtcNow, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));
            var currentWindow = GetCurrentOrNextWindow(config, saTime);

            var record = new CheckInRecord
            {
                CheckInId = Guid.NewGuid().ToString(),
                UserId = userId,
                CheckInTime = DateTime.UtcNow,
                WindowId = currentWindow?.WindowId ?? 0,
                SourceIp = sourceIp,
                UserAgent = userAgent,
                CodewordVerified = codewordValid,
                Status = codewordValid ? "SUCCESS" : "INVALID_CODEWORD",
                Metadata = new Dictionary<string, object>
                {
                    ["sa_time"] = saTime.ToString("yyyy-MM-dd HH:mm:ss"),
                    ["window_id"] = currentWindow?.WindowId ?? 0,
                    ["scheduled_time"] = currentWindow?.ScheduledTime.ToString() ?? "N/A"
                }
            };

            lock (_lock)
            {
                if (!_checkInHistory.ContainsKey(userId))
                {
                    _checkInHistory[userId] = new List<CheckInRecord>();
                }
                _checkInHistory[userId].Add(record);

                // Keep only last 100 records
                if (_checkInHistory[userId].Count > 100)
                {
                    _checkInHistory[userId] = _checkInHistory[userId].OrderByDescending(r => r.CheckInTime).Take(100).ToList();
                }
            }

            _logger.LogInformation("Check-in recorded for {UserId}: Window {WindowId}, Codeword {Valid}, Status: {Status}",
                userId, record.WindowId, codewordValid ? "VALID" : "INVALID", record.Status);

            return record;
        }

        public async Task<DeadManSwitchStatus> GetStatusAsync(string userId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            var config = await GetConfigAsync(userId, ct);
            if (config == null)
            {
                return new DeadManSwitchStatus
                {
                    Enabled = false,
                    UserId = userId
                };
            }

            CheckInRecord? lastCheckIn = null;
            lock (_lock)
            {
                if (_checkInHistory.ContainsKey(userId))
                {
                    lastCheckIn = _checkInHistory[userId]
                        .Where(r => r.CodewordVerified && r.Status == "SUCCESS")
                        .OrderByDescending(r => r.CheckInTime)
                        .FirstOrDefault();
                }
            }

            var saTime = TimeZoneInfo.ConvertTimeFromUtc(DateTime.UtcNow, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));
            var nextWindow = GetCurrentOrNextWindow(config, saTime);

            int hoursSinceLastCheckIn = 0;
            if (lastCheckIn != null)
            {
                hoursSinceLastCheckIn = (int)(DateTime.UtcNow - lastCheckIn.CheckInTime).TotalHours;
            }

            var status = new DeadManSwitchStatus
            {
                Enabled = config.Enabled,
                UserId = userId,
                LastCheckInTime = lastCheckIn?.CheckInTime,
                LastCheckInWindowId = lastCheckIn?.WindowId,
                NextCheckInDue = nextWindow != null ? GetNextWindowTime(config, nextWindow, saTime) : null,
                NextWindowId = nextWindow?.WindowId,
                HoursSinceLastCheckIn = hoursSinceLastCheckIn,
                IsWarningThresholdExceeded = hoursSinceLastCheckIn >= config.WarningThresholdHours,
                IsTriggerThresholdExceeded = hoursSinceLastCheckIn >= config.MissedCheckInThresholdHours,
                ConfiguredDestinationsCount = config.Destinations.Count(d => d.Enabled),
                UpcomingWindows = config.CheckInWindows.Where(w => w.Enabled).OrderBy(w => w.ScheduledTime).ToList()
            };

            return status;
        }

        public async Task<DeadManSwitchConfig> GetConfigAsync(string userId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            lock (_lock)
            {
                return _configs.ContainsKey(userId) ? _configs[userId] : null;
            }
        }

        public async Task<DeadManSwitchConfig> UpdateConfigAsync(DeadManSwitchConfig config, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            config.UpdatedAt = DateTime.UtcNow;

            lock (_lock)
            {
                _configs[config.UserId] = config;
            }

            _logger.LogInformation("Dead Man Switch config updated for user: {UserId}", config.UserId);
            return config;
        }

        public async Task<bool> ShouldTriggerWithdrawalAsync(string userId, CancellationToken ct = default)
        {
            var status = await GetStatusAsync(userId, ct);
            return status.Enabled && status.IsTriggerThresholdExceeded;
        }

        public async Task<List<CheckInWindow>> GetMissedWindowsAsync(string userId, CancellationToken ct = default)
        {
            await Task.CompletedTask;

            var config = await GetConfigAsync(userId, ct);
            if (config == null || !config.Enabled)
            {
                return new List<CheckInWindow>();
            }

            CheckInRecord? lastCheckIn = null;
            lock (_lock)
            {
                if (_checkInHistory.ContainsKey(userId))
                {
                    lastCheckIn = _checkInHistory[userId]
                        .Where(r => r.CodewordVerified && r.Status == "SUCCESS")
                        .OrderByDescending(r => r.CheckInTime)
                        .FirstOrDefault();
                }
            }

            if (lastCheckIn == null)
            {
                // No check-ins yet - all windows are considered missed if we're past threshold
                var hoursSinceStart = (DateTime.UtcNow - config.CreatedAt).TotalHours;
                if (hoursSinceStart >= config.MissedCheckInThresholdHours)
                {
                    return config.CheckInWindows.Where(w => w.Enabled).ToList();
                }
                return new List<CheckInWindow>();
            }

            // Check which windows have been missed since last check-in
            var missedWindows = new List<CheckInWindow>();
            var saTime = TimeZoneInfo.ConvertTimeFromUtc(DateTime.UtcNow, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));
            var lastCheckInSaTime = TimeZoneInfo.ConvertTimeFromUtc(lastCheckIn.CheckInTime, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));

            foreach (var window in config.CheckInWindows.Where(w => w.Enabled))
            {
                var windowTime = GetNextWindowTime(config, window, lastCheckInSaTime);
                if (windowTime.HasValue && windowTime.Value.AddMinutes(window.GracePeriodMinutes) < DateTime.UtcNow)
                {
                    missedWindows.Add(window);
                }
            }

            return missedWindows;
        }

        private CheckInWindow? GetCurrentOrNextWindow(DeadManSwitchConfig config, DateTime saTime)
        {
            var currentTime = saTime.TimeOfDay;
            
            // Find the closest upcoming window
            var upcomingWindow = config.CheckInWindows
                .Where(w => w.Enabled)
                .OrderBy(w => w.ScheduledTime)
                .FirstOrDefault(w => w.ScheduledTime > currentTime);

            // If no upcoming window today, return first window of tomorrow
            if (upcomingWindow == null)
            {
                upcomingWindow = config.CheckInWindows
                    .Where(w => w.Enabled)
                    .OrderBy(w => w.ScheduledTime)
                    .FirstOrDefault();
            }

            return upcomingWindow;
        }

        private DateTime? GetNextWindowTime(DeadManSwitchConfig config, CheckInWindow window, DateTime fromSaTime)
        {
            var nextWindowDate = fromSaTime.Date;
            
            // If the window time has already passed today, schedule for tomorrow
            if (fromSaTime.TimeOfDay > window.ScheduledTime.Add(TimeSpan.FromMinutes(window.GracePeriodMinutes)))
            {
                nextWindowDate = nextWindowDate.AddDays(1);
            }

            var nextWindowSaTime = nextWindowDate.Add(window.ScheduledTime);
            var nextWindowUtc = TimeZoneInfo.ConvertTimeToUtc(nextWindowSaTime, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));

            return nextWindowUtc;
        }
    }
}
