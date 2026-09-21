namespace KoreNet.Common.Krpt;

// One concrete handler per canonical AFRA trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptAfraAssetRegisterHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.ASSET.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptAfraAssetVerifyHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.ASSET.VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptAfraAssetValueHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.ASSET.VALUE";
    public override string TriggerId => Id;
}

public sealed class KrptAfraReserveHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.RESERVE";
    public override string TriggerId => Id;
}

public sealed class KrptAfraCertificateHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.CERTIFICATE";
    public override string TriggerId => Id;
}

public sealed class KrptAfraTransferHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.TRANSFER";
    public override string TriggerId => Id;
}

public sealed class KrptAfraReconcileHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptAfraDisputeHandler(KrptTriggerRegistry registry, IKrptAfraAuditSink sink)
    : KrptAfraHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AFRA.DISPUTE";
    public override string TriggerId => Id;
}
