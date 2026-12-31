using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Utilities;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public class ApprovalWorkflowService : IApprovalWorkflowService
    {
        private readonly IConfiguration _configuration;
        private readonly IHttpContextAccessor? _http;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IMessageBus _messageBus;
        private readonly IDistributedCache _cache;
        private readonly ILogger<ApprovalWorkflowService> _logger;
        private readonly byte[]? _integrityKey;
        private readonly StackExchange.Redis.IDatabase? _approvalIndex;
        private const string BankIndex = "korenet:approval:index:bank-pending:v1";

        private static readonly JsonSerializerOptions _jsonOpts =
            new() { PropertyNameCaseInsensitive = true };

        private static readonly DistributedCacheEntryOptions RequestTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(48) };

        private static readonly DistributedCacheEntryOptions RuleTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };

        private static readonly DistributedCacheEntryOptions NotifTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };

        // Default rules are immutable config — static readonly is correct
        private static readonly IReadOnlyDictionary<string, ApprovalRule> DefaultRules;

        static ApprovalWorkflowService()
        {
            var rules = new Dictionary<string, ApprovalRule>
            {
                ["kcsa-500m-limit"] = new ApprovalRule
                {
                    RuleId = "kcsa-500m-limit",
                    PaymentType = "crypto_withdrawal",
                    MinAmount = 500_000_000,
                    MaxAmount = decimal.MaxValue,
                    Currency = "USD",
                    RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip", "APPROVER_COMPLIANCE", "lara.authorized@korenet.vip" },
                    RequiredApprovalCount = 2,
                    ExpirationHours = 24,
                    Description = "KCSA vault transfers over 500M USD require 2-of-4 approval"
                },
                ["standard-transfer"] = new ApprovalRule
                {
                    RuleId = "standard-transfer",
                    PaymentType = "crypto_withdrawal",
                    MinAmount = 1000,
                    MaxAmount = 499_999_999,
                    Currency = "USD",
                    RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip" },
                    RequiredApprovalCount = 2,
                    ExpirationHours = 12,
                    Description = "Standard crypto withdrawals require 2 approvals"
                },
                ["fiat-transfer"] = new ApprovalRule
                {
                    RuleId = "fiat-transfer",
                    PaymentType = "fiat_conversion",
                    MinAmount = 10000,
                    MaxAmount = decimal.MaxValue,
                    Currency = "USD",
                    RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip" },
                    RequiredApprovalCount = 2,
                    ExpirationHours = 8,
                    Description = "Fiat conversions require 2 approvals"
                }
            };
            DefaultRules = rules;
        }

        public ApprovalWorkflowService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IMessageBus messageBus,
            IDistributedCache cache,
            ILogger<ApprovalWorkflowService> logger,
            IConfiguration configuration,
            StackExchange.Redis.IConnectionMultiplexer? redis = null, IHttpContextAccessor? http = null)
        {
            _configuration = configuration;
            _http = http;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _messageBus = messageBus;
            _cache = cache;
            _approvalIndex = redis?.GetDatabase();
            _logger = logger;

            var configured = configuration["Approvals:RecordIntegrityKey"] ?? configuration["LICK:HmacKey"];
            _integrityKey = string.IsNullOrWhiteSpace(configured) ? null : DecodeIntegrityKey(configured);
            if (_integrityKey is null)
                _logger.LogError(
                    "Approval record integrity key is not configured; approval storage and retrieval will fail closed.");
        }

        private static byte[] DecodeIntegrityKey(string configured)
        {
            try { return Convert.FromBase64String(configured); }
            catch (FormatException) { return Encoding.UTF8.GetBytes(configured); }
        }

        private Task<UsdValuation?> OwnerInitiation(decimal amount, string? currency, string maker) =>
            SigningApprovalPolicy.OwnerInitiated(_configuration, _http?.HttpContext?.User, maker)
                ? SigningApprovalPolicy.OwnerValueAsync(amount, currency, _configuration)
                : Task.FromResult<UsdValuation?>(null);

        private async Task<ApprovalRequest> RecordInternalApprovalAsync(ApprovalRequest request, InternalDecision decision)
        {
            var metadata = System.Text.Json.Nodes.JsonNode.Parse(request.Metadata ?? "{}")!.AsObject();
            metadata["internalApproval"] = JsonSerializer.SerializeToNode(decision);
            request.Metadata = metadata.ToJsonString();
            request.Status = ApprovalStatus.Approved;
            request.RequiredApprovalCount = 0;
            request.RequiredApprovers = Array.Empty<string>();
            request.ApprovalBand = decision.Kind == "initiation" ? "OWNER_INITIATED" : "INTERNAL_OVERRIDE";
            await _auditTrail.LogAsync("InternalApprovalRecorded", new
            {
                request.RequestId, request.PaymentId, request.Amount, request.Currency,
                decision.Actor, decision.Reference, decision.Revision, decision.Kind, decision.Valuation
            });
            await SetRequestAsync(request);
            // This closes the approval only. No vote, signature or payment instruction is produced.
            return request;
        }

        private Task<ApprovalRequest> OwnerApprovalAsync(ApprovalRequest request, UsdValuation value) =>
            RecordInternalApprovalAsync(request, new InternalDecision(SigningApprovalPolicy.Owner,
                "Owner initiation below USD 1bn actual value", request.RequestId, null, "initiation", request.RequestId,
                SigningApprovalPolicy.Revision(request), DateTime.UtcNow, value));

        internal async Task<bool> OverrideAsync(InternalDecision decision)
        {
            if (_approvalIndex is null) return false; // Require distributed serialization across API replicas.
            var key = $"approval:decision:{decision.Item}";
            var holder = Guid.NewGuid().ToString();
            if (!await _approvalIndex.LockTakeAsync(key, holder, TimeSpan.FromMinutes(2))) return false;
            try
            {
                var current = await GetRequestAsync(decision.Item);
                if (current == null || !SigningApprovalPolicy.BankReview(current)
                    || decision.Kind != "workflow" || current.RequestId != decision.Item
                    || SigningApprovalPolicy.Revision(current) != decision.Revision
                    || (decision.Actor == SigningApprovalPolicy.Agent &&
                        !SigningApprovalPolicy.InBand(current.Amount, current.Currency))) return false;
                await RecordInternalApprovalAsync(current, decision);
                return true;
            }
            finally { await _approvalIndex.LockReleaseAsync(key, holder); }
        }

        public async Task<ApprovalRequest> InitiatePaymentApprovalAsync(PaymentInitiationRequest request, string initiatedBy)
        {
            var ownerValue = await OwnerInitiation(request.Amount, request.Currency, initiatedBy);
            var owner = ownerValue is not null;
            var rule = owner ? new ApprovalRule
            {
                RuleId = "OWNER_INITIATED", RequiredApprovers = Array.Empty<string>(),
                RequiredApprovalCount = 0, ExpirationHours = 24
            } : await GetApplicableRuleAsync(request);
            if (rule == null || (!owner && (rule.RequiredApprovalCount < 1 ||
                rule.RequiredApprovers == null || rule.ExpirationHours <= 0 ||
                rule.RequiredApprovalCount > rule.RequiredApprovers
                    .Where(a => !string.IsNullOrWhiteSpace(a)).Select(a => a.Trim())
                    .Distinct(StringComparer.OrdinalIgnoreCase).Count())))
                throw new ApprovalRuleRequiredException(
                    "APPROVAL_RULE_REQUIRED: no delegated-authority rule covers this payment; "
                    + "an approval cannot be issued without one.");

            var approvalRequest = new ApprovalRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                PaymentId = $"ID-{Guid.NewGuid():N}",
                PaymentType = "bank_transfer",
                Amount = request.Amount,
                Currency = request.Currency,
                FromVaultId = request.DebtorAccountId,
                ToAddress = request.CreditorAccountId,
                InitiatedBy = initiatedBy,
                RequiredApprovers = rule.RequiredApprovers,
                RequiredApprovalCount = rule.RequiredApprovalCount,
                ExpiresAt = DateTime.UtcNow.AddHours(rule.ExpirationHours),
                Metadata = JsonSerializer.Serialize(new
                {
                    reference = request.Reference,
                    remittanceInformation = request.RemittanceInformation,
                    ruleId = rule.RuleId
                })
            };

            if (owner) return await OwnerApprovalAsync(approvalRequest, ownerValue!);
            await SetRequestAsync(approvalRequest);

            await _auditTrail.LogAsync("PaymentApprovalInitiated", new
            {
                requestId = approvalRequest.RequestId,
                paymentId = approvalRequest.PaymentId,
                paymentType = "bank_transfer",
                amount = request.Amount,
                currency = request.Currency,
                initiatedBy,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            await NotifyApproversAsync(approvalRequest);

            return approvalRequest;
        }

        public async Task<ApprovalRequest> GetApprovalRequestAsync(string requestId)
        {
            var request = await GetRequestAsync(requestId);
            return request ?? throw new KeyNotFoundException($"Approval request not found: {requestId}");
        }

        public async Task<ApprovalRequest> CreateKoreBankTransferReviewAsync(
            KoreBankTransferReviewRequest request,
            CancellationToken cancellationToken = default)
        {
            if (request.Amount <= 0 || string.IsNullOrWhiteSpace(request.Currency) ||
                request.ApprovalAmountZar <= 0 || request.FxRateToZar <= 0 ||
                string.IsNullOrWhiteSpace(request.BeneficiaryAccount) ||
                string.IsNullOrWhiteSpace(request.BeneficiaryName) ||
                string.IsNullOrWhiteSpace(request.Originator) ||
                string.IsNullOrWhiteSpace(request.Rail))
                throw new ArgumentException(
                    "Amount, currency, beneficiary account, beneficiary name, originator, and rail are required.");

            var ownerValue = await OwnerInitiation(request.Amount, request.Currency, request.Originator);
            var owner = ownerValue is not null;
            var band = owner ? new DelegatedAuthorityApprovalBand("OWNER_INITIATED", 0, [], false)
                : DelegatedAuthorityApprovalPolicy.Resolve(request.ApprovalAmountZar);
            var approvalRequest = new ApprovalRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                PaymentId = $"KBR-{Guid.NewGuid():N}",
                PaymentType = "bank_transfer_review",
                Amount = request.Amount,
                Currency = request.Currency.Trim().ToUpperInvariant(),
                FromVaultId = request.SourceAccountId ?? request.Originator.Trim().ToLowerInvariant(),
                ToAddress = request.BeneficiaryAccount.Trim(),
                InitiatedBy = request.Originator.Trim().ToLowerInvariant(),
                ApprovalAmountZar = request.ApprovalAmountZar,
                ApprovalBand = band.BandId,
                Status = ApprovalStatus.Pending,
                RequiredApprovers = band.RequiredApproverRoles,
                RequiredApprovalCount = band.RequiredApprovalCount,
                ExpiresAt = DateTime.UtcNow.AddHours(8),
                Metadata = JsonSerializer.Serialize(new
                {
                    sourceAccountId = request.SourceAccountId,
                    beneficiary = request.BeneficiaryName.Trim(),
                    beneficiaryAccount = request.BeneficiaryAccount.Trim(),
                    rail = request.Rail.Trim(),
                    reference = request.Reference.Trim(),
                    destinationBic = request.SwiftBic?.Trim(),
                    approvalBand = band.BandId,
                    approvalAmountZar = request.ApprovalAmountZar,
                    fxRateToZar = request.FxRateToZar,
                    complianceSignOffRequired = band.ComplianceSignOffRequired
                })
            };

            if (owner) return await OwnerApprovalAsync(approvalRequest, ownerValue!);
            await SetRequestAsync(approvalRequest);
            await _auditTrail.LogAsync("KoreBankTransferReviewRequested", new
            {
                requestId = approvalRequest.RequestId,
                paymentId = approvalRequest.PaymentId,
                amount = request.Amount,
                currency = approvalRequest.Currency,
                rail = request.Rail,
                initiatedBy = approvalRequest.InitiatedBy,
                approvalBand = band.BandId,
                approvalAmountZar = request.ApprovalAmountZar,
                requiredApproverRoles = band.RequiredApproverRoles,
                requiredCount = band.RequiredApprovalCount
            });
            await NotifyApproversAsync(approvalRequest);
            await _messageBus.PublishAsync("approval.requested", approvalRequest);
            return approvalRequest;
        }

        public async Task<ApprovalRequest> CreatePaymentApprovalAsync(
            PaymentApprovalCreateRequest request, string initiatedBy, CancellationToken cancellationToken = default)
        {
            if (string.IsNullOrWhiteSpace(request.PaymentId))
                throw new ArgumentException("PaymentId (koreId) is required for a per-payment approval.");
            if (request.Amount <= 0 || string.IsNullOrWhiteSpace(request.Currency) ||
                string.IsNullOrWhiteSpace(request.BeneficiaryAccount))
                throw new ArgumentException("Amount, currency, and beneficiary account are required.");
            if (request.RequiredApprovers.Length == 0 || request.RequiredApprovalCount < 1)
                throw new ArgumentException("A mandatory approval needs at least one approver and a positive approval count.");
            if (request.RequiredApprovalCount > request.RequiredApprovers.Length)
                throw new ArgumentException("Required approval count cannot exceed the number of approvers.");

            var approvalRequest = new ApprovalRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                PaymentId = request.PaymentId,
                PaymentType = "force_settlement",
                Amount = request.Amount,
                Currency = request.Currency,
                FromVaultId = request.FromVaultId,
                ToAddress = request.BeneficiaryAccount,
                InitiatedBy = initiatedBy,
                Status = ApprovalStatus.Pending,
                RequiredApprovers = request.RequiredApprovers,
                RequiredApprovalCount = request.RequiredApprovalCount,
                ExpiresAt = DateTime.UtcNow.AddHours(request.ExpirationHours <= 0 ? 24 : request.ExpirationHours),
                Metadata = JsonSerializer.Serialize(new
                {
                    uetr = request.Uetr,
                    beneficiary = request.BeneficiaryAccount
                })
            };

            await SetRequestAsync(approvalRequest);

            await _auditTrail.LogAsync("ForceSettlementApprovalCreated", new
            {
                requestId = approvalRequest.RequestId,
                paymentId = approvalRequest.PaymentId,
                uetr = request.Uetr,
                amount = request.Amount,
                currency = request.Currency,
                initiatedBy,
                requiredApprovers = request.RequiredApprovers,
                requiredCount = request.RequiredApprovalCount
            });

            await NotifyApproversAsync(approvalRequest);

            // BPM hook: emit an approval-requested event so the BPM workflow can negotiate
            // routing/escalation. The approve/reject transitions already publish payment.approved
            // / payment.rejected via EvaluateApprovalStatusAsync.
            await _messageBus.PublishAsync("approval.requested", approvalRequest);

            return approvalRequest;
        }

        /// <summary>
        /// Creates a Pending maker-checker approval for a crypto withdrawal. The
        /// venue and network are bound into metadata so the withdrawal gate only
        /// spends the approval on the exact rail it covered. Never auto-approves.
        /// </summary>
        public async Task<ApprovalRequest> CreateCryptoWithdrawalApprovalAsync(
            CryptoWithdrawalApprovalCreateRequest request, string initiatedBy,
            CancellationToken cancellationToken = default)
        {
            if (request == null) throw new ArgumentNullException(nameof(request));
            if (string.IsNullOrWhiteSpace(initiatedBy))
                throw new ArgumentException("initiatedBy (maker identity) is required.", nameof(initiatedBy));
            if (string.IsNullOrWhiteSpace(request.VaultId) || request.Amount <= 0 ||
                string.IsNullOrWhiteSpace(request.DestinationAddress) ||
                string.IsNullOrWhiteSpace(request.Cryptocurrency))
                throw new ArgumentException(
                    "VaultId, a positive amount, destination address and cryptocurrency are required.");

            var venue = CryptoWithdrawalApprovalGate.NormalizeVenue(request.Venue);
            if (venue is not (CryptoWithdrawalApprovalGate.VaultVenue or CryptoWithdrawalApprovalGate.SpectraCoinVenue))
                throw new ArgumentException($"Unsupported crypto withdrawal venue '{request.Venue}'.");

            var asset = CryptoWithdrawalApprovalGate.NormalizeAsset(request.Cryptocurrency);
            var network = CryptoWithdrawalApprovalGate.NormalizeNetwork(request.Network);

            if (venue == CryptoWithdrawalApprovalGate.SpectraCoinVenue)
            {
                if (network.Length == 0)
                    throw new ArgumentException("A network is required for a SpectraCoin withdrawal approval.");
                if (!CryptoWithdrawalApprovalGate.IsExchangeAssetCode(asset))
                    throw new ArgumentException($"'{request.Cryptocurrency}' is not a valid exchange asset code.");
            }
            else if (asset is not ("BTC" or "ETH" or "USDT" or "USDC"))
            {
                throw new ArgumentException(
                    $"'{request.Cryptocurrency}' cannot be sent through the vault relay.");
            }

            var approvalRequest = new ApprovalRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                PaymentId = $"CWD-{Guid.NewGuid():N}",
                PaymentType = CryptoWithdrawalApprovalGate.PaymentType,
                Amount = request.Amount,
                Currency = asset,
                FromVaultId = request.VaultId.Trim(),
                ToAddress = request.DestinationAddress.Trim(),
                InitiatedBy = initiatedBy.Trim(),
                Status = ApprovalStatus.Pending,
                RequiredApprovers = new[] { DelegatedAuthorityApprovalPolicy.CheckerRole },
                RequiredApprovalCount = 1,
                ExpiresAt = DateTime.UtcNow.AddHours(48),
                Metadata = JsonSerializer.Serialize(new
                {
                    venue,
                    network = network.Length == 0 ? null : network,
                    reason = request.Reason
                })
            };

            await SetRequestAsync(approvalRequest);

            await _auditTrail.LogAsync("CryptoWithdrawalApprovalCreated", new
            {
                requestId = approvalRequest.RequestId,
                paymentId = approvalRequest.PaymentId,
                venue,
                asset,
                network = network.Length == 0 ? null : network,
                amount = request.Amount,
                vaultId = LogSanitizer.MaskVaultId(request.VaultId),
                initiatedBy = approvalRequest.InitiatedBy
            });

            await NotifyApproversAsync(approvalRequest);
            await _messageBus.PublishAsync("approval.requested", approvalRequest);

            return approvalRequest;
        }

        public async Task<ApprovalRequest[]> GetPendingApprovalsForUserAsync(
            string userId,
            IReadOnlyCollection<string>? userRoles = null)
        {
            var pending = await GetAllPendingRequestsAsync();
            return pending
                .Where(r => r.Status == ApprovalStatus.Pending &&
                           (r.RequiredApprovers.Contains(userId, StringComparer.OrdinalIgnoreCase) ||
                            DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
                                r.RequiredApprovers,
                                userRoles ?? Array.Empty<string>(),
                                r.Votes.Select(vote => vote.ApprovalRole)) != null) &&
                           !r.Votes.Any(v => string.Equals(v.VoterId, userId, StringComparison.OrdinalIgnoreCase)))
                .ToArray();
        }

        public async Task<ApprovalRequest> SubmitVoteAsync(
            string requestId,
            ApprovalVoteRequest voteRequest,
            string voterId,
            IReadOnlyCollection<string>? voterRoles = null)
        {
            var key = $"approval:decision:{requestId}";
            var holder = Guid.NewGuid().ToString();
            if (_approvalIndex != null && !await _approvalIndex.LockTakeAsync(key, holder, TimeSpan.FromMinutes(2)))
                throw new InvalidOperationException("Decision in progress. Refresh before retrying.");
            try { return await VoteUnderLockAsync(requestId, voteRequest, voterId, voterRoles); }
            finally
            {
                if (_approvalIndex != null) await _approvalIndex.LockReleaseAsync(key, holder);
            }
        }

        private async Task<ApprovalRequest> VoteUnderLockAsync(string requestId, ApprovalVoteRequest voteRequest,
            string voterId, IReadOnlyCollection<string>? voterRoles)
        {
            var request = await GetApprovalRequestAsync(requestId);
            if (voteRequest.ExpectedRevision is not null && voteRequest.ExpectedRevision != SigningApprovalPolicy.Revision(request))
                throw new InvalidOperationException("Request changed since review. Refresh before voting.");

            if (request.Status != ApprovalStatus.Pending)
                throw new InvalidOperationException($"Cannot vote on request with status: {request.Status}");

            if (request.ExpiresAt.HasValue && DateTime.UtcNow > request.ExpiresAt.Value)
                throw new InvalidOperationException("Approval request has expired"); // Production: operation guard

            DelegatedAuthorityApprovalPolicy.EnsureMakerCheckerSeparation(request.InitiatedBy, voterId);

            var matchedRole = DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
                request.RequiredApprovers,
                voterRoles ?? Array.Empty<string>(),
                request.Votes.Select(vote => vote.ApprovalRole));
            var authorizedByIdentity = request.RequiredApprovers.Contains(voterId, StringComparer.OrdinalIgnoreCase);
            if (!authorizedByIdentity && matchedRole == null)
                throw new UnauthorizedAccessException("User not authorized to vote on this request");

            if (request.Votes.Any(v => string.Equals(v.VoterId, voterId, StringComparison.OrdinalIgnoreCase)))
                throw new InvalidOperationException("User has already voted on this request"); // Production: operation guard

            var payloadToSign = JsonSerializer.Serialize(new
            {
                requestId,
                paymentId = request.PaymentId,
                decision = voteRequest.Decision.ToString(),
                voterId,
                timestamp = DateTime.UtcNow.ToString("O")
            }, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase });

            var signature = await _encryption.GenerateHashAsync(payloadToSign);
            // Generate a deterministic public key identifier based on voter ID hash
            // In production, this should be replaced with actual key retrieval from HSM/Key Vault
            var publicKey = await _encryption.GenerateHashAsync($"voter-public-key-{voterId}");

            var vote = new ApprovalVote
            {
                VoterId = voterId,
                VoterUsername = voterId,
                Decision = voteRequest.Decision,
                Signature = signature,
                PublicKey = publicKey,
                ApprovalRole = matchedRole ?? string.Empty,
                Reason = voteRequest.Reason
            };

            var votes = request.Votes.ToList();
            votes.Add(vote);
            request.Votes = votes.ToArray();

            await _auditTrail.LogAsync("ApprovalVoteSubmitted", new
            {
                requestId,
                paymentId = request.PaymentId,
                voterId,
                decision = voteRequest.Decision.ToString(),
                reason = voteRequest.Reason,
                signature
            });

            await EvaluateApprovalStatusAsync(request);
            await SetRequestAsync(request);

            return request;
        }

        public async Task<bool> IsPaymentApprovedAsync(string requestId)
        {
            var request = await GetApprovalRequestAsync(requestId);
            return request.Status == ApprovalStatus.Approved;
        }

        public async Task<ApprovalRequest?> GetApprovalByPaymentAsync(
            string paymentId, string? uetr = null, CancellationToken cancellationToken = default)
        {
            if (string.IsNullOrWhiteSpace(paymentId)) return null;

            var requestId = await _cache.GetStringAsync($"approval:index:payment:{paymentId}", cancellationToken);
            if (string.IsNullOrWhiteSpace(requestId)) return null;

            var request = await GetRequestAsync(requestId);
            if (request == null) return null;

            // If a UETR was supplied and the approval recorded one in metadata, they must match —
            // fail closed on mismatch rather than authorizing the wrong payment.
            if (!string.IsNullOrWhiteSpace(uetr) && !string.IsNullOrWhiteSpace(request.Metadata))
            {
                try
                {
                    using var doc = JsonDocument.Parse(request.Metadata);
                    if (doc.RootElement.ValueKind == JsonValueKind.Object &&
                        doc.RootElement.TryGetProperty("uetr", out var uetrEl) &&
                        uetrEl.ValueKind == JsonValueKind.String)
                    {
                        var recordedUetr = uetrEl.GetString();
                        if (!string.IsNullOrWhiteSpace(recordedUetr) &&
                            !string.Equals(recordedUetr, uetr, StringComparison.OrdinalIgnoreCase))
                        {
                            return null;
                        }
                    }
                }
                catch (JsonException)
                {
                    // Non-JSON metadata: cannot cross-check UETR here; the caller still
                    // independently validates amount/currency/beneficiary before executing.
                }
            }

            return request;
        }

        public async Task<bool> MarkApprovalExecutedAsync(
            string requestId, CancellationToken cancellationToken = default)
        {
            var request = await GetRequestAsync(requestId);
            if (request == null) return false;

            request.Status = ApprovalStatus.Executed;
            await SetRequestAsync(request);

            await _auditTrail.LogAsync("ApprovalConsumed", new
            {
                requestId = request.RequestId,
                paymentId = request.PaymentId,
                consumedAt = DateTime.UtcNow
            });

            return true;
        }

        public async Task<ApprovalRule[]> GetApprovalRulesAsync()
        {
            var rules = await GetAllRulesAsync();
            return rules.Where(r => r.IsActive).ToArray();
        }

        public async Task<ApprovalRule> CreateApprovalRuleAsync(ApprovalRule rule)
        {
            rule.RuleId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            await SetDynamicRuleAsync(rule);

            await _auditTrail.LogAsync("ApprovalRuleCreated", new
            {
                ruleId = rule.RuleId,
                paymentType = rule.PaymentType,
                minAmount = rule.MinAmount,
                maxAmount = rule.MaxAmount,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            return rule;
        }

        public async Task<ApprovalRule> UpdateApprovalRuleAsync(ApprovalRule rule)
        {
            var existing = DefaultRules.ContainsKey(rule.RuleId)
                ? DefaultRules[rule.RuleId]
                : JsonSerializer.Deserialize<ApprovalRule>(
                    await _cache.GetStringAsync($"approval:rule:{rule.RuleId}") ?? "", _jsonOpts);
            if (existing == null)
                throw new KeyNotFoundException($"Approval rule not found: {rule.RuleId}");

            await SetDynamicRuleAsync(rule);

            await _auditTrail.LogAsync("ApprovalRuleUpdated", new
            {
                ruleId = rule.RuleId,
                paymentType = rule.PaymentType,
                minAmount = rule.MinAmount,
                maxAmount = rule.MaxAmount,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            return rule;
        }

        public async Task<bool> DeleteApprovalRuleAsync(string ruleId)
        {
            var json = await _cache.GetStringAsync($"approval:rule:{ruleId}");
            ApprovalRule? rule = null;
            if (json != null)
                rule = JsonSerializer.Deserialize<ApprovalRule>(json, _jsonOpts);
            else if (DefaultRules.TryGetValue(ruleId, out var defaultRule))
            {
                // ApprovalRule is a class, not a record — clone via serialization then set IsActive = false
                rule = JsonSerializer.Deserialize<ApprovalRule>(JsonSerializer.Serialize(defaultRule, _jsonOpts), _jsonOpts);
                if (rule != null) rule.IsActive = false;
            }

            if (rule == null) return false;

            rule.IsActive = false;
            await SetDynamicRuleAsync(rule);

            await _auditTrail.LogAsync("ApprovalRuleDeleted", new { ruleId });

            return true;
        }

        public async Task<ApprovalNotification[]> GetNotificationsForUserAsync(string userId)
        {
            var notifications = await GetUserNotificationsAsync(userId);
            return notifications.OrderByDescending(n => n.CreatedAt).ToArray();
        }

        public async Task<bool> MarkNotificationAsReadAsync(string notificationId)
        {
            // Find which user owns this notification by checking all recently-notified users is not efficient;
            // we scan only if we have a way to locate by notificationId prefix in the id.
            // Notification IDs are prefixed: "NOTIF-{userId}-...", so extract userId.
            var parts = notificationId.Split('-');
            if (parts.Length < 2) return false;
            var userId = parts[1];
            var notifications = await GetUserNotificationsAsync(userId);
            var notification = notifications.FirstOrDefault(n => n.NotificationId == notificationId);
            if (notification == null) return false;
            notification.IsRead = true;
            await SetUserNotificationsAsync(userId, notifications);
            return true;
        }

        public async Task<ApprovalRequest[]> GetApprovalQueueAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            var pending = await GetAllPendingRequestsAsync();
            return pending
                .OrderByDescending(r => r.CreatedAt)
                .Take(limit)
                .ToArray();
        }

        public async Task ProcessExpiredApprovalsAsync()
        {
            var pending = await GetAllPendingRequestsAsync();
            var expired = pending
                .Where(r => r.Status == ApprovalStatus.Pending &&
                           r.ExpiresAt.HasValue &&
                           DateTime.UtcNow > r.ExpiresAt.Value)
                .ToArray();

            foreach (var request in expired)
            {
                request.Status = ApprovalStatus.Expired;
                await SetRequestAsync(request);

                await _auditTrail.LogAsync("ApprovalRequestExpired", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    expiredAt = DateTime.UtcNow
                });
            }
        }

        private async Task<ApprovalRule?> GetApplicableRuleAsync(PaymentInitiationRequest request)
        {
            var rules = await GetAllRulesAsync();
            return rules
                .Where(r => r.IsActive &&
                           r.PaymentType == "bank_transfer" &&
                           request.Amount >= r.MinAmount &&
                           request.Amount <= r.MaxAmount &&
                           (string.IsNullOrEmpty(r.Currency) || r.Currency == request.Currency))
                .OrderByDescending(r => r.MinAmount)
                .FirstOrDefault();
        }

        private async Task NotifyApproversAsync(ApprovalRequest request)
        {
            foreach (var approverId in request.RequiredApprovers)
            {
                var notification = new ApprovalNotification
                {
                    NotificationId = $"NOTIF-{approverId}-{Guid.NewGuid():N}",
                    RequestId = request.RequestId,
                    RecipientUserId = approverId,
                    RecipientUsername = approverId,
                    NotificationType = "approval_request",
                    Title = $"Payment Approval Required: {request.Currency} {request.Amount:N2}",
                    Message = $"A {request.PaymentType} payment of {request.Currency} {request.Amount:N2} requires your approval. Initiated by {request.InitiatedBy}.",
                    ActionUrl = $"/api/approval/requests/{request.RequestId}"
                };

                var notifications = await GetUserNotificationsAsync(approverId);
                notifications.Add(notification);
                await SetUserNotificationsAsync(approverId, notifications);

                await _messageBus.PublishAsync("approval.notification", notification);
            }
        }

        private async Task EvaluateApprovalStatusAsync(ApprovalRequest request)
        {
            var approvalVotes = request.Votes.Count(v => v.Decision == VoteDecision.Approve);
            var rejectionVotes = request.Votes.Count(v => v.Decision == VoteDecision.Reject);

            if (approvalVotes >= request.RequiredApprovalCount)
            {
                request.Status = ApprovalStatus.Approved;

                await _auditTrail.LogAsync("PaymentApprovalApproved", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    approvalVotes,
                    requiredCount = request.RequiredApprovalCount,
                    approvedAt = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("payment.approved", request);
            }
            else if (rejectionVotes > (request.RequiredApprovers.Length - request.RequiredApprovalCount))
            {
                request.Status = ApprovalStatus.Rejected;

                await _auditTrail.LogAsync("PaymentApprovalRejected", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    rejectionVotes,
                    rejectedAt = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("payment.rejected", request);
            }
        }

        // ---------------------------------------------------------------
        // Cache helpers
        // ---------------------------------------------------------------

        private async Task SetRequestAsync(ApprovalRequest request)
        {
            var key = $"approval:request:{request.RequestId}";
            var record = Protect(JsonSerializer.Serialize(request));
            if (_approvalIndex != null && request.PaymentType == "bank_transfer" &&
                request.Status == ApprovalStatus.Pending)
            {
                // Publish the protected record last. An interrupted index write can
                // leave only an inert pointer, never an unindexed pending approval.
                // ZADD adds one independent member without a read/modify/write race.
                var now = DateTimeOffset.UtcNow;
                await _approvalIndex.SortedSetRemoveRangeByScoreAsync(
                    BankIndex, double.NegativeInfinity, now.ToUnixTimeSeconds());
                await _approvalIndex.SortedSetAddAsync(
                    BankIndex, request.RequestId, now.AddHours(49).ToUnixTimeSeconds());
                await _cache.SetStringAsync($"approval:index:payment:{request.PaymentId}",
                    request.RequestId, RequestTtlOptions);
                await _cache.SetStringAsync(key, record, RequestTtlOptions);
                return;
            }
            await _cache.SetStringAsync(key, record, RequestTtlOptions);

            // Payment-keyed index (survives status transitions, unlike the pending index) so the
            // per-payment force-settle gate can find the approval by PaymentId once it is Approved.
            if (!string.IsNullOrWhiteSpace(request.PaymentId))
            {
                await _cache.SetStringAsync(
                    $"approval:index:payment:{request.PaymentId}", request.RequestId, RequestTtlOptions);
            }

            var indexKey = "approval:index:pending";
            var indexJson = await _cache.GetStringAsync(indexKey);
            var ids = indexJson == null
                ? new List<string>()
                : JsonSerializer.Deserialize<List<string>>(indexJson, _jsonOpts) ?? new List<string>();

            if (request.Status == ApprovalStatus.Pending)
            {
                if (!ids.Contains(request.RequestId))
                {
                    ids.Add(request.RequestId);
                    await _cache.SetStringAsync(indexKey, JsonSerializer.Serialize(ids), RequestTtlOptions);
                }
            }
            else
            {
                if (ids.Remove(request.RequestId))
                    await _cache.SetStringAsync(indexKey, JsonSerializer.Serialize(ids), RequestTtlOptions);
            }
        }

        private async Task<ApprovalRequest?> GetRequestAsync(string requestId)
        {
            var json = await _cache.GetStringAsync($"approval:request:{requestId}");
            if (json == null) return null;

            var verified = Unprotect(json);
            if (verified == null)
            {
                // The stored record is unsigned or does not match its MAC, so it cannot authorize anything.
                _logger.LogError("Approval record {RequestId} failed integrity verification and was discarded.", requestId);
                await _auditTrail.LogAsync("ApprovalRecordIntegrityViolation", new
                {
                    requestId,
                    severity = "HIGH",
                    timestampUtc = DateTime.UtcNow
                });
            }
            return verified;
        }

        private string Protect(string payload)
        {
            if (_integrityKey is null)
                throw new InvalidOperationException(
                    "APPROVAL_INTEGRITY_KEY_MISSING: approvals cannot be stored without integrity protection.");

            using var hmac = new HMACSHA256(_integrityKey);
            var mac = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload)));
            return JsonSerializer.Serialize(new ProtectedApprovalRecord { Payload = payload, Mac = mac });
        }

        private ApprovalRequest? Unprotect(string stored)
        {
            if (_integrityKey is null) return null;

            ProtectedApprovalRecord? envelope;
            try { envelope = JsonSerializer.Deserialize<ProtectedApprovalRecord>(stored, _jsonOpts); }
            catch (JsonException) { return null; }
            if (string.IsNullOrEmpty(envelope?.Payload) || string.IsNullOrEmpty(envelope.Mac)) return null;

            byte[] presented;
            try { presented = Convert.FromHexString(envelope.Mac); }
            catch (FormatException) { return null; }

            using var hmac = new HMACSHA256(_integrityKey);
            var expected = hmac.ComputeHash(Encoding.UTF8.GetBytes(envelope.Payload));
            if (!CryptographicOperations.FixedTimeEquals(expected, presented)) return null;

            try { return JsonSerializer.Deserialize<ApprovalRequest>(envelope.Payload, _jsonOpts); }
            catch (JsonException) { return null; }
        }

        private sealed class ProtectedApprovalRecord
        {
            public string Payload { get; set; } = string.Empty;
            public string Mac { get; set; } = string.Empty;
        }

        private async Task<List<ApprovalRequest>> GetAllPendingRequestsAsync()
        {
            var indexJson = await _cache.GetStringAsync("approval:index:pending");
            var ids = new HashSet<string>(
                JsonSerializer.Deserialize<List<string>>(indexJson ?? "[]", _jsonOpts) ?? new List<string>(),
                StringComparer.Ordinal);
            if (_approvalIndex != null)
            {
                var members = await _approvalIndex.SortedSetRangeByScoreAsync(
                    BankIndex, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                foreach (var member in members) ids.Add(member.ToString());
            }
            var results = new List<ApprovalRequest>();
            foreach (var id in ids)
            {
                var req = await GetRequestAsync(id);
                if (req?.Status == ApprovalStatus.Pending) results.Add(req);
            }
            return results;
        }

        private async Task SetDynamicRuleAsync(ApprovalRule rule)
        {
            await _cache.SetStringAsync($"approval:rule:{rule.RuleId}", JsonSerializer.Serialize(rule), RuleTtlOptions);
            var indexJson = await _cache.GetStringAsync("approval:rules:dynamic:index");
            var ids = indexJson == null
                ? new List<string>()
                : JsonSerializer.Deserialize<List<string>>(indexJson, _jsonOpts) ?? new List<string>();
            if (!ids.Contains(rule.RuleId))
            {
                ids.Add(rule.RuleId);
                await _cache.SetStringAsync("approval:rules:dynamic:index", JsonSerializer.Serialize(ids), RuleTtlOptions);
            }
        }

        private async Task<IEnumerable<ApprovalRule>> GetAllRulesAsync()
        {
            var rules = new List<ApprovalRule>(DefaultRules.Values);
            var indexJson = await _cache.GetStringAsync("approval:rules:dynamic:index");
            if (indexJson != null)
            {
                var ids = JsonSerializer.Deserialize<List<string>>(indexJson, _jsonOpts) ?? new List<string>();
                foreach (var id in ids)
                {
                    if (DefaultRules.ContainsKey(id)) continue; // default already included
                    var json = await _cache.GetStringAsync($"approval:rule:{id}");
                    if (json != null)
                    {
                        var rule = JsonSerializer.Deserialize<ApprovalRule>(json, _jsonOpts);
                        if (rule != null) rules.Add(rule);
                    }
                }
            }
            return rules;
        }

        private async Task<List<ApprovalNotification>> GetUserNotificationsAsync(string userId)
        {
            var json = await _cache.GetStringAsync($"approval:notifications:{userId}");
            return json == null
                ? new List<ApprovalNotification>()
                : JsonSerializer.Deserialize<List<ApprovalNotification>>(json, _jsonOpts) ?? new List<ApprovalNotification>();
        }

        private async Task SetUserNotificationsAsync(string userId, List<ApprovalNotification> notifications)
        {
            await _cache.SetStringAsync($"approval:notifications:{userId}", JsonSerializer.Serialize(notifications), NotifTtlOptions);
        }
    }
}
