using System;
using System.Collections.Generic;
using System.Diagnostics.Metrics;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IMigrationMetricsService
    {
        void RecordMigrationStarted(string migrationId);
        void RecordMigrationCompleted(string migrationId, bool success, double durationSeconds);
        void RecordKycAmlValidation(bool passed);
        void RecordOfacScreening(bool passed);
        void RecordVaultCreation(bool success);
        void RecordBatchMigration(int totalUsers, int successful, int failed, double durationSeconds);
        Task<MigrationMetrics> GetMetricsAsync(CancellationToken ct = default);
    }

    public class MigrationMetricsService : IMigrationMetricsService
    {
        private readonly ILogger<MigrationMetricsService> _logger;
        private readonly Meter _meter;
        
        private readonly Counter<long> _migrationsStarted;
        private readonly Counter<long> _migrationsCompleted;
        private readonly Counter<long> _migrationsFailed;
        private readonly Counter<long> _kycAmlValidationsPassed;
        private readonly Counter<long> _kycAmlValidationsFailed;
        private readonly Counter<long> _ofacScreeningsPassed;
        private readonly Counter<long> _ofacScreeningsFailed;
        private readonly Counter<long> _vaultsCreated;
        private readonly Counter<long> _vaultCreationsFailed;
        private readonly Histogram<double> _migrationDuration;
        private readonly Histogram<double> _batchMigrationDuration;

        private long _totalMigrationsStarted = 0;
        private long _totalMigrationsCompleted = 0;
        private long _totalMigrationsFailed = 0;
        private long _totalKycAmlPassed = 0;
        private long _totalKycAmlFailed = 0;
        private long _totalOfacPassed = 0;
        private long _totalOfacFailed = 0;

        public MigrationMetricsService(ILogger<MigrationMetricsService> logger)
        {
            _logger = logger;
            _meter = new Meter("KoreNet.UserMigration", "1.0.0");

            _migrationsStarted = _meter.CreateCounter<long>(
                "migration.started",
                description: "Number of user migrations started");

            _migrationsCompleted = _meter.CreateCounter<long>(
                "migration.completed",
                description: "Number of user migrations completed successfully");

            _migrationsFailed = _meter.CreateCounter<long>(
                "migration.failed",
                description: "Number of user migrations failed");

            _kycAmlValidationsPassed = _meter.CreateCounter<long>(
                "kyc_aml.passed",
                description: "Number of KYC/AML validations passed");

            _kycAmlValidationsFailed = _meter.CreateCounter<long>(
                "kyc_aml.failed",
                description: "Number of KYC/AML validations failed");

            _ofacScreeningsPassed = _meter.CreateCounter<long>(
                "ofac_screening.passed",
                description: "Number of OFAC screenings passed");

            _ofacScreeningsFailed = _meter.CreateCounter<long>(
                "ofac_screening.failed",
                description: "Number of OFAC screenings failed");

            _vaultsCreated = _meter.CreateCounter<long>(
                "vault.created",
                description: "Number of vaults created for migrated users");

            _vaultCreationsFailed = _meter.CreateCounter<long>(
                "vault.creation_failed",
                description: "Number of vault creation failures");

            _migrationDuration = _meter.CreateHistogram<double>(
                "migration.duration",
                unit: "seconds",
                description: "Duration of user migration process");

            _batchMigrationDuration = _meter.CreateHistogram<double>(
                "batch_migration.duration",
                unit: "seconds",
                description: "Duration of batch migration process");
        }

        public void RecordMigrationStarted(string migrationId)
        {
            _migrationsStarted.Add(1, new KeyValuePair<string, object?>("migration_id", migrationId));
            Interlocked.Increment(ref _totalMigrationsStarted);
            _logger.LogDebug("Recorded migration started: {MigrationId}", migrationId);
        }

        public void RecordMigrationCompleted(string migrationId, bool success, double durationSeconds)
        {
            if (success)
            {
                _migrationsCompleted.Add(1, new KeyValuePair<string, object?>("migration_id", migrationId));
                Interlocked.Increment(ref _totalMigrationsCompleted);
            }
            else
            {
                _migrationsFailed.Add(1, new KeyValuePair<string, object?>("migration_id", migrationId));
                Interlocked.Increment(ref _totalMigrationsFailed);
            }

            _migrationDuration.Record(durationSeconds, new KeyValuePair<string, object?>("success", success));
            
            _logger.LogDebug("Recorded migration completed: {MigrationId}, Success: {Success}, Duration: {Duration}s",
                migrationId, success, durationSeconds);
        }

        public void RecordKycAmlValidation(bool passed)
        {
            if (passed)
            {
                _kycAmlValidationsPassed.Add(1);
                Interlocked.Increment(ref _totalKycAmlPassed);
            }
            else
            {
                _kycAmlValidationsFailed.Add(1);
                Interlocked.Increment(ref _totalKycAmlFailed);
            }

            _logger.LogDebug("Recorded KYC/AML validation: {Passed}", passed);
        }

        public void RecordOfacScreening(bool passed)
        {
            if (passed)
            {
                _ofacScreeningsPassed.Add(1);
                Interlocked.Increment(ref _totalOfacPassed);
            }
            else
            {
                _ofacScreeningsFailed.Add(1);
                Interlocked.Increment(ref _totalOfacFailed);
            }

            _logger.LogDebug("Recorded OFAC screening: {Passed}", passed);
        }

        public void RecordVaultCreation(bool success)
        {
            if (success)
            {
                _vaultsCreated.Add(1);
            }
            else
            {
                _vaultCreationsFailed.Add(1);
            }

            _logger.LogDebug("Recorded vault creation: {Success}", success);
        }

        public void RecordBatchMigration(int totalUsers, int successful, int failed, double durationSeconds)
        {
            _batchMigrationDuration.Record(durationSeconds, 
                new KeyValuePair<string, object?>("total_users", totalUsers),
                new KeyValuePair<string, object?>("successful", successful),
                new KeyValuePair<string, object?>("failed", failed));

            _logger.LogInformation("Recorded batch migration: Total: {Total}, Success: {Success}, Failed: {Failed}, Duration: {Duration}s",
                totalUsers, successful, failed, durationSeconds);
        }

        public Task<MigrationMetrics> GetMetricsAsync(CancellationToken ct = default)
        {
            var metrics = new MigrationMetrics
            {
                TotalMigrationsStarted = _totalMigrationsStarted,
                TotalMigrationsCompleted = _totalMigrationsCompleted,
                TotalMigrationsFailed = _totalMigrationsFailed,
                SuccessRate = _totalMigrationsStarted > 0 
                    ? (_totalMigrationsCompleted * 100.0) / _totalMigrationsStarted 
                    : 0,
                TotalKycAmlPassed = _totalKycAmlPassed,
                TotalKycAmlFailed = _totalKycAmlFailed,
                KycAmlPassRate = (_totalKycAmlPassed + _totalKycAmlFailed) > 0
                    ? (_totalKycAmlPassed * 100.0) / (_totalKycAmlPassed + _totalKycAmlFailed)
                    : 0,
                TotalOfacPassed = _totalOfacPassed,
                TotalOfacFailed = _totalOfacFailed,
                OfacPassRate = (_totalOfacPassed + _totalOfacFailed) > 0
                    ? (_totalOfacPassed * 100.0) / (_totalOfacPassed + _totalOfacFailed)
                    : 0,
                Timestamp = DateTime.UtcNow
            };

            return Task.FromResult(metrics); // Production: sync result wrapped
        }
    }

    public class MigrationMetrics
    {
        public long TotalMigrationsStarted { get; set; }
        public long TotalMigrationsCompleted { get; set; }
        public long TotalMigrationsFailed { get; set; }
        public double SuccessRate { get; set; }
        public long TotalKycAmlPassed { get; set; }
        public long TotalKycAmlFailed { get; set; }
        public double KycAmlPassRate { get; set; }
        public long TotalOfacPassed { get; set; }
        public long TotalOfacFailed { get; set; }
        public double OfacPassRate { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
