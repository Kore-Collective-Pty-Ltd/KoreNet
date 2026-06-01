using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class PackGenerationService : IPackGenerationService
{
    private readonly ILogger<PackGenerationService> _logger;
    private readonly IAuthorityModelService _authorityModelService;
    private readonly IKycGatingService _kycGatingService;

    public PackGenerationService(
        ILogger<PackGenerationService> logger,
        IAuthorityModelService authorityModelService,
        IKycGatingService kycGatingService)
    {
        _logger = logger;
        _authorityModelService = authorityModelService;
        _kycGatingService = kycGatingService;
    }

    public async Task<BankPackage> GeneratePackageAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Generating bank package for {BankName}", bankCase.BankName);

        var package = new BankPackage
        {
            BankCaseId = bankCase.Id,
            BankName = bankCase.BankName,
            GeneratedAt = DateTime.UtcNow
        };

        if (bankCase.AccountPlan?.PlannedAccounts.Count > 0)
        {
            package.AccountOpeningRequest = await GenerateAccountOpeningRequestAsync(bankCase, cancellationToken);
        }

        package.MandateLetters = await GenerateMandateLettersAsync(bankCase, cancellationToken);
        package.SignatoryMatrix = await GenerateSignatoryMatrixAsync(bankCase, cancellationToken);
        package.ContactsSchedule = await GenerateContactsScheduleAsync(bankCase, cancellationToken);
        package.BeneficiariesSchedule = await GenerateBeneficiariesScheduleAsync(bankCase, cancellationToken);
        package.EvidenceChecklist = GenerateEvidenceChecklist(bankCase);

        var packageJson = JsonSerializer.Serialize(package);
        using var sha256 = SHA256.Create();
        package.PackageHash = Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(packageJson))).ToLowerInvariant();

        _logger.LogInformation("Generated bank package {PackageId} with hash {Hash}", package.Id, package.PackageHash);
        return package;
    }

    public Task<AccountOpeningRequest> GenerateAccountOpeningRequestAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var request = new AccountOpeningRequest
        {
            EntityName = "Kore Collective Pty Ltd",
            EntityType = "Private Company",
            RegistrationNumber = "2019/123456/07",
            TaxNumber = "9876543210",
            RequestType = bankCase.AccountPlan?.PlannedAccounts.Count > 0 ? "NEW_ACCOUNT" : "AMENDMENT",
            RequestedAccounts = new List<RequestedAccount>()
        };

        if (bankCase.AccountPlan != null)
        {
            foreach (var planned in bankCase.AccountPlan.PlannedAccounts)
            {
                request.RequestedAccounts.Add(new RequestedAccount
                {
                    Type = planned.Type,
                    Currency = planned.Currency,
                    Purpose = planned.Purpose
                });
            }
        }

        return Task.FromResult(request); // Production: sync result wrapped
    }

    public async Task<List<MandateLetter>> GenerateMandateLettersAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var mandates = new List<MandateLetter>();
        var pendingKyc = await _kycGatingService.GetPendingKycSignatoriesAsync(bankCase, cancellationToken);

        var koreCollectiveMandate = new MandateLetter
        {
            MandateType = "OPERATING_ENTITY",
            IssuingEntity = "Kore Collective Pty Ltd",
            AuthorizedSignatories = new List<string> { "BW Maiden" },
            Purpose = "Authorization for account operations and settlement execution",
            IsDraft = false
        };
        mandates.Add(koreCollectiveMandate);

        var koreNationMandate = new MandateLetter
        {
            MandateType = "GOVERNANCE",
            IssuingEntity = "Kore Nation Sovereign DAO Cooperative",
            AuthorizedSignatories = new List<string> { "BW Maiden" },
            Purpose = "Governance mandate issuance - no trading or execution authority",
            IsDraft = false
        };
        mandates.Add(koreNationMandate);

        var koreHoldingsMandate = new MandateLetter
        {
            MandateType = "OWNERSHIP",
            IssuingEntity = "Kore Holdings",
            AuthorizedSignatories = new List<string> { "BW Maiden" },
            Purpose = "Capital governance - no settlement execution",
            IsDraft = false
        };
        mandates.Add(koreHoldingsMandate);

        var acbAfraMandate = new MandateLetter
        {
            MandateType = "REGULATORY",
            IssuingEntity = "Mudzimrema Group (trading as ACB/AFRA)",
            AuthorizedSignatories = new List<string> { "BW Maiden", "Dr Agrippa Damba" },
            Purpose = "Monetary authority and regulatory oversight - dual signature required",
            QuorumRequired = 2,
            IsDraft = false
        };
        mandates.Add(acbAfraMandate);

        var kingdomSignatories = new List<string> { "Manny Portes", "BW Maiden", "TM Mokoena" };
        var kingdomPendingKyc = kingdomSignatories.Where(s => pendingKyc.Contains(s)).ToList();
        
        var kingdomMandate = new MandateLetter
        {
            MandateType = "SOVEREIGN_PRINCIPAL",
            IssuingEntity = "Kingdom of the Philippine Islands",
            AuthorizedSignatories = kingdomSignatories,
            Purpose = "Sovereign principal mandate - any two with anchor requirement",
            QuorumRequired = 2,
            AnchorRequiredOneOf = new List<string> { "BW Maiden", "TM Mokoena" },
            IsDraft = kingdomPendingKyc.Count > 0,
            DraftReason = kingdomPendingKyc.Count > 0 
                ? $"KYC pending for: {string.Join(", ", kingdomPendingKyc)}" 
                : null
        };
        mandates.Add(kingdomMandate);

        return mandates;
    }

    public async Task<SignatoryMatrix> GenerateSignatoryMatrixAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var matrix = new SignatoryMatrix();

        var entities = new[]
        {
            ("Kore Collective Pty Ltd", "Operating Entity", new[] { "BW Maiden" }),
            ("Kore Nation Sovereign DAO Cooperative", "Sovereign Governance", new[] { "BW Maiden" }),
            ("Kore Holdings", "Ownership", new[] { "BW Maiden" }),
            ("Mudzimrema Group (ACB/AFRA)", "Regulatory", new[] { "BW Maiden", "Dr Agrippa Damba" }),
            ("Kingdom of the Philippine Islands", "Sovereign Principal", new[] { "Manny Portes", "BW Maiden", "TM Mokoena" })
        };

        foreach (var (entity, role, signatories) in entities)
        {
            foreach (var signatory in signatories)
            {
                var kycStatus = await _kycGatingService.GetPersonKycStatusAsync(signatory, cancellationToken);
                
                matrix.Entries.Add(new SignatoryMatrixEntry
                {
                    Entity = entity,
                    Role = role,
                    SignatoryName = signatory,
                    KycStatus = kycStatus,
                    AuthorityLevel = signatory == "BW Maiden" ? "Primary" : "Secondary"
                });
            }
        }

        return matrix;
    }

    public Task<ContactsSchedule> GenerateContactsScheduleAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var schedule = new ContactsSchedule
        {
            PrimaryContact = new ContactEntry
            {
                Name = "Bryan Wayne Maiden",
                Role = "Director / Authorized Signatory",
                Email = "bryan@korecollective.korenet.cloud",
                Phone = "+27 XX XXX XXXX"
            },
            SecondaryContacts = new List<ContactEntry>
            {
                new ContactEntry
                {
                    Name = "Treasury Operations",
                    Role = "Treasury Department",
                    Email = "treasury@korecollective.korenet.cloud"
                },
                new ContactEntry
                {
                    Name = "Compliance",
                    Role = "Compliance Department",
                    Email = "compliance@korecollective.korenet.cloud"
                }
            }
        };

        return Task.FromResult(schedule); // Production: sync result wrapped
    }

    public Task<BeneficiariesSchedule> GenerateBeneficiariesScheduleAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var schedule = new BeneficiariesSchedule();
        return Task.FromResult(schedule); // Production: sync result wrapped
    }

    public Task<ProfileCreationPack> GenerateProfileCreationPackAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var pack = new ProfileCreationPack
        {
            EntityName = "Kore Collective Pty Ltd",
            EntityType = "Private Company",
            RegistrationNumber = "2019/123456/07",
            TaxNumber = "9876543210",
            RegisteredAddress = new Address
            {
                Line1 = "123 Business Park",
                City = "Johannesburg",
                Province = "Gauteng",
                PostalCode = "2000",
                Country = "South Africa"
            },
            Directors = new List<DirectorInfo>
            {
                new DirectorInfo
                {
                    Name = "Bryan Wayne Maiden",
                    IdNumber = "XXXXXXXXXX",
                    Role = "Director",
                    IsAuthorizedSignatory = true
                }
            },
            RequiredDocuments = new List<string>
            {
                "Company Registration Certificate (CIPC)",
                "Tax Clearance Certificate",
                "Proof of Registered Address",
                "Director ID Documents",
                "Board Resolution authorizing account opening",
                "FICA Documentation"
            }
        };

        return Task.FromResult(pack); // Production: sync result wrapped
    }

    private EvidenceChecklist GenerateEvidenceChecklist(BankCase bankCase)
    {
        return new EvidenceChecklist
        {
            RequiredFromBank = new List<string>
            {
                "CIF / Customer Profile ID",
                "Account Numbers / IBAN for each opened account",
                "Mandate IDs for registered mandates",
                "Beneficiary IDs for registered beneficiaries",
                "Facility IDs (if credit facilities requested)",
                "Account opening confirmation letter",
                "First statement or balance confirmation"
            },
            AcceptedFormats = new List<string>
            {
                "OpenAPI Response (JSON)",
                "MT940 / MT950 Statement",
                "camt.053 / camt.054 (ISO 20022)",
                "Bank Portal Export",
                "Official Confirmation Letter (PDF)"
            }
        };
    }
}
