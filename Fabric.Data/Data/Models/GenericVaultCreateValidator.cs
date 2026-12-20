namespace Fabric.Data.Data.Models;

public static class GenericVaultCreateValidator
{
    public static bool TryNormalize(
        string? requestedVaultName,
        string? requestedOwnerId,
        string? requestedCurrency,
        string? requestedVaultType,
        double initialBalance,
        string? requestedVaultId,
        out string vaultName,
        out string ownerId,
        out string currency,
        out VaultType vaultType,
        out string error)
    {
        vaultName = requestedVaultName?.Trim() ?? string.Empty;
        ownerId = requestedOwnerId?.Trim() ?? string.Empty;
        currency = requestedCurrency?.Trim().ToUpperInvariant() ?? string.Empty;
        vaultType = default;
        error = string.Empty;

        if (string.IsNullOrWhiteSpace(vaultName))
        {
            error = "Vault name is required";
            return false;
        }

        if (string.IsNullOrWhiteSpace(ownerId))
        {
            error = "Owner ID is required";
            return false;
        }

        if (currency.Length is < 3 or > 10 || currency.Any(character => !char.IsLetter(character)))
        {
            error = "Currency must be a 3-10 letter code";
            return false;
        }

        if (!Enum.TryParse(requestedVaultType, true, out vaultType)
            || !Enum.IsDefined(vaultType))
        {
            error = "Vault type is invalid";
            return false;
        }

        if (initialBalance != 0)
        {
            error = "Initial balance must be zero; fund the vault through an audited deposit";
            return false;
        }

        if (!string.IsNullOrWhiteSpace(requestedVaultId) && requestedVaultId.Trim().Length > 34)
        {
            error = "Vault ID cannot exceed 34 characters";
            return false;
        }

        return true;
    }
}
