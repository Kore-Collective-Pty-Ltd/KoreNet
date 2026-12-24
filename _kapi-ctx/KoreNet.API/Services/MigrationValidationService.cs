using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IMigrationValidationService
    {
        Task<MigrationValidationResult> ValidatePreMigrationAsync(SandboxUserMigrationRequest request, CancellationToken ct = default);
        Task<MigrationValidationResult> ValidatePostMigrationAsync(string migrationId, UserMigrationResult result, CancellationToken ct = default);
        Task<List<MigrationValidationRule>> GetValidationRulesAsync(CancellationToken ct = default);
        Task<bool> AddValidationRuleAsync(MigrationValidationRule rule, CancellationToken ct = default);
    }

    public class MigrationValidationService : IMigrationValidationService
    {
        private readonly ILogger<MigrationValidationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;
        private const string RulesCacheKey = "migration:validation:rules";
        private static readonly DistributedCacheEntryOptions RulesTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };
        private static readonly JsonSerializerOptions _jsonOpts = new() { PropertyNameCaseInsensitive = true };

        private static readonly List<MigrationValidationRule> DefaultRules = new()
        {
            new MigrationValidationRule { Name = "EMAIL_FORMAT", Type = "FORMAT", Severity = "ERROR", Pattern = @"^[^@\s]+@[^@\s]+\.[^@\s]+$" },
            new MigrationValidationRule { Name = "USER_TYPE_VALID", Type = "ENUM", Severity = "ERROR", AllowedValues = new List<string> { "standard", "premium", "enterprise" } },
            new MigrationValidationRule { Name = "PERMISSIONS_VALID", Type = "AUTHORIZATION", Severity = "WARNING" },
            new MigrationValidationRule { Name = "BIOMETRIC_DATA_COMPLETE", Type = "COMPLETENESS", Severity = "WARNING" },
            new MigrationValidationRule { Name = "CURRENCY_SUPPORTED", Type = "ENUM", Severity = "ERROR", AllowedValues = new List<string> { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" } },
            new MigrationValidationRule { Name = "BANK_SUPPORTED", Type = "ENUM", Severity = "ERROR", AllowedValues = new List<string> { "CAPITEC", "FNB", "NEDBANK", "ABSA" } }
        };

        public MigrationValidationService(
            ILogger<MigrationValidationService> logger,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<MigrationValidationResult> ValidatePreMigrationAsync(
            SandboxUserMigrationRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Performing pre-migration validation for user {UserId}", request.SandboxUserId);

            var errors = new List<MigrationValidationError>();
            var warnings = new List<MigrationValidationError>();

            if (string.IsNullOrEmpty(request.Email) || !System.Text.RegularExpressions.Regex.IsMatch(request.Email, @"^[^@\s]+@[^@\s]+\.[^@\s]+$"))
            {
                errors.Add(new MigrationValidationError
                {
                    Field = "Email",
                    Rule = "EMAIL_FORMAT",
                    Message = "Invalid email format",
                    Severity = "ERROR"
                });
            }

            if (string.IsNullOrEmpty(request.FullName))
            {
                errors.Add(new MigrationValidationError
                {
                    Field = "FullName",
                    Rule = "REQUIRED_FIELD",
                    Message = "Full name is required",
                    Severity = "ERROR"
                });
            }

            var validUserTypes = new[] { "standard", "premium", "enterprise" };
            if (!validUserTypes.Contains(request.UserType?.ToLowerInvariant()))
            {
                warnings.Add(new MigrationValidationError
                {
                    Field = "UserType",
                    Rule = "USER_TYPE_VALID",
                    Message = $"User type '{request.UserType}' not in recommended list. Defaulting to 'standard'.",
                    Severity = "WARNING"
                });
            }

            if (request.Currencies != null && request.Currencies.Any())
            {
                var supportedCurrencies = new[] { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
                var unsupportedCurrencies = request.Currencies.Except(supportedCurrencies).ToList();
                
                if (unsupportedCurrencies.Any())
                {
                    errors.Add(new MigrationValidationError
                    {
                        Field = "Currencies",
                        Rule = "CURRENCY_SUPPORTED",
                        Message = $"Unsupported currencies: {string.Join(", ", unsupportedCurrencies)}",
                        Severity = "ERROR"
                    });
                }
            }

            if (request.BanksToLink != null && request.BanksToLink.Any())
            {
                var supportedBanks = new[] { "CAPITEC", "FNB", "NEDBANK", "ABSA" };
                var unsupportedBanks = request.BanksToLink.Except(supportedBanks, StringComparer.OrdinalIgnoreCase).ToList();
                
                if (unsupportedBanks.Any())
                {
                    errors.Add(new MigrationValidationError
                    {
                        Field = "BanksToLink",
                        Rule = "BANK_SUPPORTED",
                        Message = $"Unsupported banks: {string.Join(", ", unsupportedBanks)}",
                        Severity = "ERROR"
                    });
                }
            }

            if (request.RequireBiometric && request.BiometricData == null)
            {
                warnings.Add(new MigrationValidationError
                {
                    Field = "BiometricData",
                    Rule = "BIOMETRIC_DATA_COMPLETE",
                    Message = "Biometric verification requested but no biometric data provided",
                    Severity = "WARNING"
                });
            }

            await _auditTrail.LogAsync("PRE_MIGRATION_VALIDATION", new
            {
                userId = request.SandboxUserId,
                totalErrors = errors.Count,
                totalWarnings = warnings.Count,
                passed = errors.Count == 0,
                timestamp = DateTime.UtcNow
            });

            return new MigrationValidationResult
            {
                IsValid = errors.Count == 0,
                Errors = errors,
                Warnings = warnings,
                ValidatedAt = DateTime.UtcNow,
                ValidationStage = "PRE_MIGRATION"
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<MigrationValidationResult> ValidatePostMigrationAsync(
            string migrationId,
            UserMigrationResult result,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Performing post-migration validation for migration {MigrationId}", migrationId);

            var errors = new List<MigrationValidationError>();
            var warnings = new List<MigrationValidationError>();

            if (!result.Success)
            {
                errors.Add(new MigrationValidationError
                {
                    Field = "Success",
                    Rule = "MIGRATION_SUCCESS",
                    Message = "Migration did not complete successfully",
                    Severity = "ERROR"
                });
            }

            if (string.IsNullOrEmpty(result.ProductionUserId))
            {
                errors.Add(new MigrationValidationError
                {
                    Field = "ProductionUserId",
                    Rule = "REQUIRED_FIELD",
                    Message = "Production user ID not generated",
                    Severity = "ERROR"
                });
            }

            if (string.IsNullOrEmpty(result.AccessToken) || string.IsNullOrEmpty(result.RefreshToken))
            {
                errors.Add(new MigrationValidationError
                {
                    Field = "Tokens",
                    Rule = "TOKENS_GENERATED",
                    Message = "Authentication tokens not generated",
                    Severity = "ERROR"
                });
            }

            if (!result.AssignedRoles.Any())
            {
                warnings.Add(new MigrationValidationError
                {
                    Field = "AssignedRoles",
                    Rule = "ROLES_ASSIGNED",
                    Message = "No roles assigned to user",
                    Severity = "WARNING"
                });
            }

            if (string.IsNullOrEmpty(result.WalletId))
            {
                warnings.Add(new MigrationValidationError
                {
                    Field = "WalletId",
                    Rule = "WALLET_CREATED",
                    Message = "Wallet not created",
                    Severity = "WARNING"
                });
            }

            if (!result.BiometricVerified)
            {
                warnings.Add(new MigrationValidationError
                {
                    Field = "BiometricVerified",
                    Rule = "BIOMETRIC_VERIFICATION",
                    Message = "Biometric verification not completed",
                    Severity = "WARNING"
                });
            }

            await _auditTrail.LogAsync("POST_MIGRATION_VALIDATION", new
            {
                migrationId,
                userId = result.ProductionUserId,
                totalErrors = errors.Count,
                totalWarnings = warnings.Count,
                passed = errors.Count == 0,
                timestamp = DateTime.UtcNow
            });

            return new MigrationValidationResult
            {
                IsValid = errors.Count == 0,
                Errors = errors,
                Warnings = warnings,
                ValidatedAt = DateTime.UtcNow,
                ValidationStage = "POST_MIGRATION"
            };
        }

        public async Task<List<MigrationValidationRule>> GetValidationRulesAsync(CancellationToken ct = default)
        {
            var json = await _cache.GetStringAsync(RulesCacheKey);
            if (json == null) return new List<MigrationValidationRule>(DefaultRules);
            return JsonSerializer.Deserialize<List<MigrationValidationRule>>(json, _jsonOpts) ?? new List<MigrationValidationRule>(DefaultRules);
        }

        public async Task<bool> AddValidationRuleAsync(MigrationValidationRule rule, CancellationToken ct = default)
        {
            var rules = await GetValidationRulesAsync(ct);
            rules.Add(rule);
            await _cache.SetStringAsync(RulesCacheKey, JsonSerializer.Serialize(rules), RulesTtl);
            return true;
        }
    }

    public class MigrationValidationResult
    {
        public bool IsValid { get; set; }
        public List<MigrationValidationError> Errors { get; set; } = new();
        public List<MigrationValidationError> Warnings { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
        public string ValidationStage { get; set; } = string.Empty;
    }

    public class MigrationValidationError
    {
        public string Field { get; set; } = string.Empty;
        public string Rule { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
    }

    public class MigrationValidationRule
    {
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string? Pattern { get; set; }
        public List<string>? AllowedValues { get; set; }
        public bool Enabled { get; set; } = true;
    }
}
