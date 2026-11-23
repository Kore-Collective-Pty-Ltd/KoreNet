using KoreNet.Sovereign.Core.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public sealed class DigitalAssetFreezePolicyEngineTests
{
    private static readonly DateTime Now = new(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc);
    private static readonly RSA ComplianceKey = RSA.Create(2048);
    private static readonly RSA CustodyKey = RSA.Create(2048);
    private readonly DigitalAssetFreezePolicyEngine _engine = new();

    [Fact]
    public void Evaluate_ValidFreezeOrderPassesInShadowMode()
    {
        var decision = _engine.Evaluate(Order(DigitalAssetControlAction.ActivateFreeze), Context());
        Assert.True(decision.Allowed);
        Assert.True(decision.WouldBlockWithdrawals);
        Assert.True(decision.ShadowModeOnly);
        Assert.Equal(64, decision.DecisionSha256.Length);
    }

    [Fact]
    public void Evaluate_RejectsUntrustedAuthorityAndInsufficientQuorum()
    {
        var untrusted = _engine.Evaluate(Order(DigitalAssetControlAction.ActivateFreeze),
            Context() with { TrustedLegalAuthorityIds = new HashSet<string>() });
        var insufficient = _engine.Evaluate(Order(DigitalAssetControlAction.ActivateFreeze) with
        {
            Approvals = [Order(DigitalAssetControlAction.ActivateFreeze).Approvals[0]]
        }, Context());
        Assert.Equal("LEGAL_AUTHORITY_UNTRUSTED", untrusted.Reason);
        Assert.Equal("APPROVAL_QUORUM_NOT_MET", insufficient.Reason);
    }

    [Fact]
    public void Evaluate_ReleaseMustReferenceActiveFreeze()
    {
        var invalid = _engine.Evaluate(Order(DigitalAssetControlAction.ReleaseFreeze, "FREEZE-OTHER"),
            Context() with { ActiveFreezeOrderId = "FREEZE-001" });
        var valid = _engine.Evaluate(Order(DigitalAssetControlAction.ReleaseFreeze, "FREEZE-001"),
            Context() with { ActiveFreezeOrderId = "FREEZE-001" });
        Assert.False(invalid.Allowed);
        Assert.True(invalid.WouldBlockWithdrawals);
        Assert.True(valid.Allowed);
        Assert.False(valid.WouldBlockWithdrawals);
    }

    [Fact]
    public void Evaluate_IsDeterministicAcrossApprovalOrder()
    {
        var first = _engine.Evaluate(Order(DigitalAssetControlAction.ActivateFreeze), Context());
        var second = _engine.Evaluate(Order(DigitalAssetControlAction.ActivateFreeze) with
        {
            Approvals = Order(DigitalAssetControlAction.ActivateFreeze).Approvals.Reverse().ToArray()
        }, Context());
        Assert.Equal(first.DecisionSha256, second.DecisionSha256);
    }

    [Fact]
    public void Evaluate_RejectsForgedApprovalSignature()
    {
        var forged = Order(DigitalAssetControlAction.ActivateFreeze);
        forged = forged with
        {
            Approvals = [forged.Approvals[0] with { SignatureBase64 = Convert.ToBase64String(new byte[256]) }, forged.Approvals[1]]
        };
        var result = _engine.Evaluate(forged, Context());
        Assert.False(result.Allowed);
        Assert.Equal("APPROVAL_SIGNATURE_INVALID", result.Reason);
    }

    [Fact]
    public void Evaluate_RejectsSelfAssertedApprovalRole()
    {
        var order = Order(DigitalAssetControlAction.ActivateFreeze);
        order = order with
        {
            Approvals = [order.Approvals[0] with { Role = "custody" }, order.Approvals[1]]
        };

        var result = _engine.Evaluate(order, Context());

        Assert.False(result.Allowed);
        Assert.Equal("APPROVER_ROLE_UNTRUSTED", result.Reason);
    }

    [Fact]
    public void Evaluate_RejectsUndefinedAction()
    {
        var unsigned = UnsignedOrder((DigitalAssetControlAction)99);
        var order = unsigned with
        {
            Approvals = [Approval("KID-COMP", "compliance", unsigned), Approval("KID-CUSTODY", "custody", unsigned)]
        };

        Assert.Throws<ArgumentException>(() => _engine.Evaluate(order, Context()));
    }

    private static DigitalAssetControlOrder Order(
        DigitalAssetControlAction action,
        string? referencedFreezeOrderId = null)
    {
        var unsigned = UnsignedOrder(action, referencedFreezeOrderId);
        return unsigned with
        {
            Approvals = [Approval("KID-COMP", "compliance", unsigned), Approval("KID-CUSTODY", "custody", unsigned)]
        };
    }

    private static DigitalAssetControlOrder UnsignedOrder(
        DigitalAssetControlAction action,
        string? referencedFreezeOrderId = null) => new()
    {
        OrderId = "FREEZE-001", Action = action, WalletKoreId = "KID-WALLET-001", AssetCode = "BTC",
        Network = "bitcoin", LegalAuthorityId = "QUANTUM_LEGAL", LegalBasis = "court-order-reference",
        IssuedAtUtc = Now.AddMinutes(-5), ExpiresAtUtc = Now.AddHours(1), RequiredApprovals = 2,
        ReferencedFreezeOrderId = referencedFreezeOrderId, Approvals = []
    };
    private static DigitalAssetControlApproval Approval(string id, string role, DigitalAssetControlOrder order)
    {
        var key = role == "compliance" ? ComplianceKey : CustodyKey;
        var signature = key.SignData(
            DigitalAssetFreezePolicyEngine.ApprovalSigningPayload(order, id, role),
            HashAlgorithmName.SHA256,
            RSASignaturePadding.Pkcs1);
        return new DigitalAssetControlApproval { ApproverKoreId = id, Role = role, SignatureBase64 = Convert.ToBase64String(signature) };
    }
    private static DigitalAssetControlContext Context() => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450", CausationId = "legal-case-001",
        EvaluatedAtUtc = Now, TrustedLegalAuthorityIds = new HashSet<string> { "QUANTUM_LEGAL" },
        ApproverPublicKeysPem = new Dictionary<string, string>
        {
            ["KID-COMP"] = ComplianceKey.ExportSubjectPublicKeyInfoPem(),
            ["KID-CUSTODY"] = CustodyKey.ExportSubjectPublicKeyInfoPem()
        },
        ApproverRoles = new Dictionary<string, string>
        {
            ["KID-COMP"] = "compliance",
            ["KID-CUSTODY"] = "custody"
        }
    };
}