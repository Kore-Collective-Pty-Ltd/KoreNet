using UCC.Module.Models;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace UCC.Module.Services;

public class UCCDeedService : IUCCDeedService
{
    private readonly ILogger<UCCDeedService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    
    private static readonly ConcurrentDictionary<string, UCCDeedOfAssignment> _deeds = new();
    
    public UCCDeedService(
        ILogger<UCCDeedService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        
        InitializeDefaultDeeds();
    }
    
    private void InitializeDefaultDeeds()
    {
        var deed = new UCCDeedOfAssignment
        {
            DeedId = "DA-LPBC-000019",
            UccFilingNumber = "20242067079",
            MasterIdNumber = "20242067079",
            ValidationNumber = "20242067079",
            DebtorName = "Organisation Mondiale DU Numerique, L.P.B.C.",
            SecuredParty = "Organisation Mondiale DU Numerique, LPBCA",
            AssignorName = "CENTRALE BANQUE OF ORGANISATION MONDIALE DU NUMERIQUE",
            AssignorAddress = "1942 Broadway Street, STE 314C, Boulder, CO 80302, United States",
            AssignorRegistrationNumber = "20241534372",
            AssignorLei = "98450070C57395F6B906",
            EntityCreatedDate = new DateTime(2024, 5, 15),
            AssigneeName = "Kore Collective Pty Ltd",
            // PRODUCTION ENFORCEMENT: UCC assignee details must be explicitly configured
            AssigneeContact = Environment.GetEnvironmentVariable("UCC_ASSIGNEE_CONTACT") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: UCC_ASSIGNEE_CONTACT must be configured."),
            AssigneeEmail = Environment.GetEnvironmentVariable("UCC_ASSIGNEE_EMAIL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: UCC_ASSIGNEE_EMAIL must be configured."),
            AssigneePhone = Environment.GetEnvironmentVariable("UCC_ASSIGNEE_PHONE") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: UCC_ASSIGNEE_PHONE must be configured."),
            Purpose = "ANY AND ALL LAWFUL PURPOSES TOWARDS EPTE",
            Beneficiary = "Multiple Payees",
            CollateralDescription = "Assignment No. DA-LPBC-000019. The financing statement covers the following collateral: Assignee(s) Payee Kore Collective Pty Ltd Purpose (Not Specifically Limited To) ANY AND ALL LAWFUL PURPOSES TOWARDS EPTE Beneficiary Multiple Payees",
            AssignmentAmount = 100000000000000.00m, // €100 trillion
            Currency = "EUR",
            WalletValueHex = "0x5AF3107A4000",
            WalletIncludes = "GRU-Euro-TRI M00/M0/M1",
            M1Value = 100000000000000.00m, // €100,000 B
            M0Value = 20000000000000.00m,   // €20,000 B
            M00AssignedAmount = 4000000000000.00m, // €4,000 B
            AssignmentDate = new DateTime(2024, 7, 23, 17, 14, 11, DateTimeKind.Utc),
            FilingDate = new DateTime(2024, 7, 23, 17, 14, 11, DateTimeKind.Utc),
            FilingAmount = 8.00m,
            Jurisdiction = "US",
            FilingState = "CO",
            ValidationStatus = "PENDING",
            FundsValidated = false,
            UllBroadcasted = false,
            LedgerRecorded = false,
            TreasuryVerified = false,
            Timestamp = DateTime.UtcNow,
            AttachmentFileName = "Deed of Assignment - DA-LPBC000019 -Kore Collective Pty Ltd.pdf",
            AttachmentUploadDate = new DateTime(2024, 7, 23, 16, 56, 21, DateTimeKind.Utc),
            Metadata = new Dictionary<string, object>
            {
                ["alternativeDesignation"] = "Multiple Terms",
                ["financingStatementType"] = "Non-UCC Lien",
                ["debtorIsTransmittingUtility"] = true,
                ["securedPartyIsAssignor"] = true,
                ["governingLaw"] = "Organisation Mondiale Du Numerique, L.P.B.C.",
                ["bindingEffect"] = "Deemed legally binding and enforceable without signature when recorded",
                ["effectiveDate"] = "Date of recording",
                ["documentationPurpose"] = "Documentation and archiving"
            }
        };
        
        _deeds.TryAdd(deed.DeedId, deed);
        _logger.LogInformation("Initialized UCC deed storage with DA-LPBC-000019 (€100 trillion assignment to Kore Collective)");
    }
    
    public Task<UCCDeedOfAssignment?> GetDeedByIdAsync(string deedId)
    {
        _deeds.TryGetValue(deedId, out var deed);
        return Task.FromResult(deed); // Production: sync result wrapped
    }
    
    public Task<UCCDeedOfAssignment?> GetDeedByFilingNumberAsync(string filingNumber)
    {
        var deed = _deeds.Values.FirstOrDefault(d => d.UccFilingNumber == filingNumber);
        return Task.FromResult(deed); // Production: sync result wrapped
    }
    
    public Task<List<UCCDeedOfAssignment>> GetRecentDeedsAsync(int sinceMinutes = 5)
    {
        var cutoffTime = DateTime.UtcNow.AddMinutes(-sinceMinutes);
        var recentDeeds = _deeds.Values
            .Where(d => d.Timestamp >= cutoffTime)
            .OrderByDescending(d => d.Timestamp)
            .ToList();
        
        _logger.LogInformation("Retrieved {Count} recent UCC deeds (since {Minutes} minutes ago)", recentDeeds.Count, sinceMinutes);
        return Task.FromResult(recentDeeds); // Production: sync result wrapped
    }
    
    public Task<List<UCCDeedOfAssignment>> GetAllDeedsAsync()
    {
        var allDeeds = _deeds.Values.OrderByDescending(d => d.Timestamp).ToList();
        return Task.FromResult(allDeeds); // Production: sync result wrapped
    }
    
    public async Task<UCCDeedOfAssignment> RegisterDeedAsync(UCCDeedOfAssignment deed)
    {
        if (string.IsNullOrEmpty(deed.DeedId))
        {
            deed.DeedId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }
        
        deed.Timestamp = DateTime.UtcNow;
        _deeds.AddOrUpdate(deed.DeedId, deed, (key, existing) => deed);
        
        await _structuredLogger.LogAsync("UCC.DeedRegistered", new 
        { 
            deed.DeedId, 
            deed.UccFilingNumber, 
            deed.AssignmentAmount, 
            deed.Currency,
            deed.AssigneeName
        }, LogLevel.Information);
        
        await _auditTrail.LogAsync("UCC.DeedRegistration", new 
        { 
            deed.DeedId, 
            deed.UccFilingNumber,
            Action = "Registered"
        });
        
        _logger.LogInformation("Registered UCC deed {DeedId} - {FilingNumber} for {Amount} {Currency}", 
            deed.DeedId, deed.UccFilingNumber, deed.AssignmentAmount, deed.Currency);
        
        return deed;
    }
    
    public async Task<bool> UpdateDeedValidationStatusAsync(string deedId, string validationStatus, bool fundsValidated, bool treasuryVerified)
    {
        if (!_deeds.TryGetValue(deedId, out var deed))
        {
            return false;
        }
        
        deed.ValidationStatus = validationStatus;
        deed.FundsValidated = fundsValidated;
        deed.TreasuryVerified = treasuryVerified;
        
        await _auditTrail.LogAsync("UCC.DeedValidationUpdated", new 
        { 
            deedId, 
            validationStatus, 
            fundsValidated, 
            treasuryVerified 
        });
        
        return true;
    }
    
    public async Task<bool> UpdateDeedBroadcastStatusAsync(string deedId, bool ullBroadcasted, bool ledgerRecorded)
    {
        if (!_deeds.TryGetValue(deedId, out var deed))
        {
            return false;
        }
        
        deed.UllBroadcasted = ullBroadcasted;
        deed.LedgerRecorded = ledgerRecorded;
        
        await _auditTrail.LogAsync("UCC.DeedBroadcastUpdated", new 
        { 
            deedId, 
            ullBroadcasted, 
            ledgerRecorded 
        });
        
        return true;
    }
}
