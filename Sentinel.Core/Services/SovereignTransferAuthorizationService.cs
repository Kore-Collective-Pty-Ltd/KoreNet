using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services;

public class SovereignTransferAuthorizationService : ISovereignTransferAuthorizationService
{
    private readonly ILogger<SovereignTransferAuthorizationService> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly IKoreIDValidationService _koreIdValidation;
    
    private static readonly string[] AuthorizedSovereignUsers = new[]
    {
        "bryan@korenet.vip",
        "general.benjii@korenet.vip",
        "lara@korenet.vip",
        "luke@korenet.vip",
        "kore.collective@korenet.vip"
    };

    public SovereignTransferAuthorizationService(
        ILogger<SovereignTransferAuthorizationService> logger,
        IAuditLogService auditLogService,
        IKoreIDValidationService koreIdValidation)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _koreIdValidation = koreIdValidation;
    }

    public async Task<SovereignTransferAuthorizationResult> AuthorizeSovereignTransferAsync(
        string userId,
        string vaultId,
        decimal amount,
        string targetAccount,
        string transferType)
    {
        _logger.LogInformation(
            "Authorizing sovereign transfer: User={UserId}, Vault={VaultId}, Amount={Amount}, Target={Target}, Type={Type}",
            userId, vaultId, amount, targetAccount, transferType);

        var hasPrivileges = await HasSovereignTransferPrivilegesAsync(userId);
        
        if (!hasPrivileges)
        {
            await _auditLogService.LogAsync(
                "SOVEREIGN_TRANSFER_DENIED",
                $"User {userId} denied sovereign transfer authorization for {amount:C} to {targetAccount} - insufficient privileges",
                userId);

            return new SovereignTransferAuthorizationResult
            {
                IsAuthorized = false,
                DenialReason = $"User {userId} does not have sovereign transfer privileges. " +
                    "Sovereign transfers require authorization from an authorized signer."
            };
        }

        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        await _auditLogService.LogAsync(
            "SOVEREIGN_TRANSFER_AUTHORIZED",
            $"Sovereign transfer authorized: {authorizationId} - User {userId} authorized {amount:C} to {targetAccount}",
            userId);

        _logger.LogInformation(
            "Sovereign transfer authorized: {AuthorizationId} for user {UserId}",
            authorizationId, userId);

        return new SovereignTransferAuthorizationResult
        {
            IsAuthorized = true,
            AuthorizationId = authorizationId,
            AuthorizationMethod = "SOVEREIGN_SIGNER_AUTHORIZATION",
            AuthorizedSigners = new[] { userId },
            AuthorizedAt = DateTime.UtcNow
        };
    }

    public async Task<bool> ValidateMultiSignatureAuthorizationAsync(
        string transferId,
        string[] requiredSigners,
        int threshold)
    {
        _logger.LogInformation(
            "Validating multi-signature authorization for transfer {TransferId}: {SignerCount} signers, threshold {Threshold}",
            transferId, requiredSigners.Length, threshold);

        var validSigners = requiredSigners
            .Where(s => AuthorizedSovereignUsers.Contains(s, StringComparer.OrdinalIgnoreCase))
            .ToArray();

        var isValid = validSigners.Length >= threshold;

        await _auditLogService.LogAsync(
            isValid ? "MULTI_SIG_VALIDATED" : "MULTI_SIG_FAILED",
            $"Multi-signature validation for {transferId}: {validSigners.Length}/{threshold} valid signers - {(isValid ? "PASSED" : "FAILED")}",
            "system");

        return isValid;
    }

    public Task<bool> HasSovereignTransferPrivilegesAsync(string userId)
    {
        if (string.IsNullOrEmpty(userId))
        {
            return Task.FromResult(false);
        }

        var hasPrivileges = AuthorizedSovereignUsers.Contains(userId, StringComparer.OrdinalIgnoreCase) ||
            userId.EndsWith("@korenet.vip", StringComparison.OrdinalIgnoreCase);

        _logger.LogDebug("User {UserId} sovereign privileges check: {HasPrivileges}", userId, hasPrivileges);

        return Task.FromResult(hasPrivileges);
    }

    public async Task<SovereignTransferAuditRecord> RecordSovereignTransferAsync(
        string transferId,
        string userId,
        string vaultId,
        decimal amount,
        string targetAccount,
        string authorizationMethod)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        var koreId = await _koreIdValidation.GenerateKoreIDAsync();

        var record = new SovereignTransferAuditRecord
        {
            RecordId = recordId,
            TransferId = transferId,
            UserId = userId,
            VaultId = vaultId,
            Amount = amount,
            TargetAccount = targetAccount,
            AuthorizationMethod = authorizationMethod,
            RecordedAt = DateTime.UtcNow,
            BlockchainAnchor = $"ANCHOR-{koreId}"
        };

        await _auditLogService.LogAsync(
            "SOVEREIGN_TRANSFER_RECORDED",
            $"Sovereign transfer recorded: {recordId} - Transfer {transferId} for {amount:C} to {targetAccount} by {userId}",
            userId);

        _logger.LogInformation(
            "Sovereign transfer audit record created: {RecordId} for transfer {TransferId}",
            recordId, transferId);

        return record;
    }
}
