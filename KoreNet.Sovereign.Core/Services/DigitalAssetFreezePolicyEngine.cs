using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Sovereign.Core.Services;

public enum DigitalAssetControlAction { ActivateFreeze, ReleaseFreeze }

public sealed record DigitalAssetControlApproval
{
    public required string ApproverKoreId { get; init; }
    public required string Role { get; init; }
    public required string SignatureBase64 { get; init; }
}

public sealed record DigitalAssetControlOrder
{
    public required string OrderId { get; init; }
    public required DigitalAssetControlAction Action { get; init; }
    public required string WalletKoreId { get; init; }
    public required string AssetCode { get; init; }
    public required string Network { get; init; }
    public required string LegalAuthorityId { get; init; }
    public required string LegalBasis { get; init; }
    public required DateTime IssuedAtUtc { get; init; }
    public required DateTime ExpiresAtUtc { get; init; }
    public required int RequiredApprovals { get; init; }
    public required IReadOnlyList<DigitalAssetControlApproval> Approvals { get; init; }
    public string? ReferencedFreezeOrderId { get; init; }
}

public sealed record DigitalAssetControlContext
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime EvaluatedAtUtc { get; init; }
    public required IReadOnlySet<string> TrustedLegalAuthorityIds { get; init; }
    public required IReadOnlyDictionary<string, string> ApproverPublicKeysPem { get; init; }
    public required IReadOnlyDictionary<string, string> ApproverRoles { get; init; }
    public string? ActiveFreezeOrderId { get; init; }
}

public sealed record DigitalAssetControlDecision
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required bool Allowed { get; init; }
    public required string Reason { get; init; }
    public required bool WouldBlockWithdrawals { get; init; }
    public required string DecisionSha256 { get; init; }
}

public sealed class DigitalAssetFreezePolicyEngine
{
    public DigitalAssetControlDecision Evaluate(DigitalAssetControlOrder order, DigitalAssetControlContext context)
    {
        ArgumentNullException.ThrowIfNull(order);
        ArgumentNullException.ThrowIfNull(context);
        Validate(order, context);
        var reason = Decide(order, context);
        var allowed = reason == "CONTROL_ORDER_VALID";
        var wouldBlock = order.Action == DigitalAssetControlAction.ActivateFreeze
            ? allowed
            : !allowed && context.ActiveFreezeOrderId is not null;
        var hash = Hash(new
        {
            context.CorrelationId, context.CausationId, context.EvaluatedAtUtc,
            order.OrderId, Action = order.Action.ToString(), order.WalletKoreId, order.AssetCode,
            order.Network, order.LegalAuthorityId, order.LegalBasis, order.IssuedAtUtc,
            order.ExpiresAtUtc, order.RequiredApprovals,
            Approvals = order.Approvals.OrderBy(item => item.ApproverKoreId, StringComparer.Ordinal)
                .Select(item => new { item.ApproverKoreId, item.Role, SignatureSha256 = Hash(item.SignatureBase64) }),
            order.ReferencedFreezeOrderId, context.ActiveFreezeOrderId, Allowed = allowed, Reason = reason
        });
        return new DigitalAssetControlDecision
        {
            EventType = "digital_asset.freeze_policy.evaluated",
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            ShadowModeOnly = true,
            Allowed = allowed,
            Reason = reason,
            WouldBlockWithdrawals = wouldBlock,
            DecisionSha256 = hash
        };
    }

    private static string Decide(DigitalAssetControlOrder order, DigitalAssetControlContext context)
    {
        if (!context.TrustedLegalAuthorityIds.Contains(order.LegalAuthorityId)) return "LEGAL_AUTHORITY_UNTRUSTED";
        if (order.IssuedAtUtc > context.EvaluatedAtUtc || order.ExpiresAtUtc <= context.EvaluatedAtUtc) return "CONTROL_ORDER_EXPIRED_OR_NOT_YET_VALID";
        if (order.Approvals.Select(item => item.ApproverKoreId).Distinct(StringComparer.Ordinal).Count() < order.RequiredApprovals)
            return "APPROVAL_QUORUM_NOT_MET";
        foreach (var approval in order.Approvals)
        {
            if (!context.ApproverRoles.TryGetValue(approval.ApproverKoreId, out var authoritativeRole) ||
                !string.Equals(authoritativeRole, approval.Role, StringComparison.Ordinal))
                return "APPROVER_ROLE_UNTRUSTED";
            if (!context.ApproverPublicKeysPem.TryGetValue(approval.ApproverKoreId, out var publicKeyPem) ||
                !VerifySignature(ApprovalSigningPayload(order, approval.ApproverKoreId, approval.Role),
                    approval.SignatureBase64, publicKeyPem))
                return "APPROVAL_SIGNATURE_INVALID";
        }
        if (!order.Approvals.Any(item => item.Role == "compliance") || !order.Approvals.Any(item => item.Role == "custody"))
            return "REQUIRED_ROLES_MISSING";
        if (order.Action == DigitalAssetControlAction.ActivateFreeze && context.ActiveFreezeOrderId is not null)
            return "WALLET_ALREADY_FROZEN";
        if (order.Action == DigitalAssetControlAction.ReleaseFreeze &&
            (context.ActiveFreezeOrderId is null || order.ReferencedFreezeOrderId != context.ActiveFreezeOrderId))
            return "FREEZE_RELEASE_REFERENCE_MISMATCH";
        return "CONTROL_ORDER_VALID";
    }

    private static void Validate(DigitalAssetControlOrder order, DigitalAssetControlContext context)
    {
        if (string.IsNullOrWhiteSpace(context.CorrelationId) || string.IsNullOrWhiteSpace(context.CausationId) ||
            context.EvaluatedAtUtc.Kind != DateTimeKind.Utc || string.IsNullOrWhiteSpace(order.OrderId) ||
            string.IsNullOrWhiteSpace(order.WalletKoreId) || string.IsNullOrWhiteSpace(order.AssetCode) ||
            string.IsNullOrWhiteSpace(order.Network) || string.IsNullOrWhiteSpace(order.LegalAuthorityId) ||
            string.IsNullOrWhiteSpace(order.LegalBasis) || order.IssuedAtUtc.Kind != DateTimeKind.Utc ||
            order.ExpiresAtUtc.Kind != DateTimeKind.Utc || order.ExpiresAtUtc <= order.IssuedAtUtc ||
            order.RequiredApprovals < 2 || order.Approvals.Count == 0 || !Enum.IsDefined(order.Action))
            throw new ArgumentException("Digital asset control order/context is invalid");
        if (order.Approvals.Any(item => string.IsNullOrWhiteSpace(item.ApproverKoreId) ||
            string.IsNullOrWhiteSpace(item.Role) || string.IsNullOrWhiteSpace(item.SignatureBase64)))
            throw new ArgumentException("Digital asset control approval evidence is invalid");
    }

    public static byte[] SigningPayload(DigitalAssetControlOrder order) => Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
    {
        order.OrderId,
        Action = order.Action.ToString(),
        order.WalletKoreId,
        order.AssetCode,
        order.Network,
        order.LegalAuthorityId,
        order.LegalBasis,
        order.IssuedAtUtc,
        order.ExpiresAtUtc,
        order.RequiredApprovals,
        order.ReferencedFreezeOrderId
    }));

    public static byte[] ApprovalSigningPayload(
        DigitalAssetControlOrder order,
        string approverKoreId,
        string role) => Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
    {
        OrderSha256 = Hash(SigningPayload(order)),
        ApproverKoreId = approverKoreId,
        Role = role
    }));

    private static bool VerifySignature(byte[] payload, string signatureBase64, string publicKeyPem)
    {
        try
        {
            using var rsa = RSA.Create();
            rsa.ImportFromPem(publicKeyPem);
            return rsa.VerifyData(payload, Convert.FromBase64String(signatureBase64), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();

    private static string Hash(byte[] value) => Convert.ToHexString(SHA256.HashData(value)).ToLowerInvariant();
}