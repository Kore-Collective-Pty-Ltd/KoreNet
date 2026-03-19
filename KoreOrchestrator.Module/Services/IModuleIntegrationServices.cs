using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

public interface IGlobalPassportIntegrationService
{
    Task<GlobalPassportResponse> ValidateIdentityAsync(GlobalPassportRequest request, CancellationToken ct = default);
    Task<GlobalPassportResponse> IssuePassportAsync(GlobalPassportRequest request, CancellationToken ct = default);
    Task<GlobalPassportResponse> RevokePassportAsync(GlobalPassportRequest request, CancellationToken ct = default);
}

public interface ISymbolicIntegrationService
{
    Task<SymbolicResponse> ProcessSymbolicTransactionAsync(SymbolicRequest request, CancellationToken ct = default);
    Task<SymbolicResponse> ValidateSymbolicRulesAsync(SymbolicRequest request, CancellationToken ct = default);
}

public interface IQuestIntegrationService
{
    Task<QuestResponse> InitiateQuestAsync(QuestRequest request, CancellationToken ct = default);
    Task<QuestResponse> CompleteQuestAsync(QuestRequest request, CancellationToken ct = default);
    Task<QuestResponse> GetQuestStatusAsync(QuestRequest request, CancellationToken ct = default);
}

public interface IOneKoreIntegrationService
{
    Task<OneKoreResponse> UnifyAccountsAsync(OneKoreRequest request, CancellationToken ct = default);
    Task<OneKoreResponse> SyncDataAsync(OneKoreRequest request, CancellationToken ct = default);
}

public interface IKoreHQIntegrationService
{
    Task<KoreHQResponse> ExecuteCommandAsync(KoreHQRequest request, CancellationToken ct = default);
    Task<KoreHQResponse> GetSystemStatusAsync(KoreHQRequest request, CancellationToken ct = default);
}

public interface IKESFIntegrationService
{
    Task<KESFResponse> ProcessKESFTransactionAsync(KESFRequest request, CancellationToken ct = default);
    Task<KESFResponse> ValidateKESFComplianceAsync(KESFRequest request, CancellationToken ct = default);
}

public interface IPortalIntegrationService
{
    Task<PortalResponse> UpdatePortalVisibilityAsync(PortalRequest request, CancellationToken ct = default);
    Task<PortalResponse> SyncPortalDataAsync(PortalRequest request, CancellationToken ct = default);
}

public interface IITTIntegrationService
{
    Task<ITTResponse> ProcessITTTransactionAsync(ITTRequest request, CancellationToken ct = default);
    Task<ITTResponse> ValidateITTComplianceAsync(ITTRequest request, CancellationToken ct = default);
}

public interface IReleaseIntegrationService
{
    Task<ReleaseResponse> ReleaseFundsAsync(ReleaseRequest request, CancellationToken ct = default);
    Task<ReleaseResponse> ValidateReleaseConditionsAsync(ReleaseRequest request, CancellationToken ct = default);
    Task<ReleaseResponse> GenerateReleaseDocumentationAsync(ReleaseRequest request, CancellationToken ct = default);
}

public interface IMASSIntegrationService
{
    Task<MASSResponse> ExecuteMASSWorkflowAsync(MASSRequest request, CancellationToken ct = default);
    Task<MASSResponse> ValidateMASSPersonaAsync(MASSRequest request, CancellationToken ct = default);
}

public interface ISaharaSandsIntegrationService
{
    Task<SaharaSandsResponse> ProcessSaharaSandsTransactionAsync(SaharaSandsRequest request, CancellationToken ct = default);
    Task<SaharaSandsResponse> ValidateSaharaSandsComplianceAsync(SaharaSandsRequest request, CancellationToken ct = default);
}

public interface IRRRIntegrationService
{
    Task<RRRResponse> ProcessRRRTransactionAsync(RRRRequest request, CancellationToken ct = default);
    Task<RRRResponse> ValidateRRRComplianceAsync(RRRRequest request, CancellationToken ct = default);
}

public interface IGetBackIntegrationService
{
    Task<GetBackResponse> InitiateGetBackAsync(GetBackRequest request, CancellationToken ct = default);
    Task<GetBackResponse> ProcessGetBackClaimAsync(GetBackRequest request, CancellationToken ct = default);
}

public interface IAfriCommodityNexusIntegrationService
{
    Task<AfriCommodityNexusResponse> ProcessCommodityTransactionAsync(AfriCommodityNexusRequest request, CancellationToken ct = default);
    Task<AfriCommodityNexusResponse> ValidateCommodityComplianceAsync(AfriCommodityNexusRequest request, CancellationToken ct = default);
}

public interface IKoreNationIntegrationService
{
    Task<KoreNationResponse> RegisterCitizenAsync(KoreNationRequest request, CancellationToken ct = default);
    Task<KoreNationResponse> ValidateCitizenshipAsync(KoreNationRequest request, CancellationToken ct = default);
}

public interface IKoreSocietyIntegrationService
{
    Task<KoreSocietyResponse> ProcessSocietyTransactionAsync(KoreSocietyRequest request, CancellationToken ct = default);
    Task<KoreSocietyResponse> ValidateSocietyMembershipAsync(KoreSocietyRequest request, CancellationToken ct = default);
}

public interface ITreasuryIntegrationService
{
    Task<TreasuryResponse> ReserveFundsAsync(TreasuryRequest request, CancellationToken ct = default);
    Task<TreasuryResponse> ReleaseFundsAsync(TreasuryRequest request, CancellationToken ct = default);
    Task<TreasuryResponse> GetBalanceAsync(TreasuryRequest request, CancellationToken ct = default);
}

public interface IGovernanceIntegrationService
{
    Task<GovernanceResponse> SubmitProposalAsync(GovernanceRequest request, CancellationToken ct = default);
    Task<GovernanceResponse> VoteOnProposalAsync(GovernanceRequest request, CancellationToken ct = default);
    Task<GovernanceResponse> ExecuteProposalAsync(GovernanceRequest request, CancellationToken ct = default);
}

public interface IComplianceIntegrationService
{
    Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default);
    Task<ComplianceResponse> GenerateComplianceReportAsync(ComplianceRequest request, CancellationToken ct = default);
}

public interface IKoreNowIntegrationService
{
    Task<KoreNowResponse> ProcessRealTimeTransactionAsync(KoreNowRequest request, CancellationToken ct = default);
    Task<KoreNowResponse> GetRealTimeStatusAsync(KoreNowRequest request, CancellationToken ct = default);
}

public interface IKorePulseIntegrationService
{
    Task<KorePulseResponse> GetHealthMetricsAsync(KorePulseRequest request, CancellationToken ct = default);
    Task<KorePulseResponse> TriggerHealthCheckAsync(KorePulseRequest request, CancellationToken ct = default);
}

public interface IKoreGuardIntegrationService
{
    Task<KoreGuardResponse> ValidateSecurityAsync(KoreGuardRequest request, CancellationToken ct = default);
    Task<KoreGuardResponse> DetectThreatAsync(KoreGuardRequest request, CancellationToken ct = default);
}

public interface IWatchdogIntegrationService
{
    Task<WatchdogResponse> MonitorSystemAsync(WatchdogRequest request, CancellationToken ct = default);
    Task<WatchdogResponse> TriggerAlertAsync(WatchdogRequest request, CancellationToken ct = default);
}

public interface IKoreDoctorIntegrationService
{
    Task<KoreDoctorResponse> DiagnoseSystemAsync(KoreDoctorRequest request, CancellationToken ct = default);
    Task<KoreDoctorResponse> HealSystemAsync(KoreDoctorRequest request, CancellationToken ct = default);
}

public interface IApiKoreMeshIntegrationService
{
    Task<ApiKoreMeshResponse> RouteRequestAsync(ApiKoreMeshRequest request, CancellationToken ct = default);
    Task<ApiKoreMeshResponse> GetMeshStatusAsync(ApiKoreMeshRequest request, CancellationToken ct = default);
}

public interface IGlobalMeshIntegrationService
{
    Task<GlobalMeshResponse> SyncGlobalDataAsync(GlobalMeshRequest request, CancellationToken ct = default);
    Task<GlobalMeshResponse> GetGlobalStatusAsync(GlobalMeshRequest request, CancellationToken ct = default);
}
