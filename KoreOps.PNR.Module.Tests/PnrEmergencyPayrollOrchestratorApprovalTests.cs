using Common.Fabric.Audit;
using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class PnrEmergencyPayrollOrchestratorApprovalTests
{
    // Mirrors PnrEmergencyPayrollOrchestrator.ProcessAckAuthorityRef. Held once so a
    // rename cannot leave half the assertions behind, as it did before.
    private const string ProcessAckAuthority = "The Operator Ops";

    [Fact]
    public async Task EmergencyPayrollRosterLoader_reads_decimal_amounts_encoded_as_strings()
    {
        var path = Path.Combine(Path.GetTempPath(), $"pnr-roster-{Guid.NewGuid():N}.json");
        await File.WriteAllTextAsync(path, """
        {
          "employees": [
            {
              "beneficiaryId": "EMP001",
              "amount": "100.25",
              "currency": "ZAR",
              "rail": "eft"
            }
          ]
        }
        """);

        try
        {
            var (roster, _) = await new EmergencyPayrollRosterLoader().LoadAndHashAsync(path, CancellationToken.None);

            Assert.Equal(100.25m, roster.Employees.Single().Amount);
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Fact]
    public async Task RecordApprovalAsync_requires_both_named_authorities_before_release()
    {
        var (orchestrator, _, eventBus) = CreateOrchestrator();
        var init = await InitiateAsync(orchestrator);

        var first = await orchestrator.RecordApprovalAsync(init.TicketId!, new EmergencyPayrollApproveRequest
        {
            ApprovedBy = "Zaheer Sheikh CFO",
            ApprovalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE - written approval by Zaheer Sheikh"
        }, CancellationToken.None);

        Assert.False(first.Halted);
        Assert.Equal(EmergencyPayrollPhase.AwaitingApproval, first.Phase);
        Assert.Contains("Bryan Maiden CEO", first.NextAction);
        Assert.Equal(PnrTopicRegistry.ApprovalRequested, eventBus.Events.Last().EventType);
        Assert.DoesNotContain(eventBus.Events, e => e.EventType == PnrTopicRegistry.ApprovalApproved);

        var second = await orchestrator.RecordApprovalAsync(init.TicketId!, new EmergencyPayrollApproveRequest
        {
            ApprovedBy = "Bryan Maiden CEO",
            ApprovalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE"
        }, CancellationToken.None);

        Assert.False(second.Halted);
        Assert.Equal(EmergencyPayrollPhase.Approved, second.Phase);
        Assert.Equal(PnrTopicRegistry.ApprovalApproved, eventBus.Events.Last().EventType);
        Assert.Equal(new[] { "Zaheer Sheikh CFO", "Bryan Maiden CEO" },
            second.Release!.ApprovalAuthorityRefs.Select(a => a.AuthorityRef).ToArray());
        Assert.All(second.Release!.ApprovalAuthorityRefs,
            approval => Assert.Contains("APPROVED FOR EMERGENCY PAYROLL RELEASE", approval.ApprovalStatement));
    }

    [Fact]
    public async Task RecordApprovalAsync_requires_written_release_approval_statement()
    {
        var (orchestrator, _, _) = CreateOrchestrator();
        var init = await InitiateAsync(orchestrator);

        var rejected = await orchestrator.RecordApprovalAsync(init.TicketId!, new EmergencyPayrollApproveRequest
        {
            ApprovedBy = "Zaheer Sheikh CFO",
            ApprovalStatement = "APPROVED"
        }, CancellationToken.None);

        Assert.True(rejected.Halted);
        Assert.Contains("Written approval statement", rejected.Error);
    }

    [Fact]
    public async Task RecordMt199AckAsync_requires_canonical_process_ack()
    {
        var (orchestrator, _, _) = CreateOrchestrator();
        var release = await FullyApproveAndSendMt199Async(orchestrator);

        var rejected = await orchestrator.RecordMt199AckAsync(release.TicketId, new EmergencyPayrollMt199AckRequest
        {
            AckReference = "ACK-001",
            AcknowledgedBy = "Zaheer Sheikh CFO"
        }, CancellationToken.None);

        Assert.True(rejected.Halted);
        Assert.Contains(ProcessAckAuthority, rejected.Error);

        var accepted = await orchestrator.RecordMt199AckAsync(release.TicketId, new EmergencyPayrollMt199AckRequest
        {
            AckReference = "ACK-001",
            AcknowledgedBy = ProcessAckAuthority
        }, CancellationToken.None);

        Assert.False(accepted.Halted);
        Assert.Equal(EmergencyPayrollPhase.AckReceived, accepted.Phase);
        Assert.Equal(ProcessAckAuthority, accepted.Release!.ProcessAcknowledgedBy);
    }

    [Fact]
    public async Task ExecutePaymentsAsync_allows_process_ack_without_bank_ack()
    {
        var (orchestrator, _, _) = CreateOrchestrator();
        var release = await FullyApproveAndSendMt199Async(orchestrator);

        var processAck = await orchestrator.RecordMt199AckAsync(release.TicketId, new EmergencyPayrollMt199AckRequest
        {
            AcknowledgedBy = ProcessAckAuthority
        }, CancellationToken.None);

        Assert.False(processAck.Halted);
        Assert.Null(processAck.Release!.Mt199AckReference);
        Assert.Null(processAck.Release.Mt199AckAtUtc);
        Assert.Contains("PROCESS ACK RECORDED", processAck.TeamsMessage);
        Assert.Contains("Bank ACK/NACK captured after rail submission", processAck.TeamsMessage);

        var executed = await orchestrator.ExecutePaymentsAsync(release.TicketId, CancellationToken.None);

        Assert.False(executed.Halted);
        Assert.Equal(EmergencyPayrollPhase.Executed, executed.Phase);
        Assert.All(executed.Release!.Payments, payment => Assert.Equal(EmergencyPayrollPaymentStatus.Sent, payment.Status));
    }

    [Fact]
    public async Task ExecutePaymentsAsync_fails_closed_without_process_ack()
    {
        var (orchestrator, store, _) = CreateOrchestrator();
        var release = await FullyApproveAndSendMt199Async(orchestrator);
        store.Save(release with
        {
            Phase = EmergencyPayrollPhase.AckReceived,
            Mt199AckReference = "ACK-001",
            Mt199AckAtUtc = DateTime.UtcNow
        });

        var executed = await orchestrator.ExecutePaymentsAsync(release.TicketId, CancellationToken.None);

        Assert.True(executed.Halted);
        Assert.Contains("Process acknowledgement", executed.Error);
    }

    private static async Task<EmergencyPayrollOperationResult> InitiateAsync(IPnrEmergencyPayrollOrchestrator orchestrator) =>
        await orchestrator.InitiateAsync(new EmergencyPayrollInitiateRequest
        {
            BatchName = "EMERGENCY PAYROLL",
            EncryptedRosterPath = "/secure/roster.json",
            PayrollRunDate = DateOnly.FromDateTime(DateTime.UtcNow),
            ConfirmTeamsVisibilityPosted = true,
            TeamsPostReference = "ops-teams-test"
        }, CancellationToken.None);

    private static async Task<EmergencyPayrollRelease> FullyApproveAndSendMt199Async(IPnrEmergencyPayrollOrchestrator orchestrator)
    {
        var init = await InitiateAsync(orchestrator);
        await orchestrator.RecordApprovalAsync(init.TicketId!, new EmergencyPayrollApproveRequest
        {
            ApprovedBy = "Zaheer Sheikh CFO",
            ApprovalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE - written approval by Zaheer Sheikh"
        }, CancellationToken.None);
        var approved = await orchestrator.RecordApprovalAsync(init.TicketId!, new EmergencyPayrollApproveRequest
        {
            ApprovedBy = "Bryan Maiden CEO",
            ApprovalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE"
        }, CancellationToken.None);
        var sent = await orchestrator.SendMt199Async(approved.TicketId!, CancellationToken.None);
        return sent.Release!;
    }

    private static (IPnrEmergencyPayrollOrchestrator Orchestrator, IEmergencyPayrollStateStore Store, RecordingEventBusPublisher EventBus) CreateOrchestrator()
    {
        var store = new EmergencyPayrollStateStore();
        var goLive = new PnrGoLiveStateStore();
        goLive.ArmGoLive("unit-test", Guid.NewGuid());
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["PnrEmergencyPayroll:DryRun"] = "true"
            })
            .Build();

        var eventBus = new RecordingEventBusPublisher();
        var orchestrator = new PnrEmergencyPayrollOrchestrator(
            store,
            new StaticRosterLoader(),
            new NoopCrmClient(),
            new PnrExecutionGateService(goLive, config),
            goLive,
            eventBus,
            new NoopRailExecutor(),
            new NoopAuditTrail(),
            config,
            NullLogger<PnrEmergencyPayrollOrchestrator>.Instance);
        return (orchestrator, store, eventBus);
    }

    private sealed class StaticRosterLoader : IEmergencyPayrollRosterLoader
    {
        public Task<(EmergencyPayrollRosterFile Roster, string Sha256Hex)> LoadAndHashAsync(string encryptedRosterPath, CancellationToken ct) =>
            Task.FromResult((new EmergencyPayrollRosterFile
            {
                Employees = new List<EmergencyPayrollRosterLine>
                {
                    new()
                    {
                        BeneficiaryId = "EMP001",
                        Amount = 100m,
                        Currency = "ZAR",
                        Rail = EmergencyPayrollRail.Eft,
                        Country = "ZA",
                        SsiRef = "VAULT-BENEFICIARY-001"
                    }
                }
            }, "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"));
    }

    private sealed class NoopCrmClient : IPnrEmergencyPayrollCrmClient
    {
        public bool IsConfigured => false;
        public Task<string?> CreateTicketAsync(
            EmergencyPayrollRelease release,
            IReadOnlyList<EmergencyPayrollRosterLine>? employees,
            CancellationToken ct) => Task.FromResult<string?>(null);
        public Task<bool> RecordApprovalAsync(string crmCaseId, EmergencyPayrollApproveRequest approval, CancellationToken ct) => Task.FromResult(true);
    }

    private sealed class RecordingEventBusPublisher : IPnrEventBusPublisher
    {
        public List<PnrEventEnvelope> Events { get; } = new();

        public Task<bool> PublishAsync(PnrEventEnvelope envelope, CancellationToken ct = default)
        {
            Events.Add(envelope);
            return Task.FromResult(true);
        }
    }

    private sealed class NoopRailExecutor : IPnrEmergencyPayrollPaymentRailExecutor
    {
        public Task<RailExecutionResult> SendMt199Async(EmergencyPayrollRelease release, string mt199Text, string mt199Ref, CancellationToken ct) =>
            Task.FromResult(new RailExecutionResult(true, mt199Ref, null));

        public Task<RailLineResult> ExecuteEftAsync(EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line, string eftBatchRef, CancellationToken ct) =>
            Task.FromResult(new RailLineResult(true, $"{eftBatchRef}-{line.BeneficiaryId}", null, null));

        public Task<RailLineResult> ExecutePacs008Async(EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line, CancellationToken ct) =>
            Task.FromResult(new RailLineResult(true, $"PACS008-{line.BeneficiaryId}", Guid.NewGuid().ToString(), null));
    }

    private sealed class NoopAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}
