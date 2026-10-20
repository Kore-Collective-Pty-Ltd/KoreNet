namespace Rtn.Module.Models
{
    /// <summary>A settlement hop declared on an executable field of a payment message.</summary>
    public sealed record TerminalHop(string TerminalId);

    /// <summary>Normalized claim extracted from an inbound bank confirmation document.</summary>
    public sealed class ConfirmationClaim
    {
        public string DocumentHash { get; set; } = "";
        public string Reference { get; set; } = "";      // UETR / IMAD / payment id / tx hash
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "";
        public string SenderBank { get; set; } = "";     // BIC or ABA of claiming institution
        public string Beneficiary { get; set; } = "";
        public string Chain { get; set; } = "";          // for token confirmations
        public string TxHash { get; set; } = "";
        public int Confirmations { get; set; }           // on-chain depth observed
    }

    public enum ClaimStatus
    {
        Verified,        // corroborated by independent rail/on-chain evidence
        Uncorroborated,  // internally consistent, no independent evidence found
        Contradicted,    // conflicts with topology, registry, or rail truth
        Malformed        // could not be parsed into a claim
    }

    public sealed class VerificationReport
    {
        public ClaimStatus Status { get; set; }
        public List<string> Problems { get; set; } = new();
        public List<string> EvidenceRefs { get; set; } = new();
    }

    /// <summary>Signed artifact returned to the requester. Only ever states
    /// what was verified — it never manufactures settlement evidence.</summary>
    public sealed class ConfirmationEnvelope
    {
        public ConfirmationClaim Claim { get; set; } = new();
        public VerificationReport Report { get; set; } = new();
        public string IssuedBy { get; set; } = "";
        public DateTimeOffset IssuedAt { get; set; } = DateTimeOffset.UtcNow;
        public string EnvelopeHash { get; set; } = "";
        public string OperatorSignature { get; set; } = "";
        public string PqSignature { get; set; } = "";
        public string LamportSignature { get; set; } = "";   // sig||pubkey, HBS-LAMPORT-SHA256-PQ
        public string SignatureAlgorithm { get; set; } = "";   // e.g. RS256+ML-DSA-65+HBS-LAMPORT
        public string KeyId { get; set; } = "";                // Key Vault key id (versioned)
    }

    /// <summary>Bus events the agent consumes.</summary>
    public sealed record BankTransactionVisible(string Reference, string Currency,
        decimal Amount, string SenderBank, string Beneficiary, DateTimeOffset SeenAt);

    public sealed record ChainTxIndexed(string TxHash, string Chain, string Asset,
        decimal Amount, int Confirmations, string ToAddress);

    /// <summary>Domain event published after a validation decision.</summary>
    public sealed record RtnDecision(string Reference, ClaimStatus Status,
        string Reason, string EnvelopeHash, DateTimeOffset DecidedAt);
}
