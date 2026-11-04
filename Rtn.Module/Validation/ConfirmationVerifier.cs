using Rtn.Module.Models;
using Rtn.Module.Topology;

namespace Rtn.Module.Validation
{
    /// <summary>
    /// Verifies inbound bank-confirmation claims. A document is a *claim*,
    /// never proof: it must pass internal consistency, rail topology, asset
    /// registration, and (when a corroboration source is configured)
    /// independent evidence — UETR status, post-settlement evidence, or
    /// on-chain confirmation depth.
    /// </summary>
    public sealed class ConfirmationVerifier
    {
        private static readonly Dictionary<string, int> MinConfirmations = new()
        {
            ["USDT"] = 19, ["USDC"] = 12, ["BTC"] = 3, ["ETH"] = 12,
        };
        private static readonly Dictionary<string, string> AssetChain = new()
        {
            ["USDT"] = "tron", ["USDC"] = "ethereum",
            ["BTC"] = "bitcoin", ["ETH"] = "ethereum",
        };

        private readonly RailTopology _topology;
        private readonly Func<ConfirmationClaim, Task<List<string>>>? _evidenceFn;

        public ConfirmationVerifier(RailTopology topology,
            Func<ConfirmationClaim, Task<List<string>>>? evidenceFn = null)
        {
            _topology = topology;
            _evidenceFn = evidenceFn;
        }

        public async Task<VerificationReport> VerifyAsync(ConfirmationClaim claim)
        {
            var problems = new List<string>();

            if (claim.Amount <= 0) problems.Add("non-positive amount");
            if (string.IsNullOrEmpty(claim.Reference) && string.IsNullOrEmpty(claim.TxHash))
                problems.Add("no traceable reference (UETR/ref/tx hash)");

            if (AssetChain.TryGetValue(claim.Currency, out var expectedChain)
                && !string.IsNullOrEmpty(claim.Chain)
                && !expectedChain.Equals(claim.Chain, StringComparison.OrdinalIgnoreCase))
                problems.Add($"{claim.Currency} claimed on {claim.Chain}; registered chain is {expectedChain}");

            // rail topology: the claiming bank must sit on a rail carrying the currency
            if (!string.IsNullOrEmpty(claim.SenderBank))
            {
                var rails = _topology.RailsOf(claim.SenderBank);
                if (rails.Count == 0)
                    problems.Add($"unregistered terminal node: {claim.SenderBank}");
                else if (!rails.Any(r => _topology.RailCarries(r, claim.Currency)))
                    problems.Add($"{claim.SenderBank} on [{string.Join(",", rails)}] cannot carry {claim.Currency} settlements");
            }

            if (MinConfirmations.TryGetValue(claim.Currency, out var minConf)
                && !string.IsNullOrEmpty(claim.TxHash)
                && claim.Confirmations < minConf)
                problems.Add($"insufficient chain confirmations: {claim.Confirmations}/{minConf}");

            if (problems.Count > 0)
                return new VerificationReport { Status = ClaimStatus.Contradicted, Problems = problems };

            var evidence = _evidenceFn is null ? new List<string>() : await _evidenceFn(claim);
            // refs tagged *_mismatch are negative evidence: the source knows
            // this reference and it does NOT match the claim -> CONTRADICTED
            var mismatch = evidence
                .Where(e => e.Split(':').Last().EndsWith("_mismatch")).ToList();
            var good = evidence.Where(e => !mismatch.Contains(e)).ToList();
            if (mismatch.Count > 0)
                return new VerificationReport
                {
                    Status = ClaimStatus.Contradicted,
                    Problems = mismatch
                        .Select(e => $"independent evidence contradicts: {e}").ToList(),
                    EvidenceRefs = good,
                };
            return new VerificationReport
            {
                Status = good.Count > 0 ? ClaimStatus.Verified : ClaimStatus.Uncorroborated,
                Problems = problems,
                EvidenceRefs = good,
            };
        }
    }
}
