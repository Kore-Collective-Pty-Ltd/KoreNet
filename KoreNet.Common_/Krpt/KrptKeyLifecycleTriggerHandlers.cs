namespace KoreNet.Common.Krpt;

/// <summary>
/// The four CRYPTO key-lifecycle triggers. Each is a thin identity over
/// <see cref="KrptKeyLifecycleHandlerBase"/>; the shared base carries the behaviour so that no
/// single trigger can quietly acquire its own semantics.
///
/// KRPT.CRYPTO.VERIFY and KRPT.CRYPTO.SIGNATURE_FAILURE are handled elsewhere.
/// KRPT.CRYPTO.HSM_FAILURE has no handler anywhere because nothing produces it, not because
/// OBSERVE puts it out of reach - see <see cref="KrptKeyLifecycleHandlerBase"/>.
/// </summary>
public sealed class KrptCryptoKeyCreateHandler(
    KrptTriggerRegistry registry, IKrptKeyLifecycleAuditSink auditSink)
    : KrptKeyLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CRYPTO.KEY_CREATE";

    public override string TriggerId => Id;
}

public sealed class KrptCryptoKeyRotateHandler(
    KrptTriggerRegistry registry, IKrptKeyLifecycleAuditSink auditSink)
    : KrptKeyLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CRYPTO.KEY_ROTATE";

    public override string TriggerId => Id;
}

public sealed class KrptCryptoKeyRevokeHandler(
    KrptTriggerRegistry registry, IKrptKeyLifecycleAuditSink auditSink)
    : KrptKeyLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CRYPTO.KEY_REVOKE";

    public override string TriggerId => Id;
}

public sealed class KrptCryptoSignHandler(
    KrptTriggerRegistry registry, IKrptKeyLifecycleAuditSink auditSink)
    : KrptKeyLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CRYPTO.SIGN";

    public override string TriggerId => Id;
}
