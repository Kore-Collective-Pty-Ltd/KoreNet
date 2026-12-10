using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Common.Fabric.Audit;
using Common.Fabric.Crypto;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;
using Rtn.Module.Bridges;
using Rtn.Module.Models;
using Rtn.Module.Topology;
using Rtn.Module.Validation;

namespace Rtn.Module.Services
{
    /// <summary>
    /// Rail Terminal Node fleet agent. Consumes inbound bank-visibility events,
    /// chain-index events, and SWIFT payloads; runs envelope gating, topology
    /// validation, and confirmation verification; publishes decisions and
    /// signed envelopes. Every decision is audit-trailed — the agent attests
    /// to what it verified, never to what it was merely told.
    /// </summary>
    public sealed class RtnAgentService : BackgroundService
    {
        public const string AgentId = "rtn-prime";

        /// <summary>Durable subscription owned by this agent on each domain topic.</summary>
        public const string SubscriptionName = "rtn-service";

        // topics the fleet registry advertises for this agent
        private static readonly string[] DomainTopics =
        {
            "rtn.confirmation.verified",
            "rtn.envelope.sealed",
            "rtn.bridge.verified",
            "settlement.route.decided",
        };
        private static readonly string[] ErrorTopics =
        {
            "korenet-payment-errors",
            "korenet-settlement-errors",
            "korenet-compliance-errors",
        };

        private readonly IMessageBus _bus;
        private readonly IAuditTrail _audit;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<RtnAgentService> _logger;
        private readonly RailTopology _topology;
        private readonly ConfirmationVerifier _verifier;
        private readonly EnvelopeSigner _signer;

        public RtnAgentService(
            IServiceScopeFactory scopeFactory,
            IConfiguration configuration,
            ILogger<RtnAgentService> logger,
            ILogger<EnvelopeSigner> signerLogger)
        {
            // fabric services are scoped; hold one scope for the agent's lifetime
            var scope = scopeFactory.CreateScope();
            _bus = scope.ServiceProvider.GetRequiredService<IMessageBus>();
            _audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
            _encryption = scope.ServiceProvider.GetRequiredService<IEncryptionService>();
            _logger = logger;

            _topology = new RailTopology();
            // SAMOS: domestic ZAR RTGS — ZA clearing members only
            _topology.RegisterRail("SAMOS", new[] { "ZAR" },
                new[] { "IVESZAJJXXX", "FIRNZAJJXXX", "ABSAZAJJXXX",
                        "SBZAZAJJXXX", "NEDSZAJJXXX", "FIRNZAJJ896" });
            _topology.RegisterRail("FEDWIRE", new[] { "USD" },
                new[] { "//US021000021", "CHASUS33XXX", "PNBPUS3NXXX" });
            _topology.RegisterRail("TARGET2", new[] { "EUR" },
                new[] { "DEUTDEFFXXX", "CHASUS33XXX", "BARCGB22XXX" });
            _topology.RegisterRail("SEPA", new[] { "EUR" },
                new[] { "DEUTDEFFXXX", "BNPAFRPPXXX", "TRWIBEB1XXX" });
            _topology.RegisterRail("ACH", new[] { "USD" },
                new[] { "021000021", "026009593", "121000358" });
            _topology.RegisterRail("RTGS", new[] { "ZAR", "USD", "EUR", "GBP" },
                new[] { "ABSAZAJJXXX", "FIRNZAJJXXX", "CHASUS33XXX",
                        "BARCGB22XXX" });
            _topology.RegisterRail("BAS", new[] { "ZAR" },
                new[] { "ABSAZAJJXXX", "SBZAZAJJXXX" });
            _topology.RegisterRail("CHAPS", new[] { "GBP" },
                new[] { "BARCGB22XXX", "LOYDGB2LXXX" });
            _topology.RegisterRail("FEDNOW", new[] { "USD" },
                new[] { "021000021", "026009593" });
            _topology.RegisterRail("PIX", new[] { "BRL" },
                new[] { "BRASBRRJXXX" });
            _topology.RegisterRail("PAYSHAP", new[] { "ZAR" },
                new[] { "FIRNZAJJXXX", "ABSAZAJJXXX", "SBZAZAJJXXX" });
            _topology.RegisterRail("RTC", new[] { "ZAR" },
                new[] { "ABSAZAJJXXX", "SBZAZAJJXXX" });
            _topology.RegisterRail("PASA", new[] { "ZAR" },
                new[] { "ABSAZAJJXXX", "SBZAZAJJXXX" });
            _topology.RegisterRail("DEBICHECK", new[] { "ZAR" },
                new[] { "ABSAZAJJXXX", "SBZAZAJJXXX" });
            _topology.RegisterRail("CHIPS", new[] { "USD" },
                new[] { "CHASUS33XXX", "PNBPUS3NXXX" });
            _topology.RegisterRail("LYNX", new[] { "CAD" },
                new[] { "ROYCCAT2XXX", "TDOMCATTXXX" });
            _topology.RegisterRail("INTERAC", new[] { "CAD" },
                new[] { "ROYCCAT2XXX", "TDOMCATTXXX" });
            _topology.RegisterRail("ACSS", new[] { "CAD" },
                new[] { "ROYCCAT2XXX", "TDOMCATTXXX" });
            _topology.RegisterRail("BACS", new[] { "GBP" },
                new[] { "BARCGB22XXX", "LOYDGB2LXXX" });
            _topology.RegisterRail("FPS", new[] { "GBP" },
                new[] { "BARCGB22XXX", "LOYDGB2LXXX" });
            _topology.RegisterRail("UAEFTS", new[] { "AED" },
                new[] { "NBADAEAAXXX", "EBILAEADXXX" });
            _topology.RegisterRail("IPP", new[] { "AED" },
                new[] { "NBADAEAAXXX", "EBILAEADXXX" });
            _topology.RegisterRail("EBICS", new[] { "EUR" },
                new[] { "CEKOSKBXXXX", "DEUTDEFFXXX" });
            _topology.RegisterRail("WISE",
                new[] { "USD", "EUR", "GBP", "ZAR", "AED", "CAD",
                        "AUD", "SGD", "JPY" },
                new[] { "TRWIBEB1XXX" });
            _topology.RegisterRail("OPENBANK", new[] { "ZAR", "EUR", "GBP" },
                new[] { "FIRNZAJJXXX", "TRWIBEB1XXX", "BARCGB22XXX" });
            _topology.RegisterRail("INTERNAL",
                new[] { "KORE", "KBTC", "KRPT", "UV", "LICK" },
                new[] { "KORENETVXXX", "RTN-ZA-1", "RTN-US-1", "RTN-EU-1" });
            _topology.RegisterRail("KORENET", new[] { "ZAR", "USD", "EUR", "USDT", "BTC", "KORE" },
                new[] { "RTN-ZA-1", "RTN-US-1", "RTN-EU-1", "RTN-APAC-1" });
            // every bridge provider becomes a rail: chain endpoints are
            // registered terminal nodes, assets are the carried currencies
            BridgeRegistry.RegisterIntoTopology(_topology);
            // the whole estate: ledgers, korechain, rpc, routers, oracles,
            // bank + edge agents, gateways, pipelines, corridors, toggles,
            // vaults, control plane, mesh, sentinel, monitoring, identity.
            // Carrying components join live rails; control/observe
            // components join rails carrying nothing — registered but can
            // never appear on a valid settlement path.
            Rtn.Module.Estate.EstateRegistry.RegisterIntoTopology(_topology);

            // corroboration fans out to every configured bridge status
            // surface (KoreBridge gRPC + BitcoinService REST); unconfigured
            // sources contribute nothing — fail closed
            var bridgeEvidence = scope.ServiceProvider
                .GetRequiredService<IBridgeEvidenceSource>();
            _verifier = new ConfirmationVerifier(_topology,
                c => bridgeEvidence.CorroborateAsync(c));

            // envelope signing: Key Vault RSA-HSM (RS256) + PQ layer.
            // Key id comes from config — no key material in code.
            var keyId = configuration["Rtn:EnvelopeKeyId"]
                ?? "rtn-envelope-signing"; // vault key name
            var pq = scope.ServiceProvider.GetRequiredService<IPQKeyProvider>();
            _signer = new EnvelopeSigner(
                scope.ServiceProvider.GetRequiredService<ILICKKeyService>(),
                pq, keyId, signerLogger);
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            await _audit.LogAsync("RtnAgentStarted", new { agentId = AgentId, DomainTopics, ErrorTopics });

            // All five are Service Bus topics — subscribe through the
            // topic/subscription path so this agent holds its own durable
            // subscription cursor instead of a doomed receiver on the
            // topic path itself.
            await _bus.SubscribeToTopicAsync<BankTransactionVisible>(
                "bank.transaction.visible", SubscriptionName, OnBankTransactionVisible);
            await _bus.SubscribeToTopicAsync<ChainTxIndexed>(
                "chain.tx.indexed", SubscriptionName, OnChainTxIndexed);
            await _bus.SubscribeToTopicAsync<SwiftPayload>(
                "rtn.swift.inbound", SubscriptionName, OnSwiftPayload);
            await _bus.SubscribeToTopicAsync<BridgeTransferEvent>(
                "bridge.transfer.status", SubscriptionName, OnBridgeTransfer);
            await _bus.SubscribeToTopicAsync<BridgeTransferEvent>(
                "bridge.swap.status", SubscriptionName, OnBridgeTransfer);
        }

        private sealed record SwiftPayload(string RawMessage, string ReceivedFrom);

        /// <summary>Bus event from a bridge module: KoreBridge publishes
        /// BridgeKoreId/status/targetTxHash; BitcoinService publishes
        /// swapId/status/targetTxHash.</summary>
        private sealed record BridgeTransferEvent(
            string Reference, string SourceChain, string TargetChain,
            string Asset, decimal Amount, string Status,
            string SourceTxHash, string TargetTxHash);

        private async Task OnBridgeTransfer(BridgeTransferEvent evt)
        {
            // 1. pair/asset/amount must exist in the bridge registry
            try
            {
                foreach (var spec in BridgeRegistry.Find(
                             evt.SourceChain, evt.TargetChain))
                    BridgeRegistry.Validate(spec, evt.Asset, evt.Amount);
                if (BridgeRegistry.Find(evt.SourceChain, evt.TargetChain).Count == 0)
                    throw new RtnTopologyException(
                        $"no registered bridge {evt.SourceChain}->{evt.TargetChain}");
            }
            catch (RtnTopologyException ex)
            {
                await PublishDecision(evt.Reference, ClaimStatus.Contradicted, ex.Message);
                return;
            }

            // 2. topology: both chain endpoints on a bridge rail carrying the asset
            try
            {
                _topology.ValidateHops(
                    new[]
                    {
                        BridgeRegistry.Terminals[evt.SourceChain.ToUpperInvariant()],
                        BridgeRegistry.Terminals[evt.TargetChain.ToUpperInvariant()],
                    }, evt.Asset);
            }
            catch (RtnTopologyException ex)
            {
                await PublishDecision(evt.Reference, ClaimStatus.Contradicted, ex.Message);
                return;
            }

            // 3. verify + seal — the bridge's own status surface must
            //    corroborate the event before it attests VERIFIED
            var claim = new ConfirmationClaim
            {
                DocumentHash = Hash(evt),
                Reference = evt.Reference,
                Amount = evt.Amount,
                Currency = evt.Asset,
                Chain = evt.TargetChain,
                TxHash = evt.TargetTxHash,
            };
            var report = await _verifier.VerifyAsync(claim);
            var envelope = await _signer.SealAsync(claim, report, AgentId);
            await _bus.PublishAsync("rtn.bridge.verified", envelope);
            await PublishDecision(evt.Reference, report.Status,
                string.Join("; ", report.Problems), envelope.EnvelopeHash);
        }

        private async Task OnBankTransactionVisible(BankTransactionVisible evt)
        {
            var claim = new ConfirmationClaim
            {
                DocumentHash = Hash(evt),
                Reference = evt.Reference,
                Amount = evt.Amount,
                Currency = evt.Currency,
                SenderBank = evt.SenderBank,
                Beneficiary = evt.Beneficiary,
            };
            await VerifyAndPublish(claim);
        }

        private async Task OnChainTxIndexed(ChainTxIndexed evt)
        {
            var claim = new ConfirmationClaim
            {
                DocumentHash = Hash(evt),
                Reference = evt.TxHash,
                Amount = evt.Amount,
                Currency = evt.Asset,
                Chain = evt.Chain,
                TxHash = evt.TxHash,
                Confirmations = evt.Confirmations,
            };
            await VerifyAndPublish(claim);
        }

        private async Task OnSwiftPayload(SwiftPayload evt)
        {
            try
            {
                var msg = SwiftEnvelopeGate.Gate(evt.RawMessage);
                if (msg.UnstructuredRefs.Count > 0)
                    await _bus.PublishAsync("telemetry.rtn", new
                    {
                        kind = "validation.unstructured_node",
                        refs = msg.UnstructuredRefs,
                        note = "node-like identifiers in :79: do not route",
                    });
                _topology.ValidateHops(msg.Hops, CurrencyOf(msg));
            }
            catch (RtnEnvelopeException ex)
            {
                await PublishDecision(evt.RawMessage.GetHashCode().ToString(),
                    ClaimStatus.Malformed, ex.Message);
            }
            catch (RtnTopologyException ex)
            {
                await PublishDecision(evt.RawMessage.GetHashCode().ToString(),
                    ClaimStatus.Contradicted, ex.Message);
            }
        }

        private static string CurrencyOf(SwiftEnvelopeGate.ParsedMessage msg)
        {
            if (msg.Fields.TryGetValue("32A", out var v) && v.Count > 0)
            {
                var m = Regex.Match(v[0], @"\d{6}([A-Z]{3})");
                if (m.Success) return m.Groups[1].Value;
            }
            return "";
        }

        private async Task VerifyAndPublish(ConfirmationClaim claim)
        {
            var report = await _verifier.VerifyAsync(claim);
            var envelope = await _signer.SealAsync(claim, report, AgentId);
            await _bus.PublishAsync("rtn.confirmation.verified", envelope);
            await _bus.PublishAsync("rtn.envelope.sealed", new
            {
                envelope.EnvelopeHash, envelope.KeyId, envelope.SignatureAlgorithm,
            });
            await PublishDecision(claim.Reference, report.Status,
                string.Join("; ", report.Problems), envelope.EnvelopeHash);
        }

        private async Task PublishDecision(string reference, ClaimStatus status,
            string reason, string envelopeHash = "")
        {
            await _audit.LogAsync("RtnDecision", new { reference, status, reason });
            await _bus.PublishAsync("settlement.route.decided",
                new RtnDecision(reference, status, reason, envelopeHash, DateTimeOffset.UtcNow));
            _logger.LogInformation("RTN decision {Ref}: {Status} ({Reason})",
                reference, status, reason);
        }

        private static string Hash(object o) => Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(o))));
    }
}
