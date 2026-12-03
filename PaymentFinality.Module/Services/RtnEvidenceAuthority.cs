namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// How the issuing institution's identity was cryptographically verified at
    /// the inbound boundary. An internal API key, bearer token, bank-agent name or
    /// KoreNet anchor is NOT institutional authentication and maps to
    /// <see cref="None"/>.
    /// </summary>
    public enum RtnInstitutionalAuthMethod
    {
        None = 0,
        /// <summary>mTLS client certificate chained to the institution's pinned CA.</summary>
        PinnedMutualTls = 1,
        /// <summary>Message-level signature verified against the institution's registered key.</summary>
        InstitutionMessageSignature = 2
    }

    /// <summary>
    /// Attestation produced by the inbound transport boundary after it verified the
    /// issuing institution. Only a verifier that actually checked a credential may
    /// populate this; callers that merely relay stored or internal evidence must
    /// leave it null.
    /// </summary>
    public sealed class RtnInstitutionalAttestation
    {
        /// <summary>BIC / bank code bound to the verified credential.</summary>
        public string? AttestedInstitution { get; init; }
        public RtnInstitutionalAuthMethod Method { get; init; }
        /// <summary>Certificate thumbprint or signing-key id that was verified.</summary>
        public string? CredentialFingerprint { get; init; }
        public DateTimeOffset? VerifiedAt { get; init; }
    }

    public enum RtnCreditDisposition
    {
        /// <summary>Institutionally authenticated and consistent with the instruction of record.</summary>
        Authenticated,
        /// <summary>Not authenticated or incomplete — may evidence the rail leg only, never beneficiary credit.</summary>
        Insufficient,
        /// <summary>Contradicts the instruction of record or its own attestation — no state may advance.</summary>
        Contradicted
    }

    public sealed record RtnCreditAssessment(
        RtnCreditDisposition Disposition,
        string Code,
        string Detail,
        string? Issuer = null,
        string? PayloadHash = null)
    {
        public bool Authenticated => Disposition == RtnCreditDisposition.Authenticated;
    }

    /// <summary>
    /// Pure policy deciding what RTN evidence may lawfully assert. Beneficiary
    /// credit requires institution-bound authentication plus evidence-carried
    /// amount, currency, issuer and payload digest that match the instruction of
    /// record exactly. No value is inferred, defaulted or rounded.
    /// </summary>
    public static class RtnEvidenceAuthority
    {
        public static RtnCreditAssessment AssessCredit(
            RtnFinalityProjectionInput input, decimal recordAmount, string? recordCurrency)
        {
            ArgumentNullException.ThrowIfNull(input);

            var bankCode = input.BankCode?.Trim();
            var attestation = input.Attestation;

            // Contradictions first: these fail closed regardless of authentication.
            if (input.Amount.HasValue && recordAmount > 0m && input.Amount.Value != recordAmount)
            {
                return Contradicted("CREDIT_AMOUNT_MISMATCH",
                    $"evidence amount {input.Amount.Value} does not equal instruction-of-record amount {recordAmount}");
            }
            if (!string.IsNullOrWhiteSpace(input.Currency) && !string.IsNullOrWhiteSpace(recordCurrency)
                && !string.Equals(input.Currency.Trim(), recordCurrency.Trim(), StringComparison.OrdinalIgnoreCase))
            {
                return Contradicted("CREDIT_CURRENCY_MISMATCH",
                    $"evidence currency {input.Currency.Trim()} does not equal instruction-of-record currency {recordCurrency.Trim()}");
            }
            if (attestation is not null && attestation.Method != RtnInstitutionalAuthMethod.None
                && !string.IsNullOrWhiteSpace(attestation.AttestedInstitution)
                && !string.IsNullOrWhiteSpace(bankCode)
                && !string.Equals(attestation.AttestedInstitution.Trim(), bankCode, StringComparison.OrdinalIgnoreCase))
            {
                return Contradicted("ISSUER_ATTESTATION_MISMATCH",
                    $"evidence claims issuer {bankCode} but the verified credential belongs to {attestation.AttestedInstitution.Trim()}");
            }

            if (attestation is null || attestation.Method == RtnInstitutionalAuthMethod.None)
            {
                return Insufficient("CREDIT_EVIDENCE_NOT_INSTITUTIONALLY_AUTHENTICATED",
                    "no verified institutional credential is bound to this evidence (internal API keys, agent identity and KoreNet anchoring are not institutional authentication)");
            }
            if (string.IsNullOrWhiteSpace(attestation.AttestedInstitution) || string.IsNullOrWhiteSpace(attestation.CredentialFingerprint))
            {
                return Insufficient("ATTESTATION_INCOMPLETE",
                    "attestation lacks the attested institution or credential fingerprint");
            }
            if (string.IsNullOrWhiteSpace(bankCode))
            {
                return Insufficient("EVIDENCE_ISSUER_MISSING", "evidence carries no issuing bank code");
            }
            if (string.IsNullOrWhiteSpace(input.UpstreamDigest))
            {
                return Insufficient("EVIDENCE_PAYLOAD_HASH_MISSING", "evidence carries no upstream payload digest");
            }
            if (!input.Amount.HasValue)
            {
                return Insufficient("EVIDENCE_AMOUNT_MISSING", "evidence carries no credited amount");
            }
            if (string.IsNullOrWhiteSpace(input.Currency))
            {
                return Insufficient("EVIDENCE_CURRENCY_MISSING", "evidence carries no credited currency");
            }
            if (recordAmount <= 0m || string.IsNullOrWhiteSpace(recordCurrency))
            {
                return Insufficient("INSTRUCTION_OF_RECORD_INCOMPLETE",
                    "the tracked payment has no positive amount/currency to match credit evidence against");
            }

            return new RtnCreditAssessment(
                RtnCreditDisposition.Authenticated,
                "CREDIT_EVIDENCE_AUTHENTICATED",
                $"verified via {attestation.Method} credential {attestation.CredentialFingerprint!.Trim()}",
                Issuer: $"RTN:{attestation.AttestedInstitution.Trim().ToUpperInvariant()}",
                PayloadHash: input.UpstreamDigest!.Trim());
        }

        /// <summary>
        /// Returns null when the evidence carries enough instruction data to mint a
        /// tracking row; otherwise the reason minting is refused. A tracking row is
        /// never minted with a defaulted amount or currency.
        /// </summary>
        public static string? MintRefusal(RtnFinalityProjectionInput input)
        {
            ArgumentNullException.ThrowIfNull(input);
            if (string.IsNullOrWhiteSpace(input.KoreId) && string.IsNullOrWhiteSpace(input.InstructionId)
                && string.IsNullOrWhiteSpace(input.TransferId))
                return "no KoreId, InstructionId or TransferId to key the tracking row";
            var amount = input.InstructionAmount ?? input.Amount;
            var currency = input.InstructionCurrency ?? input.Currency;
            if (!amount.HasValue || amount.Value <= 0m)
                return "no positive instruction or evidence amount — tracking row is never minted with a defaulted amount";
            if (string.IsNullOrWhiteSpace(currency) || currency.Trim().Length != 3)
                return "no ISO 4217 instruction or evidence currency — tracking row is never minted with a defaulted currency";
            return null;
        }

        /// <summary>
        /// Issuer label for non-promoting observation facts, or null when the
        /// evidence does not identify who observed it (never "unknown").
        /// </summary>
        public static string? ObservationIssuer(RtnFinalityProjectionInput input)
        {
            var who = !string.IsNullOrWhiteSpace(input.BankCode) ? input.BankCode
                : !string.IsNullOrWhiteSpace(input.NodeId) ? input.NodeId : null;
            return who is null ? null : $"RTN:{who.Trim()}";
        }

        private static RtnCreditAssessment Contradicted(string code, string detail) =>
            new(RtnCreditDisposition.Contradicted, code, detail);

        private static RtnCreditAssessment Insufficient(string code, string detail) =>
            new(RtnCreditDisposition.Insufficient, code, detail);
    }
}
