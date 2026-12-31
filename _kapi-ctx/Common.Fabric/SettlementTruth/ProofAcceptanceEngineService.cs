using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// PROOF ACCEPTANCE ENGINE (Section 3)
    /// Version: 7.7.7
    /// 
    /// GLOBAL TRUTH PRINCIPLE:
    /// Settlement is PROVEN when:
    /// 1. Proof of Credit exists (Bank rail OR Open Banking)
    /// 2. Proof of Liquidity Use exists (Bank rail OR Open Banking)
    /// 3. Temporal + balance correlation is satisfied
    /// 
    /// Proofs need not be the same transaction and need not be from the same source.
    /// </summary>
    public interface IProofAcceptanceEngineService
    {
        Task<ProofOfCredit> ValidateCreditProofAsync(ProofOfCredit proof, CancellationToken ct = default);
        Task<ProofOfLiquidityUse> ValidateLiquidityProofAsync(ProofOfLiquidityUse proof, CancellationToken ct = default);
        Task<ProofCorrelation> CorrelateProofsAsync(ProofOfCredit creditProof, ProofOfLiquidityUse liquidityProof, CancellationToken ct = default);
        Task<ProofAcceptanceResult> EvaluateSettlementTruthAsync(string koreId, ProofOfCredit? creditProof, ProofOfLiquidityUse? liquidityProof, CancellationToken ct = default);
        Task<ProofAcceptanceResult> EvaluateFromOpenBankingDeltaAsync(string koreId, string accountId, decimal balanceDelta, DateTime timestamp, string rawPayload, CancellationToken ct = default);
        Task<ProofAcceptanceResult> EvaluateFromBankRailConfirmationAsync(string koreId, string uetr, string bankCode, decimal amount, string currency, DateTime timestamp, CancellationToken ct = default);
    }

    public class ProofAcceptanceEngineService : IProofAcceptanceEngineService
    {
        private readonly ILogger<ProofAcceptanceEngineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;

        private const int MAX_TEMPORAL_PROXIMITY_MINUTES = 240; // 4 hours
        private const int MIN_CORRELATION_SCORE = 2; // Minimum 2 factors required

        public ProofAcceptanceEngineService(
            ILogger<ProofAcceptanceEngineService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
        }

        public async Task<ProofOfCredit> ValidateCreditProofAsync(ProofOfCredit proof, CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Validating credit proof {ProofId} for KoreId {KoreId}",
                proof.ProofId, proof.KoreId);

            var validationMessages = new List<string>();

            // Rule 1: Source must be Bank Rail or Open Banking
            var validSources = new[] { ProofSource.BANK_RAIL, ProofSource.OPEN_BANKING, ProofSource.SWIFT,
                ProofSource.RTGS, ProofSource.SEPA, ProofSource.FEDWIRE, ProofSource.CHIPS,
                ProofSource.TARGET2, ProofSource.CHAPS, ProofSource.SAMOS };

            if (!Array.Exists(validSources, s => s == proof.Source))
            {
                validationMessages.Add($"Invalid proof source: {proof.Source}");
            }

            // Rule 2: Timestamp must be present
            if (proof.Timestamp == default)
            {
                validationMessages.Add("Timestamp is required");
            }

            // Rule 3: Positive balance delta
            if (proof.BalanceDelta <= 0)
            {
                validationMessages.Add($"Balance delta must be positive, got: {proof.BalanceDelta}");
            }

            // Rule 4: Account ownership confirmed
            if (string.IsNullOrEmpty(proof.AccountOwnerConfirmed))
            {
                validationMessages.Add("Account ownership confirmation is required");
            }

            // Generate payload hash for integrity
            proof.PayloadHash = ComputePayloadHash(proof.RawPayload);

            // Set validation result
            proof.IsValid = validationMessages.Count == 0;
            proof.ValidationReason = proof.IsValid ? "All validation rules passed" : string.Join("; ", validationMessages);
            proof.ValidatedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new { proof.ProofId, proof.IsValid, proof.ValidatedAt });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            proof.LickSignature = signResult;

            await _auditTrail.LogAsync("ProofAcceptanceEngine.CreditProofValidated", new
            {
                proof.ProofId,
                proof.KoreId,
                proof.Source,
                proof.IsValid,
                proof.ValidationReason,
                proof.ValidatedAt
            });

            _logger.LogInformation("ProofAcceptanceEngine: Credit proof {ProofId} validation result: {IsValid}",
                proof.ProofId, proof.IsValid);

            return proof;
        }

        public async Task<ProofOfLiquidityUse> ValidateLiquidityProofAsync(ProofOfLiquidityUse proof, CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Validating liquidity proof {ProofId} for KoreId {KoreId}",
                proof.ProofId, proof.KoreId);

            var validationMessages = new List<string>();

            // Rule 1: Source must be Bank Rail or Open Banking
            var validSources = new[] { ProofSource.BANK_RAIL, ProofSource.OPEN_BANKING, ProofSource.SWIFT,
                ProofSource.RTGS, ProofSource.SEPA, ProofSource.FEDWIRE, ProofSource.CHIPS,
                ProofSource.TARGET2, ProofSource.CHAPS, ProofSource.SAMOS };

            if (!Array.Exists(validSources, s => s == proof.Source))
            {
                validationMessages.Add($"Invalid proof source: {proof.Source}");
            }

            // Rule 2: Timestamp must be present
            if (proof.Timestamp == default)
            {
                validationMessages.Add("Timestamp is required");
            }

            // Rule 3: Valid liquidity use type
            var validUseTypes = new[] {
                LiquidityUseType.OUTBOUND_PAYMENT_EXECUTED,
                LiquidityUseType.DEBIT_CAPABILITY_TEST_SUCCESS,
                LiquidityUseType.BALANCE_DECREASE_AFTER_CREDIT
            };

            if (!Array.Exists(validUseTypes, t => t == proof.UseType))
            {
                validationMessages.Add($"Invalid liquidity use type: {proof.UseType}");
            }

            // Rule 4: Amount must be positive
            if (proof.Amount <= 0)
            {
                validationMessages.Add($"Amount must be positive, got: {proof.Amount}");
            }

            // Set validation result
            proof.IsValid = validationMessages.Count == 0;
            proof.ValidationReason = proof.IsValid ? "All validation rules passed" : string.Join("; ", validationMessages);
            proof.ValidatedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new { proof.ProofId, proof.IsValid, proof.ValidatedAt });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            proof.LickSignature = signResult;

            await _auditTrail.LogAsync("ProofAcceptanceEngine.LiquidityProofValidated", new
            {
                proof.ProofId,
                proof.KoreId,
                proof.Source,
                proof.UseType,
                proof.IsValid,
                proof.ValidationReason,
                proof.ValidatedAt
            });

            _logger.LogInformation("ProofAcceptanceEngine: Liquidity proof {ProofId} validation result: {IsValid}",
                proof.ProofId, proof.IsValid);

            return proof;
        }

        public async Task<ProofCorrelation> CorrelateProofsAsync(ProofOfCredit creditProof, ProofOfLiquidityUse liquidityProof, CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Correlating proofs - Credit: {CreditId}, Liquidity: {LiquidityId}",
                creditProof.ProofId, liquidityProof.ProofId);

            var correlation = new ProofCorrelation
            {
                ProofOfCreditId = creditProof.ProofId,
                ProofOfLiquidityUseId = liquidityProof.ProofId,
                MatchedFactors = new List<CorrelationFactor>()
            };

            // Factor 1: Temporal Proximity (within 240 minutes)
            var timeDiff = Math.Abs((creditProof.Timestamp - liquidityProof.Timestamp).TotalMinutes);
            var temporalMatch = timeDiff <= MAX_TEMPORAL_PROXIMITY_MINUTES;
            correlation.MatchedFactors.Add(new CorrelationFactor
            {
                FactorType = "temporal_proximity",
                FactorValue = $"{timeDiff:F0} minutes",
                Matched = temporalMatch,
                MatchDetails = temporalMatch
                    ? $"Within {MAX_TEMPORAL_PROXIMITY_MINUTES} minute threshold"
                    : $"Exceeds {MAX_TEMPORAL_PROXIMITY_MINUTES} minute threshold"
            });

            // Factor 2: Balance Delta Match
            var deltaMatch = Math.Abs(creditProof.BalanceDelta - liquidityProof.Amount) < 0.01m;
            correlation.MatchedFactors.Add(new CorrelationFactor
            {
                FactorType = "balance_delta_match",
                FactorValue = $"Credit: {creditProof.BalanceDelta}, Liquidity: {liquidityProof.Amount}",
                Matched = deltaMatch,
                MatchDetails = deltaMatch
                    ? "Balance delta matches liquidity amount"
                    : "Balance delta does not match liquidity amount"
            });

            // Factor 3: KoreID Linkage
            var koreIdMatch = !string.IsNullOrEmpty(creditProof.KoreId) &&
                              creditProof.KoreId.Equals(liquidityProof.KoreId, StringComparison.OrdinalIgnoreCase);
            correlation.MatchedFactors.Add(new CorrelationFactor
            {
                FactorType = "koreid_linkage",
                FactorValue = $"Credit KoreId: {creditProof.KoreId}, Liquidity KoreId: {liquidityProof.KoreId}",
                Matched = koreIdMatch,
                MatchDetails = koreIdMatch
                    ? "KoreID linkage confirmed"
                    : "KoreID linkage not confirmed"
            });

            // Factor 4: Account Match
            var accountMatch = !string.IsNullOrEmpty(creditProof.AccountId) &&
                               creditProof.AccountId.Equals(liquidityProof.AccountId, StringComparison.OrdinalIgnoreCase);
            correlation.MatchedFactors.Add(new CorrelationFactor
            {
                FactorType = "account_match",
                FactorValue = $"Credit Account: {creditProof.AccountId}, Liquidity Account: {liquidityProof.AccountId}",
                Matched = accountMatch,
                MatchDetails = accountMatch
                    ? "Account match confirmed"
                    : "Account match not confirmed"
            });

            // Calculate correlation score
            correlation.CorrelationScore = correlation.MatchedFactors.FindAll(f => f.Matched).Count;
            correlation.IsCorrelated = correlation.CorrelationScore >= MIN_CORRELATION_SCORE;
            correlation.CorrelatedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                correlation.CorrelationId,
                correlation.CorrelationScore,
                correlation.IsCorrelated,
                correlation.CorrelatedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            correlation.LickSignature = signResult;

            await _auditTrail.LogAsync("ProofAcceptanceEngine.ProofsCorrelated", new
            {
                correlation.CorrelationId,
                correlation.ProofOfCreditId,
                correlation.ProofOfLiquidityUseId,
                correlation.CorrelationScore,
                correlation.IsCorrelated,
                MatchedFactors = correlation.MatchedFactors.FindAll(f => f.Matched).ConvertAll(f => f.FactorType)
            });

            _logger.LogInformation("ProofAcceptanceEngine: Correlation result - Score: {Score}, IsCorrelated: {IsCorrelated}",
                correlation.CorrelationScore, correlation.IsCorrelated);

            return correlation;
        }

        public async Task<ProofAcceptanceResult> EvaluateSettlementTruthAsync(
            string koreId,
            ProofOfCredit? creditProof,
            ProofOfLiquidityUse? liquidityProof,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Evaluating settlement truth for KoreId {KoreId}", koreId);

            var result = new ProofAcceptanceResult
            {
                KoreId = koreId,
                CreditProof = creditProof,
                LiquidityProof = liquidityProof,
                ValidationMessages = new List<string>()
            };

            // Step 1: Validate credit proof if provided
            if (creditProof != null && !creditProof.IsValid)
            {
                creditProof = await ValidateCreditProofAsync(creditProof, ct);
                result.CreditProof = creditProof;
            }

            // Step 2: Validate liquidity proof if provided
            if (liquidityProof != null && !liquidityProof.IsValid)
            {
                liquidityProof = await ValidateLiquidityProofAsync(liquidityProof, ct);
                result.LiquidityProof = liquidityProof;
            }

            // Step 3: Determine settlement status based on proof availability
            if (creditProof == null && liquidityProof == null)
            {
                result.SettlementStatus = SettlementStatus.PENDING_PROOF;
                result.ValidationMessages.Add("No proofs provided");
            }
            else if (creditProof != null && creditProof.IsValid && liquidityProof == null)
            {
                result.SettlementStatus = SettlementStatus.CREDIT_PROVEN;
                result.ValidationMessages.Add("Credit proof validated, awaiting liquidity proof");
            }
            else if (creditProof == null && liquidityProof != null && liquidityProof.IsValid)
            {
                result.SettlementStatus = SettlementStatus.LIQUIDITY_PROVEN;
                result.ValidationMessages.Add("Liquidity proof validated, awaiting credit proof");
            }
            else if (creditProof != null && creditProof.IsValid && liquidityProof != null && liquidityProof.IsValid)
            {
                // Step 4: Correlate proofs
                var correlation = await CorrelateProofsAsync(creditProof, liquidityProof, ct);
                result.Correlation = correlation;

                if (correlation.IsCorrelated)
                {
                    result.SettlementStatus = SettlementStatus.SETTLEMENT_PROVEN;
                    result.SettlementProven = true;
                    result.ValidationMessages.Add($"Settlement PROVEN with correlation score {correlation.CorrelationScore}");

                    // TRUTH CONTROL: record the decision that authorises this claim.
                    result.CompletionDecision = PaymentTruthControls.AcceptForPurpose(
                        scope: "SettlementProven",
                        evidenceRef: correlation.CorrelationId,
                        decider: "PROOF_ACCEPTANCE_ENGINE",
                        reason: $"Credit proof {creditProof.ProofId} + liquidity proof {liquidityProof.ProofId} correlated at score {correlation.CorrelationScore}.",
                        nextAuthorisedAction: "RECORD_SEPARATE_FACTS_AND_CONTINUE_RECONCILIATION");
                }
                else
                {
                    result.SettlementStatus = SettlementStatus.PENDING_PROOF;
                    result.ValidationMessages.Add($"Correlation insufficient (score: {correlation.CorrelationScore}, required: {MIN_CORRELATION_SCORE})");
                }
            }
            else
            {
                result.SettlementStatus = SettlementStatus.PENDING_PROOF;
                if (creditProof != null && !creditProof.IsValid)
                    result.ValidationMessages.Add($"Credit proof invalid: {creditProof.ValidationReason}");
                if (liquidityProof != null && !liquidityProof.IsValid)
                    result.ValidationMessages.Add($"Liquidity proof invalid: {liquidityProof.ValidationReason}");
            }

            result.EvaluatedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                result.ResultId,
                result.KoreId,
                result.SettlementStatus,
                result.SettlementProven,
                result.EvaluatedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            result.LickSignature = signResult;

            // Publish settlement truth event
            await _messageBus.PublishAsync("settlement-truth-events", new
            {
                EventType = "SETTLEMENT_TRUTH_EVALUATED",
                result.KoreId,
                result.SettlementStatus,
                result.SettlementProven,
                result.EvaluatedAt
            });

            await _auditTrail.LogAsync("ProofAcceptanceEngine.SettlementTruthEvaluated", new
            {
                result.ResultId,
                result.KoreId,
                result.SettlementStatus,
                result.SettlementProven,
                CreditProofValid = creditProof?.IsValid,
                LiquidityProofValid = liquidityProof?.IsValid,
                CorrelationScore = result.Correlation?.CorrelationScore,
                DecisionRecordId = result.CompletionDecision?.DecisionRecordId,
                Decision = result.CompletionDecision?.Decision.ToString(),
                result.EvaluatedAt
            });

            _logger.LogInformation("ProofAcceptanceEngine: Settlement truth for {KoreId} - Status: {Status}, Proven: {Proven}",
                koreId, result.SettlementStatus, result.SettlementProven);

            return result;
        }

        public async Task<ProofAcceptanceResult> EvaluateFromOpenBankingDeltaAsync(
            string koreId,
            string accountId,
            decimal balanceDelta,
            DateTime timestamp,
            string rawPayload,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Evaluating from Open Banking delta for KoreId {KoreId}", koreId);

            // Create credit proof from Open Banking data.
            // TRUTH CONTROL: AccountOwnerConfirmed must come from payload evidence —
            // the account id cannot confirm its own ownership.
            var creditProof = new ProofOfCredit
            {
                KoreId = koreId,
                Source = ProofSource.OPEN_BANKING,
                Timestamp = timestamp,
                BalanceDelta = balanceDelta,
                AccountId = accountId,
                AccountOwnerConfirmed = ExtractOwnerConfirmation(rawPayload),
                RawPayload = rawPayload
            };

            // TRUTH CONTROL: a credit delta is ONE fact. Previously a liquidity-use proof
            // was fabricated from the same delta (BALANCE_DECREASE_AFTER_CREDIT on a
            // POSITIVE delta), guaranteeing correlation and claiming SETTLEMENT_PROVEN
            // from a single inbound credit. That leg is not evidenced here — the honest
            // result is CREDIT_PROVEN awaiting real liquidity-use evidence.
            return await EvaluateSettlementTruthAsync(koreId, creditProof, liquidityProof: null, ct);
        }

        /// <summary>
        /// Extracts an account-ownership confirmation from an Open Banking payload.
        /// Returns empty when the payload does not carry an owner/holder field — the
        /// proof then fails validation Rule 4 and the evaluation stays fail-closed.
        /// </summary>
        private static string ExtractOwnerConfirmation(string rawPayload)
        {
            if (string.IsNullOrWhiteSpace(rawPayload)) return string.Empty;
            try
            {
                using var doc = JsonDocument.Parse(rawPayload);
                if (doc.RootElement.ValueKind != JsonValueKind.Object) return string.Empty;
                foreach (var name in new[] { "accountOwner", "account_owner", "accountHolder", "account_holder", "owner", "holderName" })
                {
                    if (doc.RootElement.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String)
                    {
                        return el.GetString() ?? string.Empty;
                    }
                }
            }
            catch (JsonException)
            {
                // Unparseable payload: no ownership evidence extractable.
            }
            return string.Empty;
        }

        public async Task<ProofAcceptanceResult> EvaluateFromBankRailConfirmationAsync(
            string koreId,
            string uetr,
            string bankCode,
            decimal amount,
            string currency,
            DateTime timestamp,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ProofAcceptanceEngine: Evaluating from bank rail confirmation for KoreId {KoreId}, UETR {UETR}",
                koreId, uetr);

            // Get bank profile to determine rail type
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            var railSource = bankProfile.SupportedRails.Count > 0 ? bankProfile.SupportedRails[0] : ProofSource.BANK_RAIL;

            // Create credit proof from bank rail confirmation.
            // TRUTH CONTROL: the bank code identifies the reporting institution — that is
            // evidence the bank confirmed the account, which is the ownership signal
            // available from a rail confirmation.
            var creditProof = new ProofOfCredit
            {
                KoreId = koreId,
                Source = railSource,
                Timestamp = timestamp,
                BalanceDelta = amount,
                AccountOwnerConfirmed = bankCode,
                UETR = uetr,
                RawPayload = JsonSerializer.Serialize(new { uetr, bankCode, amount, currency, timestamp })
            };

            // TRUTH CONTROL: a rail confirmation is ONE fact (a RailSettlement/DestinationPosting
            // observation). Previously a liquidity-use proof was fabricated from the same
            // confirmation, self-correlating into SETTLEMENT_PROVEN. Outbound liquidity use
            // is not evidenced by an inbound confirmation — the honest result is
            // CREDIT_PROVEN awaiting real liquidity evidence.
            return await EvaluateSettlementTruthAsync(koreId, creditProof, liquidityProof: null, ct);
        }

        private static string ComputePayloadHash(string payload)
        {
            if (string.IsNullOrEmpty(payload)) return string.Empty; // Production: empty string return

            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(payload);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToBase64String(hash);
        }
    }
}
