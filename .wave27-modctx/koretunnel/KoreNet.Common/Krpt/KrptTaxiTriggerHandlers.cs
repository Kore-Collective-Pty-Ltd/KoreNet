namespace KoreNet.Common.Krpt;

// One concrete handler per canonical TAXI trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptTaxiDriverRegisterHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.DRIVER.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiDriverVerifyHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.DRIVER.VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiVehicleRegisterHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.VEHICLE.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiRideRequestHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.RIDE.REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiRideAcceptHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.RIDE.ACCEPT";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiRideStartHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.RIDE.START";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiRideCompleteHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.RIDE.COMPLETE";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiPaymentHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.PAYMENT";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiSettlementHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.SETTLEMENT";
    public override string TriggerId => Id;
}

public sealed class KrptTaxiDisputeHandler(KrptTriggerRegistry registry, IKrptTaxiAuditSink sink)
    : KrptTaxiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TAXI.DISPUTE";
    public override string TriggerId => Id;
}
