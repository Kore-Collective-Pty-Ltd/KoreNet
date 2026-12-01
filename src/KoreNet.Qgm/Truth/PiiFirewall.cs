using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using KoreNet.Qgm.Domain;

namespace KoreNet.Qgm.Truth;

/// <summary>PII categories the firewall recognises.</summary>
public enum PiiCategory
{
    None,
    PersonalName,
    Address,
    AccountNumber,
    GovernmentId,
    ContactDetail,
    KycDocument,
    FinancialHistory
}

/// <summary>The result of an export gate check (§27–§30).</summary>
public sealed record ExportGateResult
{
    public required bool Permitted { get; init; }
    public IReadOnlyList<string> BlockedFields { get; init; } = Array.Empty<string>();
    public string? Reason { get; init; }
}

/// <summary>
/// Spec §27–§30 — the PII firewall. Bank-node data is tokenised/minimised before
/// it can cross to edge nodes or the truth fabric; where only proof is needed the
/// fabric stores KoreId + hashes + states + signatures, never raw customer data.
/// </summary>
public interface IPiiFirewall
{
    PiiCategory ClassifyPII(string fieldName);
    string TokeniseIdentifier(string value, string scope);
    string PseudonymiseAccount(string accountNumber, string institutionScope);
    IReadOnlySet<string> FieldsPermittedForPurpose(string purpose);
    ExportGateResult CheckExport(IDictionary<string, string> fields, string purpose,
        string fromJurisdiction, string toJurisdiction);
    /// <summary>Spec §30 — build the proof tuple that may leave the bank boundary.</summary>
    BankTruthAssertion BuildProofTuple(string koreId, BankTruthView view, string state,
        string evidenceHash, string sourceSystem, string? sourceReference, string bankNodeSignature);
}

public sealed class PiiFirewall : IPiiFirewall
{
    private static readonly (Regex Pattern, PiiCategory Category)[] FieldRules =
    {
        (new Regex("name|fullname|surname|firstname", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.PersonalName),
        (new Regex("address|street|city|postal|zip", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.Address),
        (new Regex("account|iban|acct", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.AccountNumber),
        (new Regex("idnumber|passport|nationalid|ssn|taxid", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.GovernmentId),
        (new Regex("email|phone|mobile|contact", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.ContactDetail),
        (new Regex("kyc|document|selfie|proof_of", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.KycDocument),
        (new Regex("history|statement_lines|transactions", RegexOptions.IgnoreCase | RegexOptions.Compiled), PiiCategory.FinancialHistory)
    };

    /// <summary>Purposes and the field suffixes they legitimately carry across a boundary.</summary>
    private static readonly IReadOnlyDictionary<string, ISet<string>> PurposeFieldAllowlist =
        new Dictionary<string, ISet<string>>(StringComparer.OrdinalIgnoreCase)
        {
            ["settlement-proof"] = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
                { "koreId", "evidenceHash", "postingState", "settlementState", "nostroState", "reversalState", "timestamp", "bankNodeSignature" },
            ["reconciliation"] = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
                { "koreId", "evidenceHash", "postingState", "statementState", "reconState", "timestamp", "bankNodeSignature" },
            ["payment-status"] = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
                { "koreId", "uetr", "status", "timestamp", "correlationId" }
        };

    public PiiCategory ClassifyPII(string fieldName)
    {
        foreach (var (pattern, category) in FieldRules)
            if (pattern.IsMatch(fieldName))
                return category;
        return PiiCategory.None;
    }

    public string TokeniseIdentifier(string value, string scope)
    {
        var hash = Convert.ToHexString(HMACSHA256.HashData(
            Encoding.UTF8.GetBytes($"PII-TOKEN-{scope}"), Encoding.UTF8.GetBytes(value)));
        return $"TOK-{hash[..24]}";
    }

    public string PseudonymiseAccount(string accountNumber, string institutionScope)
        => $"ACCT-PSEUDO-{TokeniseIdentifier(accountNumber, institutionScope)[4..]}";

    public IReadOnlySet<string> FieldsPermittedForPurpose(string purpose)
        => PurposeFieldAllowlist.TryGetValue(purpose, out var set)
            ? (IReadOnlySet<string>)set : new HashSet<string>();

    /// <summary>
    /// Default deny: fields not on the purpose allowlist are blocked; PII-category
    /// fields are blocked regardless of allowlist; cross-jurisdiction export of
    /// any account-number class is blocked unless purpose allows it explicitly.
    /// </summary>
    public ExportGateResult CheckExport(IDictionary<string, string> fields, string purpose,
        string fromJurisdiction, string toJurisdiction)
    {
        var allowed = FieldsPermittedForPurpose(purpose);
        var blocked = new List<string>();
        foreach (var name in fields.Keys)
        {
            var pii = ClassifyPII(name);
            if (pii != PiiCategory.None)
            {
                blocked.Add(name);
                continue;
            }
            if (allowed.Count > 0 && !allowed.Contains(name))
                blocked.Add(name);
        }
        var crossBorder = !string.Equals(fromJurisdiction, toJurisdiction, StringComparison.OrdinalIgnoreCase);
        if (crossBorder && fields.Keys.Any(k => ClassifyPII(k) is PiiCategory.AccountNumber or PiiCategory.PersonalName))
            foreach (var name in fields.Keys.Where(k => ClassifyPII(k) != PiiCategory.None))
                if (!blocked.Contains(name)) blocked.Add(name);

        return new ExportGateResult
        {
            Permitted = blocked.Count == 0,
            BlockedFields = blocked,
            Reason = blocked.Count == 0 ? null : "pii-or-purpose-violation"
        };
    }

    public BankTruthAssertion BuildProofTuple(string koreId, BankTruthView view, string state,
        string evidenceHash, string sourceSystem, string? sourceReference, string bankNodeSignature)
        => new()
        {
            AssertionId = $"BTA-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = koreId,
            View = view,
            State = state,
            EvidenceHash = evidenceHash,
            SourceSystem = sourceSystem,
            SourceReference = sourceReference,
            ObservedAt = DateTimeOffset.UtcNow,
            BankNodeSignature = bankNodeSignature,
            Classification = TruthClassification.Observed
        };
}
