using UCC.Module.Models;

namespace UCC.Module.Services;

public interface IUCCDeedService
{
    Task<UCCDeedOfAssignment?> GetDeedByIdAsync(string deedId);
    Task<UCCDeedOfAssignment?> GetDeedByFilingNumberAsync(string filingNumber);
    Task<List<UCCDeedOfAssignment>> GetRecentDeedsAsync(int sinceMinutes = 5);
    Task<List<UCCDeedOfAssignment>> GetAllDeedsAsync();
    Task<UCCDeedOfAssignment> RegisterDeedAsync(UCCDeedOfAssignment deed);
    Task<bool> UpdateDeedValidationStatusAsync(string deedId, string validationStatus, bool fundsValidated, bool treasuryVerified);
    Task<bool> UpdateDeedBroadcastStatusAsync(string deedId, bool ullBroadcasted, bool ledgerRecorded);
}
