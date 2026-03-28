using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace KoreNet.Territorial.Models
{
    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum AcquisitionPathwayType
    {
        LandPurchase,
        LongTermLease,
        BilateralTreaty,
        SpecialEconomicZone,
        CharterCityAgreement,
        DigitalJurisdictionAgreement,
        FreeTradeZoneDesignation,
        JointVentureAgreement,
        ConcessionAgreement
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum TreatyType
    {
        BilateralRecognition,
        TradeAgreement,
        TaxTreaty,
        InvestmentProtection,
        DigitalGovernance,
        JurisdictionalCooperation,
        MutualLegalAssistance,
        TerritorialConcession,
        SpecialStatusAgreement
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum RecognitionPhase
    {
        Phase1_InternalFormation,
        Phase2_LegalEntity,
        Phase3_EconomicPresence,
        Phase4_BilateralOutreach,
        Phase5_ObserverStatus,
        Phase6_LimitedRecognition,
        Phase7_BroadRecognition,
        Phase8_FullRecognition
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum RecognitionStatus
    {
        NotInitiated,
        InProgress,
        Achieved,
        Suspended,
        Revoked
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum DiplomaticPrinciple
    {
        NonMilitarization,
        HostLawSupremacy,
        VoluntaryJurisdiction,
        DigitalCitizenshipClarity,
        TransparencyObligation,
        PeacefulCoexistence,
        MutualBenefit,
        SovereignEquality,
        NonInterference,
        GoodFaith
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum ConflictResolutionMethod
    {
        HostLawPrevails,
        InternationalArbitration,
        MediationFirst,
        TreatyProvisionApplies,
        MutualConsultation,
        JudicialReview
    }

    public class AcquisitionPathway
    {
        [Required]
        public string PathwayId { get; set; } = string.Empty;

        [Required]
        public AcquisitionPathwayType PathwayType { get; set; }

        [Required]
        public string Name { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        public string TargetJurisdiction { get; set; } = string.Empty;

        public string LegalFramework { get; set; } = string.Empty;

        public List<string> Prerequisites { get; set; } = new();

        public List<string> RegulatoryRequirements { get; set; } = new();

        public string EstimatedTimeline { get; set; } = string.Empty;

        public string RiskAssessment { get; set; } = string.Empty;

        public bool RequiresHostConsent { get; set; } = true;

        public bool IsUnilateral { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class TreatyTemplate
    {
        [Required]
        public string TemplateId { get; set; } = string.Empty;

        [Required]
        public TreatyType TreatyType { get; set; }

        [Required]
        public string Title { get; set; } = string.Empty;

        public string Preamble { get; set; } = string.Empty;

        public List<TreatyArticle> Articles { get; set; } = new();

        public string CounterpartyPlaceholder { get; set; } = string.Empty;

        public string GoverningLaw { get; set; } = string.Empty;

        public string DisputeResolution { get; set; } = string.Empty;

        public string TerminationClause { get; set; } = string.Empty;

        public int DurationYears { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string Version { get; set; } = "7777.7.7";

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class TreatyArticle
    {
        [Required]
        public int ArticleNumber { get; set; }

        [Required]
        public string Title { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        public List<string> SubClauses { get; set; } = new();

        public bool IsMandatory { get; set; } = true;

        public string Notes { get; set; } = string.Empty;
    }

    public class RecognitionMilestone
    {
        [Required]
        public string MilestoneId { get; set; } = string.Empty;

        [Required]
        public RecognitionPhase Phase { get; set; }

        [Required]
        public string Title { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        public List<string> Objectives { get; set; } = new();

        public List<string> Deliverables { get; set; } = new();

        public int TargetYearOffset { get; set; }

        public int DurationMonths { get; set; }

        public RecognitionStatus Status { get; set; } = RecognitionStatus.NotInitiated;

        public double CompletionPercentage { get; set; }

        public DateTime? TargetDate { get; set; }

        public DateTime? CompletedDate { get; set; }

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RecognitionEscalationPlan
    {
        [Required]
        public string PlanId { get; set; } = string.Empty;

        public string PlanName { get; set; } = "Kore Nation 20-Year Recognition Escalation Framework";

        public int TotalDurationYears { get; set; } = 20;

        public DateTime BaselineDate { get; set; } = DateTime.UtcNow;

        public List<RecognitionMilestone> Milestones { get; set; } = new();

        public List<DiplomaticPrinciple> GoverningPrinciples { get; set; } = new();

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ConflictOfLawRule
    {
        [Required]
        public string RuleId { get; set; } = string.Empty;

        [Required]
        public string PrimaryJurisdiction { get; set; } = string.Empty;

        [Required]
        public string SecondaryJurisdiction { get; set; } = string.Empty;

        [Required]
        public ConflictResolutionMethod ResolutionMethod { get; set; }

        public string Description { get; set; } = string.Empty;

        public int PriorityOrder { get; set; }

        public bool HostLawPrevails { get; set; } = true;

        public string ApplicableTreatyId { get; set; } = string.Empty;

        public string EscalationPath { get; set; } = string.Empty;

        public DateTime EffectiveFrom { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class TerritorialValidationResult
    {
        public bool IsValid { get; set; }

        public string PathwayId { get; set; } = string.Empty;

        public List<string> Violations { get; set; } = new();

        public List<string> Warnings { get; set; } = new();

        public bool ContainsUnilateralClaim { get; set; }

        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }
}
