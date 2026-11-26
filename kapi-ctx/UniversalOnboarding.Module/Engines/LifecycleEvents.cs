using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Canonical lifecycle event catalogue (§51). Audit actions matching a
/// canonical name also emit an outbox row (audit.lifecycle_events) — the
/// durable handoff to the Service Bus publisher adapter.
/// </summary>
public static class LifecycleEvents
{
    public static readonly IReadOnlySet<string> All = new HashSet<string>
    {
        "OnboardingStarted", "TemplateSelected", "CapabilityResolved",
        "ModulesResolved", "BlueprintGenerated", "DSMGenerated",
        "DSMValidated", "DSMApproved", "ProvisioningPlanned",
        "ProvisioningStarted", "DatabaseProvisioned", "ModuleProvisioned",
        "ValidationPassed", "TrainingAssigned", "TrainingCompleted",
        "ActivationApproved", "TenantActivated", "UserActivated",
        "BankActivated", "CountryActivated", "KingdomActivated",
        "VendorActivated", "BeneficiaryActivated", "EntityActivated",
        "DriftDetected", "DriftResolved", "DriftRequiresApproval"
    };

    /// <summary>Map onboarding kind → its canonical activation event.</summary>
    public static string ActivationForKind(string kind) => kind switch
    {
        "USER" => "UserActivated",
        "BANK" => "BankActivated",
        "COUNTRY" => "CountryActivated",
        "KINGDOM" => "KingdomActivated",
        "VENDOR" => "VendorActivated",
        "BENEFICIARY" => "BeneficiaryActivated",
        "ENTITY" or "KORENATION_ENTITY" => "EntityActivated",
        _ => "TenantActivated"
    };

    public static LifecycleEventEntity ToOutbox(
        string eventType, string onboardingId, string tenantId,
        string correlationId, string payloadJson) => new()
    {
        EventType = eventType,
        OnboardingId = onboardingId ?? string.Empty,
        TenantId = tenantId ?? string.Empty,
        CorrelationId = correlationId,
        PayloadJson = payloadJson,
        PublishStatus = "pending"
    };
}
