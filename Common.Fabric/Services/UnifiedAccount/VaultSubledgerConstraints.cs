using System;

namespace Common.Fabric.Services.UnifiedAccount
{
    /// <summary>
    /// Where a balance figure came from. Only <see cref="BankConfirmed"/> is money.
    /// <see cref="VaultAttributed"/> is an internal subledger entry.
    /// </summary>
    public enum BalanceOrigin
    {
        /// <summary>Confirmed by the holding bank on the common account.</summary>
        BankConfirmed = 0,

        /// <summary>Attributed to a vault subledger. Not money, not spendable.</summary>
        VaultAttributed = 1
    }

    /// <summary>
    /// Raised when an operation would breach the vault/common-account subledger permission.
    /// Callers must fail closed on this; it is never recoverable by retry.
    /// </summary>
    public sealed class VaultSubledgerViolationException : InvalidOperationException
    {
        public VaultSubledgerViolationException(string clause, string message)
            : base($"VAULT_SUBLEDGER_VIOLATION[{clause}]: {message}")
        {
            Clause = clause;
        }

        /// <summary>Clause of the permission document that was breached (e.g. "§9").</summary>
        public string Clause { get; }
    }

    /// <summary>
    /// Machine-enforced form of the bank permission that authorises the vault subledger
    /// (SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826).
    ///
    /// Attribution is one-directional: bank-confirmed money MAY be attributed to a vault;
    /// a vault row can NEVER become money in the common account. Treating a vault row as
    /// spendable converts an internal ledger entry into a real payment instruction.
    /// </summary>
    public static class VaultSubledgerConstraints
    {
        public const string PermissionDocument =
            "SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826";

        private static readonly string[] NonAccountableIdentities =
        {
            "unknown", "system", "anonymous", "n/a", "na", "null", "none", "-"
        };

        /// <summary>
        /// §3 — a subledger must not establish a cleared, available, current or closing
        /// balance independently. A vault-attributed figure may be displayed, but never
        /// published as the account's balance.
        /// </summary>
        public static void AssertNoIndependentBalance(BalanceOrigin origin, string figureName)
        {
            if (origin == BalanceOrigin.VaultAttributed)
            {
                throw new VaultSubledgerViolationException(
                    "§3",
                    $"'{figureName}' is vault-attributed and cannot be published as a cleared, " +
                    $"available, current or closing balance ({PermissionDocument}).");
            }
        }

        /// <summary>
        /// §5/§6 — attribution is one-directional and administrative only. Bank-confirmed
        /// money may be attributed to a vault; a vault figure may never be attributed back
        /// into the common account, because no title transfers on attribution.
        /// </summary>
        public static void AssertAttributionDirection(BalanceOrigin from, BalanceOrigin to)
        {
            if (from == BalanceOrigin.VaultAttributed && to == BalanceOrigin.BankConfirmed)
            {
                throw new VaultSubledgerViolationException(
                    "§5",
                    "Attribution is one-directional: a vault-attributed amount cannot become " +
                    $"money in the common account ({PermissionDocument}).");
            }
        }

        /// <summary>
        /// §7 — an amount may be recognised once only. Re-recognising the same reference
        /// double-counts the same underlying bank credit.
        /// </summary>
        public static void AssertRecognisedOnce(bool alreadyRecognised, string reference)
        {
            if (alreadyRecognised)
            {
                throw new VaultSubledgerViolationException(
                    "§7",
                    $"Amount '{reference}' has already been recognised; an amount may be " +
                    $"recognised once only ({PermissionDocument}).");
            }
        }

        /// <summary>
        /// §8 — no fabricated bank balance. A bank-confirmed figure may only be non-zero
        /// when a bank account is actually linked to the vault.
        /// </summary>
        public static void AssertNoFabricatedBankBalance(bool bankAccountLinked, decimal bankConfirmedBalance)
        {
            if (!bankAccountLinked && bankConfirmedBalance != 0m)
            {
                throw new VaultSubledgerViolationException(
                    "§8",
                    "A bank-confirmed balance was reported for a vault with no linked bank " +
                    $"account ({PermissionDocument}).");
            }
        }

        /// <summary>
        /// §3/§4/§9 — the subledger is not a separate bank account and confers no payment or
        /// debit authority. A payment funding source must resolve to a bank-confirmed balance
        /// on a linked account; a vault-only balance is refused.
        /// </summary>
        public static void AssertFundingSourceIsBankConfirmed(
            string vaultId,
            string currency,
            decimal amount,
            bool bankAccountLinked,
            decimal bankConfirmedAvailable,
            decimal vaultAttributedAvailable)
        {
            if (!bankAccountLinked)
            {
                throw new VaultSubledgerViolationException(
                    "§9",
                    $"Vault '{vaultId}' has no linked bank account, so its balance is " +
                    $"vault-attributed only and confers no payment or debit authority " +
                    $"(vault-attributed available {vaultAttributedAvailable} {currency}; " +
                    $"{PermissionDocument}).");
            }

            AssertNoFabricatedBankBalance(true, bankConfirmedAvailable);

            if (bankConfirmedAvailable < amount)
            {
                throw new VaultSubledgerViolationException(
                    "§3",
                    $"Vault '{vaultId}' has bank-confirmed available {bankConfirmedAvailable} " +
                    $"{currency} against a requested {amount} {currency}. The shortfall cannot " +
                    $"be covered by the vault-attributed balance of {vaultAttributedAvailable} " +
                    $"{currency} ({PermissionDocument}).");
            }
        }

        /// <summary>
        /// Attribution must be traceable to an accountable identity. A literal 'unknown'
        /// actor is refused at write time.
        /// </summary>
        public static void AssertAccountableIdentity(string? identity, string field)
        {
            var value = identity?.Trim();
            if (string.IsNullOrEmpty(value) ||
                Array.Exists(NonAccountableIdentities, candidate =>
                    string.Equals(candidate, value, StringComparison.OrdinalIgnoreCase)))
            {
                throw new VaultSubledgerViolationException(
                    "§6",
                    $"'{field}' must carry an accountable identity; '{identity ?? "(null)"}' " +
                    $"is not attributable ({PermissionDocument}).");
            }
        }
    }
}
