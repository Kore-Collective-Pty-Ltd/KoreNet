namespace KoreNet.Common.Krpt;

// One concrete handler per canonical KOREUP trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptKoreUpRegisterHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpAccountCreateHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.ACCOUNT_CREATE";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpIdentityBindHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.IDENTITY_BIND";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpBalanceUpdateHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.BALANCE_UPDATE";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpPaymentHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.PAYMENT";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpPayoutHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.PAYOUT";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpRefundHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.REFUND";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpDisputeHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.DISPUTE";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpSuspendHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.SUSPEND";
    public override string TriggerId => Id;
}

public sealed class KrptKoreUpRestoreHandler(KrptTriggerRegistry registry, IKrptKoreUpAuditSink sink)
    : KrptKoreUpHandlerBase(registry, sink)
{
    public const string Id = "KRPT.KOREUP.RESTORE";
    public override string TriggerId => Id;
}
