namespace KoreNet.AzureSql.Entities.Ledger;

/// <summary>An account in the double-entry journal.</summary>
/// <remarks>
/// Has no balance column. A balance is the sum of its posted journal lines and
/// is never stored, because a stored balance can be written without a posting —
/// which is how <c>public."Vaults"</c> came to hold $3.85 quadrillion across
/// 822 rows with no offsetting entries anywhere.
/// </remarks>
public sealed class LedgerAccount
{
    public long AccountPk { get; set; }

    /// <summary>Stable business identifier.</summary>
    public string AccountCode { get; set; } = null!;

    public string AccountName { get; set; } = null!;

    /// <summary>One of <see cref="AccountPurpose"/>. Never null.</summary>
    public string Purpose { get; set; } = null!;

    public string Currency { get; set; } = null!;

    /// <summary>Platform-wide subject identity (§7.1).</summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Whose money this holds. Set for client-funds accounts so a safeguarding
    /// shortfall can be attributed rather than merely detected.
    /// </summary>
    public string? BeneficialOwner { get; set; }

    public bool IsActive { get; set; } = true;
    public DateTimeOffset OpenedAt { get; set; }
    public DateTimeOffset? ClosedAt { get; set; }

    public ICollection<JournalLine> Lines { get; set; } = new List<JournalLine>();
}
