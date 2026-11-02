using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Trust;

namespace KoreNet.Ksscp.Onboarding;

/// <summary>Spec §33 — capabilities discoverable on a node (delegated subset only).</summary>
public static class NodeCapabilities
{
    public const string PaymentReceive = "payment_receive";
    public const string PaymentStatus = "payment_status";
    public const string LedgerObservation = "ledger_observation";
    public const string CorePostingObservation = "core_posting_observation";
    public const string StatementFeed = "statement_feed";
    public const string NostroFeed = "nostro_feed";
    public const string SuspenseFeed = "suspense_feed";
    public const string SettlementFeed = "settlement_feed";
    public const string Iso20022 = "iso20022";
    public const string Grpc = "grpc";
    public const string ServiceBus = "servicebus";
    public const string EventGrid = "eventgrid";
    public const string EventHub = "eventhub";
    public const string SignalR = "signalr";
    public const string Api = "api";
    public const string Webhook = "webhook";
}

/// <summary>
/// Spec §33 — discovers the capabilities a node is actually permitted to use:
/// the intersection of what it declares and what its delegation grants.
/// </summary>
public interface INodeCapabilityDiscovery
{
    Task<IReadOnlySet<string>> DiscoverAsync(string nodeId, string delegationId, CancellationToken ct = default);
}

public sealed class NodeCapabilityDiscovery : INodeCapabilityDiscovery
{
    private readonly KsscpRegistries _registries;

    public NodeCapabilityDiscovery(KsscpRegistries registries) => _registries = registries;

    public async Task<IReadOnlySet<string>> DiscoverAsync(
        string nodeId, string delegationId, CancellationToken ct = default)
    {
        var node = await _registries.Node.GetAsync(nodeId, ct);
        if (node is not { Revoked: false })
            return new HashSet<string>();

        var delegation = await _registries.Delegation.GetAsync(delegationId, ct);
        if (delegation is null || !delegation.IsEffective(DateTimeOffset.UtcNow))
            return new HashSet<string>();

        // Declared capabilities ∩ delegated operations — never wider than the delegation.
        return node.Capabilities.Intersect(delegation.Operations).ToHashSet();
    }
}

/// <summary>
/// Spec §32 — bank node bootstrap: identity + AP + certificate + mandate + explicit
/// consent → node registration → capability discovery → trusted pairing →
/// authorised allowlisting → operational connectivity (quantum handshake).
/// Fails closed at the first failed stage.
/// </summary>
public interface IBankNodeBootstrap
{
    Task<OnboardingResult> BootstrapAsync(BankOnboardingRequest request, string correlationId, CancellationToken ct = default);
}

public sealed class BankNodeBootstrap : IBankNodeBootstrap
{
    private readonly KsscpRegistries _registries;
    private readonly IWhitelistAutomationService _whitelist;
    private readonly INodeCapabilityDiscovery _capabilities;
    private readonly IKoreQuantumHandshake _handshake;
    private readonly IKsscpEventSink _events;

    public BankNodeBootstrap(
        KsscpRegistries registries,
        IWhitelistAutomationService whitelist,
        INodeCapabilityDiscovery capabilities,
        IKoreQuantumHandshake handshake,
        IKsscpEventSink events)
    {
        _registries = registries;
        _whitelist = whitelist;
        _capabilities = capabilities;
        _handshake = handshake;
        _events = events;
    }

    public async Task<OnboardingResult> BootstrapAsync(
        BankOnboardingRequest request, string correlationId, CancellationToken ct = default)
    {
        // Stages 1-8: institution → mandate → sovereignty → AP → cert → consent → policy → allowlists.
        var result = await _whitelist.ProcessAsync(request, correlationId, ct);
        var stages = result.Stages.ToList();
        if (result.FailedAtStage is not null)
            return result;

        var delegationId = $"D-{request.InstitutionId}-NODE";
        var nodeId = $"BN-{request.InstitutionId}";

        // 9. Node registration — under the validated certificate.
        var node = new NodeIdentity
        {
            NodeId = nodeId,
            InstitutionId = request.InstitutionId,
            TenantId = request.TenantId,
            Kind = NodeKind.BankAgentNode,
            Jurisdiction = request.Jurisdiction,
            Capabilities = request.RequestedCapabilities,
            CertificateThumbprint = request.CertificateThumbprint
        };
        await _registries.Node.PutAsync(nodeId, node, correlationId, ct);
        stages.Add(new PipelineStageResult { Stage = "node-registered", Passed = true });

        // 10. Capability discovery — delegated subset only.
        var delegation = await _registries.Delegation.GetAsync(delegationId, ct);
        var granted = delegation is null
            ? new HashSet<string>()
            : await _capabilities.DiscoverAsync(nodeId, delegationId, ct);
        stages.Add(new PipelineStageResult
        {
            Stage = "capability-discovery",
            Passed = true,
            Detail = $"granted: {string.Join(",", granted)}"
        });

        // 11. Trusted pairing — requires an effective delegation; creates NodePairingIdentity.
        if (delegation is null || !delegation.IsEffective(DateTimeOffset.UtcNow))
        {
            stages.Add(new PipelineStageResult
            {
                Stage = "trusted-pairing", Passed = false,
                Detail = $"delegation {delegationId} absent — create it under mandate {request.MandateId} first"
            });
            return new OnboardingResult { Activated = false, Stages = stages, NodeId = nodeId, FailedAtStage = "trusted-pairing" };
        }

        var pairingId = $"PAIR-{nodeId}-{request.EdgeNodeId}";
        var pairing = new NodePairingIdentity
        {
            PairingId = pairingId,
            BankNodeId = nodeId,
            EdgeNodeId = request.EdgeNodeId,
            BankTenantId = request.TenantId,
            KoreTenantId = "korenet",
            TrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
            MandateId = request.MandateId,
            DelegationId = delegationId,
            PairingCertificate = request.CertificateThumbprint,
            AllowedOperations = granted,
            AllowedCommunicationScopes = new HashSet<string> { "ops" },
            AllowedLedgerScopes = granted.Where(c => c.Contains("ledger") || c.Contains("nostro") || c.Contains("statement")).ToHashSet(),
            AllowedSettlementScopes = granted.Where(c => c.Contains("settlement")).ToHashSet(),
            Jurisdiction = request.Jurisdiction,
            ExpiresAt = delegation.ExpiresAt
        };
        await _registries.Trust.PutAsync(pairingId, pairing, correlationId, ct);
        stages.Add(new PipelineStageResult { Stage = "trusted-pairing", Passed = true, Detail = pairingId });

        // 12. Operational connectivity — the quantum handshake.
        var handshake = await _handshake.ExecuteAsync(new HandshakeContext
        {
            CorrelationId = correlationId,
            InstitutionId = request.InstitutionId,
            Jurisdiction = request.Jurisdiction,
            TenantId = request.TenantId,
            NodeId = nodeId,
            CertificateThumbprint = request.CertificateThumbprint,
            TrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
            MandateId = request.MandateId,
            DelegationId = delegationId,
            ApNumber = request.ApNumber,
            ParticipantId = request.InstitutionId,
            RequestedOperations = granted,
            TargetCountryId = request.TargetCountryId
        }, ct);

        var connected = handshake.Result is HandshakeResult.Trusted or HandshakeResult.TrustedWithLimitations;
        // IMPORTANT: the handshake validates provisioned registry claims
        // (certificate, mandate, delegation, sovereignty, policy) — it does NOT
        // open or verify a transport session to a bank-controlled endpoint.
        // "operational-connectivity" here means institutional-trust-activated,
        // not counterpart reachability; see the transport check stage below.
        stages.Add(new PipelineStageResult
        {
            Stage = "institutional-trust",
            Passed = connected,
            Detail = $"{handshake.Result}: {handshake.Reason} (registry-claims validation; transport not probed)"
        });
        stages.Add(new PipelineStageResult
        {
            Stage = "operational-connectivity",
            Passed = connected,
            Detail = connected
                ? "institutional trust established; live counterpart transport NOT verified by this pipeline"
                : $"institutional trust not established: {handshake.Reason}"
        });

        if (connected)
        {
            stages.Add(new PipelineStageResult { Stage = "trust-activated", Passed = true });
            await _events.EmitAsync(new KsscpEvent
            {
                EventType = KrptEvents.TrustNodePaired,
                CorrelationId = correlationId,
                TimestampUtc = DateTimeOffset.UtcNow,
                Attributes = new Dictionary<string, string>
                {
                    ["nodeId"] = nodeId, ["pairingId"] = pairingId, ["institutionId"] = request.InstitutionId
                }
            }, ct);
        }

        return new OnboardingResult
        {
            Activated = connected,
            Stages = stages,
            NodeId = nodeId,
            PairingId = connected ? pairingId : null,
            FailedAtStage = connected ? null : "operational-connectivity"
        };
    }
}
