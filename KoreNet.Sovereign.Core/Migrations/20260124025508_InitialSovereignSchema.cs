using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Sovereign.Core.Migrations
{
    /// <inheritdoc />
    public partial class InitialSovereignSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "arbitration_courts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    ChiefArbitratorId = table.Column<string>(type: "text", nullable: false),
                    ChiefArbitratorName = table.Column<string>(type: "text", nullable: false),
                    ArbitrationRules = table.Column<string>(type: "text", nullable: false),
                    ArbitrationRulesHash = table.Column<string>(type: "text", nullable: false),
                    ArbitrationRulesVersion = table.Column<int>(type: "integer", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_arbitration_courts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "audit_authorities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    ChiefAuditorId = table.Column<string>(type: "text", nullable: false),
                    ChiefAuditorName = table.Column<string>(type: "text", nullable: false),
                    HasUnrestrictedAccess = table.Column<bool>(type: "boolean", nullable: false),
                    CannotBeOverridden = table.Column<bool>(type: "boolean", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_authorities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "capital_rules",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    RuleCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RuleName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ApplicableTo = table.Column<string>(type: "text", nullable: false),
                    MinimumRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    RatioType = table.Column<string>(type: "text", nullable: false),
                    BaselReference = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SupersededDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RuleHash = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_capital_rules", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "central_banks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    SupportedCurrencies = table.Column<List<string>>(type: "text[]", nullable: false),
                    BaseInterestRate = table.Column<decimal>(type: "numeric", nullable: false),
                    ReserveRequirement = table.Column<decimal>(type: "numeric", nullable: false),
                    CapitalAdequacyMinimum = table.Column<decimal>(type: "numeric", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    GovernorId = table.Column<string>(type: "text", nullable: false),
                    GovernorName = table.Column<string>(type: "text", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_central_banks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "commonwealth_reserves",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    TotalReserveValue = table.Column<decimal>(type: "numeric", nullable: false),
                    ValuationCurrency = table.Column<string>(type: "text", nullable: false),
                    LastValuationUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MinimumReserveRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    CurrentReserveRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    LiquidityBackstopLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CustodianId = table.Column<string>(type: "text", nullable: false),
                    CustodianName = table.Column<string>(type: "text", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_commonwealth_reserves", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "correspondent_relationships",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    NetworkId = table.Column<Guid>(type: "uuid", nullable: false),
                    RelationshipCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PrincipalMemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    CorrespondentMemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    RelationshipType = table.Column<string>(type: "text", nullable: false),
                    ServicesProvided = table.Column<List<string>>(type: "text[]", nullable: false),
                    CurrenciesSupported = table.Column<List<string>>(type: "text[]", nullable: false),
                    NostroAccountNumber = table.Column<string>(type: "text", nullable: true),
                    VostroAccountNumber = table.Column<string>(type: "text", nullable: true),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TerminatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RelationshipHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_correspondent_relationships", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "custodial_trusts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    TrusteeId = table.Column<string>(type: "text", nullable: false),
                    TrusteeName = table.Column<string>(type: "text", nullable: false),
                    TrustDeed = table.Column<string>(type: "text", nullable: false),
                    TrustDeedHash = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_custodial_trusts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "oversight_appointments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DaoId = table.Column<Guid>(type: "uuid", nullable: false),
                    ProposalId = table.Column<Guid>(type: "uuid", nullable: false),
                    Position = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Authority = table.Column<string>(type: "text", nullable: false),
                    AppointeeId = table.Column<string>(type: "text", nullable: false),
                    AppointeeName = table.Column<string>(type: "text", nullable: false),
                    AppointedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TermStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TermEndUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RemovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RemovalReason = table.Column<string>(type: "text", nullable: true),
                    AppointmentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_oversight_appointments", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "payout_automation_rules",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InsuranceFundId = table.Column<Guid>(type: "uuid", nullable: false),
                    RuleCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RuleName = table.Column<string>(type: "text", nullable: false),
                    CoverageType = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AutoApprovalThreshold = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    MaxProcessingDays = table.Column<int>(type: "integer", nullable: true),
                    RequiresDualApproval = table.Column<bool>(type: "boolean", nullable: false),
                    TriggerConditions = table.Column<string>(type: "text", nullable: false),
                    PayoutCalculation = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RuleHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payout_automation_rules", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "peoples_bank_networks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    NetworkCharter = table.Column<string>(type: "text", nullable: false),
                    NetworkCharterHash = table.Column<string>(type: "text", nullable: false),
                    CharterVersion = table.Column<int>(type: "integer", nullable: false),
                    TotalNetworkAssets = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalNetworkDeposits = table.Column<decimal>(type: "numeric", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    NetworkDirectorId = table.Column<string>(type: "text", nullable: false),
                    NetworkDirectorName = table.Column<string>(type: "text", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_peoples_bank_networks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sovereign_daos",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ConstitutionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ConstitutionVersion = table.Column<int>(type: "integer", nullable: false),
                    FoundedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sovereign_daos", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sovereign_treasuries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    TotalBudget = table.Column<decimal>(type: "numeric", nullable: false),
                    AllocatedBudget = table.Column<decimal>(type: "numeric", nullable: false),
                    AvailableBudget = table.Column<decimal>(type: "numeric", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    TreasuryCeiling = table.Column<decimal>(type: "numeric", nullable: false),
                    CurrentDebt = table.Column<decimal>(type: "numeric", nullable: false),
                    DebtCeiling = table.Column<decimal>(type: "numeric", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    TreasurerSecretaryId = table.Column<string>(type: "text", nullable: false),
                    TreasurerSecretaryName = table.Column<string>(type: "text", nullable: false),
                    FiscalYearStart = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    FiscalYearEnd = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sovereign_treasuries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "standards_authorities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    DirectorId = table.Column<string>(type: "text", nullable: false),
                    DirectorName = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_standards_authorities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "systemic_insurance_funds",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    LegalEntityId = table.Column<string>(type: "text", nullable: false),
                    TotalFundValue = table.Column<decimal>(type: "numeric", nullable: false),
                    AvailableFundValue = table.Column<decimal>(type: "numeric", nullable: false),
                    CommittedFundValue = table.Column<decimal>(type: "numeric", nullable: false),
                    PaidOutValue = table.Column<decimal>(type: "numeric", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    TargetFundRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    CurrentFundRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    MinimumFundRatio = table.Column<decimal>(type: "numeric", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    DirectorId = table.Column<string>(type: "text", nullable: false),
                    DirectorName = table.Column<string>(type: "text", nullable: false),
                    EstablishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_systemic_insurance_funds", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "waterfall_executions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    WaterfallId = table.Column<Guid>(type: "uuid", nullable: false),
                    ClaimId = table.Column<Guid>(type: "uuid", nullable: true),
                    ResolutionActionId = table.Column<Guid>(type: "uuid", nullable: true),
                    ExecutionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TriggerEvent = table.Column<string>(type: "text", nullable: false),
                    TriggerEntityId = table.Column<string>(type: "text", nullable: false),
                    TriggerEntityName = table.Column<string>(type: "text", nullable: false),
                    TotalLoss = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    TotalAbsorbed = table.Column<decimal>(type: "numeric", nullable: false),
                    Shortfall = table.Column<decimal>(type: "numeric", nullable: true),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "text", nullable: false),
                    ExecutionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_waterfall_executions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "arbitration_rulings",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ArbitrationCourtId = table.Column<Guid>(type: "uuid", nullable: false),
                    DisputeId = table.Column<Guid>(type: "uuid", nullable: false),
                    RulingNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RulingType = table.Column<string>(type: "text", nullable: false),
                    IsFinal = table.Column<bool>(type: "boolean", nullable: false),
                    IsBinding = table.Column<bool>(type: "boolean", nullable: false),
                    Summary = table.Column<string>(type: "text", nullable: false),
                    FactualFindings = table.Column<string>(type: "text", nullable: false),
                    LegalAnalysis = table.Column<string>(type: "text", nullable: false),
                    Decision = table.Column<string>(type: "text", nullable: false),
                    Reasoning = table.Column<string>(type: "text", nullable: false),
                    DispositionForClaimant = table.Column<string>(type: "text", nullable: false),
                    DispositionForRespondent = table.Column<string>(type: "text", nullable: false),
                    AwardedAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    AwardedCurrency = table.Column<string>(type: "text", nullable: true),
                    CostsAllocation = table.Column<string>(type: "text", nullable: true),
                    IssuedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AppealDeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ArbitratorIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    PresidingArbitratorId = table.Column<Guid>(type: "uuid", nullable: false),
                    IsAppealed = table.Column<bool>(type: "boolean", nullable: false),
                    AppealDisputeId = table.Column<Guid>(type: "uuid", nullable: true),
                    RulingHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ArbitratorSignatures = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_arbitration_rulings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_arbitration_rulings_arbitration_courts_ArbitrationCourtId",
                        column: x => x.ArbitrationCourtId,
                        principalTable: "arbitration_courts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "arbitrators",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ArbitrationCourtId = table.Column<Guid>(type: "uuid", nullable: false),
                    ArbitratorNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PersonId = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Qualifications = table.Column<List<string>>(type: "text[]", nullable: false),
                    Specializations = table.Column<List<string>>(type: "text[]", nullable: false),
                    Languages = table.Column<List<string>>(type: "text[]", nullable: false),
                    YearsExperience = table.Column<int>(type: "integer", nullable: false),
                    Biography = table.Column<string>(type: "text", nullable: false),
                    AppointedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TermEndUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsChiefArbitrator = table.Column<bool>(type: "boolean", nullable: false),
                    DisputesAssigned = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    ArbitratorHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_arbitrators", x => x.Id);
                    table.ForeignKey(
                        name: "FK_arbitrators_arbitration_courts_ArbitrationCourtId",
                        column: x => x.ArbitrationCourtId,
                        principalTable: "arbitration_courts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "disputes",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ArbitrationCourtId = table.Column<Guid>(type: "uuid", nullable: false),
                    CaseNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ClaimSummary = table.Column<string>(type: "text", nullable: false),
                    ClaimantId = table.Column<string>(type: "text", nullable: false),
                    ClaimantName = table.Column<string>(type: "text", nullable: false),
                    ClaimantType = table.Column<string>(type: "text", nullable: false),
                    ClaimantCounselId = table.Column<string>(type: "text", nullable: true),
                    ClaimantCounselName = table.Column<string>(type: "text", nullable: true),
                    RespondentId = table.Column<string>(type: "text", nullable: false),
                    RespondentName = table.Column<string>(type: "text", nullable: false),
                    RespondentType = table.Column<string>(type: "text", nullable: false),
                    RespondentCounselId = table.Column<string>(type: "text", nullable: true),
                    RespondentCounselName = table.Column<string>(type: "text", nullable: true),
                    ClaimedAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    ClaimedCurrency = table.Column<string>(type: "text", nullable: true),
                    FiledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResponseDeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResponseReceivedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssignedArbitratorIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    PresidingArbitratorId = table.Column<Guid>(type: "uuid", nullable: true),
                    RulingId = table.Column<Guid>(type: "uuid", nullable: true),
                    SettledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SettlementTerms = table.Column<string>(type: "text", nullable: true),
                    DismissedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DismissalReason = table.Column<string>(type: "text", nullable: true),
                    DisputeHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_disputes", x => x.Id);
                    table.ForeignKey(
                        name: "FK_disputes_arbitration_courts_ArbitrationCourtId",
                        column: x => x.ArbitrationCourtId,
                        principalTable: "arbitration_courts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "audit_engagements",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    EngagementNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AuditType = table.Column<int>(type: "integer", nullable: false),
                    EngagementTitle = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AuditeeId = table.Column<string>(type: "text", nullable: false),
                    AuditeeName = table.Column<string>(type: "text", nullable: false),
                    AuditeeType = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Objectives = table.Column<string>(type: "text", nullable: false),
                    Methodology = table.Column<string>(type: "text", nullable: false),
                    PlanningStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    FieldworkStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    FieldworkEndUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReportingDeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LeadAuditorId = table.Column<string>(type: "text", nullable: false),
                    LeadAuditorName = table.Column<string>(type: "text", nullable: false),
                    ReportId = table.Column<Guid>(type: "uuid", nullable: true),
                    IsCompleted = table.Column<bool>(type: "boolean", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EngagementHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_engagements", x => x.Id);
                    table.ForeignKey(
                        name: "FK_audit_engagements_audit_authorities_AuditAuthorityId",
                        column: x => x.AuditAuthorityId,
                        principalTable: "audit_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "audit_reports",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    EngagementId = table.Column<Guid>(type: "uuid", nullable: false),
                    ReportNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Classification = table.Column<int>(type: "integer", nullable: false),
                    ExecutiveSummary = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Methodology = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Conclusions = table.Column<string>(type: "text", nullable: false),
                    Recommendations = table.Column<string>(type: "text", nullable: false),
                    Opinion = table.Column<string>(type: "text", nullable: false),
                    OpinionType = table.Column<string>(type: "text", nullable: false),
                    ReportDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    PeriodStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    PeriodEndUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SignedById = table.Column<string>(type: "text", nullable: false),
                    SignedByName = table.Column<string>(type: "text", nullable: false),
                    SignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsPublished = table.Column<bool>(type: "boolean", nullable: false),
                    PublishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PublicRepositoryReference = table.Column<string>(type: "text", nullable: true),
                    ReportHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    SignatureHash = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_reports", x => x.Id);
                    table.ForeignKey(
                        name: "FK_audit_reports_audit_authorities_AuditAuthorityId",
                        column: x => x.AuditAuthorityId,
                        principalTable: "audit_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "forensic_investigations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    InvestigationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Allegations = table.Column<string>(type: "text", nullable: false),
                    SubjectId = table.Column<string>(type: "text", nullable: false),
                    SubjectName = table.Column<string>(type: "text", nullable: false),
                    SubjectType = table.Column<string>(type: "text", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    InitiatedBy = table.Column<string>(type: "text", nullable: false),
                    InitiationReason = table.Column<string>(type: "text", nullable: false),
                    LeadInvestigatorId = table.Column<string>(type: "text", nullable: false),
                    LeadInvestigatorName = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: true),
                    Conclusions = table.Column<string>(type: "text", nullable: true),
                    Recommendations = table.Column<string>(type: "text", nullable: true),
                    IsCompleted = table.Column<bool>(type: "boolean", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ReferredToLaw = table.Column<bool>(type: "boolean", nullable: false),
                    LawEnforcementReference = table.Column<string>(type: "text", nullable: true),
                    ReferredAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InvestigationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_forensic_investigations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_forensic_investigations_audit_authorities_AuditAuthorityId",
                        column: x => x.AuditAuthorityId,
                        principalTable: "audit_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "governance_audits",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    InstitutionId = table.Column<string>(type: "text", nullable: false),
                    InstitutionName = table.Column<string>(type: "text", nullable: false),
                    InstitutionType = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Objectives = table.Column<string>(type: "text", nullable: false),
                    AuditPeriodStart = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditPeriodEnd = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    OverallAssessment = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Recommendations = table.Column<string>(type: "text", nullable: false),
                    IsCompleted = table.Column<bool>(type: "boolean", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ReportId = table.Column<Guid>(type: "uuid", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_governance_audits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_governance_audits_audit_authorities_AuditAuthorityId",
                        column: x => x.AuditAuthorityId,
                        principalTable: "audit_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "licenses",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    LicenseeId = table.Column<string>(type: "text", nullable: false),
                    LicenseeName = table.Column<string>(type: "text", nullable: false),
                    LicenseeLegalEntityId = table.Column<string>(type: "text", nullable: false),
                    LicenseeJurisdiction = table.Column<string>(type: "text", nullable: false),
                    AuthorizedActivities = table.Column<List<string>>(type: "text[]", nullable: false),
                    Restrictions = table.Column<List<string>>(type: "text[]", nullable: false),
                    MinimumCapital = table.Column<decimal>(type: "numeric", nullable: true),
                    MaximumExposure = table.Column<decimal>(type: "numeric", nullable: true),
                    ApplicationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    GrantedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspendedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    RevocationReason = table.Column<string>(type: "text", nullable: true),
                    LicenseHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_licenses", x => x.Id);
                    table.ForeignKey(
                        name: "FK_licenses_central_banks_CentralBankId",
                        column: x => x.CentralBankId,
                        principalTable: "central_banks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "lolr_facilities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BorrowerId = table.Column<string>(type: "text", nullable: false),
                    BorrowerName = table.Column<string>(type: "text", nullable: false),
                    FacilityAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    DrawnAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    InterestRate = table.Column<decimal>(type: "numeric", nullable: false),
                    PenaltyRate = table.Column<decimal>(type: "numeric", nullable: false),
                    CollateralDescription = table.Column<string>(type: "text", nullable: false),
                    CollateralValue = table.Column<decimal>(type: "numeric", nullable: false),
                    HaircutPercentage = table.Column<decimal>(type: "numeric", nullable: false),
                    GrantedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MaturityDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RepaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsEmergency = table.Column<bool>(type: "boolean", nullable: false),
                    Justification = table.Column<string>(type: "text", nullable: false),
                    FacilityHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_lolr_facilities", x => x.Id);
                    table.ForeignKey(
                        name: "FK_lolr_facilities_central_banks_CentralBankId",
                        column: x => x.CentralBankId,
                        principalTable: "central_banks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "monetary_policy_decisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    DecisionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PolicyType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Rationale = table.Column<string>(type: "text", nullable: false),
                    PreviousRate = table.Column<decimal>(type: "numeric", nullable: true),
                    NewRate = table.Column<decimal>(type: "numeric", nullable: true),
                    RateType = table.Column<string>(type: "text", nullable: true),
                    DecisionDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    VotingMembers = table.Column<List<string>>(type: "text[]", nullable: false),
                    VotesInFavor = table.Column<int>(type: "integer", nullable: false),
                    VotesAgainst = table.Column<int>(type: "integer", nullable: false),
                    Abstentions = table.Column<int>(type: "integer", nullable: false),
                    DecisionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_monetary_policy_decisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_monetary_policy_decisions_central_banks_CentralBankId",
                        column: x => x.CentralBankId,
                        principalTable: "central_banks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "resolution_actions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: false),
                    ActionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ActionType = table.Column<int>(type: "integer", nullable: false),
                    TargetEntityId = table.Column<string>(type: "text", nullable: false),
                    TargetEntityName = table.Column<string>(type: "text", nullable: false),
                    TriggerEvent = table.Column<string>(type: "text", nullable: false),
                    Justification = table.Column<string>(type: "text", nullable: false),
                    ResolutionPlan = table.Column<string>(type: "text", nullable: false),
                    EstimatedLoss = table.Column<decimal>(type: "numeric", nullable: true),
                    RecoveryEstimate = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionAuthorityId = table.Column<string>(type: "text", nullable: false),
                    ResolutionAuthorityName = table.Column<string>(type: "text", nullable: false),
                    ActionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_resolution_actions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_resolution_actions_central_banks_CentralBankId",
                        column: x => x.CentralBankId,
                        principalTable: "central_banks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "supervisory_actions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CentralBankId = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: true),
                    ActionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ActionType = table.Column<int>(type: "integer", nullable: false),
                    TargetEntityId = table.Column<string>(type: "text", nullable: false),
                    TargetEntityName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    RequiredActions = table.Column<string>(type: "text", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    DeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SupervisorId = table.Column<string>(type: "text", nullable: false),
                    SupervisorName = table.Column<string>(type: "text", nullable: false),
                    IsCompliant = table.Column<bool>(type: "boolean", nullable: false),
                    ComplianceEvidence = table.Column<string>(type: "text", nullable: true),
                    ActionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_supervisory_actions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_supervisory_actions_central_banks_CentralBankId",
                        column: x => x.CentralBankId,
                        principalTable: "central_banks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "liquidity_backstop_drawdowns",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ReserveId = table.Column<Guid>(type: "uuid", nullable: false),
                    DrawdownNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RequestorId = table.Column<string>(type: "text", nullable: false),
                    RequestorName = table.Column<string>(type: "text", nullable: false),
                    RequestedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    ApprovedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    DisbursedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    Justification = table.Column<string>(type: "text", nullable: false),
                    RequestedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DisbursedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RepaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    RejectionReason = table.Column<string>(type: "text", nullable: true),
                    RepaidAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    InterestPaid = table.Column<decimal>(type: "numeric", nullable: true),
                    IsEmergency = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresDaoApproval = table.Column<bool>(type: "boolean", nullable: false),
                    DaoProposalId = table.Column<Guid>(type: "uuid", nullable: true),
                    DrawdownHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_liquidity_backstop_drawdowns", x => x.Id);
                    table.ForeignKey(
                        name: "FK_liquidity_backstop_drawdowns_commonwealth_reserves_ReserveId",
                        column: x => x.ReserveId,
                        principalTable: "commonwealth_reserves",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "proof_of_reserves",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ReserveId = table.Column<Guid>(type: "uuid", nullable: false),
                    AttestationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    TotalAssetsValue = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalLiabilitiesValue = table.Column<decimal>(type: "numeric", nullable: false),
                    NetReserveValue = table.Column<decimal>(type: "numeric", nullable: false),
                    ValuationCurrency = table.Column<string>(type: "text", nullable: false),
                    AttestationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CutoffDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditorId = table.Column<string>(type: "text", nullable: false),
                    AuditorName = table.Column<string>(type: "text", nullable: false),
                    AuditorLicense = table.Column<string>(type: "text", nullable: false),
                    Methodology = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Discrepancies = table.Column<string>(type: "text", nullable: true),
                    MerkleRoot = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    AttestationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    AuditorSignature = table.Column<string>(type: "text", nullable: false),
                    IsPublished = table.Column<bool>(type: "boolean", nullable: false),
                    PublishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PublicRepositoryReference = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_proof_of_reserves", x => x.Id);
                    table.ForeignKey(
                        name: "FK_proof_of_reserves_commonwealth_reserves_ReserveId",
                        column: x => x.ReserveId,
                        principalTable: "commonwealth_reserves",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reserve_assets",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ReserveId = table.Column<Guid>(type: "uuid", nullable: false),
                    AssetCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AssetName = table.Column<string>(type: "text", nullable: false),
                    AssetType = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Quantity = table.Column<decimal>(type: "numeric", nullable: false),
                    Unit = table.Column<string>(type: "text", nullable: false),
                    UnitValue = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalValue = table.Column<decimal>(type: "numeric", nullable: false),
                    ValuationCurrency = table.Column<string>(type: "text", nullable: false),
                    Isin = table.Column<string>(type: "text", nullable: true),
                    Cusip = table.Column<string>(type: "text", nullable: true),
                    BlockchainAddress = table.Column<string>(type: "text", nullable: true),
                    BlockchainNetwork = table.Column<string>(type: "text", nullable: true),
                    CustodianId = table.Column<string>(type: "text", nullable: false),
                    CustodianName = table.Column<string>(type: "text", nullable: false),
                    CustodianAccountReference = table.Column<string>(type: "text", nullable: false),
                    Location = table.Column<string>(type: "text", nullable: false),
                    Jurisdiction = table.Column<string>(type: "text", nullable: false),
                    AcquiredAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AcquisitionCost = table.Column<decimal>(type: "numeric", nullable: false),
                    AcquisitionCurrency = table.Column<string>(type: "text", nullable: false),
                    LastValuationUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValuationSource = table.Column<string>(type: "text", nullable: false),
                    IsEncumbered = table.Column<bool>(type: "boolean", nullable: false),
                    EncumbranceDetails = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    DisposedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DisposalReason = table.Column<string>(type: "text", nullable: true),
                    AssetHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reserve_assets", x => x.Id);
                    table.ForeignKey(
                        name: "FK_reserve_assets_commonwealth_reserves_ReserveId",
                        column: x => x.ReserveId,
                        principalTable: "commonwealth_reserves",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reserve_rebalancings",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ReserveId = table.Column<Guid>(type: "uuid", nullable: false),
                    RebalancingNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Reason = table.Column<string>(type: "text", nullable: false),
                    Strategy = table.Column<string>(type: "text", nullable: false),
                    PlannedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TotalValueBefore = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalValueAfter = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    ExecutedBy = table.Column<string>(type: "text", nullable: false),
                    RebalancingHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reserve_rebalancings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_reserve_rebalancings_commonwealth_reserves_ReserveId",
                        column: x => x.ReserveId,
                        principalTable: "commonwealth_reserves",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "beneficial_ownerships",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CustodialTrustId = table.Column<Guid>(type: "uuid", nullable: false),
                    TitleRegistrationId = table.Column<Guid>(type: "uuid", nullable: true),
                    OwnershipNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    AssetDescription = table.Column<string>(type: "text", nullable: false),
                    LegalOwnerId = table.Column<string>(type: "text", nullable: false),
                    LegalOwnerName = table.Column<string>(type: "text", nullable: false),
                    BeneficialOwnerId = table.Column<string>(type: "text", nullable: false),
                    BeneficialOwnerName = table.Column<string>(type: "text", nullable: false),
                    BeneficialOwnerType = table.Column<string>(type: "text", nullable: false),
                    BeneficialOwnerJurisdiction = table.Column<string>(type: "text", nullable: false),
                    OwnershipPercentage = table.Column<decimal>(type: "numeric", nullable: false),
                    OwnershipBasis = table.Column<string>(type: "text", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TerminationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsUltimate = table.Column<bool>(type: "boolean", nullable: false),
                    ParentOwnershipId = table.Column<Guid>(type: "uuid", nullable: true),
                    KycReference = table.Column<string>(type: "text", nullable: true),
                    KycVerifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    OwnershipHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_beneficial_ownerships", x => x.Id);
                    table.ForeignKey(
                        name: "FK_beneficial_ownerships_custodial_trusts_CustodialTrustId",
                        column: x => x.CustodialTrustId,
                        principalTable: "custodial_trusts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "rehypothecation_controls",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CustodialTrustId = table.Column<Guid>(type: "uuid", nullable: false),
                    TitleRegistrationId = table.Column<Guid>(type: "uuid", nullable: true),
                    ControlNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    AssetDescription = table.Column<string>(type: "text", nullable: false),
                    OwnerId = table.Column<string>(type: "text", nullable: false),
                    OwnerName = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    RehypothecationAllowed = table.Column<bool>(type: "boolean", nullable: false),
                    RehypothecationLimit = table.Column<decimal>(type: "numeric", nullable: true),
                    RehypothecationCurrency = table.Column<string>(type: "text", nullable: true),
                    CurrentRehypothecatedAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    ConsentReference = table.Column<string>(type: "text", nullable: true),
                    ConsentDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ConsentedBy = table.Column<string>(type: "text", nullable: true),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    ControlHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_rehypothecation_controls", x => x.Id);
                    table.ForeignKey(
                        name: "FK_rehypothecation_controls_custodial_trusts_CustodialTrustId",
                        column: x => x.CustodialTrustId,
                        principalTable: "custodial_trusts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "title_registrations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CustodialTrustId = table.Column<Guid>(type: "uuid", nullable: false),
                    TitleNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TitleType = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    AssetDescription = table.Column<string>(type: "text", nullable: false),
                    AssetType = table.Column<string>(type: "text", nullable: false),
                    AssetValue = table.Column<decimal>(type: "numeric", nullable: true),
                    ValuationCurrency = table.Column<string>(type: "text", nullable: true),
                    ValuationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LegalOwnerId = table.Column<string>(type: "text", nullable: false),
                    LegalOwnerName = table.Column<string>(type: "text", nullable: false),
                    LegalOwnerJurisdiction = table.Column<string>(type: "text", nullable: false),
                    PreviousOwnerId = table.Column<string>(type: "text", nullable: true),
                    PreviousOwnerName = table.Column<string>(type: "text", nullable: true),
                    RegistrationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TransferDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsEncumbered = table.Column<bool>(type: "boolean", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CancelledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CancellationReason = table.Column<string>(type: "text", nullable: true),
                    TitleHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousTitleHash = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_title_registrations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_title_registrations_custodial_trusts_CustodialTrustId",
                        column: x => x.CustodialTrustId,
                        principalTable: "custodial_trusts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "vault_attestations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CustodialTrustId = table.Column<Guid>(type: "uuid", nullable: false),
                    AttestationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "text", nullable: false),
                    VaultName = table.Column<string>(type: "text", nullable: false),
                    VaultType = table.Column<string>(type: "text", nullable: false),
                    CustodianId = table.Column<string>(type: "text", nullable: false),
                    CustodianName = table.Column<string>(type: "text", nullable: false),
                    TotalAssetsValue = table.Column<decimal>(type: "numeric", nullable: false),
                    ValuationCurrency = table.Column<string>(type: "text", nullable: false),
                    AttestationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CutoffDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AttestorId = table.Column<string>(type: "text", nullable: false),
                    AttestorName = table.Column<string>(type: "text", nullable: false),
                    AttestorRole = table.Column<string>(type: "text", nullable: false),
                    Methodology = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    HasDiscrepancies = table.Column<bool>(type: "boolean", nullable: false),
                    DiscrepancyDetails = table.Column<string>(type: "text", nullable: true),
                    MerkleRoot = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    AttestationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    AttestorSignature = table.Column<string>(type: "text", nullable: false),
                    IsPublished = table.Column<bool>(type: "boolean", nullable: false),
                    PublishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_attestations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_vault_attestations_custodial_trusts_CustodialTrustId",
                        column: x => x.CustodialTrustId,
                        principalTable: "custodial_trusts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "network_agreements",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    NetworkId = table.Column<Guid>(type: "uuid", nullable: false),
                    AgreementNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AgreementType = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    PartyMemberIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    Terms = table.Column<string>(type: "text", nullable: false),
                    TermsHash = table.Column<string>(type: "text", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    TerminatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TerminationReason = table.Column<string>(type: "text", nullable: true),
                    AgreementHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_network_agreements", x => x.Id);
                    table.ForeignKey(
                        name: "FK_network_agreements_peoples_bank_networks_NetworkId",
                        column: x => x.NetworkId,
                        principalTable: "peoples_bank_networks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "network_members",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    NetworkId = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    MemberType = table.Column<int>(type: "integer", nullable: false),
                    InstitutionId = table.Column<string>(type: "text", nullable: false),
                    InstitutionName = table.Column<string>(type: "text", nullable: false),
                    InstitutionType = table.Column<string>(type: "text", nullable: false),
                    SwiftCode = table.Column<string>(type: "text", nullable: false),
                    Bic = table.Column<string>(type: "text", nullable: true),
                    Jurisdiction = table.Column<string>(type: "text", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: true),
                    LicenseNumber = table.Column<string>(type: "text", nullable: false),
                    TotalAssets = table.Column<decimal>(type: "numeric", nullable: true),
                    TotalDeposits = table.Column<decimal>(type: "numeric", nullable: true),
                    AssetCurrency = table.Column<string>(type: "text", nullable: true),
                    ServicesProvided = table.Column<List<string>>(type: "text[]", nullable: false),
                    CurrenciesSupported = table.Column<List<string>>(type: "text[]", nullable: false),
                    JoinedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    TerminatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TerminationReason = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    MemberHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_network_members", x => x.Id);
                    table.ForeignKey(
                        name: "FK_network_members_peoples_bank_networks_NetworkId",
                        column: x => x.NetworkId,
                        principalTable: "peoples_bank_networks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "network_services",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    NetworkId = table.Column<Guid>(type: "uuid", nullable: false),
                    ServiceCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ServiceName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ServiceType = table.Column<string>(type: "text", nullable: false),
                    SupportedCurrencies = table.Column<List<string>>(type: "text[]", nullable: false),
                    SupportedCountries = table.Column<List<string>>(type: "text[]", nullable: false),
                    MinimumAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    MaximumAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    AmountCurrency = table.Column<string>(type: "text", nullable: true),
                    FeeStructure = table.Column<string>(type: "text", nullable: true),
                    FlatFee = table.Column<decimal>(type: "numeric", nullable: true),
                    PercentageFee = table.Column<decimal>(type: "numeric", nullable: true),
                    ProcessingTime = table.Column<string>(type: "text", nullable: true),
                    CutoffTime = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    ServiceHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_network_services", x => x.Id);
                    table.ForeignKey(
                        name: "FK_network_services_peoples_bank_networks_NetworkId",
                        column: x => x.NetworkId,
                        principalTable: "peoples_bank_networks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "network_settlements",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    NetworkId = table.Column<Guid>(type: "uuid", nullable: false),
                    SettlementNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SettlementType = table.Column<string>(type: "text", nullable: false),
                    SettlementCycle = table.Column<string>(type: "text", nullable: false),
                    SettlementDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CutoffDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TotalGrossValue = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalNetValue = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    SettlementStatus = table.Column<string>(type: "text", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    FailedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    FailureReason = table.Column<string>(type: "text", nullable: true),
                    SettlementHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_network_settlements", x => x.Id);
                    table.ForeignKey(
                        name: "FK_network_settlements_peoples_bank_networks_NetworkId",
                        column: x => x.NetworkId,
                        principalTable: "peoples_bank_networks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "chambers",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DaoId = table.Column<Guid>(type: "uuid", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    TotalSeats = table.Column<int>(type: "integer", nullable: false),
                    QuorumThreshold = table.Column<int>(type: "integer", nullable: false),
                    SuperMajorityThreshold = table.Column<decimal>(type: "numeric", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_chambers", x => x.Id);
                    table.ForeignKey(
                        name: "FK_chambers_sovereign_daos_DaoId",
                        column: x => x.DaoId,
                        principalTable: "sovereign_daos",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "constitutional_events",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DaoId = table.Column<Guid>(type: "uuid", nullable: false),
                    EventNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<int>(type: "integer", nullable: false),
                    ViolatedInvariant = table.Column<int>(type: "integer", nullable: true),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Evidence = table.Column<string>(type: "text", nullable: false),
                    EvidenceHash = table.Column<string>(type: "text", nullable: false),
                    DetectedBy = table.Column<string>(type: "text", nullable: false),
                    DetectedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Resolution = table.Column<string>(type: "text", nullable: true),
                    ResolvedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolvedBy = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresEmergencyAction = table.Column<bool>(type: "boolean", nullable: false),
                    EventHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousEventHash = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_constitutional_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_constitutional_events_sovereign_daos_DaoId",
                        column: x => x.DaoId,
                        principalTable: "sovereign_daos",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "emergency_frameworks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DaoId = table.Column<Guid>(type: "uuid", nullable: false),
                    FrameworkName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    TriggerConditions = table.Column<List<string>>(type: "text[]", nullable: false),
                    AuthorizedActions = table.Column<List<string>>(type: "text[]", nullable: false),
                    RequiredApprovers = table.Column<List<string>>(type: "text[]", nullable: false),
                    MaxDurationDays = table.Column<int>(type: "integer", nullable: false),
                    RequiresChamberRatification = table.Column<bool>(type: "boolean", nullable: false),
                    RatificationDeadlineDays = table.Column<int>(type: "integer", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    ActivatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ActivatedBy = table.Column<string>(type: "text", nullable: true),
                    ActivationReason = table.Column<string>(type: "text", nullable: true),
                    DeactivatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_emergency_frameworks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_emergency_frameworks_sovereign_daos_DaoId",
                        column: x => x.DaoId,
                        principalTable: "sovereign_daos",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "governance_proposals",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DaoId = table.Column<Guid>(type: "uuid", nullable: false),
                    ProposalNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Title = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    FullText = table.Column<string>(type: "text", nullable: false),
                    ProposalHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ActionType = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    SponsorId = table.Column<Guid>(type: "uuid", nullable: false),
                    SponsorName = table.Column<string>(type: "text", nullable: false),
                    CoSponsorIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    RequiresKingdomApproval = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresCountryApproval = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresSuperMajority = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresUnanimity = table.Column<bool>(type: "boolean", nullable: false),
                    SubmittedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    DeliberationStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VotingStartUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VotingEndUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EnactedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiresAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VetoedBy = table.Column<string>(type: "text", nullable: true),
                    VetoReason = table.Column<string>(type: "text", nullable: true),
                    VetoedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_governance_proposals", x => x.Id);
                    table.ForeignKey(
                        name: "FK_governance_proposals_sovereign_daos_DaoId",
                        column: x => x.DaoId,
                        principalTable: "sovereign_daos",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "budgets",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryId = table.Column<Guid>(type: "uuid", nullable: false),
                    BudgetCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BudgetName = table.Column<string>(type: "text", nullable: false),
                    Category = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AllocatedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    SpentAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    CommittedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    FiscalYearStart = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    FiscalYearEnd = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ApprovedByProposalId = table.Column<Guid>(type: "uuid", nullable: true),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsFrozen = table.Column<bool>(type: "boolean", nullable: false),
                    FreezeReason = table.Column<string>(type: "text", nullable: true),
                    BudgetHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_budgets", x => x.Id);
                    table.ForeignKey(
                        name: "FK_budgets_sovereign_treasuries_TreasuryId",
                        column: x => x.TreasuryId,
                        principalTable: "sovereign_treasuries",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reserve_allocations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryId = table.Column<Guid>(type: "uuid", nullable: false),
                    AllocationCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AllocatedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    UtilizedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    DestinationEntityId = table.Column<string>(type: "text", nullable: false),
                    DestinationEntityName = table.Column<string>(type: "text", nullable: false),
                    AllocatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ApprovedByProposalId = table.Column<Guid>(type: "uuid", nullable: true),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsRevoked = table.Column<bool>(type: "boolean", nullable: false),
                    RevocationReason = table.Column<string>(type: "text", nullable: true),
                    AllocationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reserve_allocations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_reserve_allocations_sovereign_treasuries_TreasuryId",
                        column: x => x.TreasuryId,
                        principalTable: "sovereign_treasuries",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sovereign_guarantees",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryId = table.Column<Guid>(type: "uuid", nullable: false),
                    GuaranteeNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryId = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryName = table.Column<string>(type: "text", nullable: false),
                    ObligorId = table.Column<string>(type: "text", nullable: false),
                    ObligorName = table.Column<string>(type: "text", nullable: false),
                    GuaranteeAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    MaximumLiability = table.Column<decimal>(type: "numeric", nullable: true),
                    CoveragePercentage = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    UnderlyingObligation = table.Column<string>(type: "text", nullable: false),
                    UnderlyingObligationReference = table.Column<string>(type: "text", nullable: true),
                    IssuedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsCalled = table.Column<bool>(type: "boolean", nullable: false),
                    CalledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CalledAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    PaidAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    PaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ApprovedByProposalId = table.Column<Guid>(type: "uuid", nullable: true),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    GuaranteeHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sovereign_guarantees", x => x.Id);
                    table.ForeignKey(
                        name: "FK_sovereign_guarantees_sovereign_treasuries_TreasuryId",
                        column: x => x.TreasuryId,
                        principalTable: "sovereign_treasuries",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "treasury_transactions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryId = table.Column<Guid>(type: "uuid", nullable: false),
                    BudgetId = table.Column<Guid>(type: "uuid", nullable: true),
                    TransactionReference = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransactionType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    CounterpartyId = table.Column<string>(type: "text", nullable: false),
                    CounterpartyName = table.Column<string>(type: "text", nullable: false),
                    TransactionDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValueDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuthorizedBy = table.Column<string>(type: "text", nullable: false),
                    ExecutedBy = table.Column<string>(type: "text", nullable: false),
                    TransactionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousTransactionHash = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_transactions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_transactions_sovereign_treasuries_TreasuryId",
                        column: x => x.TreasuryId,
                        principalTable: "sovereign_treasuries",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "auditor_accreditations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardsAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    AccreditationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AuditorId = table.Column<string>(type: "text", nullable: false),
                    AuditorName = table.Column<string>(type: "text", nullable: false),
                    AuditorType = table.Column<string>(type: "text", nullable: false),
                    Organization = table.Column<string>(type: "text", nullable: false),
                    AccreditedForStandards = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    Qualifications = table.Column<List<string>>(type: "text[]", nullable: false),
                    Competencies = table.Column<List<string>>(type: "text[]", nullable: false),
                    ApplicationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AccreditedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    RevokedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevocationReason = table.Column<string>(type: "text", nullable: true),
                    AccreditationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_auditor_accreditations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_auditor_accreditations_standards_authorities_StandardsAutho~",
                        column: x => x.StandardsAuthorityId,
                        principalTable: "standards_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "certifications",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardsAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardId = table.Column<Guid>(type: "uuid", nullable: false),
                    CertificationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    CertifiedEntityId = table.Column<string>(type: "text", nullable: false),
                    CertifiedEntityName = table.Column<string>(type: "text", nullable: false),
                    CertifiedEntityType = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    ApplicationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AssessmentDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CertificationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssessmentId = table.Column<Guid>(type: "uuid", nullable: true),
                    AssessorId = table.Column<string>(type: "text", nullable: false),
                    AssessorName = table.Column<string>(type: "text", nullable: false),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    RevokedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevocationReason = table.Column<string>(type: "text", nullable: true),
                    CertificationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_certifications", x => x.Id);
                    table.ForeignKey(
                        name: "FK_certifications_standards_authorities_StandardsAuthorityId",
                        column: x => x.StandardsAuthorityId,
                        principalTable: "standards_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "conformity_assessments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardsAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardId = table.Column<Guid>(type: "uuid", nullable: false),
                    CertificationId = table.Column<Guid>(type: "uuid", nullable: true),
                    AssessmentNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AssessedEntityId = table.Column<string>(type: "text", nullable: false),
                    AssessedEntityName = table.Column<string>(type: "text", nullable: false),
                    AssessorId = table.Column<string>(type: "text", nullable: false),
                    AssessorName = table.Column<string>(type: "text", nullable: false),
                    AssessorAccreditationId = table.Column<Guid>(type: "uuid", nullable: true),
                    AssessmentDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Methodology = table.Column<string>(type: "text", nullable: false),
                    OverallConclusion = table.Column<string>(type: "text", nullable: false),
                    IsConformant = table.Column<bool>(type: "boolean", nullable: false),
                    NonConformities = table.Column<List<string>>(type: "text[]", nullable: false),
                    Observations = table.Column<List<string>>(type: "text[]", nullable: false),
                    AssessmentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_conformity_assessments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_conformity_assessments_standards_authorities_StandardsAutho~",
                        column: x => x.StandardsAuthorityId,
                        principalTable: "standards_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "standards",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardsAuthorityId = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    StandardName = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Version = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Scope = table.Column<string>(type: "text", nullable: false),
                    Objectives = table.Column<string>(type: "text", nullable: false),
                    FullText = table.Column<string>(type: "text", nullable: false),
                    TextHash = table.Column<string>(type: "text", nullable: false),
                    ExternalReference = table.Column<string>(type: "text", nullable: true),
                    IsoReference = table.Column<string>(type: "text", nullable: true),
                    BaselReference = table.Column<string>(type: "text", nullable: true),
                    PublishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SupersededDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SupersededById = table.Column<Guid>(type: "uuid", nullable: true),
                    IsMandatory = table.Column<bool>(type: "boolean", nullable: false),
                    ApplicableTo = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    StandardHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_standards", x => x.Id);
                    table.ForeignKey(
                        name: "FK_standards_standards_authorities_StandardsAuthorityId",
                        column: x => x.StandardsAuthorityId,
                        principalTable: "standards_authorities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "default_waterfalls",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InsuranceFundId = table.Column<Guid>(type: "uuid", nullable: false),
                    WaterfallCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    WaterfallName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ApplicableTo = table.Column<string>(type: "text", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SupersededDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    WaterfallHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_default_waterfalls", x => x.Id);
                    table.ForeignKey(
                        name: "FK_default_waterfalls_systemic_insurance_funds_InsuranceFundId",
                        column: x => x.InsuranceFundId,
                        principalTable: "systemic_insurance_funds",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "insurance_claims",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InsuranceFundId = table.Column<Guid>(type: "uuid", nullable: false),
                    CoverageId = table.Column<Guid>(type: "uuid", nullable: false),
                    ClaimNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ClaimantId = table.Column<string>(type: "text", nullable: false),
                    ClaimantName = table.Column<string>(type: "text", nullable: false),
                    ClaimantType = table.Column<string>(type: "text", nullable: false),
                    CoverageType = table.Column<int>(type: "integer", nullable: false),
                    EventDescription = table.Column<string>(type: "text", nullable: false),
                    EventDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ClaimedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    ApprovedAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    PaidAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ClaimStatus = table.Column<string>(type: "text", nullable: false),
                    FiledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssessedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RejectedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssessorId = table.Column<string>(type: "text", nullable: true),
                    AssessorName = table.Column<string>(type: "text", nullable: true),
                    AssessmentNotes = table.Column<string>(type: "text", nullable: true),
                    RejectionReason = table.Column<string>(type: "text", nullable: true),
                    WaterfallId = table.Column<Guid>(type: "uuid", nullable: true),
                    ClaimHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_insurance_claims", x => x.Id);
                    table.ForeignKey(
                        name: "FK_insurance_claims_systemic_insurance_funds_InsuranceFundId",
                        column: x => x.InsuranceFundId,
                        principalTable: "systemic_insurance_funds",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "insurance_contributions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InsuranceFundId = table.Column<Guid>(type: "uuid", nullable: false),
                    ContributionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ContributorId = table.Column<string>(type: "text", nullable: false),
                    ContributorName = table.Column<string>(type: "text", nullable: false),
                    ContributorType = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ContributionType = table.Column<string>(type: "text", nullable: false),
                    ContributionPeriod = table.Column<string>(type: "text", nullable: false),
                    RiskBasedPremium = table.Column<decimal>(type: "numeric", nullable: true),
                    FlatPremium = table.Column<decimal>(type: "numeric", nullable: true),
                    RiskCategory = table.Column<string>(type: "text", nullable: true),
                    DueDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    PaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsPaid = table.Column<bool>(type: "boolean", nullable: false),
                    PaymentReference = table.Column<string>(type: "text", nullable: true),
                    ContributionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_insurance_contributions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_insurance_contributions_systemic_insurance_funds_InsuranceF~",
                        column: x => x.InsuranceFundId,
                        principalTable: "systemic_insurance_funds",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "insurance_coverages",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InsuranceFundId = table.Column<Guid>(type: "uuid", nullable: false),
                    CoverageCode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CoverageName = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    MaximumCoveragePerEntity = table.Column<decimal>(type: "numeric", nullable: false),
                    MaximumCoveragePerEvent = table.Column<decimal>(type: "numeric", nullable: false),
                    AggregateLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Deductible = table.Column<decimal>(type: "numeric", nullable: true),
                    CoInsurancePercentage = table.Column<decimal>(type: "numeric", nullable: true),
                    EligibleEntities = table.Column<List<string>>(type: "text[]", nullable: false),
                    ExcludedEvents = table.Column<List<string>>(type: "text[]", nullable: false),
                    EffectiveDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CoverageHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_insurance_coverages", x => x.Id);
                    table.ForeignKey(
                        name: "FK_insurance_coverages_systemic_insurance_funds_InsuranceFundId",
                        column: x => x.InsuranceFundId,
                        principalTable: "systemic_insurance_funds",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "waterfall_tier_executions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    WaterfallExecutionId = table.Column<Guid>(type: "uuid", nullable: false),
                    Tier = table.Column<int>(type: "integer", nullable: false),
                    TierOrder = table.Column<int>(type: "integer", nullable: false),
                    LossToAbsorb = table.Column<decimal>(type: "numeric", nullable: false),
                    AbsorbedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    RemainingLoss = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    IsApproved = table.Column<bool>(type: "boolean", nullable: false),
                    ApprovedBy = table.Column<string>(type: "text", nullable: true),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TierExecutionHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_waterfall_tier_executions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_waterfall_tier_executions_waterfall_executions_WaterfallExe~",
                        column: x => x.WaterfallExecutionId,
                        principalTable: "waterfall_executions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "enforcement_actions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RulingId = table.Column<Guid>(type: "uuid", nullable: false),
                    ActionNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ActionType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    TargetEntityId = table.Column<string>(type: "text", nullable: false),
                    TargetEntityName = table.Column<string>(type: "text", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    InitiatedBy = table.Column<string>(type: "text", nullable: false),
                    ExecutionMethod = table.Column<string>(type: "text", nullable: true),
                    ExecutionJurisdiction = table.Column<string>(type: "text", nullable: true),
                    IsExecuted = table.Column<bool>(type: "boolean", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExecutionResult = table.Column<string>(type: "text", nullable: true),
                    ActionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_enforcement_actions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_enforcement_actions_arbitration_rulings_RulingId",
                        column: x => x.RulingId,
                        principalTable: "arbitration_rulings",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "ruling_orders",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RulingId = table.Column<Guid>(type: "uuid", nullable: false),
                    OrderNumber = table.Column<int>(type: "integer", nullable: false),
                    OrderType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ObligorId = table.Column<string>(type: "text", nullable: false),
                    ObligorName = table.Column<string>(type: "text", nullable: false),
                    ComplianceDeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsComplied = table.Column<bool>(type: "boolean", nullable: false),
                    CompliedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ComplianceEvidence = table.Column<string>(type: "text", nullable: true),
                    OrderHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ruling_orders", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ruling_orders_arbitration_rulings_RulingId",
                        column: x => x.RulingId,
                        principalTable: "arbitration_rulings",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "dispute_documents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DisputeId = table.Column<Guid>(type: "uuid", nullable: false),
                    DocumentNumber = table.Column<string>(type: "text", nullable: false),
                    DocumentType = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    SubmittedById = table.Column<string>(type: "text", nullable: false),
                    SubmittedByName = table.Column<string>(type: "text", nullable: false),
                    SubmittedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    StorageReference = table.Column<string>(type: "text", nullable: false),
                    DocumentHash = table.Column<string>(type: "text", nullable: false),
                    IsConfidential = table.Column<bool>(type: "boolean", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_dispute_documents", x => x.Id);
                    table.ForeignKey(
                        name: "FK_dispute_documents_disputes_DisputeId",
                        column: x => x.DisputeId,
                        principalTable: "disputes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "dispute_hearings",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DisputeId = table.Column<Guid>(type: "uuid", nullable: false),
                    HearingNumber = table.Column<string>(type: "text", nullable: false),
                    HearingType = table.Column<string>(type: "text", nullable: false),
                    ScheduledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    DurationMinutes = table.Column<int>(type: "integer", nullable: false),
                    Location = table.Column<string>(type: "text", nullable: false),
                    IsVirtual = table.Column<bool>(type: "boolean", nullable: false),
                    VirtualMeetingLink = table.Column<string>(type: "text", nullable: true),
                    ArbitratorIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    AttendeeIds = table.Column<List<string>>(type: "text[]", nullable: false),
                    IsCompleted = table.Column<bool>(type: "boolean", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TranscriptReference = table.Column<string>(type: "text", nullable: true),
                    TranscriptHash = table.Column<string>(type: "text", nullable: true),
                    HearingHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_dispute_hearings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_dispute_hearings_disputes_DisputeId",
                        column: x => x.DisputeId,
                        principalTable: "disputes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "dispute_submissions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DisputeId = table.Column<Guid>(type: "uuid", nullable: false),
                    SubmissionNumber = table.Column<string>(type: "text", nullable: false),
                    SubmissionType = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Content = table.Column<string>(type: "text", nullable: false),
                    SubmittedById = table.Column<string>(type: "text", nullable: false),
                    SubmittedByName = table.Column<string>(type: "text", nullable: false),
                    SubmittedByParty = table.Column<string>(type: "text", nullable: false),
                    SubmittedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AttachedDocumentIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    SubmissionHash = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_dispute_submissions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_dispute_submissions_disputes_DisputeId",
                        column: x => x.DisputeId,
                        principalTable: "disputes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "audit_findings",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EngagementId = table.Column<Guid>(type: "uuid", nullable: false),
                    FindingNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Category = table.Column<string>(type: "text", nullable: false),
                    Severity = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Condition = table.Column<string>(type: "text", nullable: false),
                    Criteria = table.Column<string>(type: "text", nullable: false),
                    Cause = table.Column<string>(type: "text", nullable: false),
                    Effect = table.Column<string>(type: "text", nullable: false),
                    Recommendation = table.Column<string>(type: "text", nullable: false),
                    ManagementResponse = table.Column<string>(type: "text", nullable: true),
                    ManagementResponseDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EvidenceIds = table.Column<List<Guid>>(type: "uuid[]", nullable: false),
                    IsRemediated = table.Column<bool>(type: "boolean", nullable: false),
                    RemediatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RemediationEvidence = table.Column<string>(type: "text", nullable: true),
                    FindingHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_findings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_audit_findings_audit_engagements_EngagementId",
                        column: x => x.EngagementId,
                        principalTable: "audit_engagements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "audit_team_members",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EngagementId = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditorId = table.Column<string>(type: "text", nullable: false),
                    AuditorName = table.Column<string>(type: "text", nullable: false),
                    Role = table.Column<string>(type: "text", nullable: false),
                    Qualifications = table.Column<string>(type: "text", nullable: false),
                    AssignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_team_members", x => x.Id);
                    table.ForeignKey(
                        name: "FK_audit_team_members_audit_engagements_EngagementId",
                        column: x => x.EngagementId,
                        principalTable: "audit_engagements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "audit_evidences",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EngagementId = table.Column<Guid>(type: "uuid", nullable: false),
                    EvidenceNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EvidenceType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Source = table.Column<string>(type: "text", nullable: false),
                    DocumentReference = table.Column<string>(type: "text", nullable: true),
                    DocumentHash = table.Column<string>(type: "text", nullable: true),
                    StorageLocation = table.Column<string>(type: "text", nullable: true),
                    CollectedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CollectedBy = table.Column<string>(type: "text", nullable: false),
                    IsCourtAdmissible = table.Column<bool>(type: "boolean", nullable: false),
                    ChainOfCustody = table.Column<string>(type: "text", nullable: false),
                    EvidenceHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousEvidenceHash = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ForensicInvestigationId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_evidences", x => x.Id);
                    table.ForeignKey(
                        name: "FK_audit_evidences_audit_engagements_EngagementId",
                        column: x => x.EngagementId,
                        principalTable: "audit_engagements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_audit_evidences_forensic_investigations_ForensicInvestigati~",
                        column: x => x.ForensicInvestigationId,
                        principalTable: "forensic_investigations",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "forensic_access_requests",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InvestigationId = table.Column<Guid>(type: "uuid", nullable: false),
                    RequestNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TargetSystem = table.Column<string>(type: "text", nullable: false),
                    TargetEntity = table.Column<string>(type: "text", nullable: false),
                    DataRequested = table.Column<string>(type: "text", nullable: false),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    RequestedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RequestedBy = table.Column<string>(type: "text", nullable: false),
                    IsGranted = table.Column<bool>(type: "boolean", nullable: false),
                    GrantedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AccessedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DataReceivedHash = table.Column<string>(type: "text", nullable: true),
                    RequestHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_forensic_access_requests", x => x.Id);
                    table.ForeignKey(
                        name: "FK_forensic_access_requests_forensic_investigations_Investigat~",
                        column: x => x.InvestigationId,
                        principalTable: "forensic_investigations",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "governance_controls",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    GovernanceAuditId = table.Column<Guid>(type: "uuid", nullable: false),
                    ControlId = table.Column<string>(type: "text", nullable: false),
                    ControlName = table.Column<string>(type: "text", nullable: false),
                    ControlCategory = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ExpectedBehavior = table.Column<string>(type: "text", nullable: false),
                    ActualBehavior = table.Column<string>(type: "text", nullable: false),
                    Assessment = table.Column<string>(type: "text", nullable: false),
                    IsEffective = table.Column<bool>(type: "boolean", nullable: false),
                    Deficiency = table.Column<string>(type: "text", nullable: true),
                    ControlHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_governance_controls", x => x.Id);
                    table.ForeignKey(
                        name: "FK_governance_controls_governance_audits_GovernanceAuditId",
                        column: x => x.GovernanceAuditId,
                        principalTable: "governance_audits",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "license_conditions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: false),
                    ConditionCode = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    ComplianceRequirement = table.Column<string>(type: "text", nullable: false),
                    DeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsMet = table.Column<bool>(type: "boolean", nullable: false),
                    MetAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Evidence = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_license_conditions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_license_conditions_licenses_LicenseId",
                        column: x => x.LicenseId,
                        principalTable: "licenses",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "license_reviews",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    LicenseId = table.Column<Guid>(type: "uuid", nullable: false),
                    ReviewType = table.Column<string>(type: "text", nullable: false),
                    ReviewDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReviewerId = table.Column<string>(type: "text", nullable: false),
                    ReviewerName = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Recommendations = table.Column<string>(type: "text", nullable: false),
                    RecommendedStatus = table.Column<int>(type: "integer", nullable: false),
                    ReviewHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_license_reviews", x => x.Id);
                    table.ForeignKey(
                        name: "FK_license_reviews_licenses_LicenseId",
                        column: x => x.LicenseId,
                        principalTable: "licenses",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "lolr_drawdowns",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    DrawdownDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    DrawdownHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_lolr_drawdowns", x => x.Id);
                    table.ForeignKey(
                        name: "FK_lolr_drawdowns_lolr_facilities_FacilityId",
                        column: x => x.FacilityId,
                        principalTable: "lolr_facilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "lolr_repayments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    PrincipalAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    InterestAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    PenaltyAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    RepaymentDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RepaymentHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_lolr_repayments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_lolr_repayments_lolr_facilities_FacilityId",
                        column: x => x.FacilityId,
                        principalTable: "lolr_facilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "affected_creditors",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ResolutionActionId = table.Column<Guid>(type: "uuid", nullable: false),
                    CreditorId = table.Column<string>(type: "text", nullable: false),
                    CreditorName = table.Column<string>(type: "text", nullable: false),
                    CreditorType = table.Column<string>(type: "text", nullable: false),
                    ClaimAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    WaterfallPosition = table.Column<int>(type: "integer", nullable: false),
                    RecoveryAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    HaircutPercentage = table.Column<decimal>(type: "numeric", nullable: true),
                    PayoutDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_affected_creditors", x => x.Id);
                    table.ForeignKey(
                        name: "FK_affected_creditors_resolution_actions_ResolutionActionId",
                        column: x => x.ResolutionActionId,
                        principalTable: "resolution_actions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "resolution_milestones",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ResolutionActionId = table.Column<Guid>(type: "uuid", nullable: false),
                    MilestoneName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    PlannedDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActualDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsCompleted = table.Column<bool>(type: "boolean", nullable: false),
                    CompletionEvidence = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_resolution_milestones", x => x.Id);
                    table.ForeignKey(
                        name: "FK_resolution_milestones_resolution_actions_ResolutionActionId",
                        column: x => x.ResolutionActionId,
                        principalTable: "resolution_actions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "supervisory_findings",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SupervisoryActionId = table.Column<Guid>(type: "uuid", nullable: false),
                    FindingCode = table.Column<string>(type: "text", nullable: false),
                    Category = table.Column<string>(type: "text", nullable: false),
                    Severity = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Evidence = table.Column<string>(type: "text", nullable: false),
                    RequiredRemediation = table.Column<string>(type: "text", nullable: false),
                    RemediationDeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsRemediated = table.Column<bool>(type: "boolean", nullable: false),
                    RemediatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_supervisory_findings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_supervisory_findings_supervisory_actions_SupervisoryActionId",
                        column: x => x.SupervisoryActionId,
                        principalTable: "supervisory_actions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "proof_of_reserves_asset_lines",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ProofOfReservesId = table.Column<Guid>(type: "uuid", nullable: false),
                    AssetId = table.Column<Guid>(type: "uuid", nullable: false),
                    AssetCode = table.Column<string>(type: "text", nullable: false),
                    AssetType = table.Column<int>(type: "integer", nullable: false),
                    ReportedValue = table.Column<decimal>(type: "numeric", nullable: false),
                    VerifiedValue = table.Column<decimal>(type: "numeric", nullable: false),
                    Discrepancy = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    VerificationNotes = table.Column<string>(type: "text", nullable: true),
                    LineHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_proof_of_reserves_asset_lines", x => x.Id);
                    table.ForeignKey(
                        name: "FK_proof_of_reserves_asset_lines_proof_of_reserves_ProofOfRese~",
                        column: x => x.ProofOfReservesId,
                        principalTable: "proof_of_reserves",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "asset_valuations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AssetId = table.Column<Guid>(type: "uuid", nullable: false),
                    UnitValue = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalValue = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ValuationSource = table.Column<string>(type: "text", nullable: false),
                    ValuationMethod = table.Column<string>(type: "text", nullable: false),
                    ValuationDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValuedBy = table.Column<string>(type: "text", nullable: false),
                    ValuationHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_valuations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_asset_valuations_reserve_assets_AssetId",
                        column: x => x.AssetId,
                        principalTable: "reserve_assets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "rebalancing_trades",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RebalancingId = table.Column<Guid>(type: "uuid", nullable: false),
                    TradeType = table.Column<string>(type: "text", nullable: false),
                    SellAssetId = table.Column<Guid>(type: "uuid", nullable: true),
                    BuyAssetId = table.Column<Guid>(type: "uuid", nullable: true),
                    SellQuantity = table.Column<decimal>(type: "numeric", nullable: false),
                    BuyQuantity = table.Column<decimal>(type: "numeric", nullable: false),
                    ExecutionPrice = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TradeHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_rebalancing_trades", x => x.Id);
                    table.ForeignKey(
                        name: "FK_rebalancing_trades_reserve_rebalancings_RebalancingId",
                        column: x => x.RebalancingId,
                        principalTable: "reserve_rebalancings",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "rehypothecation_events",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RehypothecationControlId = table.Column<Guid>(type: "uuid", nullable: false),
                    EventType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    CounterpartyId = table.Column<string>(type: "text", nullable: true),
                    CounterpartyName = table.Column<string>(type: "text", nullable: true),
                    EventDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RecordedBy = table.Column<string>(type: "text", nullable: false),
                    EventHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_rehypothecation_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_rehypothecation_events_rehypothecation_controls_Rehypotheca~",
                        column: x => x.RehypothecationControlId,
                        principalTable: "rehypothecation_controls",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "title_encumbrances",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TitleRegistrationId = table.Column<Guid>(type: "uuid", nullable: false),
                    EncumbranceType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    EncumbranceHolderId = table.Column<string>(type: "text", nullable: false),
                    EncumbranceHolderName = table.Column<string>(type: "text", nullable: false),
                    SecuredAmount = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    RegisteredAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReleasedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EncumbranceHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_title_encumbrances", x => x.Id);
                    table.ForeignKey(
                        name: "FK_title_encumbrances_title_registrations_TitleRegistrationId",
                        column: x => x.TitleRegistrationId,
                        principalTable: "title_registrations",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "title_transfers",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TitleRegistrationId = table.Column<Guid>(type: "uuid", nullable: false),
                    TransferNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransferorId = table.Column<string>(type: "text", nullable: false),
                    TransferorName = table.Column<string>(type: "text", nullable: false),
                    TransfereeId = table.Column<string>(type: "text", nullable: false),
                    TransfereeName = table.Column<string>(type: "text", nullable: false),
                    TransferReason = table.Column<string>(type: "text", nullable: false),
                    Consideration = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    TransferDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuthorizedBy = table.Column<string>(type: "text", nullable: false),
                    TransferHash = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_title_transfers", x => x.Id);
                    table.ForeignKey(
                        name: "FK_title_transfers_title_registrations_TitleRegistrationId",
                        column: x => x.TitleRegistrationId,
                        principalTable: "title_registrations",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "vault_attestation_lines",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    VaultAttestationId = table.Column<Guid>(type: "uuid", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    AssetType = table.Column<string>(type: "text", nullable: false),
                    AssetDescription = table.Column<string>(type: "text", nullable: false),
                    Quantity = table.Column<decimal>(type: "numeric", nullable: false),
                    Unit = table.Column<string>(type: "text", nullable: false),
                    UnitValue = table.Column<decimal>(type: "numeric", nullable: false),
                    TotalValue = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    VerificationMethod = table.Column<string>(type: "text", nullable: true),
                    LineHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_attestation_lines", x => x.Id);
                    table.ForeignKey(
                        name: "FK_vault_attestation_lines_vault_attestations_VaultAttestation~",
                        column: x => x.VaultAttestationId,
                        principalTable: "vault_attestations",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "agreement_signatures",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AgreementId = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    SignatoryId = table.Column<string>(type: "text", nullable: false),
                    SignatoryName = table.Column<string>(type: "text", nullable: false),
                    SignatoryTitle = table.Column<string>(type: "text", nullable: false),
                    SignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SignatureHash = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_agreement_signatures", x => x.Id);
                    table.ForeignKey(
                        name: "FK_agreement_signatures_network_agreements_AgreementId",
                        column: x => x.AgreementId,
                        principalTable: "network_agreements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "member_accounts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    AccountType = table.Column<string>(type: "text", nullable: false),
                    AccountNumber = table.Column<string>(type: "text", nullable: false),
                    AccountName = table.Column<string>(type: "text", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Iban = table.Column<string>(type: "text", nullable: true),
                    SwiftCode = table.Column<string>(type: "text", nullable: true),
                    BranchCode = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_member_accounts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_member_accounts_network_members_MemberId",
                        column: x => x.MemberId,
                        principalTable: "network_members",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "member_contacts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    ContactType = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Email = table.Column<string>(type: "text", nullable: false),
                    Phone = table.Column<string>(type: "text", nullable: true),
                    IsPrimary = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_member_contacts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_member_contacts_network_members_MemberId",
                        column: x => x.MemberId,
                        principalTable: "network_members",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "settlement_instructions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SettlementId = table.Column<Guid>(type: "uuid", nullable: false),
                    InstructionNumber = table.Column<string>(type: "text", nullable: false),
                    PayerMemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    PayeeMemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    PaymentMethod = table.Column<string>(type: "text", nullable: false),
                    PaymentReference = table.Column<string>(type: "text", nullable: true),
                    InstructionStatus = table.Column<string>(type: "text", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InstructionHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_instructions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_settlement_instructions_network_settlements_SettlementId",
                        column: x => x.SettlementId,
                        principalTable: "network_settlements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "settlement_positions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SettlementId = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberCode = table.Column<string>(type: "text", nullable: false),
                    GrossPayable = table.Column<decimal>(type: "numeric", nullable: false),
                    GrossReceivable = table.Column<decimal>(type: "numeric", nullable: false),
                    NetPosition = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    IsSettled = table.Column<bool>(type: "boolean", nullable: false),
                    SettledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PositionHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_positions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_settlement_positions_network_settlements_SettlementId",
                        column: x => x.SettlementId,
                        principalTable: "network_settlements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "chamber_members",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ChamberId = table.Column<Guid>(type: "uuid", nullable: false),
                    EntityId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    EntityName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EntityType = table.Column<string>(type: "text", nullable: false),
                    VotingWeight = table.Column<int>(type: "integer", nullable: false),
                    HasVetoRight = table.Column<bool>(type: "boolean", nullable: false),
                    IsFoundingMember = table.Column<bool>(type: "boolean", nullable: false),
                    JoinedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RepresentativeId = table.Column<string>(type: "text", nullable: false),
                    RepresentativeName = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_chamber_members", x => x.Id);
                    table.ForeignKey(
                        name: "FK_chamber_members_chambers_ChamberId",
                        column: x => x.ChamberId,
                        principalTable: "chambers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "chamber_votes",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ProposalId = table.Column<Guid>(type: "uuid", nullable: false),
                    ChamberId = table.Column<Guid>(type: "uuid", nullable: false),
                    MemberId = table.Column<Guid>(type: "uuid", nullable: false),
                    IsInFavor = table.Column<bool>(type: "boolean", nullable: false),
                    IsAbstention = table.Column<bool>(type: "boolean", nullable: false),
                    VotingWeight = table.Column<int>(type: "integer", nullable: false),
                    Comments = table.Column<string>(type: "text", nullable: true),
                    VotedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    VoteHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LickSignature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    VerifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_chamber_votes", x => x.Id);
                    table.ForeignKey(
                        name: "FK_chamber_votes_chambers_ChamberId",
                        column: x => x.ChamberId,
                        principalTable: "chambers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_chamber_votes_governance_proposals_ProposalId",
                        column: x => x.ProposalId,
                        principalTable: "governance_proposals",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "proposal_amendments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ProposalId = table.Column<Guid>(type: "uuid", nullable: false),
                    AmendmentNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AmendmentText = table.Column<string>(type: "text", nullable: false),
                    SponsorId = table.Column<Guid>(type: "uuid", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    SubmittedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AmendmentHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_proposal_amendments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_proposal_amendments_governance_proposals_ProposalId",
                        column: x => x.ProposalId,
                        principalTable: "governance_proposals",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "budget_line_items",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    BudgetId = table.Column<Guid>(type: "uuid", nullable: false),
                    LineItemCode = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    AllocatedAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    SpentAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    ResponsibleParty = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_budget_line_items", x => x.Id);
                    table.ForeignKey(
                        name: "FK_budget_line_items_budgets_BudgetId",
                        column: x => x.BudgetId,
                        principalTable: "budgets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "budget_transfers",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SourceBudgetId = table.Column<Guid>(type: "uuid", nullable: false),
                    DestinationBudgetId = table.Column<Guid>(type: "uuid", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Justification = table.Column<string>(type: "text", nullable: false),
                    ApprovedBy = table.Column<string>(type: "text", nullable: false),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TransferHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_budget_transfers", x => x.Id);
                    table.ForeignKey(
                        name: "FK_budget_transfers_budgets_SourceBudgetId",
                        column: x => x.SourceBudgetId,
                        principalTable: "budgets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "guarantee_events",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    GuaranteeId = table.Column<Guid>(type: "uuid", nullable: false),
                    EventType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: true),
                    EventDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RecordedBy = table.Column<string>(type: "text", nullable: false),
                    EventHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_guarantee_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_guarantee_events_sovereign_guarantees_GuaranteeId",
                        column: x => x.GuaranteeId,
                        principalTable: "sovereign_guarantees",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "accreditation_reviews",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AccreditationId = table.Column<Guid>(type: "uuid", nullable: false),
                    ReviewType = table.Column<string>(type: "text", nullable: false),
                    ReviewDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReviewerId = table.Column<string>(type: "text", nullable: false),
                    ReviewerName = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Recommendation = table.Column<string>(type: "text", nullable: false),
                    RecommendedStatus = table.Column<int>(type: "integer", nullable: false),
                    ReviewHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_accreditation_reviews", x => x.Id);
                    table.ForeignKey(
                        name: "FK_accreditation_reviews_auditor_accreditations_AccreditationId",
                        column: x => x.AccreditationId,
                        principalTable: "auditor_accreditations",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "certification_audits",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CertificationId = table.Column<Guid>(type: "uuid", nullable: false),
                    AuditType = table.Column<string>(type: "text", nullable: false),
                    AuditDateUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditorId = table.Column<string>(type: "text", nullable: false),
                    AuditorName = table.Column<string>(type: "text", nullable: false),
                    Findings = table.Column<string>(type: "text", nullable: false),
                    Conclusion = table.Column<string>(type: "text", nullable: false),
                    CertificationMaintained = table.Column<bool>(type: "boolean", nullable: false),
                    AuditHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_certification_audits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_certification_audits_certifications_CertificationId",
                        column: x => x.CertificationId,
                        principalTable: "certifications",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "certification_conditions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CertificationId = table.Column<Guid>(type: "uuid", nullable: false),
                    ConditionCode = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    DeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsMet = table.Column<bool>(type: "boolean", nullable: false),
                    MetAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Evidence = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_certification_conditions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_certification_conditions_certifications_CertificationId",
                        column: x => x.CertificationId,
                        principalTable: "certifications",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "requirement_assessments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ConformityAssessmentId = table.Column<Guid>(type: "uuid", nullable: false),
                    RequirementId = table.Column<Guid>(type: "uuid", nullable: false),
                    RequirementCode = table.Column<string>(type: "text", nullable: false),
                    IsConformant = table.Column<bool>(type: "boolean", nullable: false),
                    Evidence = table.Column<string>(type: "text", nullable: false),
                    NonConformityDetails = table.Column<string>(type: "text", nullable: true),
                    CorrectiveAction = table.Column<string>(type: "text", nullable: true),
                    AssessmentHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_requirement_assessments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_requirement_assessments_conformity_assessments_ConformityAs~",
                        column: x => x.ConformityAssessmentId,
                        principalTable: "conformity_assessments",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "standard_requirements",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    StandardId = table.Column<Guid>(type: "uuid", nullable: false),
                    RequirementCode = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Criteria = table.Column<string>(type: "text", nullable: false),
                    EvidenceRequired = table.Column<string>(type: "text", nullable: false),
                    IsMandatory = table.Column<bool>(type: "boolean", nullable: false),
                    SortOrder = table.Column<int>(type: "integer", nullable: false),
                    RequirementHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_standard_requirements", x => x.Id);
                    table.ForeignKey(
                        name: "FK_standard_requirements_standards_StandardId",
                        column: x => x.StandardId,
                        principalTable: "standards",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "waterfall_tier_configs",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    WaterfallId = table.Column<Guid>(type: "uuid", nullable: false),
                    Tier = table.Column<int>(type: "integer", nullable: false),
                    TierOrder = table.Column<int>(type: "integer", nullable: false),
                    TierName = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    MaximumAbsorption = table.Column<decimal>(type: "numeric", nullable: true),
                    AbsorptionPercentage = table.Column<decimal>(type: "numeric", nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    FundingSource = table.Column<string>(type: "text", nullable: false),
                    FundingSourceId = table.Column<string>(type: "text", nullable: true),
                    RequiresApproval = table.Column<bool>(type: "boolean", nullable: false),
                    ApprovalAuthority = table.Column<string>(type: "text", nullable: true),
                    TierHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_waterfall_tier_configs", x => x.Id);
                    table.ForeignKey(
                        name: "FK_waterfall_tier_configs_default_waterfalls_WaterfallId",
                        column: x => x.WaterfallId,
                        principalTable: "default_waterfalls",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "claim_documents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ClaimId = table.Column<Guid>(type: "uuid", nullable: false),
                    DocumentType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    StorageReference = table.Column<string>(type: "text", nullable: false),
                    DocumentHash = table.Column<string>(type: "text", nullable: false),
                    UploadedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UploadedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_claim_documents", x => x.Id);
                    table.ForeignKey(
                        name: "FK_claim_documents_insurance_claims_ClaimId",
                        column: x => x.ClaimId,
                        principalTable: "insurance_claims",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "claim_payments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ClaimId = table.Column<Guid>(type: "uuid", nullable: false),
                    PaymentNumber = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    PaymentMethod = table.Column<string>(type: "text", nullable: false),
                    PaymentReference = table.Column<string>(type: "text", nullable: false),
                    PaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    PaidBy = table.Column<string>(type: "text", nullable: false),
                    FundedFromTier = table.Column<int>(type: "integer", nullable: true),
                    PaymentHash = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_claim_payments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_claim_payments_insurance_claims_ClaimId",
                        column: x => x.ClaimId,
                        principalTable: "insurance_claims",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "coverage_conditions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CoverageId = table.Column<Guid>(type: "uuid", nullable: false),
                    ConditionCode = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Requirement = table.Column<string>(type: "text", nullable: false),
                    IsMandatory = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_coverage_conditions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_coverage_conditions_insurance_coverages_CoverageId",
                        column: x => x.CoverageId,
                        principalTable: "insurance_coverages",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_accreditation_reviews_AccreditationId",
                table: "accreditation_reviews",
                column: "AccreditationId");

            migrationBuilder.CreateIndex(
                name: "IX_affected_creditors_ResolutionActionId",
                table: "affected_creditors",
                column: "ResolutionActionId");

            migrationBuilder.CreateIndex(
                name: "IX_agreement_signatures_AgreementId",
                table: "agreement_signatures",
                column: "AgreementId");

            migrationBuilder.CreateIndex(
                name: "IX_arbitration_courts_Code",
                table: "arbitration_courts",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_arbitration_rulings_ArbitrationCourtId",
                table: "arbitration_rulings",
                column: "ArbitrationCourtId");

            migrationBuilder.CreateIndex(
                name: "IX_arbitration_rulings_DisputeId",
                table: "arbitration_rulings",
                column: "DisputeId");

            migrationBuilder.CreateIndex(
                name: "IX_arbitration_rulings_IssuedAtUtc",
                table: "arbitration_rulings",
                column: "IssuedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_arbitration_rulings_RulingNumber",
                table: "arbitration_rulings",
                column: "RulingNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_arbitrators_ArbitrationCourtId",
                table: "arbitrators",
                column: "ArbitrationCourtId");

            migrationBuilder.CreateIndex(
                name: "IX_arbitrators_ArbitratorNumber",
                table: "arbitrators",
                column: "ArbitratorNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_asset_valuations_AssetId",
                table: "asset_valuations",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_authorities_Code",
                table: "audit_authorities",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_engagements_AuditAuthorityId",
                table: "audit_engagements",
                column: "AuditAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_engagements_AuditeeId",
                table: "audit_engagements",
                column: "AuditeeId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_engagements_AuditType",
                table: "audit_engagements",
                column: "AuditType");

            migrationBuilder.CreateIndex(
                name: "IX_audit_engagements_EngagementNumber",
                table: "audit_engagements",
                column: "EngagementNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_evidences_EngagementId",
                table: "audit_evidences",
                column: "EngagementId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_evidences_ForensicInvestigationId",
                table: "audit_evidences",
                column: "ForensicInvestigationId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_findings_EngagementId",
                table: "audit_findings",
                column: "EngagementId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_reports_AuditAuthorityId",
                table: "audit_reports",
                column: "AuditAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_audit_reports_IsPublished",
                table: "audit_reports",
                column: "IsPublished");

            migrationBuilder.CreateIndex(
                name: "IX_audit_reports_PublishedAtUtc",
                table: "audit_reports",
                column: "PublishedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_audit_reports_ReportNumber",
                table: "audit_reports",
                column: "ReportNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_team_members_EngagementId",
                table: "audit_team_members",
                column: "EngagementId");

            migrationBuilder.CreateIndex(
                name: "IX_auditor_accreditations_AccreditationNumber",
                table: "auditor_accreditations",
                column: "AccreditationNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_auditor_accreditations_StandardsAuthorityId",
                table: "auditor_accreditations",
                column: "StandardsAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_beneficial_ownerships_BeneficialOwnerId",
                table: "beneficial_ownerships",
                column: "BeneficialOwnerId");

            migrationBuilder.CreateIndex(
                name: "IX_beneficial_ownerships_CustodialTrustId",
                table: "beneficial_ownerships",
                column: "CustodialTrustId");

            migrationBuilder.CreateIndex(
                name: "IX_beneficial_ownerships_LegalOwnerId",
                table: "beneficial_ownerships",
                column: "LegalOwnerId");

            migrationBuilder.CreateIndex(
                name: "IX_beneficial_ownerships_OwnershipNumber",
                table: "beneficial_ownerships",
                column: "OwnershipNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_budget_line_items_BudgetId",
                table: "budget_line_items",
                column: "BudgetId");

            migrationBuilder.CreateIndex(
                name: "IX_budget_transfers_SourceBudgetId",
                table: "budget_transfers",
                column: "SourceBudgetId");

            migrationBuilder.CreateIndex(
                name: "IX_budgets_BudgetCode",
                table: "budgets",
                column: "BudgetCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_budgets_Category",
                table: "budgets",
                column: "Category");

            migrationBuilder.CreateIndex(
                name: "IX_budgets_FiscalYearStart",
                table: "budgets",
                column: "FiscalYearStart");

            migrationBuilder.CreateIndex(
                name: "IX_budgets_TreasuryId",
                table: "budgets",
                column: "TreasuryId");

            migrationBuilder.CreateIndex(
                name: "IX_capital_rules_RuleCode",
                table: "capital_rules",
                column: "RuleCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_central_banks_Code",
                table: "central_banks",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_certification_audits_CertificationId",
                table: "certification_audits",
                column: "CertificationId");

            migrationBuilder.CreateIndex(
                name: "IX_certification_conditions_CertificationId",
                table: "certification_conditions",
                column: "CertificationId");

            migrationBuilder.CreateIndex(
                name: "IX_certifications_CertificationNumber",
                table: "certifications",
                column: "CertificationNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_certifications_CertifiedEntityId",
                table: "certifications",
                column: "CertifiedEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_certifications_ExpiryDateUtc",
                table: "certifications",
                column: "ExpiryDateUtc");

            migrationBuilder.CreateIndex(
                name: "IX_certifications_StandardsAuthorityId",
                table: "certifications",
                column: "StandardsAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_certifications_Status",
                table: "certifications",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_chamber_members_ChamberId",
                table: "chamber_members",
                column: "ChamberId");

            migrationBuilder.CreateIndex(
                name: "IX_chamber_votes_ChamberId",
                table: "chamber_votes",
                column: "ChamberId");

            migrationBuilder.CreateIndex(
                name: "IX_chamber_votes_ProposalId",
                table: "chamber_votes",
                column: "ProposalId");

            migrationBuilder.CreateIndex(
                name: "IX_chambers_DaoId",
                table: "chambers",
                column: "DaoId");

            migrationBuilder.CreateIndex(
                name: "IX_claim_documents_ClaimId",
                table: "claim_documents",
                column: "ClaimId");

            migrationBuilder.CreateIndex(
                name: "IX_claim_payments_ClaimId",
                table: "claim_payments",
                column: "ClaimId");

            migrationBuilder.CreateIndex(
                name: "IX_commonwealth_reserves_Code",
                table: "commonwealth_reserves",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_conformity_assessments_AssessedEntityId",
                table: "conformity_assessments",
                column: "AssessedEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_conformity_assessments_AssessmentNumber",
                table: "conformity_assessments",
                column: "AssessmentNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_conformity_assessments_IsConformant",
                table: "conformity_assessments",
                column: "IsConformant");

            migrationBuilder.CreateIndex(
                name: "IX_conformity_assessments_StandardsAuthorityId",
                table: "conformity_assessments",
                column: "StandardsAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_constitutional_events_DaoId",
                table: "constitutional_events",
                column: "DaoId");

            migrationBuilder.CreateIndex(
                name: "IX_constitutional_events_DetectedAtUtc",
                table: "constitutional_events",
                column: "DetectedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_constitutional_events_EventNumber",
                table: "constitutional_events",
                column: "EventNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_constitutional_events_EventType",
                table: "constitutional_events",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_constitutional_events_IsActive",
                table: "constitutional_events",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_correspondent_relationships_RelationshipCode",
                table: "correspondent_relationships",
                column: "RelationshipCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_coverage_conditions_CoverageId",
                table: "coverage_conditions",
                column: "CoverageId");

            migrationBuilder.CreateIndex(
                name: "IX_custodial_trusts_Code",
                table: "custodial_trusts",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_default_waterfalls_InsuranceFundId",
                table: "default_waterfalls",
                column: "InsuranceFundId");

            migrationBuilder.CreateIndex(
                name: "IX_default_waterfalls_WaterfallCode",
                table: "default_waterfalls",
                column: "WaterfallCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_dispute_documents_DisputeId",
                table: "dispute_documents",
                column: "DisputeId");

            migrationBuilder.CreateIndex(
                name: "IX_dispute_hearings_DisputeId",
                table: "dispute_hearings",
                column: "DisputeId");

            migrationBuilder.CreateIndex(
                name: "IX_dispute_submissions_DisputeId",
                table: "dispute_submissions",
                column: "DisputeId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_ArbitrationCourtId",
                table: "disputes",
                column: "ArbitrationCourtId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_CaseNumber",
                table: "disputes",
                column: "CaseNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_disputes_ClaimantId",
                table: "disputes",
                column: "ClaimantId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_FiledAtUtc",
                table: "disputes",
                column: "FiledAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_RespondentId",
                table: "disputes",
                column: "RespondentId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_Status",
                table: "disputes",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_Type",
                table: "disputes",
                column: "Type");

            migrationBuilder.CreateIndex(
                name: "IX_emergency_frameworks_DaoId",
                table: "emergency_frameworks",
                column: "DaoId");

            migrationBuilder.CreateIndex(
                name: "IX_enforcement_actions_ActionNumber",
                table: "enforcement_actions",
                column: "ActionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_enforcement_actions_IsExecuted",
                table: "enforcement_actions",
                column: "IsExecuted");

            migrationBuilder.CreateIndex(
                name: "IX_enforcement_actions_RulingId",
                table: "enforcement_actions",
                column: "RulingId");

            migrationBuilder.CreateIndex(
                name: "IX_enforcement_actions_TargetEntityId",
                table: "enforcement_actions",
                column: "TargetEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_access_requests_InvestigationId",
                table: "forensic_access_requests",
                column: "InvestigationId");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_investigations_AuditAuthorityId",
                table: "forensic_investigations",
                column: "AuditAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_investigations_InvestigationNumber",
                table: "forensic_investigations",
                column: "InvestigationNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_forensic_investigations_IsCompleted",
                table: "forensic_investigations",
                column: "IsCompleted");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_investigations_SubjectId",
                table: "forensic_investigations",
                column: "SubjectId");

            migrationBuilder.CreateIndex(
                name: "IX_governance_audits_AuditAuthorityId",
                table: "governance_audits",
                column: "AuditAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_governance_audits_AuditNumber",
                table: "governance_audits",
                column: "AuditNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_governance_controls_GovernanceAuditId",
                table: "governance_controls",
                column: "GovernanceAuditId");

            migrationBuilder.CreateIndex(
                name: "IX_governance_proposals_DaoId",
                table: "governance_proposals",
                column: "DaoId");

            migrationBuilder.CreateIndex(
                name: "IX_governance_proposals_ProposalNumber",
                table: "governance_proposals",
                column: "ProposalNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_governance_proposals_SponsorId",
                table: "governance_proposals",
                column: "SponsorId");

            migrationBuilder.CreateIndex(
                name: "IX_governance_proposals_Status",
                table: "governance_proposals",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_governance_proposals_SubmittedAtUtc",
                table: "governance_proposals",
                column: "SubmittedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_guarantee_events_GuaranteeId",
                table: "guarantee_events",
                column: "GuaranteeId");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_claims_ClaimantId",
                table: "insurance_claims",
                column: "ClaimantId");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_claims_ClaimNumber",
                table: "insurance_claims",
                column: "ClaimNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_insurance_claims_ClaimStatus",
                table: "insurance_claims",
                column: "ClaimStatus");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_claims_FiledAtUtc",
                table: "insurance_claims",
                column: "FiledAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_claims_InsuranceFundId",
                table: "insurance_claims",
                column: "InsuranceFundId");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_contributions_ContributionNumber",
                table: "insurance_contributions",
                column: "ContributionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_insurance_contributions_InsuranceFundId",
                table: "insurance_contributions",
                column: "InsuranceFundId");

            migrationBuilder.CreateIndex(
                name: "IX_insurance_coverages_CoverageCode",
                table: "insurance_coverages",
                column: "CoverageCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_insurance_coverages_InsuranceFundId",
                table: "insurance_coverages",
                column: "InsuranceFundId");

            migrationBuilder.CreateIndex(
                name: "IX_license_conditions_LicenseId",
                table: "license_conditions",
                column: "LicenseId");

            migrationBuilder.CreateIndex(
                name: "IX_license_reviews_LicenseId",
                table: "license_reviews",
                column: "LicenseId");

            migrationBuilder.CreateIndex(
                name: "IX_licenses_CentralBankId",
                table: "licenses",
                column: "CentralBankId");

            migrationBuilder.CreateIndex(
                name: "IX_licenses_ExpiryDateUtc",
                table: "licenses",
                column: "ExpiryDateUtc");

            migrationBuilder.CreateIndex(
                name: "IX_licenses_LicenseeId",
                table: "licenses",
                column: "LicenseeId");

            migrationBuilder.CreateIndex(
                name: "IX_licenses_LicenseNumber",
                table: "licenses",
                column: "LicenseNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_licenses_Status",
                table: "licenses",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_liquidity_backstop_drawdowns_DrawdownNumber",
                table: "liquidity_backstop_drawdowns",
                column: "DrawdownNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_liquidity_backstop_drawdowns_ReserveId",
                table: "liquidity_backstop_drawdowns",
                column: "ReserveId");

            migrationBuilder.CreateIndex(
                name: "IX_lolr_drawdowns_FacilityId",
                table: "lolr_drawdowns",
                column: "FacilityId");

            migrationBuilder.CreateIndex(
                name: "IX_lolr_facilities_CentralBankId",
                table: "lolr_facilities",
                column: "CentralBankId");

            migrationBuilder.CreateIndex(
                name: "IX_lolr_facilities_FacilityNumber",
                table: "lolr_facilities",
                column: "FacilityNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_lolr_repayments_FacilityId",
                table: "lolr_repayments",
                column: "FacilityId");

            migrationBuilder.CreateIndex(
                name: "IX_member_accounts_MemberId",
                table: "member_accounts",
                column: "MemberId");

            migrationBuilder.CreateIndex(
                name: "IX_member_contacts_MemberId",
                table: "member_contacts",
                column: "MemberId");

            migrationBuilder.CreateIndex(
                name: "IX_monetary_policy_decisions_CentralBankId",
                table: "monetary_policy_decisions",
                column: "CentralBankId");

            migrationBuilder.CreateIndex(
                name: "IX_monetary_policy_decisions_DecisionNumber",
                table: "monetary_policy_decisions",
                column: "DecisionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_network_agreements_AgreementNumber",
                table: "network_agreements",
                column: "AgreementNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_network_agreements_NetworkId",
                table: "network_agreements",
                column: "NetworkId");

            migrationBuilder.CreateIndex(
                name: "IX_network_members_JoinedAtUtc",
                table: "network_members",
                column: "JoinedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_network_members_MemberCode",
                table: "network_members",
                column: "MemberCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_network_members_MemberType",
                table: "network_members",
                column: "MemberType");

            migrationBuilder.CreateIndex(
                name: "IX_network_members_NetworkId",
                table: "network_members",
                column: "NetworkId");

            migrationBuilder.CreateIndex(
                name: "IX_network_services_NetworkId",
                table: "network_services",
                column: "NetworkId");

            migrationBuilder.CreateIndex(
                name: "IX_network_services_ServiceCode",
                table: "network_services",
                column: "ServiceCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_network_settlements_NetworkId",
                table: "network_settlements",
                column: "NetworkId");

            migrationBuilder.CreateIndex(
                name: "IX_network_settlements_SettlementDateUtc",
                table: "network_settlements",
                column: "SettlementDateUtc");

            migrationBuilder.CreateIndex(
                name: "IX_network_settlements_SettlementNumber",
                table: "network_settlements",
                column: "SettlementNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_network_settlements_SettlementStatus",
                table: "network_settlements",
                column: "SettlementStatus");

            migrationBuilder.CreateIndex(
                name: "IX_payout_automation_rules_RuleCode",
                table: "payout_automation_rules",
                column: "RuleCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_peoples_bank_networks_Code",
                table: "peoples_bank_networks",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_proof_of_reserves_AttestationDateUtc",
                table: "proof_of_reserves",
                column: "AttestationDateUtc");

            migrationBuilder.CreateIndex(
                name: "IX_proof_of_reserves_AttestationNumber",
                table: "proof_of_reserves",
                column: "AttestationNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_proof_of_reserves_IsPublished",
                table: "proof_of_reserves",
                column: "IsPublished");

            migrationBuilder.CreateIndex(
                name: "IX_proof_of_reserves_ReserveId",
                table: "proof_of_reserves",
                column: "ReserveId");

            migrationBuilder.CreateIndex(
                name: "IX_proof_of_reserves_asset_lines_ProofOfReservesId",
                table: "proof_of_reserves_asset_lines",
                column: "ProofOfReservesId");

            migrationBuilder.CreateIndex(
                name: "IX_proposal_amendments_ProposalId",
                table: "proposal_amendments",
                column: "ProposalId");

            migrationBuilder.CreateIndex(
                name: "IX_rebalancing_trades_RebalancingId",
                table: "rebalancing_trades",
                column: "RebalancingId");

            migrationBuilder.CreateIndex(
                name: "IX_rehypothecation_controls_ControlNumber",
                table: "rehypothecation_controls",
                column: "ControlNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_rehypothecation_controls_CustodialTrustId",
                table: "rehypothecation_controls",
                column: "CustodialTrustId");

            migrationBuilder.CreateIndex(
                name: "IX_rehypothecation_events_RehypothecationControlId",
                table: "rehypothecation_events",
                column: "RehypothecationControlId");

            migrationBuilder.CreateIndex(
                name: "IX_requirement_assessments_ConformityAssessmentId",
                table: "requirement_assessments",
                column: "ConformityAssessmentId");

            migrationBuilder.CreateIndex(
                name: "IX_reserve_allocations_AllocationCode",
                table: "reserve_allocations",
                column: "AllocationCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reserve_allocations_TreasuryId",
                table: "reserve_allocations",
                column: "TreasuryId");

            migrationBuilder.CreateIndex(
                name: "IX_reserve_assets_AssetCode",
                table: "reserve_assets",
                column: "AssetCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reserve_assets_AssetType",
                table: "reserve_assets",
                column: "AssetType");

            migrationBuilder.CreateIndex(
                name: "IX_reserve_assets_ReserveId",
                table: "reserve_assets",
                column: "ReserveId");

            migrationBuilder.CreateIndex(
                name: "IX_reserve_assets_ValuationCurrency",
                table: "reserve_assets",
                column: "ValuationCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_reserve_rebalancings_RebalancingNumber",
                table: "reserve_rebalancings",
                column: "RebalancingNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reserve_rebalancings_ReserveId",
                table: "reserve_rebalancings",
                column: "ReserveId");

            migrationBuilder.CreateIndex(
                name: "IX_resolution_actions_ActionNumber",
                table: "resolution_actions",
                column: "ActionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_resolution_actions_ActionType",
                table: "resolution_actions",
                column: "ActionType");

            migrationBuilder.CreateIndex(
                name: "IX_resolution_actions_CentralBankId",
                table: "resolution_actions",
                column: "CentralBankId");

            migrationBuilder.CreateIndex(
                name: "IX_resolution_actions_TargetEntityId",
                table: "resolution_actions",
                column: "TargetEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_resolution_milestones_ResolutionActionId",
                table: "resolution_milestones",
                column: "ResolutionActionId");

            migrationBuilder.CreateIndex(
                name: "IX_ruling_orders_RulingId",
                table: "ruling_orders",
                column: "RulingId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_instructions_SettlementId",
                table: "settlement_instructions",
                column: "SettlementId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_positions_SettlementId",
                table: "settlement_positions",
                column: "SettlementId");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_daos_CreatedAtUtc",
                table: "sovereign_daos",
                column: "CreatedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_daos_IsActive",
                table: "sovereign_daos",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_daos_Name",
                table: "sovereign_daos",
                column: "Name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_guarantees_BeneficiaryId",
                table: "sovereign_guarantees",
                column: "BeneficiaryId");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_guarantees_GuaranteeNumber",
                table: "sovereign_guarantees",
                column: "GuaranteeNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_guarantees_TreasuryId",
                table: "sovereign_guarantees",
                column: "TreasuryId");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_guarantees_Type",
                table: "sovereign_guarantees",
                column: "Type");

            migrationBuilder.CreateIndex(
                name: "IX_sovereign_treasuries_Code",
                table: "sovereign_treasuries",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_standard_requirements_StandardId",
                table: "standard_requirements",
                column: "StandardId");

            migrationBuilder.CreateIndex(
                name: "IX_standards_StandardCode",
                table: "standards",
                column: "StandardCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_standards_StandardsAuthorityId",
                table: "standards",
                column: "StandardsAuthorityId");

            migrationBuilder.CreateIndex(
                name: "IX_standards_authorities_Code",
                table: "standards_authorities",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_supervisory_actions_ActionNumber",
                table: "supervisory_actions",
                column: "ActionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_supervisory_actions_ActionType",
                table: "supervisory_actions",
                column: "ActionType");

            migrationBuilder.CreateIndex(
                name: "IX_supervisory_actions_CentralBankId",
                table: "supervisory_actions",
                column: "CentralBankId");

            migrationBuilder.CreateIndex(
                name: "IX_supervisory_actions_TargetEntityId",
                table: "supervisory_actions",
                column: "TargetEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_supervisory_findings_SupervisoryActionId",
                table: "supervisory_findings",
                column: "SupervisoryActionId");

            migrationBuilder.CreateIndex(
                name: "IX_systemic_insurance_funds_Code",
                table: "systemic_insurance_funds",
                column: "Code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_title_encumbrances_TitleRegistrationId",
                table: "title_encumbrances",
                column: "TitleRegistrationId");

            migrationBuilder.CreateIndex(
                name: "IX_title_registrations_CustodialTrustId",
                table: "title_registrations",
                column: "CustodialTrustId");

            migrationBuilder.CreateIndex(
                name: "IX_title_registrations_IsActive",
                table: "title_registrations",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_title_registrations_LegalOwnerId",
                table: "title_registrations",
                column: "LegalOwnerId");

            migrationBuilder.CreateIndex(
                name: "IX_title_registrations_TitleNumber",
                table: "title_registrations",
                column: "TitleNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_title_registrations_TitleType",
                table: "title_registrations",
                column: "TitleType");

            migrationBuilder.CreateIndex(
                name: "IX_title_transfers_TitleRegistrationId",
                table: "title_transfers",
                column: "TitleRegistrationId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_transactions_TransactionReference",
                table: "treasury_transactions",
                column: "TransactionReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_transactions_TreasuryId",
                table: "treasury_transactions",
                column: "TreasuryId");

            migrationBuilder.CreateIndex(
                name: "IX_vault_attestation_lines_VaultAttestationId",
                table: "vault_attestation_lines",
                column: "VaultAttestationId");

            migrationBuilder.CreateIndex(
                name: "IX_vault_attestations_AttestationNumber",
                table: "vault_attestations",
                column: "AttestationNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_vault_attestations_CustodialTrustId",
                table: "vault_attestations",
                column: "CustodialTrustId");

            migrationBuilder.CreateIndex(
                name: "IX_waterfall_executions_ExecutionNumber",
                table: "waterfall_executions",
                column: "ExecutionNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_waterfall_executions_TriggerEntityId",
                table: "waterfall_executions",
                column: "TriggerEntityId");

            migrationBuilder.CreateIndex(
                name: "IX_waterfall_executions_TriggerEvent",
                table: "waterfall_executions",
                column: "TriggerEvent");

            migrationBuilder.CreateIndex(
                name: "IX_waterfall_tier_configs_WaterfallId",
                table: "waterfall_tier_configs",
                column: "WaterfallId");

            migrationBuilder.CreateIndex(
                name: "IX_waterfall_tier_executions_WaterfallExecutionId",
                table: "waterfall_tier_executions",
                column: "WaterfallExecutionId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "accreditation_reviews");

            migrationBuilder.DropTable(
                name: "affected_creditors");

            migrationBuilder.DropTable(
                name: "agreement_signatures");

            migrationBuilder.DropTable(
                name: "arbitrators");

            migrationBuilder.DropTable(
                name: "asset_valuations");

            migrationBuilder.DropTable(
                name: "audit_evidences");

            migrationBuilder.DropTable(
                name: "audit_findings");

            migrationBuilder.DropTable(
                name: "audit_reports");

            migrationBuilder.DropTable(
                name: "audit_team_members");

            migrationBuilder.DropTable(
                name: "beneficial_ownerships");

            migrationBuilder.DropTable(
                name: "budget_line_items");

            migrationBuilder.DropTable(
                name: "budget_transfers");

            migrationBuilder.DropTable(
                name: "capital_rules");

            migrationBuilder.DropTable(
                name: "certification_audits");

            migrationBuilder.DropTable(
                name: "certification_conditions");

            migrationBuilder.DropTable(
                name: "chamber_members");

            migrationBuilder.DropTable(
                name: "chamber_votes");

            migrationBuilder.DropTable(
                name: "claim_documents");

            migrationBuilder.DropTable(
                name: "claim_payments");

            migrationBuilder.DropTable(
                name: "constitutional_events");

            migrationBuilder.DropTable(
                name: "correspondent_relationships");

            migrationBuilder.DropTable(
                name: "coverage_conditions");

            migrationBuilder.DropTable(
                name: "dispute_documents");

            migrationBuilder.DropTable(
                name: "dispute_hearings");

            migrationBuilder.DropTable(
                name: "dispute_submissions");

            migrationBuilder.DropTable(
                name: "emergency_frameworks");

            migrationBuilder.DropTable(
                name: "enforcement_actions");

            migrationBuilder.DropTable(
                name: "forensic_access_requests");

            migrationBuilder.DropTable(
                name: "governance_controls");

            migrationBuilder.DropTable(
                name: "guarantee_events");

            migrationBuilder.DropTable(
                name: "insurance_contributions");

            migrationBuilder.DropTable(
                name: "license_conditions");

            migrationBuilder.DropTable(
                name: "license_reviews");

            migrationBuilder.DropTable(
                name: "liquidity_backstop_drawdowns");

            migrationBuilder.DropTable(
                name: "lolr_drawdowns");

            migrationBuilder.DropTable(
                name: "lolr_repayments");

            migrationBuilder.DropTable(
                name: "member_accounts");

            migrationBuilder.DropTable(
                name: "member_contacts");

            migrationBuilder.DropTable(
                name: "monetary_policy_decisions");

            migrationBuilder.DropTable(
                name: "network_services");

            migrationBuilder.DropTable(
                name: "oversight_appointments");

            migrationBuilder.DropTable(
                name: "payout_automation_rules");

            migrationBuilder.DropTable(
                name: "proof_of_reserves_asset_lines");

            migrationBuilder.DropTable(
                name: "proposal_amendments");

            migrationBuilder.DropTable(
                name: "rebalancing_trades");

            migrationBuilder.DropTable(
                name: "rehypothecation_events");

            migrationBuilder.DropTable(
                name: "requirement_assessments");

            migrationBuilder.DropTable(
                name: "reserve_allocations");

            migrationBuilder.DropTable(
                name: "resolution_milestones");

            migrationBuilder.DropTable(
                name: "ruling_orders");

            migrationBuilder.DropTable(
                name: "settlement_instructions");

            migrationBuilder.DropTable(
                name: "settlement_positions");

            migrationBuilder.DropTable(
                name: "standard_requirements");

            migrationBuilder.DropTable(
                name: "supervisory_findings");

            migrationBuilder.DropTable(
                name: "title_encumbrances");

            migrationBuilder.DropTable(
                name: "title_transfers");

            migrationBuilder.DropTable(
                name: "treasury_transactions");

            migrationBuilder.DropTable(
                name: "vault_attestation_lines");

            migrationBuilder.DropTable(
                name: "waterfall_tier_configs");

            migrationBuilder.DropTable(
                name: "waterfall_tier_executions");

            migrationBuilder.DropTable(
                name: "auditor_accreditations");

            migrationBuilder.DropTable(
                name: "network_agreements");

            migrationBuilder.DropTable(
                name: "reserve_assets");

            migrationBuilder.DropTable(
                name: "audit_engagements");

            migrationBuilder.DropTable(
                name: "budgets");

            migrationBuilder.DropTable(
                name: "certifications");

            migrationBuilder.DropTable(
                name: "chambers");

            migrationBuilder.DropTable(
                name: "insurance_claims");

            migrationBuilder.DropTable(
                name: "insurance_coverages");

            migrationBuilder.DropTable(
                name: "disputes");

            migrationBuilder.DropTable(
                name: "forensic_investigations");

            migrationBuilder.DropTable(
                name: "governance_audits");

            migrationBuilder.DropTable(
                name: "sovereign_guarantees");

            migrationBuilder.DropTable(
                name: "licenses");

            migrationBuilder.DropTable(
                name: "lolr_facilities");

            migrationBuilder.DropTable(
                name: "network_members");

            migrationBuilder.DropTable(
                name: "proof_of_reserves");

            migrationBuilder.DropTable(
                name: "governance_proposals");

            migrationBuilder.DropTable(
                name: "reserve_rebalancings");

            migrationBuilder.DropTable(
                name: "rehypothecation_controls");

            migrationBuilder.DropTable(
                name: "conformity_assessments");

            migrationBuilder.DropTable(
                name: "resolution_actions");

            migrationBuilder.DropTable(
                name: "arbitration_rulings");

            migrationBuilder.DropTable(
                name: "network_settlements");

            migrationBuilder.DropTable(
                name: "standards");

            migrationBuilder.DropTable(
                name: "supervisory_actions");

            migrationBuilder.DropTable(
                name: "title_registrations");

            migrationBuilder.DropTable(
                name: "vault_attestations");

            migrationBuilder.DropTable(
                name: "default_waterfalls");

            migrationBuilder.DropTable(
                name: "waterfall_executions");

            migrationBuilder.DropTable(
                name: "audit_authorities");

            migrationBuilder.DropTable(
                name: "sovereign_treasuries");

            migrationBuilder.DropTable(
                name: "sovereign_daos");

            migrationBuilder.DropTable(
                name: "commonwealth_reserves");

            migrationBuilder.DropTable(
                name: "arbitration_courts");

            migrationBuilder.DropTable(
                name: "peoples_bank_networks");

            migrationBuilder.DropTable(
                name: "standards_authorities");

            migrationBuilder.DropTable(
                name: "central_banks");

            migrationBuilder.DropTable(
                name: "custodial_trusts");

            migrationBuilder.DropTable(
                name: "systemic_insurance_funds");
        }
    }
}
