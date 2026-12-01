using System.ComponentModel.DataAnnotations;

namespace Healthcare.Module.Models;

/// <summary>Healthcare claim submitted by a provider on behalf of a patient.</summary>
public sealed record HealthcareClaim
{
    [Required] public string ClaimId { get; init; } = string.Empty;
    [Required] public string PatientId { get; init; } = string.Empty;
    [Required] public string ProviderId { get; init; } = string.Empty;
    [Required] public string ServiceCode { get; init; } = string.Empty;
    [Required] public string ServiceDescription { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal ClaimAmount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string DiagnosisCode { get; init; } = string.Empty;
    public string Status { get; init; } = "SUBMITTED";
    public string? RejectionReason { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset SubmittedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ProcessedAt { get; init; }
    public string PostgresRef { get; init; } = string.Empty;
}

/// <summary>Sovereign healthcare provider registration.</summary>
public sealed record HealthcareProvider
{
    [Required] public string ProviderId { get; init; } = string.Empty;
    [Required] public string ProviderName { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string ProviderType { get; init; } = string.Empty; // HOSPITAL, CLINIC, PHARMACY, LAB, SPECIALIST
    [Required] public string LicenseNumber { get; init; } = string.Empty;
    public string Status { get; init; } = "PENDING_VERIFICATION";
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? VerifiedAt { get; init; }
}

/// <summary>Sovereign digital patient identity — cross-border healthcare ID.</summary>
public sealed record PatientIdentity
{
    [Required] public string PatientId { get; init; } = string.Empty;
    [Required] public string KoreIdRef { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    public string BloodType { get; init; } = string.Empty;
    public IReadOnlyList<string> Allergies { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> ChronicConditions { get; init; } = Array.Empty<string>();
    public string Status { get; init; } = "ACTIVE";
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
}
