using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// AcquisitionSuretyBondService fabricated financial and legal evidence:
///
///   - AnchorToKoreChainAsync computed a LOCAL SHA-256 digest and logged it as
///     "Anchored to KoreChain" - no chain call ever happened.
///   - GenerateAccessToken / GenerateLickPublicKey minted random bytes presented as
///     platform credentials and attorney LICK public keys.
///   - SubmitToLloydsAsync returned a fabricated "LLOYDS-..." reference.
///   - Claims hardcoded LickSignatureValid = true.
///   - ProcessLloydsPayoutAsync stamped "payout_executed" with a KoreId transaction id
///     although no funds moved.
///   - VerifyBondAsync treated a non-empty anchor hash as chain verification.
///   - ValidateLickSignatureAsync returned true for any non-empty string, so
///     CedeBondAsync would reassign a bond beneficiary on an unsigned request.
///   - LloydsInsuranceService issued "active" policies with an "APPROVED" compliance
///     endorsement and ValidateCoverageAsync always returned true.
///   - BinanceRegistryService fabricated a contract address and transaction hash and
///     stamped the record "recorded" / "Issued and active".
///
/// These guards assert the fabricated-evidence paths stay deleted.
/// </summary>
public sealed class SuretyBondEvidenceFailClosedTests
{
    private static string Source(string relative)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate))
            {
                return File.ReadAllText(candidate);
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {relative}.");
    }

    [Fact]
    public void Anchor_uses_real_korechain_client_not_local_digest()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.Contains("_koreChainClient.AnchorTamperLockAsync", src, StringComparison.Ordinal);
        Assert.DoesNotContain("nonce = Guid.Empty", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Requested_notarization_fails_closed_when_anchor_is_empty()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.Contains("KoreChain notarization was requested but the anchor call returned no anchor hash",
            src, StringComparison.Ordinal);
    }

    [Fact]
    public void No_random_credential_or_key_minting()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("GenerateAccessToken", src, StringComparison.Ordinal);
        Assert.DoesNotContain("GenerateLickPublicKey", src, StringComparison.Ordinal);
        Assert.DoesNotContain("RandomNumberGenerator.GetBytes", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Attorney_lick_key_is_issued_not_fabricated()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.Contains("_lickKeyService.GenerateKeyAsync()", src, StringComparison.Ordinal);
        Assert.Contains("_lickKeyService.StoreLickKeyAsync", src, StringComparison.Ordinal);
        Assert.Contains("attorney.LickKeyId", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Claim_does_not_hardcode_lick_signature_valid()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("LickSignatureValid = true", src, StringComparison.Ordinal);
        Assert.Contains("LickSignatureValid = lickValid", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Payout_is_pending_not_executed()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("\"payout_executed\"", src, StringComparison.Ordinal);
        Assert.DoesNotContain("lloyds_payout_executed", src, StringComparison.Ordinal);
        Assert.Contains("\"payout_pending\"", src, StringComparison.Ordinal);
        Assert.Contains("lloyds_payout_recorded_pending_settlement", src, StringComparison.Ordinal);
    }

    [Fact]
    public void No_fabricated_lloyds_reference()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("LLOYDS-{DateTime", src, StringComparison.Ordinal);
        Assert.Contains("_lloydsInsuranceService.ProcessClaimAsync", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Cession_signature_is_really_verified()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        // Any non-empty string must no longer authorize a beneficiary change.
        Assert.DoesNotContain("return !string.IsNullOrEmpty(signature);", src, StringComparison.Ordinal);
        Assert.Contains("_lickKeyService.ValidateLickSignatureAsync(payload, signature", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Verify_labels_anchor_as_issuance_record_not_verification()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.Contains("anchored at issuance", src, StringComparison.Ordinal);
        Assert.DoesNotContain("KoreChain blockchain anchor verified", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Vault_tracking_does_not_claim_escrow_or_balance()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("FundsEscrowed = true", src, StringComparison.Ordinal);
        Assert.Contains("FundsEscrowed = false", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Aml_screening_records_pending_not_passed()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        Assert.DoesNotContain("aml_kyc_screening_completed", src, StringComparison.Ordinal);
        Assert.Contains("aml_kyc_screening_recorded", src, StringComparison.Ordinal);
        Assert.Contains("pending_external_provider", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Lloyds_policy_is_draft_not_active()
    {
        var src = Source("KoreNet.API/Services/LloydsInsuranceService.cs");

        Assert.DoesNotContain("Status = \"active\"", src, StringComparison.Ordinal);
        Assert.Contains("draft_pending_underwriting", src, StringComparison.Ordinal);
        Assert.DoesNotContain("James Whitmore", src, StringComparison.Ordinal);
        Assert.DoesNotContain("claims@lloyds.com", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Lloyds_coverage_validation_fails_closed()
    {
        var src = Source("KoreNet.API/Services/LloydsInsuranceService.cs");

        Assert.Contains("lloyds_coverage_validation_unavailable", src, StringComparison.Ordinal);
        Assert.Contains("return false;", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Binance_registry_fabricates_no_chain_evidence()
    {
        var src = Source("KoreNet.API/Services/BinanceRegistryService.cs");

        Assert.DoesNotContain("GenerateContractAddress", src, StringComparison.Ordinal);
        Assert.DoesNotContain("GenerateTransactionHash", src, StringComparison.Ordinal);
        Assert.Contains("local_record_only", src, StringComparison.Ordinal);
        Assert.DoesNotContain("Issued and active", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Certificate_does_not_crash_on_unsigned_bond()
    {
        var src = Source("KoreNet.API/Services/AcquisitionSuretyBondService.cs");

        // bond.LickSignature[..32] threw ArgumentOutOfRangeException on empty signatures.
        // The certificate must guard the slice behind null/length checks.
        Assert.Contains("bond.LickSignature.Length > 32", src, StringComparison.Ordinal);
        Assert.Contains("not signed", src, StringComparison.Ordinal);
    }
}
