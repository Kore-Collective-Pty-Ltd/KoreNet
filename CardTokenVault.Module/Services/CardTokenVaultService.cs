using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace CardTokenVault.Module.Services;

/// <summary>
/// CardTokenVault service over the FabricDb card store.
/// This vault persists a one-way hash of the PAN and the last four digits; it does not encrypt or
/// store the PAN, and it holds no HSM or key-management integration. Reported key and encryption
/// state therefore derives from configuration presence only.
/// </summary>
public class CardTokenVaultService : ICardTokenVaultService
{
    private readonly ILogger<CardTokenVaultService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _dbContext;
    private readonly IKoreIdService _koreIdService;

    public CardTokenVaultService(
        ILogger<CardTokenVaultService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext dbContext,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _dbContext = dbContext;
        _koreIdService = koreIdService;
    }

    private static string ComputeHash(string input)
    {
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLower();
    }

    /// <summary>Key-management backend, reported from configuration presence only.</summary>
    private static string? ConfiguredKeyManagementUri() =>
        new[] { "CARD_VAULT_KMS_URI", "CARD_VAULT_KEY_VAULT_URI", "AZURE_KEY_VAULT_URI" }
            .Select(Environment.GetEnvironmentVariable)
            .FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));

    /// <summary>Card brand derived from the IIN of the supplied number. Never logged, never stored.</summary>
    private static string? DeriveCardBrand(string cardNumber)
    {
        var digits = new string(cardNumber.Where(char.IsDigit).ToArray());
        if (digits.Length < 2) return null;
        if (digits[0] == '4') return "VISA";
        if (int.TryParse(digits[..2], out var two))
        {
            if (two is >= 51 and <= 55) return "MASTERCARD";
            if (two is 34 or 37) return "AMEX";
            if (two is 36 or 38) return "DINERS";
            if (two == 35) return "JCB";
        }
        if (digits.Length >= 4 && int.TryParse(digits[..4], out var four) && four is >= 2221 and <= 2720) return "MASTERCARD";
        if (digits.Length >= 4 && digits.StartsWith("6011", StringComparison.Ordinal)) return "DISCOVER";
        return null;
    }

    /// <summary>Expiry instant derived from the stored month/year, or null when the card has no stored expiry.</summary>
    private static DateTime? ExpiresAt(CardRecord card)
    {
        if (card.ExpiryMonth is not { } month || card.ExpiryYear is not { } year) return null;
        if (month is < 1 or > 12 || year < 1) return null;
        var normalisedYear = year < 100 ? 2000 + year : year;
        return new DateTime(normalisedYear, month, DateTime.DaysInMonth(normalisedYear, month), 23, 59, 59, DateTimeKind.Utc);
    }

    private static string? Month(CardRecord card) => card.ExpiryMonth?.ToString("D2");

    private static string? Year(CardRecord card) => card.ExpiryYear?.ToString();

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            var canConnect = await _dbContext.Database.CanConnectAsync();
            var totalTokens = await _dbContext.CardRecords.CountAsync();
            var activeTokens = await _dbContext.CardRecords.CountAsync(c => c.Status == "ACTIVE");
            // The vault applies a one-way hash to the PAN and stores no ciphertext, so no encryption
            // algorithm can honestly be reported; only whether a key-management backend is configured.
            var encryptionStatus = ConfiguredKeyManagementUri() is null
                ? "NO_KEY_MANAGEMENT_CONFIGURED"
                : "KEY_MANAGEMENT_CONFIGURED";
            return new HealthCheckResult(canConnect, "7.7.7", DateTime.UtcNow, totalTokens, activeTokens, encryptionStatus);
        }
        catch
        {
            return new HealthCheckResult(false, "7.7.7", DateTime.UtcNow, 0, 0, "UNAVAILABLE");
        }
    }

    public async Task<TokenizeResult> TokenizeCardAsync(TokenizeCardRequest request)
    {
        var cardLast4 = request.CardNumber[^4..];
        var cardNumberHash = ComputeHash(request.CardNumber);
        var cardBrand = DeriveCardBrand(request.CardNumber);

        var existingCard = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.CardNumberHash == cardNumberHash);
        if (existingCard != null)
            return new TokenizeResult(true, existingCard.Id, cardLast4, existingCard.CardNetwork, ExpiresAt(existingCard), null);

        var cardId = _koreIdService.GenerateCardKoreId();
        var cardRecord = new CardRecord
        {
            Id = cardId,
            CardNumberHash = cardNumberHash,
            LastFourDigits = cardLast4,
            CardBrand = cardBrand ?? "UNKNOWN",
            CardholderName = request.CardholderName,
            VaultId = request.CustomerId,
            ExpiryMonth = int.TryParse(request.ExpiryMonth, out var expMonth) ? expMonth : null,
            ExpiryYear = int.TryParse(request.ExpiryYear, out var expYear) ? expYear : null,
            Status = "ACTIVE",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        _dbContext.CardRecords.Add(cardRecord);
        await _dbContext.SaveChangesAsync();

        return new TokenizeResult(true, cardId, cardLast4, cardRecord.CardBrand, ExpiresAt(cardRecord), null);
    }

    public async Task<TokenInfo> GetTokenInfoAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return null!; // Production: null-forgiving return

        return new TokenInfo(card.Id, card.CardLast4, card.CardNetwork, Month(card), Year(card), card.CardholderName, card.VaultId, card.IsActive ? "ACTIVE" : "INACTIVE", card.CreatedAt, ExpiresAt(card), new Dictionary<string, object>());
    }

    public async Task<bool> DeleteTokenAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return false;

        card.Status = "INACTIVE";
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<IEnumerable<TokenInfo>> GetTokensForCustomerAsync(string customerId)
    {
        var cards = await _dbContext.CardRecords.Where(c => c.VaultId == customerId).ToListAsync();
        return cards.Select(c => new TokenInfo(c.Id, c.CardLast4, c.CardNetwork, Month(c), Year(c), c.CardholderName, customerId, c.IsActive ? "ACTIVE" : "INACTIVE", c.CreatedAt, ExpiresAt(c), new Dictionary<string, object>()));
    }

    public async Task<TokenizeResult> UpdateTokenAsync(string token, TokenUpdateRequest request)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return new TokenizeResult(false, null, null, null, null, "Token not found");

        if (int.TryParse(request.ExpiryMonth, out var expMonth)) card.ExpiryMonth = expMonth;
        if (int.TryParse(request.ExpiryYear, out var expYear)) card.ExpiryYear = expYear;
        if (request.CardholderName != null) card.CardholderName = request.CardholderName;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return new TokenizeResult(true, token, card.LastFourDigits, card.CardBrand, ExpiresAt(card), null);
    }

    public async Task<ValidationResult> ValidateTokenAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return new ValidationResult(false, token, "NOT_FOUND", null, new[] { "Token not found" });

        var isActive = card.Status == "ACTIVE";
        var isLocked = card.BlockedAt.HasValue;
        var expiresAt = ExpiresAt(card);
        var isExpired = expiresAt.HasValue && expiresAt.Value < DateTime.UtcNow;
        var errors = new List<string>();
        if (!isActive) errors.Add("Token is not active");
        if (isLocked) errors.Add("Token is blocked");
        if (isExpired) errors.Add("Token is expired");
        return new ValidationResult(isActive && !isLocked && !isExpired, token, isActive ? "ACTIVE" : "INACTIVE", expiresAt, errors);
    }

    public async Task<bool> IsTokenActiveAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        return card?.IsActive ?? false;
    }

    public async Task<TokenStatus> GetTokenStatusAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return new TokenStatus(token, "NOT_FOUND", false, true, null, 0);

        var expiresAt = ExpiresAt(card);
        return new TokenStatus(token, card.IsActive ? "ACTIVE" : "INACTIVE", card.IsActive, expiresAt.HasValue && expiresAt.Value < DateTime.UtcNow, card.LastTransactionDate, 0);
    }

    public async Task<CardDetails> GetCardDetailsAsync(string token, string accessKey)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null)
            return new CardDetails(token, "****-****-****-****", "****", "UNKNOWN", null, null, null, null, null);
        var maskedPan = $"****-****-****-{card.CardLast4}";
        // The access key is a caller credential and is deliberately excluded from the audit payload.
        await _auditTrail.LogAsync("CardDetails.Accessed", new { tokenHash = ComputeHash(token), timestamp = DateTime.UtcNow });
        // IssuingBank and Country are not persisted by this vault and are therefore reported as absent.
        return new CardDetails(token, maskedPan, card.CardLast4, card.CardNetwork, Month(card), Year(card), card.CardholderName, null, null);
    }

    public async Task<string> GetCardPANAsync(string token, string accessKey, string purpose)
    {
        // This vault never persists the PAN, so only a masked value can be returned regardless of purpose.
        _logger.LogWarning("PAN access requested for purpose {Purpose}; vault returns masked value only", purpose);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        await _auditTrail.LogAsync("CardPAN.Accessed", new { tokenHash = ComputeHash(token), purpose, timestamp = DateTime.UtcNow });
        return card != null ? $"****-****-****-{card.CardLast4}" : "****-****-****-****";
    }

    public async Task<CardMetadata> GetCardMetadataAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return new CardMetadata(token, "UNKNOWN", null, null, null, null, null, null);
        // IssuingBank, Country, Funding and prepaid status are not persisted by this vault.
        var isDebit = string.IsNullOrWhiteSpace(card.CardType) ? (bool?)null : card.CardType.Equals("DEBIT", StringComparison.OrdinalIgnoreCase);
        return new CardMetadata(token, card.CardNetwork, card.CardType, null, null, null, isDebit, null);
    }

    public async Task<bool> ActivateTokenAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return false;

        card.IsActive = true;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<bool> SuspendTokenAsync(string token, string reason)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return false;

        card.IsLocked = true;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<bool> ReactivateTokenAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return false;

        card.IsLocked = false;
        card.IsActive = true;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<bool> ExpireTokenAsync(string token)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return false;

        card.IsActive = false;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<NetworkTokenResult> ProvisionNetworkTokenAsync(NetworkTokenRequest request)
    {
        // Fail closed: this module has no card-network (Visa/Mastercard) provisioning integration, so
        // it cannot mint a network token. Returning a locally generated value would forge a credential.
        _logger.LogWarning("Network token provisioning requested for {Network} but no network provisioning integration is configured", request.Network);
        await _auditTrail.LogAsync("NetworkToken.ProvisionRejected", new { request.Network, reason = "NO_NETWORK_PROVISIONING_INTEGRATION", timestamp = DateTime.UtcNow });
        return new NetworkTokenResult(false, null, null, request.Network, null, "No card-network provisioning integration is configured for this module");
    }

    public async Task<NetworkTokenInfo> GetNetworkTokenAsync(string networkTokenId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == networkTokenId);
        if (card == null) return null!; // Production: null-forgiving return
        // The network token value is not persisted by this vault and is never regenerated for a read.
        return new NetworkTokenInfo(networkTokenId, card.Id, string.Empty, card.CardNetwork, card.IsActive ? "ACTIVE" : "INACTIVE", card.CreatedAt, ExpiresAt(card));
    }

    public async Task<bool> UpdateNetworkTokenAsync(string networkTokenId, NetworkTokenUpdate update)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == networkTokenId);
        if (card == null) return false;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("NetworkToken.Updated", new { tokenHash = ComputeHash(networkTokenId), timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<bool> DeleteNetworkTokenAsync(string networkTokenId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == networkTokenId);
        if (card == null) return false;
        card.IsActive = false;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("NetworkToken.Deleted", new { tokenHash = ComputeHash(networkTokenId), timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<CryptogramResult> GenerateCryptogramAsync(string token, CryptogramRequest request)
    {
        // Fail closed: an EMV/network cryptogram must be derived from card-network keys held in an HSM.
        // No such key material is available here, so no cryptogram can be produced. Emitting random
        // bytes would present a forged cryptogram to an authorisation network.
        _logger.LogWarning("Cryptogram generation requested for {TransactionType} but no card-network key material is configured", request.TransactionType);
        await _auditTrail.LogAsync("Cryptogram.GenerationRejected", new { tokenHash = ComputeHash(token), reason = "NO_NETWORK_KEY_MATERIAL", timestamp = DateTime.UtcNow });
        return new CryptogramResult(false, null, null, DateTime.UtcNow, "No card-network key material is configured for cryptogram generation");
    }

    public async Task<bool> ValidateCryptogramAsync(string token, string cryptogram)
    {
        // Fail closed: without card-network key material the expected cryptogram cannot be recomputed,
        // so no presented value can be accepted. A length check is not verification.
        await _auditTrail.LogAsync("Cryptogram.ValidationRejected", new { tokenHash = ComputeHash(token), reason = "NO_NETWORK_KEY_MATERIAL", timestamp = DateTime.UtcNow });
        return false;
    }

    public async Task<BulkTokenizeResult> BulkTokenizeAsync(IEnumerable<TokenizeCardRequest> requests)
    {
        var results = new List<TokenizeResult>();
        foreach (var req in requests)
        {
            var result = await TokenizeCardAsync(req);
            results.Add(result);
        }
        return new BulkTokenizeResult(true, results.Count, results.Count(r => r.Success), results.Count(r => !r.Success), results);
    }

    public async Task<BulkDeleteResult> BulkDeleteTokensAsync(IEnumerable<string> tokens)
    {
        var tokenList = tokens.ToList();
        _logger.LogInformation("Bulk deleting {Count} tokens", tokenList.Count);
        var cards = await _dbContext.CardRecords.Where(c => tokenList.Contains(c.Id)).ToListAsync();
        foreach (var card in cards)
        {
            card.IsActive = false;
            card.LastModified = DateTime.UtcNow;
        }
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("Tokens.BulkDeleted", new { count = cards.Count, timestamp = DateTime.UtcNow });
        return new BulkDeleteResult(true, tokenList.Count, cards.Count, tokenList.Count - cards.Count);
    }

    public async Task<BulkMigrationResult> MigrateTokensAsync(MigrationRequest request)
    {
        var tokenList = request.Tokens.ToList();
        _logger.LogInformation("Migrating {Count} tokens", tokenList.Count);
        var cards = await _dbContext.CardRecords.Where(c => tokenList.Contains(c.Id)).ToListAsync();
        foreach (var card in cards)
        {
            card.LastModified = DateTime.UtcNow;
            card.AuditTrail = JsonSerializer.Serialize(new { operation = "MIGRATE", timestamp = DateTime.UtcNow });
        }
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("Tokens.Migrated", new { count = cards.Count, timestamp = DateTime.UtcNow });
        return new BulkMigrationResult(true, tokenList.Count, cards.Count, tokenList.Count - cards.Count, Array.Empty<MigrationError>());
    }

    public async Task<IEnumerable<TokenAccessLog>> GetAccessLogsAsync(string token, DateTime? from = null, DateTime? to = null)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card == null) return Array.Empty<TokenAccessLog>();
        var logs = new List<TokenAccessLog>();
        if (!string.IsNullOrEmpty(card.AuditTrail))
        {
            try
            {
                var audit = JsonSerializer.Deserialize<JsonElement>(card.AuditTrail);
                var operation = audit.TryGetProperty("operation", out var op) ? op.GetString() ?? "UNKNOWN" : "UNKNOWN";
                DateTime timestamp = audit.TryGetProperty("timestamp", out var ts) ? ts.GetDateTime() : card.LastModified;
                if ((!from.HasValue || timestamp >= from.Value) && (!to.HasValue || timestamp <= to.Value))
                    logs.Add(new TokenAccessLog(token, operation, "system", "audit_trail", timestamp, "0.0.0.0", true));
            }
            catch { /* skip malformed audit trail */ }
        }
        return logs;
    }

    public async Task<ComplianceReport> GenerateComplianceReportAsync(ComplianceReportRequest request)
    {
        // Counts are measured; report Content is empty because no renderer is implemented here.
        var reportId = $"CRP-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var totalTokens = await _dbContext.CardRecords.CountAsync();
        var activeTokens = await _dbContext.CardRecords.CountAsync(c => c.Status == "ACTIVE");
        await _auditTrail.LogAsync("ComplianceReport.Generated", new { reportId, totalTokens, activeTokens, timestamp = DateTime.UtcNow });
        return new ComplianceReport(reportId, Array.Empty<byte>(), request.Format, DateTime.UtcNow, totalTokens, activeTokens);
    }

    public async Task<bool> LogTokenAccessAsync(string token, TokenAccessEntry entry)
    {
        _logger.LogInformation("Logging token access: {AccessType} by {AccessedBy}", entry.AccessType, entry.AccessedBy);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == token);
        if (card != null)
        {
            card.AuditTrail = JsonSerializer.Serialize(new { operation = entry.AccessType, accessedBy = entry.AccessedBy, timestamp = DateTime.UtcNow });
            card.LastModified = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync();
        }
        await _auditTrail.LogAsync("TokenAccess.Logged", new { tokenHash = ComputeHash(token), entry.AccessType, entry.AccessedBy, timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<KeyRotationResult> RotateEncryptionKeyAsync(string keyId)
    {
        // Fail closed: no key-management backend is wired in, so nothing is re-encrypted. Reporting a
        // new key id and a re-encrypted count would assert a rotation that never happened.
        if (ConfiguredKeyManagementUri() is null)
        {
            await _auditTrail.LogAsync("EncryptionKey.RotationRejected", new { keyId, reason = "NO_KEY_MANAGEMENT_CONFIGURED", timestamp = DateTime.UtcNow });
            return new KeyRotationResult(false, null, DateTime.UtcNow, 0, "No key-management backend is configured; no key was rotated and no record was re-encrypted");
        }

        await _auditTrail.LogAsync("EncryptionKey.RotationRejected", new { keyId, reason = "ROTATION_NOT_IMPLEMENTED", timestamp = DateTime.UtcNow });
        return new KeyRotationResult(false, null, DateTime.UtcNow, 0, "Key rotation is not implemented in this module");
    }

    public Task<IEnumerable<EncryptionKeyInfo>> GetActiveKeysAsync()
    {
        // No key inventory exists in this module; an empty set is the honest answer.
        return Task.FromResult(Enumerable.Empty<EncryptionKeyInfo>());
    }
}
