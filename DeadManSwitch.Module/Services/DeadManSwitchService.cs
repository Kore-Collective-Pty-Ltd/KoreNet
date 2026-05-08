using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.DeadManSwitch.Models;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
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

    /// <summary>
    /// Dead Man Switch service with EF Core persistence via FabricDbContext.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// Codewords are never stored in plaintext — only SHA-256 hashes.
    /// </summary>
    public class DeadManSwitchService : IDeadManSwitchService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<DeadManSwitchService> _logger;

        private static readonly JsonSerializerOptions _jsonOpts = new(JsonSerializerDefaults.Web);
        private static readonly TimeZoneInfo _saTimeZone = TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time");

        public DeadManSwitchService(FabricDbContext db, ILogger<DeadManSwitchService> logger)
        {
            _db = db;
            _logger = logger;
        }

        // ── Codeword hashing ────────────────────────────────────────────────────

        private static string HashCodeword(string codeword)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(codeword));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        // ── Public interface ────────────────────────────────────────────────────

        public async Task<CheckInRecord> RecordCheckInAsync(string userId, string codeword, string sourceIp, string userAgent, CancellationToken ct = default)
        {
            var configEntity = await _db.DeadManSwitchConfigs
                .FirstOrDefaultAsync(c => c.UserId == userId, ct);

            if (configEntity == null || !configEntity.Enabled)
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

            var codewordHash = HashCodeword(codeword);
            bool codewordValid = string.Equals(codewordHash, configEntity.CodewordHash, StringComparison.OrdinalIgnoreCase);

            var saTime = TimeZoneInfo.ConvertTimeFromUtc(DateTime.UtcNow, _saTimeZone);
            var config = MapFromEntity(configEntity);
            var currentWindow = GetCurrentOrNextWindow(config, saTime);

            var checkInId = Guid.NewGuid().ToString();
            var metadata = new Dictionary<string, object>
            {
                ["sa_time"] = saTime.ToString("yyyy-MM-dd HH:mm:ss"),
                ["window_id"] = currentWindow?.WindowId ?? 0,
                ["scheduled_time"] = currentWindow?.ScheduledTime.ToString() ?? "N/A"
            };

            var entity = new DeadManSwitchCheckInEntity
            {
                CheckInId = checkInId,
                UserId = userId,
                CheckInTime = DateTime.UtcNow,
                WindowId = currentWindow?.WindowId ?? 0,
                SourceIp = sourceIp,
                UserAgent = userAgent,
                CodewordVerified = codewordValid,
                Status = codewordValid ? "SUCCESS" : "INVALID_CODEWORD",
                MetadataJson = JsonSerializer.Serialize(metadata, _jsonOpts)
            };

            _db.DeadManSwitchCheckIns.Add(entity);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation("Check-in recorded for {UserId}: Window {WindowId}, Codeword {Valid}, Status: {Status}",
                userId, entity.WindowId, codewordValid ? "VALID" : "INVALID", entity.Status);

            return new CheckInRecord
            {
                CheckInId = checkInId,
                UserId = userId,
                CheckInTime = entity.CheckInTime,
                WindowId = entity.WindowId,
                SourceIp = sourceIp,
                UserAgent = userAgent,
                CodewordVerified = codewordValid,
                Status = entity.Status,
                Metadata = metadata
            };
        }

        public async Task<DeadManSwitchStatus> GetStatusAsync(string userId, CancellationToken ct = default)
        {
            var configEntity = await _db.DeadManSwitchConfigs
                .AsNoTracking()
                .FirstOrDefaultAsync(c => c.UserId == userId, ct);

            if (configEntity == null)
            {
                return new DeadManSwitchStatus { Enabled = false, UserId = userId };
            }

            var config = MapFromEntity(configEntity);

            var lastCheckIn = await _db.DeadManSwitchCheckIns
                .AsNoTracking()
                .Where(r => r.UserId == userId && r.CodewordVerified && r.Status == "SUCCESS")
                .OrderByDescending(r => r.CheckInTime)
                .FirstOrDefaultAsync(ct);

            var saTime = TimeZoneInfo.ConvertTimeFromUtc(DateTime.UtcNow, _saTimeZone);
            var nextWindow = GetCurrentOrNextWindow(config, saTime);

            int hoursSinceLastCheckIn = 0;
            if (lastCheckIn != null)
            {
                hoursSinceLastCheckIn = (int)(DateTime.UtcNow - lastCheckIn.CheckInTime).TotalHours;
            }

            return new DeadManSwitchStatus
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
        }

        public async Task<DeadManSwitchConfig> GetConfigAsync(string userId, CancellationToken ct = default)
        {
            var entity = await _db.DeadManSwitchConfigs
                .AsNoTracking()
                .FirstOrDefaultAsync(c => c.UserId == userId, ct);
            return entity == null ? null! : MapFromEntity(entity);
        }

        public async Task<DeadManSwitchConfig> UpdateConfigAsync(DeadManSwitchConfig config, CancellationToken ct = default)
        {
            config.UpdatedAt = DateTime.UtcNow;

            var entity = await _db.DeadManSwitchConfigs
                .FirstOrDefaultAsync(c => c.UserId == config.UserId, ct);

            if (entity == null)
            {
                entity = new DeadManSwitchConfigEntity { UserId = config.UserId };
                _db.DeadManSwitchConfigs.Add(entity);
            }

            ApplyToEntity(config, entity);
            await _db.SaveChangesAsync(ct);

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
            var config = await GetConfigAsync(userId, ct);
            if (config == null || !config.Enabled) return new List<CheckInWindow>();

            var lastCheckIn = await _db.DeadManSwitchCheckIns
                .AsNoTracking()
                .Where(r => r.UserId == userId && r.CodewordVerified && r.Status == "SUCCESS")
                .OrderByDescending(r => r.CheckInTime)
                .FirstOrDefaultAsync(ct);

            if (lastCheckIn == null)
            {
                var hoursSinceStart = (DateTime.UtcNow - config.CreatedAt).TotalHours;
                return hoursSinceStart >= config.MissedCheckInThresholdHours
                    ? config.CheckInWindows.Where(w => w.Enabled).ToList()
                    : new List<CheckInWindow>();
            }

            var missedWindows = new List<CheckInWindow>();
            var lastCheckInSaTime = TimeZoneInfo.ConvertTimeFromUtc(lastCheckIn.CheckInTime, _saTimeZone);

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

        // ── Mapping helpers ─────────────────────────────────────────────────────

        private static DeadManSwitchConfig MapFromEntity(DeadManSwitchConfigEntity e) => new()
        {
            UserId = e.UserId,
            Enabled = e.Enabled,
            Codeword = string.Empty, // Never expose stored hash
            MissedCheckInThresholdHours = e.MissedCheckInThresholdHours,
            WarningThresholdHours = e.WarningThresholdHours,
            CheckInWindows = JsonSerializer.Deserialize<List<CheckInWindow>>(e.CheckInWindowsJson, _jsonOpts) ?? new(),
            Destinations = JsonSerializer.Deserialize<List<WithdrawalDestination>>(e.DestinationsJson, _jsonOpts) ?? new(),
            NotificationContacts = JsonSerializer.Deserialize<List<string>>(e.NotificationContactsJson, _jsonOpts) ?? new(),
            CreatedAt = e.CreatedAt,
            UpdatedAt = e.UpdatedAt,
            CreatedBy = e.CreatedBy
        };

        private static void ApplyToEntity(DeadManSwitchConfig config, DeadManSwitchConfigEntity entity)
        {
            entity.Enabled = config.Enabled;
            // Only update hash when a non-empty codeword is provided
            if (!string.IsNullOrWhiteSpace(config.Codeword))
                entity.CodewordHash = HashCodeword(config.Codeword);
            entity.MissedCheckInThresholdHours = config.MissedCheckInThresholdHours;
            entity.WarningThresholdHours = config.WarningThresholdHours;
            entity.CheckInWindowsJson = JsonSerializer.Serialize(config.CheckInWindows, _jsonOpts);
            entity.DestinationsJson = JsonSerializer.Serialize(config.Destinations, _jsonOpts);
            entity.NotificationContactsJson = JsonSerializer.Serialize(config.NotificationContacts, _jsonOpts);
            entity.UpdatedAt = config.UpdatedAt;
            entity.CreatedBy = config.CreatedBy;
        }

        private static string HashCodeword(string codeword)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(codeword));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        // ── Window helpers ───────────────────────────────────────────────────────

        private static CheckInWindow? GetCurrentOrNextWindow(DeadManSwitchConfig config, DateTime saTime)
        {
            var currentTime = saTime.TimeOfDay;
            var upcomingWindow = config.CheckInWindows
                .Where(w => w.Enabled)
                .OrderBy(w => w.ScheduledTime)
                .FirstOrDefault(w => w.ScheduledTime > currentTime);
            return upcomingWindow ?? config.CheckInWindows.Where(w => w.Enabled).OrderBy(w => w.ScheduledTime).FirstOrDefault();
        }

        private static DateTime? GetNextWindowTime(DeadManSwitchConfig config, CheckInWindow window, DateTime fromSaTime)
        {
            var nextWindowDate = fromSaTime.Date;
            if (fromSaTime.TimeOfDay > window.ScheduledTime.Add(TimeSpan.FromMinutes(window.GracePeriodMinutes)))
                nextWindowDate = nextWindowDate.AddDays(1);
            var nextWindowSaTime = nextWindowDate.Add(window.ScheduledTime);
            return TimeZoneInfo.ConvertTimeToUtc(nextWindowSaTime, TimeZoneInfo.FindSystemTimeZoneById("South Africa Standard Time"));
        }
    }
}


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
