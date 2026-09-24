using Common.Fabric.GBCC;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public class GbccTeamsCommandsControllerTests
{
    [Fact]
    public async Task HandleCommandAsync_StatusWithoutLickSignature_ReturnsUnauthorized()
    {
        var controller = new GbccTeamsCommandsController(new FakeGbccAuthorityService(), NullLogger<GbccTeamsCommandsController>.Instance);

        var result = await controller.HandleCommandAsync(new GbccTeamsCommandRequest("/gbcc status"), CancellationToken.None);

        var unauthorized = Assert.IsType<UnauthorizedObjectResult>(result);
        var response = Assert.IsType<GbccTeamsCommandResponse>(unauthorized.Value);
        Assert.Contains("LICK signature required", response.Text);
    }

    [Fact]
    public async Task HandleCommandAsync_HoldWithChairSignature_ActivatesEmergencyHold()
    {
        var service = new FakeGbccAuthorityService();
        var controller = new GbccTeamsCommandsController(service, NullLogger<GbccTeamsCommandsController>.Instance);

        var result = await controller.HandleCommandAsync(
            new GbccTeamsCommandRequest(
                Text: "/gbcc hold system freeze everything",
                LickSignature: "lick-sig",
                GbccChairSignature: "chair-sig",
                ActorDisplayName: "GBCC Chair"),
            CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var response = Assert.IsType<GbccTeamsCommandResponse>(ok.Value);
        Assert.Contains("Activated GBCC hold", response.Text);
        Assert.NotNull(service.LastEmergencyHoldRequest);
        Assert.Equal(GBCCDecisionScope.SYSTEM, service.LastEmergencyHoldRequest!.Scope);
        Assert.Equal("freeze everything", service.LastEmergencyHoldRequest.Reason);
        Assert.Equal("GBCC Chair", service.LastEmergencyHoldRequest.ActivatedBy);
    }

    [Fact]
    public async Task HandleCommandAsync_ModeCommand_ChangesControlPlaneMode()
    {
        var service = new FakeGbccAuthorityService();
        var controller = new GbccTeamsCommandsController(service, NullLogger<GbccTeamsCommandsController>.Instance);

        var result = await controller.HandleCommandAsync(
            new GbccTeamsCommandRequest(
                Text: "/gbcc mode emergency",
                LickSignature: "lick-sig",
                ActorDisplayName: "Ops Lead"),
            CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var response = Assert.IsType<GbccTeamsCommandResponse>(ok.Value);
        Assert.Contains("GBCC mode changed", response.Text);
        Assert.Equal(GBCCControlPlaneMode.EMERGENCY, service.LastRequestedMode);
    }

    private sealed class FakeGbccAuthorityService : IGBCCAuthorityControlPlaneService
    {
        public EmergencyHoldRequest? LastEmergencyHoldRequest { get; private set; }
        public GBCCControlPlaneMode? LastRequestedMode { get; private set; }

        public Task<GBCCDecisionResult> RegisterDecisionAsync(GBCCDecisionRequest request, CancellationToken ct = default)
            => Task.FromResult(new GBCCDecisionResult { Success = true, DecisionId = "DECISION-1" });

        public Task<GBCCDecision?> GetDecisionAsync(string decisionId, CancellationToken ct = default)
            => Task.FromResult<GBCCDecision?>(null);

        public Task<List<GBCCDecision>> GetActiveDecisionsAsync(GBCCDecisionScope? scope = null, CancellationToken ct = default)
            => Task.FromResult(new List<GBCCDecision>());

        public Task<bool> ValidateDecisionAsync(string decisionId, CancellationToken ct = default)
            => Task.FromResult(true);

        public Task<SentinelCommandResult> IssueSentinelCommandAsync(GBCCSentinelCommand command, CancellationToken ct = default)
            => Task.FromResult(new SentinelCommandResult { Success = true, CommandId = "CMD-1" });

        public Task<List<SentinelCommandResult>> GetCommandHistoryAsync(string? koreId = null, int limit = 100, CancellationToken ct = default)
            => Task.FromResult(new List<SentinelCommandResult>());

        public Task<BankAccountabilityRecord> GetBankAccountabilityAsync(string bankSwift, CancellationToken ct = default)
            => Task.FromResult(new BankAccountabilityRecord { BankSwift = bankSwift });

        public Task<BankAccountabilityUpdateResult> RecordAccountabilityEventAsync(BankAccountabilityEvent accountabilityEvent, CancellationToken ct = default)
            => Task.FromResult(new BankAccountabilityUpdateResult { Success = true });

        public Task<BankBehaviorIndexResult> ComputeBankBehaviorIndexAsync(string bankSwift, CancellationToken ct = default)
            => Task.FromResult(new BankBehaviorIndexResult { BankSwift = bankSwift, OverallScore = 1.0 });

        public Task<List<BankBehaviorIndexResult>> GetAllBankBehaviorIndicesAsync(CancellationToken ct = default)
            => Task.FromResult(new List<BankBehaviorIndexResult>());

        public Task<LiveWithdrawalResult> ExecuteLiveWithdrawalAsync(LiveWithdrawalRequest request, CancellationToken ct = default)
            => Task.FromResult(new LiveWithdrawalResult { Success = true, WithdrawalId = "WD-1" });

        public Task<WithdrawalTemplateResult> GetWithdrawalTemplateAsync(string bankSwift, CancellationToken ct = default)
            => Task.FromResult(new WithdrawalTemplateResult { BankSwift = bankSwift, Found = false });

        public Task<List<WithdrawalTemplate>> GetAllWithdrawalTemplatesAsync(CancellationToken ct = default)
            => Task.FromResult(new List<WithdrawalTemplate>());

        public Task<RegulatorDispatchResult> DispatchToRegulatorAsync(RegulatorDispatchRequest request, CancellationToken ct = default)
            => Task.FromResult(new RegulatorDispatchResult { Success = true, DispatchId = "DISP-1" });

        public Task<RegulatorDispatchEligibility> CheckDispatchEligibilityAsync(string bankSwift, CancellationToken ct = default)
            => Task.FromResult(new RegulatorDispatchEligibility { BankSwift = bankSwift, IsEligible = true });

        public Task<CorridorHealthResult> GetCorridorHealthAsync(string corridorId, CancellationToken ct = default)
            => Task.FromResult(new CorridorHealthResult { CorridorId = corridorId, Found = false });

        public Task<CorridorHealingResult> HealCorridorAsync(string corridorId, CancellationToken ct = default)
            => Task.FromResult(new CorridorHealingResult { CorridorId = corridorId, Success = true });

        public Task<List<CorridorHealthResult>> GetAllCorridorHealthAsync(CancellationToken ct = default)
            => Task.FromResult(new List<CorridorHealthResult>());

        public Task<EmergencyHoldResult> ActivateEmergencyHoldAsync(EmergencyHoldRequest request, CancellationToken ct = default)
        {
            LastEmergencyHoldRequest = request;
            return Task.FromResult(new EmergencyHoldResult
            {
                Success = true,
                HoldId = "HOLD-1",
                Scope = request.Scope,
                ExpiresAt = request.ExpiresAt ?? DateTime.UtcNow.AddHours(1)
            });
        }

        public Task<EmergencyHoldResult> DeactivateEmergencyHoldAsync(string holdId, string deactivatedBy, CancellationToken ct = default)
            => Task.FromResult(new EmergencyHoldResult { Success = true, HoldId = holdId, DeactivatedAt = DateTime.UtcNow });

        public Task<EmergencyHoldStatus> GetEmergencyHoldStatusAsync(CancellationToken ct = default)
            => Task.FromResult(new EmergencyHoldStatus { HasActiveHolds = true, ActiveHoldCount = 1 });

        public Task<GBCCControlPlaneStatus> GetControlPlaneStatusAsync(CancellationToken ct = default)
            => Task.FromResult(new GBCCControlPlaneStatus { CurrentMode = GBCCControlPlaneMode.STANDARD, IsOperational = true, StatusCheckedAt = DateTime.UtcNow });

        public Task<GBCCModeResult> SetControlPlaneModeAsync(GBCCControlPlaneMode mode, string authorizedBy, CancellationToken ct = default)
        {
            LastRequestedMode = mode;
            return Task.FromResult(new GBCCModeResult
            {
                Success = true,
                PreviousMode = GBCCControlPlaneMode.STANDARD,
                RequestedMode = mode,
                NewMode = mode,
                ChangedAt = DateTime.UtcNow
            });
        }
    }
}