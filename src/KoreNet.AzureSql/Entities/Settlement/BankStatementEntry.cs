namespace KoreNet.AzureSql.Entities.Settlement;

/// <summary>A single booked line on a <see cref="BankStatement"/>.</summary>
public sealed class BankStatementEntry
{
    public long EntryPk { get; set; }
    public long StatementPk { get; set; }

    /// <summary>The bank's line reference. Unique within a statement, which is what makes replay safe.</summary>
    public string EntryRef { get; set; } = null!;

    /// <summary>CREDIT or DEBIT. Direction is never inferred from the sign of the amount.</summary>
    public string Side { get; set; } = null!;

    /// <summary>Always positive; direction is carried by <see cref="Side"/>.</summary>
    public decimal Amount { get; set; }

    public string Currency { get; set; } = null!;
    public DateOnly? ValueDate { get; set; }
    public DateOnly? BookingDate { get; set; }

    public string? Counterparty { get; set; }
    public string? CounterpartyAccount { get; set; }
    public string? Remittance { get; set; }

    public string? Uetr { get; set; }
    public string? EndToEndId { get; set; }
    public string? BankReference { get; set; }

    public BankStatement Statement { get; set; } = null!;
}
