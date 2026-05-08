using FluentAssertions;
using KoreNet.Connectivity.Core.Domain;
using KoreNet.Connectivity.Core.Enums;
using Xunit;

namespace KoreNation.Genesis.Tests;

/// <summary>
/// Unit tests for KoreNet node and session state machines.
/// </summary>
public sealed class ConnectivityTests
{
    // ── Node state machine ────────────────────────────────────────────────────

    [Fact]
    public void Node_FullActivationPipeline_ReachesActive()
    {
        var node = new KoreNetNode
        {
            KoreId = "KID-TEST",
            DisplayName = "Test Node",
            NodeType = NodeType.SOVEREIGN,
            GenesisContextId = "CTX-TEST"
        };

        node.State.Should().Be(NodeState.UNREGISTERED);

        node.AdvanceState(NodeState.REGISTERED, "KID-CMD");
        node.AdvanceState(NodeState.CERTIFIED, "KID-CMD", certificateThumbprint: "THUMB-001");
        node.AdvanceState(NodeState.CONNECTED, "KID-CMD");
        node.AdvanceState(NodeState.AUTHENTICATED, "KID-CMD");
        node.AdvanceState(NodeState.ACTIVE, "KID-CMD");

        node.State.Should().Be(NodeState.ACTIVE);
        node.IsOperational.Should().BeTrue();
        node.CertificateThumbprint.Should().Be("THUMB-001");
        node.CertifiedAtUtc.Should().NotBeNull();
        node.ActiveSinceUtc.Should().NotBeNull();
    }

    [Fact]
    public void Node_Certified_WithoutThumbprint_Throws()
    {
        var node = new KoreNetNode
        {
            KoreId = "KID-TEST",
            DisplayName = "Test",
            NodeType = NodeType.INSTITUTIONAL,
            GenesisContextId = "CTX-TEST"
        };
        node.AdvanceState(NodeState.REGISTERED, "KID-CMD");

        var act = () => node.AdvanceState(NodeState.CERTIFIED, "KID-CMD"); // no thumbprint

        act.Should().Throw<ArgumentException>().WithMessage("*CertificateThumbprint*");
    }

    [Fact]
    public void Node_Decommissioned_IsTerminal()
    {
        var node = new KoreNetNode
        {
            KoreId = "KID-TEST",
            DisplayName = "Test",
            NodeType = NodeType.OBSERVER,
            GenesisContextId = "CTX-TEST"
        };
        node.AdvanceState(NodeState.REGISTERED, "KID-CMD");
        node.AdvanceState(NodeState.DECOMMISSIONED, "KID-CMD");

        var act = () => node.AdvanceState(NodeState.REGISTERED, "KID-CMD");

        act.Should().Throw<InvalidOperationException>(because: "DECOMMISSIONED is terminal");
    }

    [Fact]
    public void Node_SuspendedAndResumed_ReturnsToActive()
    {
        var node = new KoreNetNode
        {
            KoreId = "KID-TEST",
            DisplayName = "Test",
            NodeType = NodeType.SOVEREIGN,
            GenesisContextId = "CTX-TEST"
        };
        node.AdvanceState(NodeState.REGISTERED, "KID-CMD");
        node.AdvanceState(NodeState.CERTIFIED, "KID-CMD", certificateThumbprint: "T1");
        node.AdvanceState(NodeState.CONNECTED, "KID-CMD");
        node.AdvanceState(NodeState.AUTHENTICATED, "KID-CMD");
        node.AdvanceState(NodeState.ACTIVE, "KID-CMD");
        node.AdvanceState(NodeState.SUSPENDED, "KID-CMD");
        node.State.Should().Be(NodeState.SUSPENDED);

        // Resume from SUSPENDED → ACTIVE (via CERTIFIED)
        node.AdvanceState(NodeState.ACTIVE, "KID-CMD");
        node.State.Should().Be(NodeState.ACTIVE);
        node.IsOperational.Should().BeTrue();
    }

    // ── Session state machine ─────────────────────────────────────────────────

    [Fact]
    public void Session_FullActivation_ReachesActive()
    {
        var session = new KoreNetSession
        {
            InitiatorNodeId = "NODE-A",
            ResponderNodeId = "NODE-B",
            CorrelationId = "CORR-001"
        };

        session.State.Should().Be(SessionState.INITIATED);

        session.AdvanceState(SessionState.HANDSHAKING);
        session.AdvanceState(SessionState.ESTABLISHED);
        session.AdvanceState(SessionState.AUTHENTICATED);
        session.AdvanceState(SessionState.ACTIVE);

        session.IsActive.Should().BeTrue();
        session.ActiveSinceUtc.Should().NotBeNull();
    }

    [Fact]
    public void Session_Terminated_IsTerminal()
    {
        var session = new KoreNetSession
        {
            InitiatorNodeId = "NODE-A",
            ResponderNodeId = "NODE-B",
            CorrelationId = "CORR-002"
        };
        session.AdvanceState(SessionState.HANDSHAKING);
        session.AdvanceState(SessionState.ESTABLISHED);
        session.AdvanceState(SessionState.AUTHENTICATED);
        session.AdvanceState(SessionState.ACTIVE);
        session.AdvanceState(SessionState.TERMINATED, "Test termination");

        var act = () => session.AdvanceState(SessionState.ACTIVE);

        act.Should().Throw<InvalidOperationException>(because: "TERMINATED is terminal");
        session.TerminationReason.Should().Be("Test termination");
        session.TerminatedAtUtc.Should().NotBeNull();
    }

    // ── Corridor state machine ────────────────────────────────────────────────

    [Fact]
    public void Corridor_Activation_ReachesActive()
    {
        var corridor = new KoreNetCorridor
        {
            OriginNodeId = "NODE-A",
            DestinationNodeId = "NODE-B",
            CorridorType = "SATOSHI_SETTLEMENT",
            GenesisContextId = "CTX-TEST",
            AuthorizedByKoreId = "KID-CMD"
        };

        corridor.State.Should().Be(CorridorConnectionState.INACTIVE);

        corridor.AdvanceState(CorridorConnectionState.ACTIVATING);
        corridor.AdvanceState(CorridorConnectionState.ACTIVE);

        corridor.IsRouting.Should().BeTrue();
        corridor.ActiveSinceUtc.Should().NotBeNull();
    }

    [Fact]
    public void Corridor_Terminated_IsTerminal()
    {
        var corridor = new KoreNetCorridor
        {
            OriginNodeId = "NODE-A",
            DestinationNodeId = "NODE-B",
            CorridorType = "GOVERNANCE",
            GenesisContextId = "CTX-TEST",
            AuthorizedByKoreId = "KID-CMD"
        };
        corridor.AdvanceState(CorridorConnectionState.ACTIVATING);
        corridor.AdvanceState(CorridorConnectionState.ACTIVE);
        corridor.AdvanceState(CorridorConnectionState.TERMINATED);

        var act = () => corridor.AdvanceState(CorridorConnectionState.ACTIVE);

        act.Should().Throw<InvalidOperationException>(because: "TERMINATED is terminal");
    }
}
