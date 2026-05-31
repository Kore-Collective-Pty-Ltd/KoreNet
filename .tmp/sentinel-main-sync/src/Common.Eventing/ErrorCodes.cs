namespace KoreNet.Common.Eventing;

/// <summary>
/// Canonical error taxonomy. Every failure must use one of these codes.
/// </summary>
public static class ErrorCodes
{
    // Routing errors
    public const string RoutingNoEligibleRoute = "ROUTING_NO_ELIGIBLE_ROUTE";
    public const string RoutingPolicyConflict   = "ROUTING_POLICY_CONFLICT";

    // Liquidity errors
    public const string LiquidityInsufficient   = "LIQUIDITY_INSUFFICIENT";
    public const string MintCapExceeded         = "MINT_CAP_EXCEEDED";

    // Reservation errors
    public const string ReservationConflict     = "RESERVATION_CONFLICT";

    // Finality errors
    public const string FinalityTimeout         = "FINALITY_TIMEOUT";
    public const string FinalityReorg           = "FINALITY_REORG";

    // Banking errors
    public const string BankCutoffMissed        = "BANK_CUTOFF_MISSED";

    // Bridge errors
    public const string BridgeProofInvalid      = "BRIDGE_PROOF_INVALID";

    // Reconciliation errors
    public const string ReconMismatch           = "RECON_MISMATCH";

    // Catch-all
    public const string UnhandledException      = "UNHANDLED_EXCEPTION";
}

/// <summary>
/// Service Bus topic constants.  Each component routes to the correct topic.
/// </summary>
public static class ServiceBusTopics
{
    public const string PaymentErrors        = "korenet-payment-errors";
    public const string SettlementErrors     = "korenet-settlement-errors";
    public const string ComplianceErrors     = "korenet-compliance-errors";
    public const string InfrastructureErrors = "korenet-infrastructure-errors";
    public const string VaultErrors          = "korenet-vault-errors";
}
