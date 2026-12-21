using KoreNation.Module.Services;
using Moq;
using Xunit;

namespace KoreNation.Module.Tests;

public class KoreNationGrpcServiceTests
{
    private static CreateGlobalPassportRequest PassportRequest(string koreId = "KORE-ENT-0A1B2C3D-4E5F") => new()
    {
        KoreId = koreId,
        EntityType = "INDIVIDUAL",
        EntityName = "Test Citizen",
        ClearanceLevel = 2,
        Roles = { "citizen" },
        Jurisdictions = { "ZA" }
    };

    [Fact]
    public async Task CreateGlobalPassport_PersistsAcrossServiceInstances()
    {
        var h = new GrpcHarness();
        var created = await h.CreateService().CreateGlobalPassport(PassportRequest(), h.Context);

        Assert.True(created.Success, created.ErrorMessage);
        Assert.StartsWith("PASSPORT-", created.PassportId);
        Assert.False(string.IsNullOrEmpty(created.JwtToken));

        // A fresh service instance (another replica) sees the same registry.
        var validation = await h.CreateService().ValidateGlobalPassport(
            new ValidateGlobalPassportRequest { PassportId = created.PassportId.ToLowerInvariant() }, h.Context);
        Assert.True(validation.IsValid, validation.ErrorMessage);
        Assert.Equal("KORE-ENT-0A1B2C3D-4E5F", validation.KoreId);
        Assert.Contains("citizen", validation.ActiveRoles);
        h.Audit.Verify(a => a.LogAsync("KoreNation.PassportCreated", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task CreateGlobalPassport_FailsClosedWithoutSigningKey()
    {
        var h = new GrpcHarness();
        var created = await h.CreateService(withSigningKey: false).CreateGlobalPassport(PassportRequest(), h.Context);

        Assert.False(created.Success);
        Assert.Contains("JWT signing key", created.ErrorMessage);
        Assert.Empty(await h.Registry.LoadAsync<object>("passports"));
    }

    [Fact]
    public async Task CreateGlobalPassport_RequiresKoreIdAndName()
    {
        var h = new GrpcHarness();
        var created = await h.CreateService().CreateGlobalPassport(new CreateGlobalPassportRequest { EntityName = "x" }, h.Context);
        Assert.False(created.Success);
    }

    [Fact]
    public async Task ValidateGlobalPassport_RejectsRevokedAndExpired()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var revoked = await svc.CreateGlobalPassport(PassportRequest(), h.Context);
        var expiring = await svc.CreateGlobalPassport(PassportRequest("KORE-ENT-11111111-2222"), h.Context);

        var revoke = await svc.RevokeGlobalPassport(new RevokeGlobalPassportRequest
        {
            PassportId = revoked.PassportId, RevokedBy = "registrar", Reason = "test"
        }, h.Context);
        Assert.True(revoke.Success);

        var revokedResult = await svc.ValidateGlobalPassport(new ValidateGlobalPassportRequest { PassportId = revoked.PassportId }, h.Context);
        Assert.False(revokedResult.IsValid);
        Assert.Contains("revoked", revokedResult.ErrorMessage);

        h.Clock.Advance(TimeSpan.FromMinutes(61));
        var expiredResult = await svc.ValidateGlobalPassport(new ValidateGlobalPassportRequest { PassportId = expiring.PassportId }, h.Context);
        Assert.False(expiredResult.IsValid);
        Assert.Contains("expired", expiredResult.ErrorMessage);
    }

    [Fact]
    public async Task RevokeGlobalPassport_RequiresRevokerAndIsIdempotent()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var passport = await svc.CreateGlobalPassport(PassportRequest(), h.Context);

        var missingRevoker = await svc.RevokeGlobalPassport(new RevokeGlobalPassportRequest { PassportId = passport.PassportId }, h.Context);
        Assert.False(missingRevoker.Success);

        var first = await svc.RevokeGlobalPassport(new RevokeGlobalPassportRequest { PassportId = passport.PassportId, RevokedBy = "r" }, h.Context);
        h.Clock.Advance(TimeSpan.FromMinutes(5));
        var second = await svc.RevokeGlobalPassport(new RevokeGlobalPassportRequest { PassportId = passport.PassportId, RevokedBy = "r2" }, h.Context);

        Assert.True(first.Success);
        Assert.True(second.Success);
        Assert.Equal(first.RevokedAt, second.RevokedAt);
        h.Audit.Verify(a => a.LogAsync("KoreNation.PassportRevoked", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task RegisterCitizen_BindsPassportKoreIdAndRejectsDuplicates()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var passport = await svc.CreateGlobalPassport(PassportRequest(), h.Context);

        var citizen = await svc.RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "Test Citizen", Email = "Citizen@Example.org", Jurisdiction = "ZA",
            PassportId = passport.PassportId, InitialClearance = 1, InitialRoles = { "citizen" }
        }, h.Context);
        Assert.True(citizen.Success, citizen.ErrorMessage);
        Assert.Equal(passport.KoreId, citizen.KoreId);
        Assert.StartsWith("CIT-", citizen.CitizenId);

        var dupEmail = await svc.RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "Other", Email = "citizen@example.org", Jurisdiction = "ZA"
        }, h.Context);
        Assert.False(dupEmail.Success);
        Assert.Contains("email", dupEmail.ErrorMessage);

        var dupPassport = await svc.RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "Other", Email = "other@example.org", Jurisdiction = "ZA", PassportId = passport.PassportId
        }, h.Context);
        Assert.False(dupPassport.Success);
        Assert.Contains("already bound", dupPassport.ErrorMessage);
    }

    [Fact]
    public async Task RegisterCitizen_WithoutPassportGeneratesEntityKoreId()
    {
        var h = new GrpcHarness();
        var citizen = await h.CreateService().RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "No Passport", Email = "np@example.org", Jurisdiction = "ZA"
        }, h.Context);
        Assert.True(citizen.Success, citizen.ErrorMessage);
        Assert.True(new Common.Fabric.Services.KoreIdService().ValidateKoreId(citizen.KoreId), citizen.KoreId);
    }

    [Fact]
    public async Task RegisterCitizen_RejectsRevokedPassport()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var passport = await svc.CreateGlobalPassport(PassportRequest(), h.Context);
        await svc.RevokeGlobalPassport(new RevokeGlobalPassportRequest { PassportId = passport.PassportId, RevokedBy = "r" }, h.Context);

        var citizen = await svc.RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "x", Email = "x@example.org", PassportId = passport.PassportId
        }, h.Context);
        Assert.False(citizen.Success);
    }

    [Fact]
    public async Task CitizenLookups_ResolveByCitizenIdOrKoreIdScan()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var citizen = await svc.RegisterCitizen(new RegisterCitizenRequest
        {
            FullName = "Lookup", Email = "lookup@example.org", Jurisdiction = "ZA", InitialClearance = 1
        }, h.Context);

        var byId = await svc.GetCitizenProfile(new GetCitizenProfileRequest { CitizenId = citizen.CitizenId }, h.Context);
        var byKoreId = await svc.GetCitizenProfile(new GetCitizenProfileRequest { CitizenId = citizen.KoreId.ToLowerInvariant() }, h.Context);
        Assert.Equal(citizen.CitizenId, byId.CitizenId);
        Assert.Equal(citizen.CitizenId, byKoreId.CitizenId);

        var validation = await svc.ValidateCitizenship(new ValidateCitizenshipRequest { CitizenId = citizen.KoreId }, h.Context);
        Assert.True(validation.IsValid, validation.ErrorMessage);

        var missing = await Assert.ThrowsAsync<Grpc.Core.RpcException>(() =>
            svc.GetCitizenProfile(new GetCitizenProfileRequest { CitizenId = "CIT-UNKNOWN" }, h.Context));
        Assert.Equal(Grpc.Core.StatusCode.NotFound, missing.StatusCode);
    }

    [Fact]
    public async Task UpdateCitizenClearance_ValidatesRangeAndActor()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var citizen = await svc.RegisterCitizen(new RegisterCitizenRequest { FullName = "C", Email = "c@example.org" }, h.Context);

        Assert.False((await svc.UpdateCitizenClearance(new UpdateCitizenClearanceRequest { CitizenId = citizen.CitizenId, NewClearanceLevel = 6, UpdatedBy = "a" }, h.Context)).Success);
        Assert.False((await svc.UpdateCitizenClearance(new UpdateCitizenClearanceRequest { CitizenId = citizen.CitizenId, NewClearanceLevel = 3 }, h.Context)).Success);

        var updated = await svc.UpdateCitizenClearance(new UpdateCitizenClearanceRequest { CitizenId = citizen.CitizenId, NewClearanceLevel = 3, UpdatedBy = "a" }, h.Context);
        Assert.True(updated.Success, updated.ErrorMessage);
        var profile = await svc.GetCitizenProfile(new GetCitizenProfileRequest { CitizenId = citizen.CitizenId }, h.Context);
        Assert.Equal(3, profile.ClearanceLevel);
    }

    [Fact]
    public async Task CreateGovernanceProposal_ValidatesDeadline()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();

        var bad = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p", VotingDeadline = "not-a-date" }, h.Context);
        Assert.False(bad.Success);

        var past = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p", VotingDeadline = "2020-01-01T00:00:00Z" }, h.Context);
        Assert.False(past.Success);

        var explicitDeadline = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p", VotingDeadline = "2026-12-08T10:00:00Z" }, h.Context);
        Assert.True(explicitDeadline.Success, explicitDeadline.ErrorMessage);
        Assert.Equal("2026-12-08T10:00:00.0000000Z", explicitDeadline.VotingDeadline);

        var defaulted = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p" }, h.Context);
        Assert.Equal("2026-12-14T10:00:00.0000000Z", defaulted.VotingDeadline);
        Assert.Equal("OPEN", defaulted.Status);
    }

    [Fact]
    public async Task VoteOnProposal_RejectsDuplicateVotesCaseInsensitivelyAfterRoundTrip()
    {
        var h = new GrpcHarness();
        var proposal = await h.CreateService().CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p" }, h.Context);

        var first = await h.CreateService().VoteOnProposal(new VoteOnProposalRequest { ProposalId = proposal.ProposalId, VoterId = "Voter-1", VoteFor = true }, h.Context);
        Assert.True(first.Success, first.ErrorMessage);

        // Fresh service instance: the voter set has been through JSON serialization.
        var duplicate = await h.CreateService().VoteOnProposal(new VoteOnProposalRequest { ProposalId = proposal.ProposalId, VoterId = "voter-1", VoteFor = false }, h.Context);
        Assert.False(duplicate.Success);
        Assert.Contains("already voted", duplicate.ErrorMessage);

        var missingVoter = await h.CreateService().VoteOnProposal(new VoteOnProposalRequest { ProposalId = proposal.ProposalId }, h.Context);
        Assert.False(missingVoter.Success);

        var profile = await h.Registry.LoadAsync<System.Text.Json.Nodes.JsonObject>("proposals");
        Assert.Equal(1, (int)profile[proposal.ProposalId]!["votesFor"]!);
        Assert.Equal(0, (int)profile[proposal.ProposalId]!["votesAgainst"]!);
    }

    [Fact]
    public async Task VoteOnProposal_RejectsAfterDeadline()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var proposal = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p" }, h.Context);

        h.Clock.Advance(TimeSpan.FromDays(8));
        var vote = await svc.VoteOnProposal(new VoteOnProposalRequest { ProposalId = proposal.ProposalId, VoterId = "v", VoteFor = true }, h.Context);
        Assert.False(vote.Success);
        Assert.Contains("deadline", vote.ErrorMessage);
    }

    [Fact]
    public async Task VoteOnProposal_ConcurrentVotesAreNotLost()
    {
        var h = new GrpcHarness();
        var proposal = await h.CreateService().CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "t", ProposerId = "p" }, h.Context);

        var votes = Enumerable.Range(0, 40).Select(i => Task.Run(() =>
            h.CreateService().VoteOnProposal(new VoteOnProposalRequest { ProposalId = proposal.ProposalId, VoterId = $"v{i}", VoteFor = i % 4 != 0 }, h.Context)));
        var results = await Task.WhenAll(votes);

        Assert.All(results, r => Assert.True(r.Success, r.ErrorMessage));
        var stored = await h.Registry.LoadAsync<System.Text.Json.Nodes.JsonObject>("proposals");
        Assert.Equal(30, (int)stored[proposal.ProposalId]!["votesFor"]!);
        Assert.Equal(10, (int)stored[proposal.ProposalId]!["votesAgainst"]!);
    }

    [Fact]
    public async Task ExecuteGovernanceAction_RequiresClosedVotingAndMajority()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var passing = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "pass", ProposerId = "p" }, h.Context);
        var failing = await svc.CreateGovernanceProposal(new CreateGovernanceProposalRequest { Title = "fail", ProposerId = "p" }, h.Context);
        await svc.VoteOnProposal(new VoteOnProposalRequest { ProposalId = passing.ProposalId, VoterId = "a", VoteFor = true }, h.Context);
        await svc.VoteOnProposal(new VoteOnProposalRequest { ProposalId = failing.ProposalId, VoterId = "a", VoteFor = false }, h.Context);

        var early = await svc.ExecuteGovernanceAction(new ExecuteGovernanceActionRequest { ProposalId = passing.ProposalId, ExecutorId = "e" }, h.Context);
        Assert.False(early.Success);
        Assert.Contains("Voting is open", early.ErrorMessage);

        h.Clock.Advance(TimeSpan.FromDays(8));
        Assert.False((await svc.ExecuteGovernanceAction(new ExecuteGovernanceActionRequest { ProposalId = passing.ProposalId }, h.Context)).Success);
        Assert.False((await svc.ExecuteGovernanceAction(new ExecuteGovernanceActionRequest { ProposalId = failing.ProposalId, ExecutorId = "e" }, h.Context)).Success);

        var executed = await svc.ExecuteGovernanceAction(new ExecuteGovernanceActionRequest { ProposalId = passing.ProposalId, ExecutorId = "e" }, h.Context);
        Assert.True(executed.Success, executed.ErrorMessage);
        Assert.Equal("EXECUTED", executed.ExecutionStatus);

        var again = await svc.ExecuteGovernanceAction(new ExecuteGovernanceActionRequest { ProposalId = passing.ProposalId, ExecutorId = "e" }, h.Context);
        Assert.False(again.Success);
        Assert.Single(await h.Registry.LoadAsync<System.Text.Json.Nodes.JsonObject>("governance-actions"));
    }

    [Fact]
    public async Task EstablishJurisdiction_RejectsDuplicateCodeAndDrivesCompliance()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var request = new EstablishJurisdictionRequest
        {
            JurisdictionCode = "za", JurisdictionName = "South Africa", CloudProvider = "azure",
            ComplianceFrameworks = { "POPIA" }, EncryptionStandards = { "AES-256" }, DataResidencyGuaranteed = true
        };
        var first = await svc.EstablishJurisdiction(request, h.Context);
        Assert.True(first.Success, first.ErrorMessage);
        Assert.Equal("ZA", first.JurisdictionCode);

        var dup = await svc.EstablishJurisdiction(request, h.Context);
        Assert.False(dup.Success);

        var compliance = await svc.GetJurisdictionCompliance(new GetJurisdictionComplianceRequest { JurisdictionCode = "ZA" }, h.Context);
        Assert.True(compliance.IsCompliant);
        Assert.Equal("HIGH", compliance.ComplianceScore);

        var unknown = await svc.GetJurisdictionCompliance(new GetJurisdictionComplianceRequest { JurisdictionCode = "XX" }, h.Context);
        Assert.False(unknown.IsCompliant);
    }

    [Fact]
    public async Task ValidateSovereignty_RequiresActivePassportAndKnownJurisdiction()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();
        var passport = await svc.CreateGlobalPassport(PassportRequest(), h.Context);
        await svc.EstablishJurisdiction(new EstablishJurisdictionRequest { JurisdictionCode = "ZA", JurisdictionName = "SA", ComplianceFrameworks = { "POPIA" } }, h.Context);

        var ok = await svc.ValidateSovereignty(new ValidateSovereigntyRequest { PassportId = passport.PassportId, EntityId = "E1", Jurisdiction = "ZA", OperationType = "registry" }, h.Context);
        Assert.True(ok.IsValid, ok.ErrorMessage);

        var unknownJurisdiction = await svc.ValidateSovereignty(new ValidateSovereigntyRequest { PassportId = passport.PassportId, EntityId = "E1", Jurisdiction = "XX", OperationType = "registry" }, h.Context);
        Assert.False(unknownJurisdiction.IsValid);

        var noPassport = await svc.ValidateSovereignty(new ValidateSovereigntyRequest { EntityId = "E1", Jurisdiction = "ZA", OperationType = "registry" }, h.Context);
        Assert.False(noPassport.IsValid);
    }

    [Fact]
    public async Task BroadcastSyncAndOmega_FailClosed()
    {
        var h = new GrpcHarness();
        var svc = h.CreateService();

        Assert.False((await svc.BroadcastSovereignEvent(new BroadcastSovereignEventRequest { EventType = "x" }, h.Context)).Success);
        Assert.False((await svc.SyncWithModule(new SyncWithModuleRequest { SourceModule = "a", TargetModule = "b" }, h.Context)).Success);

        var omega = await svc.ExecuteOmegaOperation(new ExecuteOmegaOperationRequest { OperationType = "batch", ExecutorId = "e", ExecutionCount = 3 }, h.Context);
        Assert.False(omega.Success);
        Assert.Equal(0, omega.ExecutionsCompleted);

        var status = await svc.GetOmegaStatus(new GetOmegaStatusRequest { OperationId = omega.OperationId }, h.Context);
        Assert.Equal("FAILED", status.Status);
        Assert.Equal(3, status.FailedExecutions);
    }

    [Fact]
    public async Task Mutations_AcquireRegistryLock()
    {
        var h = new GrpcHarness();
        await h.CreateService().CreateGlobalPassport(PassportRequest(), h.Context);
        Assert.Equal(1, h.Lock.Acquisitions);
    }
}
