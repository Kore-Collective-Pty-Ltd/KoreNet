namespace KoreNation.Genesis.Services;

public interface IKoreNationGenesisService
{
    Task<IssueIdentityResultDto> IssueSovereignIdentityAsync(IssueIdentityRequestDto request, CancellationToken ct = default);
    Task<VerifyIdentityResultDto> VerifySovereignIdentityAsync(VerifyIdentityRequestDto request, CancellationToken ct = default);
    Task<RevokeSovereignIdentityResultDto> RevokeSovereignIdentityAsync(string identityId, string reason, string authorisingOfficerId, string correlationId, CancellationToken ct = default);
    Task<GenesisBlockResultDto> CreateGenesisBlockAsync(GenesisBlockRequestDto request, CancellationToken ct = default);
    Task<GenesisBlockDto> GetGenesisBlockAsync(string correlationId, CancellationToken ct = default);
    Task<RegisterFoundingMemberResultDto> RegisterFoundingMemberAsync(RegisterFoundingMemberRequestDto request, CancellationToken ct = default);
    Task<FoundingMemberDto> GetFoundingMemberAsync(string memberId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<FoundingMemberDto>> ListFoundingMembersAsync(string correlationId, CancellationToken ct = default);
    Task<ConstitutionHashResultDto> CommitConstitutionHashAsync(CommitConstitutionRequestDto request, CancellationToken ct = default);
    Task<ConstitutionDto> GetConstitutionAsync(string correlationId, CancellationToken ct = default);
    Task<RatificationResultDto> RatifyConstitutionAsync(RatificationRequestDto request, CancellationToken ct = default);
    Task<RatificationStatusDto> GetRatificationStatusAsync(string correlationId, CancellationToken ct = default);
    Task<SovereignDecreeResultDto> IssueSovereignDecreeAsync(SovereignDecreeRequestDto request, CancellationToken ct = default);
    Task<GenesisStateDto> GetGenesisStateAsync(string correlationId, CancellationToken ct = default);
}

public record IssueIdentityRequestDto(string HolderName, string HolderType, string NationalityCode, string? BiometricHash, IDictionary<string, string> Attributes, string IssuingOfficerId, string CorrelationId);
public record IssueIdentityResultDto(bool Success, string IdentityId, string IdentityHash, string Status, DateTime IssuedAt, DateTime ExpiresAt, string? ErrorMessage);
public record VerifyIdentityRequestDto(string IdentityId, string? IdentityHash, string? BiometricHash, string VerifierOrganisation, string CorrelationId);
public record VerifyIdentityResultDto(bool IsValid, string IdentityId, string Status, string HolderName, DateTime IssuedAt, DateTime ExpiresAt, string? InvalidReason);
public record RevokeSovereignIdentityResultDto(bool Success, string IdentityId, DateTime RevokedAt, string? ErrorMessage);
public record GenesisBlockRequestDto(string NationId, string NationName, string Sovereign, string? ConstitutionHash, IReadOnlyList<string> FoundingMemberIds, string AuthorisedById, string CorrelationId);
public record GenesisBlockResultDto(bool Success, string BlockHash, string NationId, int BlockHeight, DateTime CreatedAt, string? ErrorMessage);
public record GenesisBlockDto(string BlockHash, string NationId, string NationName, int BlockHeight, string Sovereign, IReadOnlyList<string> FoundingMemberIds, string? ConstitutionHash, DateTime CreatedAt);
public record RegisterFoundingMemberRequestDto(string MemberName, string OrganisationName, string Role, string PublicKey, IDictionary<string, string> Attributes, string AuthorisedById, string CorrelationId);
public record RegisterFoundingMemberResultDto(bool Success, string MemberId, string MemberName, DateTime RegisteredAt, string? ErrorMessage);
public record FoundingMemberDto(string MemberId, string MemberName, string OrganisationName, string Role, string PublicKey, bool IsActive, DateTime RegisteredAt);
public record CommitConstitutionRequestDto(string ConstitutionText, string Version, IReadOnlyList<string> AuthorIds, string AuthorisedById, string CorrelationId);
public record ConstitutionHashResultDto(bool Success, string ConstitutionHash, string Version, DateTime CommittedAt, string? ErrorMessage);
public record ConstitutionDto(string ConstitutionHash, string Version, string ConstitutionText, bool IsRatified, DateTime CommittedAt, DateTime? RatifiedAt, int RatificationCount);
public record RatificationRequestDto(string MemberId, string ConstitutionHash, string Signature, string CorrelationId);
public record RatificationResultDto(bool Success, string MemberId, string ConstitutionHash, bool QuorumMet, int CurrentRatifications, int RequiredRatifications, DateTime RatifiedAt, string? ErrorMessage);
public record RatificationStatusDto(string ConstitutionHash, bool IsFullyRatified, int RatificationCount, int RequiredRatifications, IReadOnlyList<string> RatifiedByMemberIds, IReadOnlyList<string> PendingMemberIds);
public record SovereignDecreeRequestDto(string DecreeTitle, string DecreeText, string DecreeType, string IssuedBySovereign, IReadOnlyList<string> WitnessIds, string CorrelationId);
public record SovereignDecreeResultDto(bool Success, string DecreeId, string DecreeHash, DateTime IssuedAt, string? ErrorMessage);
public record GenesisStateDto(string NationId, string NationName, bool IsInitialised, bool HasGenesisBlock, bool HasConstitution, bool IsConstitutionRatified, int FoundingMemberCount, int IssuedIdentityCount, DateTime LastUpdated);
