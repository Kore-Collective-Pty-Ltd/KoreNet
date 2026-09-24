using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Sovereign.Models;

namespace KoreNet.Sovereign.Engines
{
    public interface IMonetaryGuardrailEngine
    {
        Task<MonetaryGuardrail> RegisterGuardrailAsync(
            MonetaryGuardrailType guardrailType,
            string description,
            string enforcementRule,
            string violationConsequence,
            CancellationToken ct = default);

        List<MonetaryGuardrail> GetAllGuardrails();

        List<CanonBlock> ScanForViolations(string content);

        Task<CanonBlock?> EnforceCanonBlockAsync(
            string content,
            string detectedBy,
            CancellationToken ct = default);

        Task<List<CanonBlock>> GetCanonBlockHistoryAsync(
            CancellationToken ct = default);
    }

    public class MonetaryGuardrailEngine : IMonetaryGuardrailEngine
    {
        private readonly ILogger<MonetaryGuardrailEngine> _logger;
        private readonly ConcurrentDictionary<string, MonetaryGuardrail> _guardrails;
        private readonly ConcurrentBag<CanonBlock> _canonBlocks;

        private static readonly List<GuardrailPattern> _enforcementPatterns = new()
        {
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoFiatDeclaration,
                Patterns = new List<string>
                {
                    @"\b(?:declare[sd]?\s+(?:as\s+)?fiat)\b",
                    @"\b(?:fiat\s+currency\s+declaration)\b",
                    @"\b(?:issue[sd]?\s+fiat)\b",
                    @"\b(?:create[sd]?\s+fiat\s+money)\b"
                },
                BlockReason = "Content contains fiat currency declaration which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoLegalTenderClaim,
                Patterns = new List<string>
                {
                    @"\b(?:legal\s+tender)\b",
                    @"\b(?:compulsory\s+acceptance)\b",
                    @"\b(?:forced\s+acceptance\s+of\s+currency)\b",
                    @"\b(?:mandatory\s+legal\s+tender)\b"
                },
                BlockReason = "Content contains legal tender claim which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoUnlicensedBankingRepresentation,
                Patterns = new List<string>
                {
                    @"\b(?:licensed\s+bank(?:ing)?)\b",
                    @"\b(?:banking\s+license\s+holder)\b",
                    @"\b(?:deposit-taking\s+institution)\b",
                    @"\b(?:regulated\s+bank)\b"
                },
                BlockReason = "Content contains unlicensed banking representation which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoUnauthorizedCurrencyClaim,
                Patterns = new List<string>
                {
                    @"\b(?:national\s+currency)\b",
                    @"\b(?:sovereign\s+currency\s+issuance)\b",
                    @"\b(?:central\s+bank\s+(?:of\s+)?kore)\b",
                    @"\b(?:kore\s+(?:nation(?:al)?)\s+currency)\b"
                },
                BlockReason = "Content contains unauthorized currency claim which violates the Canon Block on Unauthorized Currency Claims"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoCentralBankImpersonation,
                Patterns = new List<string>
                {
                    @"\b(?:kore(?:net)?\s+(?:central|reserve)\s+bank)\b",
                    @"\b(?:monetary\s+authority\s+of\s+kore)\b",
                    @"\b(?:kore(?:net)?\s+monetary\s+policy)\b"
                },
                BlockReason = "Content contains central bank impersonation which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoSovereignDebtIssuance,
                Patterns = new List<string>
                {
                    @"\b(?:sovereign\s+debt\s+(?:issuance|offering))\b",
                    @"\b(?:government\s+bond\s+(?:issuance|offering))\b",
                    @"\b(?:kore\s+nation(?:al)?\s+(?:treasury\s+)?bond)\b"
                },
                BlockReason = "Content contains sovereign debt issuance claim which violates the Monetary Delimitation Guardrail"
            }
        };

        public MonetaryGuardrailEngine(ILogger<MonetaryGuardrailEngine> logger)
        {
            _logger = logger;
            _guardrails = new ConcurrentDictionary<string, MonetaryGuardrail>();
            _canonBlocks = new ConcurrentBag<CanonBlock>();

            InitializeDefaultGuardrails();

            _logger.LogInformation("MonetaryGuardrailEngine initialized with {Count} enforcement patterns",
                _enforcementPatterns.Count);
        }

        public Task<MonetaryGuardrail> RegisterGuardrailAsync(
            MonetaryGuardrailType guardrailType,
            string description,
            string enforcementRule,
            string violationConsequence,
            CancellationToken ct = default)
        {
            var guardrailId = $"GRL-{guardrailType}-{DateTime.UtcNow:yyyyMMdd}-{ComputeShortHash(description)}";

            var guardrail = new MonetaryGuardrail
            {
                GuardrailId = guardrailId,
                GuardrailType = guardrailType,
                Description = description,
                EnforcementRule = enforcementRule,
                ViolationConsequence = violationConsequence,
                IsEnforced = true,
                EffectiveFrom = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(guardrailId, description)
            };

            _guardrails[guardrailId] = guardrail;

            _logger.LogInformation("Registered guardrail {GuardrailId} of type {Type}",
                guardrailId, guardrailType);

            return Task.FromResult(guardrail);
        }

        public List<MonetaryGuardrail> GetAllGuardrails()
        {
            return _guardrails.Values.ToList();
        }

        public List<CanonBlock> ScanForViolations(string content)
        {
            var blocks = new List<CanonBlock>();

            if (string.IsNullOrWhiteSpace(content))
                return blocks;

            var normalizedContent = content.ToLowerInvariant();

            foreach (var pattern in _enforcementPatterns)
            {
                foreach (var regex in pattern.Patterns)
                {
                    if (Regex.IsMatch(normalizedContent, regex, RegexOptions.IgnoreCase))
                    {
                        var block = new CanonBlock
                        {
                            BlockId = $"CANON-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(content[..Math.Min(64, content.Length)])}",
                            ViolationType = pattern.GuardrailType.ToString(),
                            BlockedContent = content.Length > 500 ? content[..500] + "..." : content,
                            DetectedBy = "MonetaryGuardrailEngine",
                            BlockReason = pattern.BlockReason,
                            ViolatedGuardrail = pattern.GuardrailType,
                            BlockedAt = DateTime.UtcNow,
                            GenesisAnchorHash = ComputeAnchorHash("CANON_BLOCK", content)
                        };

                        blocks.Add(block);
                        _canonBlocks.Add(block);

                        _logger.LogWarning(
                            "Canon block triggered: {BlockId} for violation {ViolationType}",
                            block.BlockId, block.ViolationType);

                        break;
                    }
                }
            }

            return blocks;
        }

        public Task<CanonBlock?> EnforceCanonBlockAsync(
            string content,
            string detectedBy,
            CancellationToken ct = default)
        {
            var violations = ScanForViolations(content);

            if (violations.Count == 0)
                return Task.FromResult<CanonBlock?>(null);

            var primaryBlock = violations[0];
            primaryBlock.DetectedBy = detectedBy;

            _logger.LogWarning(
                "Canon block enforced by {DetectedBy}: {BlockId}",
                detectedBy, primaryBlock.BlockId);

            return Task.FromResult<CanonBlock?>(primaryBlock);
        }

        public Task<List<CanonBlock>> GetCanonBlockHistoryAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_canonBlocks.OrderByDescending(b => b.BlockedAt).ToList());
        }

        private void InitializeDefaultGuardrails()
        {
            var defaults = new[]
            {
                (MonetaryGuardrailType.NoFiatDeclaration,
                    "Kore Nation digital tokens and internal units of account shall not be declared, represented, or marketed as fiat currency",
                    "System must block any content or transaction metadata that declares or implies fiat currency status",
                    "Content blocked, audit trail logged, escalation to governance council"),

                (MonetaryGuardrailType.NoLegalTenderClaim,
                    "No instrument issued or managed within KoreNet shall claim legal tender status in any jurisdiction",
                    "System must reject any claim of compulsory acceptance or legal tender designation",
                    "Content blocked, audit trail logged, regulatory compliance review triggered"),

                (MonetaryGuardrailType.NoUnlicensedBankingRepresentation,
                    "KoreNet and Kore Nation shall not represent themselves as a licensed bank or deposit-taking institution unless explicitly licensed",
                    "System must prevent any representation of banking license or deposit-taking authority",
                    "Content blocked, audit trail logged, legal review triggered"),

                (MonetaryGuardrailType.NoUnauthorizedCurrencyClaim,
                    "No entity within the KoreNet ecosystem shall claim to issue a national or sovereign currency without recognized statehood",
                    "System must block any unauthorized currency issuance claims",
                    "Content blocked, audit trail logged, constitutional review triggered"),

                (MonetaryGuardrailType.NoCentralBankImpersonation,
                    "KoreNet shall not impersonate or represent itself as a central bank or monetary authority",
                    "System must prevent any central bank or monetary authority impersonation",
                    "Content blocked, immediate escalation to governance council"),

                (MonetaryGuardrailType.NoSovereignDebtIssuance,
                    "Kore Nation shall not issue sovereign debt instruments without recognized statehood and proper regulatory framework",
                    "System must block sovereign debt issuance without proper authorization",
                    "Content blocked, audit trail logged, regulatory compliance review triggered")
            };

            foreach (var (type, desc, rule, consequence) in defaults)
            {
                var guardrailId = $"GRL-{type}-DEFAULT";
                _guardrails[guardrailId] = new MonetaryGuardrail
                {
                    GuardrailId = guardrailId,
                    GuardrailType = type,
                    Description = desc,
                    EnforcementRule = rule,
                    ViolationConsequence = consequence,
                    IsEnforced = true,
                    EffectiveFrom = DateTime.UtcNow,
                    GenesisAnchorHash = ComputeAnchorHash(guardrailId, desc)
                };
            }
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_GUARDRAIL_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }
    }

    internal class GuardrailPattern
    {
        public MonetaryGuardrailType GuardrailType { get; set; }
        public List<string> Patterns { get; set; } = new();
        public string BlockReason { get; set; } = string.Empty;
    }
}
