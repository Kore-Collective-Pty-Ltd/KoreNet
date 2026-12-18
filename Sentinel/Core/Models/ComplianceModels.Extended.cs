using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class TransactionData
{
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string DestinationCountry { get; set; } = string.Empty;
    public string OriginCountry { get; set; } = string.Empty;
    public string? OriginatorName { get; set; }
    public string? OriginatorAddress { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAddress { get; set; }
    public string? Purpose { get; set; }
    public bool IsRapidSuccession { get; set; }
    public bool IsRoundAmount { get; set; }
    public bool ConsentObtained { get; set; }
    public bool DataMinimizationApplied { get; set; }
    public string? DataProcessingPurpose { get; set; }
    public DateTime TransactionTimestamp { get; set; }
}

public class AmlScreeningResult
{
    public string Provider { get; set; } = string.Empty;
    public double RiskScore { get; set; }
    public List<string> Hits { get; set; } = new();
    public DateTime ScreeningTimestamp { get; set; }
    public string Recommendation { get; set; } = string.Empty;
    public string Details { get; set; } = string.Empty;
}

public class ComplianceCheckResult
{
    public string Framework { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public List<string> Violations { get; set; } = new();
    public DateTime CheckTimestamp { get; set; }
    public List<string> RequiredActions { get; set; } = new();
}

public class SanctionsCheckResult
{
    public string ListName { get; set; } = string.Empty;
    public bool IsHit { get; set; }
    public double MatchScore { get; set; }
    public string EntityName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public DateTime CheckTimestamp { get; set; }
    public string Details { get; set; } = string.Empty;
}

public class PEPScreeningResult
{
    public string PersonName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public bool IsPEP { get; set; }
    public string RiskLevel { get; set; } = string.Empty;
    public DateTime ScreeningTimestamp { get; set; }
    public string Details { get; set; } = string.Empty;
}

public class TravelRuleResult
{
    public bool RequiresTravelRule { get; set; }
    public bool IsCompliant { get; set; }
    public List<string> MissingFields { get; set; } = new();
    public DateTime ValidatedTimestamp { get; set; }
}

public class SuspiciousActivityReport
{
    public string TransactionId { get; set; } = string.Empty;
    public string SuspiciousActivity { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string InvolvedParties { get; set; } = string.Empty;
    public DateTime ActivityDate { get; set; }
    public string FilingInstitution { get; set; } = string.Empty;
}

public class SARFilingResult
{
    public string FilingId { get; set; } = string.Empty;
    public bool Filed { get; set; }
    public DateTime FilingTimestamp { get; set; }
    public string RegulatoryAuthority { get; set; } = string.Empty;
    public string ConfirmationNumber { get; set; } = string.Empty;
    public string Details { get; set; } = string.Empty;
}
