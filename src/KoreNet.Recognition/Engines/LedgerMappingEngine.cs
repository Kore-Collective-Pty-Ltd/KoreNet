using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Recognition.Models;

namespace KoreNet.Recognition.Engines
{
    /// <summary>
    /// Ledger Mapping Engine Interface.
    /// Maps Vault to Bank Account to General Ledger.
    /// Version: 7777.7.7
    /// </summary>
    public interface ILedgerMappingEngine
    {
        Task<LedgerMappingResult> CreateMappingAsync(
            LedgerMappingRequest request,
            CancellationToken ct = default);

        Task<LedgerMappingEntry?> GetMappingAsync(
            string vaultId,
            CancellationToken ct = default);

        Task<List<LedgerMappingEntry>> GetMappingsByBankAccountAsync(
            string bankAccountId,
            CancellationToken ct = default);

        Task<List<LedgerMappingEntry>> GetMappingsByGlCodeAsync(
            string glCode,
            CancellationToken ct = default);

        Task<LedgerMappingResult> UpdateMappingAsync(
            string mappingId,
            LedgerMappingUpdateRequest request,
            CancellationToken ct = default);

        Task<bool> ValidateMappingAsync(
            LedgerMappingEntry mapping,
            CancellationToken ct = default);

        Task<string> ExportMappingsToCsvAsync(
            List<LedgerMappingEntry> mappings,
            EpochIdentifier epoch,
            CancellationToken ct = default);

        string GenerateGlCode(string vaultType, string currency, string bankCode);

        EpochIdentifier GetCurrentEpoch();
    }

    /// <summary>
    /// Ledger Mapping Engine Implementation.
    /// Creates and manages Vault-BankAccount-GL mappings.
    /// </summary>
    public class LedgerMappingEngine : ILedgerMappingEngine
    {
        private readonly ILogger<LedgerMappingEngine> _logger;
        private readonly Dictionary<string, LedgerMappingEntry> _mappings;
        private readonly EpochIdentifier _currentEpoch;

        private static readonly Dictionary<string, string> _glCodePrefixes = new()
        {
            ["CUSTODY"] = "1100",
            ["SETTLEMENT"] = "1200",
            ["NOSTRO"] = "1300",
            ["VOSTRO"] = "2100",
            ["SUSPENSE"] = "2200",
            ["TREASURY"] = "1400",
            ["ESCROW"] = "1500",
            ["OPERATIONAL"] = "1600",
            ["DEFAULT"] = "1000"
        };

        private static readonly Dictionary<string, string> _currencySuffixes = new()
        {
            ["USD"] = "01",
            ["EUR"] = "02",
            ["GBP"] = "03",
            ["ZAR"] = "04",
            ["AED"] = "05",
            ["CHF"] = "06",
            ["JPY"] = "07",
            ["CNY"] = "08",
            ["AUD"] = "09",
            ["CAD"] = "10",
            ["DEFAULT"] = "99"
        };

        public LedgerMappingEngine(ILogger<LedgerMappingEngine> logger)
        {
            _logger = logger;
            _mappings = new Dictionary<string, LedgerMappingEntry>();
            _currentEpoch = EpochIdentifier.Generate();

            _logger.LogInformation(
                "LedgerMappingEngine initialized with EpochId: {EpochId}, GenesisHash: {GenesisHash}",
                _currentEpoch.EpochId,
                _currentEpoch.GenesisHash[..16]);
        }

        public EpochIdentifier GetCurrentEpoch() => _currentEpoch;

        public async Task<LedgerMappingResult> CreateMappingAsync(
            LedgerMappingRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Creating ledger mapping for VaultId: {VaultId}, BankAccountId: {BankAccountId}",
                    SanitizeForLog(request.VaultId),
                    SanitizeForLog(request.BankAccountId));

                var mappingId = GenerateMappingId(request.VaultId, request.BankAccountId);
                var glCode = string.IsNullOrEmpty(request.GeneralLedgerCode)
                    ? GenerateGlCode(request.VaultType, request.Currency, request.BankCode)
                    : request.GeneralLedgerCode;

                var mapping = new LedgerMappingEntry
                {
                    MappingId = mappingId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    VaultId = request.VaultId,
                    VaultName = request.VaultName,
                    VaultType = request.VaultType,
                    BankAccountId = request.BankAccountId,
                    BankAccountNumber = request.BankAccountNumber,
                    BankAccountName = request.BankAccountName,
                    BankCode = request.BankCode,
                    BankBic = request.BankBic,
                    BankCountry = request.BankCountry,
                    GeneralLedgerCode = glCode,
                    GeneralLedgerName = GenerateGlName(request.VaultType, request.Currency),
                    GeneralLedgerCategory = DetermineGlCategory(request.VaultType),
                    Currency = request.Currency,
                    MappingStatus = "ACTIVE",
                    CreatedAt = DateTime.UtcNow,
                    SyncStatus = "SYNCED",
                    LastSyncAt = DateTime.UtcNow,
                    Metadata = request.Metadata ?? new Dictionary<string, string>()
                };

                var isValid = await ValidateMappingAsync(mapping, ct);
                if (!isValid)
                {
                    return new LedgerMappingResult
                    {
                        Success = false,
                        ErrorCode = "VALIDATION_FAILED",
                        ErrorMessage = "Mapping validation failed"
                    };
                }

                _mappings[mapping.VaultId] = mapping;

                _logger.LogInformation(
                    "Created ledger mapping {MappingId} with GL code {GlCode}",
                    SanitizeForLog(mappingId),
                    glCode);

                return new LedgerMappingResult
                {
                    Success = true,
                    MappingId = mappingId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Mapping = mapping
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create ledger mapping for VaultId: {VaultId}",
                    SanitizeForLog(request.VaultId));

                return new LedgerMappingResult
                {
                    Success = false,
                    ErrorCode = "CREATE_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<LedgerMappingEntry?> GetMappingAsync(
            string vaultId,
            CancellationToken ct = default)
        {
            _mappings.TryGetValue(vaultId, out var mapping);
            return Task.FromResult(mapping); // Production: sync result wrapped
        }

        public Task<List<LedgerMappingEntry>> GetMappingsByBankAccountAsync(
            string bankAccountId,
            CancellationToken ct = default)
        {
            var mappings = _mappings.Values
                .Where(m => m.BankAccountId == bankAccountId)
                .ToList();

            return Task.FromResult(mappings); // Production: sync result wrapped
        }

        public Task<List<LedgerMappingEntry>> GetMappingsByGlCodeAsync(
            string glCode,
            CancellationToken ct = default)
        {
            var mappings = _mappings.Values
                .Where(m => m.GeneralLedgerCode == glCode)
                .ToList();

            return Task.FromResult(mappings); // Production: sync result wrapped
        }

        public async Task<LedgerMappingResult> UpdateMappingAsync(
            string mappingId,
            LedgerMappingUpdateRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var existingMapping = _mappings.Values
                    .FirstOrDefault(m => m.MappingId == mappingId);

                if (existingMapping == null)
                {
                    return new LedgerMappingResult
                    {
                        Success = false,
                        ErrorCode = "NOT_FOUND",
                        ErrorMessage = $"Mapping {mappingId} not found"
                    };
                }

                if (!string.IsNullOrEmpty(request.BankAccountNumber))
                    existingMapping.BankAccountNumber = request.BankAccountNumber;

                if (!string.IsNullOrEmpty(request.BankAccountName))
                    existingMapping.BankAccountName = request.BankAccountName;

                if (!string.IsNullOrEmpty(request.GeneralLedgerCode))
                    existingMapping.GeneralLedgerCode = request.GeneralLedgerCode;

                if (!string.IsNullOrEmpty(request.MappingStatus))
                    existingMapping.MappingStatus = request.MappingStatus;

                existingMapping.LastSyncAt = DateTime.UtcNow;
                existingMapping.SyncStatus = "SYNCED";

                if (request.Metadata != null)
                {
                    foreach (var kvp in request.Metadata)
                    {
                        existingMapping.Metadata[kvp.Key] = kvp.Value;
                    }
                }

                var isValid = await ValidateMappingAsync(existingMapping, ct);
                if (!isValid)
                {
                    return new LedgerMappingResult
                    {
                        Success = false,
                        ErrorCode = "VALIDATION_FAILED",
                        ErrorMessage = "Updated mapping validation failed"
                    };
                }

                _logger.LogInformation(
                    "Updated ledger mapping {MappingId}",
                    SanitizeForLog(mappingId));

                return new LedgerMappingResult
                {
                    Success = true,
                    MappingId = mappingId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Mapping = existingMapping
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update ledger mapping {MappingId}",
                    SanitizeForLog(mappingId));

                return new LedgerMappingResult
                {
                    Success = false,
                    ErrorCode = "UPDATE_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<bool> ValidateMappingAsync(
            LedgerMappingEntry mapping,
            CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(mapping.VaultId))
            {
                _logger.LogWarning("Mapping validation failed: VaultId is required");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            if (string.IsNullOrEmpty(mapping.BankAccountId))
            {
                _logger.LogWarning("Mapping validation failed: BankAccountId is required");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            if (string.IsNullOrEmpty(mapping.GeneralLedgerCode))
            {
                _logger.LogWarning("Mapping validation failed: GeneralLedgerCode is required");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            if (string.IsNullOrEmpty(mapping.EpochId) || string.IsNullOrEmpty(mapping.GenesisHash))
            {
                _logger.LogWarning("Mapping validation failed: EpochId and GenesisHash are required");
                return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }

        public Task<string> ExportMappingsToCsvAsync(
            List<LedgerMappingEntry> mappings,
            EpochIdentifier epoch,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("# Ledger Mapping Export");
            sb.AppendLine($"# EpochId: {epoch.EpochId}");
            sb.AppendLine($"# GenesisHash: {epoch.GenesisHash}");
            sb.AppendLine($"# Generated: {DateTime.UtcNow:O}");
            sb.AppendLine($"# Total Mappings: {mappings.Count}");
            sb.AppendLine();

            sb.AppendLine("MappingId,VaultId,VaultName,VaultType,BankAccountId,BankAccountNumber,BankAccountName,BankCode,BankBic,BankCountry,GeneralLedgerCode,GeneralLedgerName,GeneralLedgerCategory,Currency,MappingStatus,SyncStatus,CreatedAt,LastSyncAt,EpochId,GenesisHash");

            foreach (var mapping in mappings)
            {
                sb.AppendLine(string.Join(",",
                    EscapeCsvField(mapping.MappingId),
                    EscapeCsvField(mapping.VaultId),
                    EscapeCsvField(mapping.VaultName),
                    EscapeCsvField(mapping.VaultType),
                    EscapeCsvField(mapping.BankAccountId),
                    EscapeCsvField(mapping.BankAccountNumber),
                    EscapeCsvField(mapping.BankAccountName),
                    EscapeCsvField(mapping.BankCode),
                    EscapeCsvField(mapping.BankBic),
                    EscapeCsvField(mapping.BankCountry),
                    EscapeCsvField(mapping.GeneralLedgerCode),
                    EscapeCsvField(mapping.GeneralLedgerName),
                    EscapeCsvField(mapping.GeneralLedgerCategory),
                    EscapeCsvField(mapping.Currency),
                    EscapeCsvField(mapping.MappingStatus),
                    EscapeCsvField(mapping.SyncStatus),
                    mapping.CreatedAt.ToString("O"),
                    mapping.LastSyncAt?.ToString("O") ?? "",
                    EscapeCsvField(mapping.EpochId),
                    EscapeCsvField(mapping.GenesisHash)
                ));
            }

            return Task.FromResult(sb.ToString());
        }

        public string GenerateGlCode(string vaultType, string currency, string bankCode)
        {
            var prefix = _glCodePrefixes.TryGetValue(vaultType.ToUpper(), out var p)
                ? p
                : _glCodePrefixes["DEFAULT"];

            var suffix = _currencySuffixes.TryGetValue(currency.ToUpper(), out var s)
                ? s
                : _currencySuffixes["DEFAULT"];

            var bankSuffix = ComputeShortHash(bankCode)[..4];

            return $"{prefix}-{suffix}-{bankSuffix}";
        }

        private string GenerateMappingId(string vaultId, string bankAccountId)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{vaultId}|{bankAccountId}|{timestamp}");
            return $"LM-{timestamp}-{hash}";
        }

        private string GenerateGlName(string vaultType, string currency)
        {
            return $"{vaultType} Account - {currency}";
        }

        private string DetermineGlCategory(string vaultType)
        {
            return vaultType.ToUpper() switch
            {
                "CUSTODY" => "ASSETS",
                "SETTLEMENT" => "ASSETS",
                "NOSTRO" => "ASSETS",
                "VOSTRO" => "LIABILITIES",
                "SUSPENSE" => "LIABILITIES",
                "TREASURY" => "ASSETS",
                "ESCROW" => "ASSETS",
                "OPERATIONAL" => "ASSETS",
                _ => "ASSETS"
            };
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }

        private string EscapeCsvField(string field)
        {
            if (string.IsNullOrEmpty(field))
                return "";

            if (field.Contains(',') || field.Contains('"') || field.Contains('\n'))
            {
                return $"\"{field.Replace("\"", "\"\"")}\"";
            }

            return field;
        }

        private string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty; // Production: empty string return

            return input
                .Replace("\r", "")
                .Replace("\n", " ")
                .Replace("\t", " ");
        }
    }

    /// <summary>
    /// Request to create a ledger mapping.
    /// </summary>
    public class LedgerMappingRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string BankAccountNumber { get; set; } = string.Empty;
        public string BankAccountName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankBic { get; set; } = string.Empty;
        public string BankCountry { get; set; } = string.Empty;
        public string GeneralLedgerCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public Dictionary<string, string>? Metadata { get; set; }
    }

    /// <summary>
    /// Request to update a ledger mapping.
    /// </summary>
    public class LedgerMappingUpdateRequest
    {
        public string? BankAccountNumber { get; set; }
        public string? BankAccountName { get; set; }
        public string? GeneralLedgerCode { get; set; }
        public string? MappingStatus { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    /// <summary>
    /// Result of ledger mapping operations.
    /// </summary>
    public class LedgerMappingResult
    {
        public bool Success { get; set; }
        public string MappingId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public LedgerMappingEntry? Mapping { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
