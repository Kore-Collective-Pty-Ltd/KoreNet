using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class LedgerMergePreconditionValidatorTests
{
    private const string Schema = "genesis_ledger";
    private const string MergeJobs = "ledger_merge_jobs";
    private const string SyncEvents = "ledger_sync_events";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*) and count(DISTINCT). A merge ran on
    /// 2026-09-04 and recorded itself Completed for all six ledger types. Of those six jobs:
    /// merge_strategy_json is NULL on all six, and hierarchies_merged, balances_reconciled and
    /// duplicates_detected sum to zero. The six sync events all carry a checksum, but there is
    /// exactly ONE distinct checksum across the six distinct ledger types, and
    /// cross_node_parity_confirmed is false on all six.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, MergeJobs, 6)
            .WithTable(Schema, SyncEvents, 6)
            .WithTable("ops", "notification_outbox", 0)
            .WithTable("payments_sa", "outbox_messages", 796)
            .WithConditionCount(Schema, MergeJobs, "status", ColumnCondition.NullOrBlank, 0)
            .WithConditionCount(Schema, MergeJobs, "merge_strategy_json", ColumnCondition.NullOrEmptyJson, 6)
            .WithConditionCount(Schema, MergeJobs, "hierarchies_merged", ColumnCondition.NonZero, 0)
            .WithConditionCount(Schema, MergeJobs, "balances_reconciled", ColumnCondition.NonZero, 0)
            .WithConditionCount(Schema, SyncEvents, "checksum_value", ColumnCondition.NullOrBlank, 0)
            .WithConditionCount(Schema, SyncEvents, "cross_node_parity_confirmed", ColumnCondition.NotTrue, 6)
            .WithDistinctCount(Schema, SyncEvents, "checksum_value", 1)
            .WithDistinctCount(Schema, SyncEvents, "ledger_type", 6);

    private static FakeFactProbe HealthyEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, MergeJobs, 6)
            .WithTable(Schema, SyncEvents, 6)
            .WithTable("ops", "notification_outbox", 0)
            .WithTable("payments_sa", "outbox_messages", 796)
            .WithConditionCount(Schema, MergeJobs, "hierarchies_merged", ColumnCondition.NonZero, 6)
            .WithConditionCount(Schema, MergeJobs, "balances_reconciled", ColumnCondition.NonZero, 6)
            .WithDistinctCount(Schema, SyncEvents, "checksum_value", 6)
            .WithDistinctCount(Schema, SyncEvents, "ledger_type", 6);

    private static LedgerMergePreconditionValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<LedgerMergePreconditionValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Merge_Strategy_Is_Not_Recorded()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "merge_strategy_defined");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("6 of 6");
        check.StatusDetail.Should().Contain("no merge strategy");
    }

    /// <summary>
    /// The merge reports itself Completed while its own counters record that it merged nothing.
    /// </summary>
    [Fact]
    public async Task Completed_Merge_That_Did_No_Work_Fails()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "merge_jobs_completed").Status.Should().Be(CheckStatus.Passed);

        var work = Check(checks, "merge_recorded_work");
        work.Status.Should().Be(CheckStatus.Failed);
        work.StatusDetail.Should().Contain("merged no hierarchy");
    }

    /// <summary>
    /// Six ledgers sharing one checksum means the checksum does not cover the ledger it names.
    /// The old validator called this "Checksum verification process defined" and passed.
    /// </summary>
    [Fact]
    public async Task One_Checksum_Across_Six_Ledgers_Fails()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "checksum_verification_process_defined").Status.Should().Be(CheckStatus.Passed);

        var distinct = Check(checks, "merge_checksums_distinguish_ledgers");
        distinct.Status.Should().Be(CheckStatus.Failed);
        distinct.StatusDetail.Should().Contain("share only 1 distinct checksum");
    }

    [Fact]
    public async Task Distinct_Checksums_Pass()
    {
        var check = Check(await RunAsync(HealthyEstate()), "merge_checksums_distinguish_ledgers");

        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("distinctChecksums");
    }

    [Fact]
    public async Task Cross_Node_Parity_Was_Never_Confirmed()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "cross_node_parity_confirmed");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("6 of 6");
        check.StatusDetail.Should().Contain("never confirmed cross-node parity");
    }

    [Fact]
    public async Task Outbox_Relations_Present_Passes()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "outbox_event_bus_healthy");

        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("payments_sa.outbox_messages");
    }

    [Fact]
    public async Task Missing_Outbox_Relation_Fails()
    {
        var probe = new FakeFactProbe()
            .WithTable(Schema, MergeJobs, 6)
            .WithTable(Schema, SyncEvents, 6)
            .WithTable("ops", "notification_outbox", 0);

        var check = Check(await RunAsync(probe), "outbox_event_bus_healthy");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("payments_sa.outbox_messages");
    }

    [Fact]
    public async Task Absent_Merge_Relation_Fails_Rather_Than_Skips()
    {
        var checks = await RunAsync(new FakeFactProbe());

        Check(checks, "merge_jobs_recorded").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "merge_strategy_defined").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "merge_recorded_work").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "merge_checksums_distinguish_ledgers").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "merge_strategy_defined").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "merge_strategy_defined").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    /// <summary>Policy declarations no relation records are reported unevaluated, not passed.</summary>
    [Fact]
    public async Task Unbacked_Policy_Checks_Are_Skipped()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "duplicate_handling_policy_defined", "canonical_naming_policy_defined",
                     "ownership_conflict_resolution_policy", "balance_reconciliation_policy_defined",
                     "rollback_strategy_defined", "cutover_checkpoints_defined",
                     "global_ledger_index_available",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Every_Pass_Carries_Evidence()
    {
        var checks = await RunAsync(MeasuredEstate());

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed && !c.IsEvidenced);
    }

    [Fact]
    public async Task No_Original_Check_Name_Disappears()
    {
        var names = (await RunAsync(MeasuredEstate())).Select(c => c.CheckName).ToList();

        names.Should().Contain(
        [
            "merge_strategy_defined", "duplicate_handling_policy_defined",
            "canonical_naming_policy_defined", "ownership_conflict_resolution_policy",
            "balance_reconciliation_policy_defined", "rollback_strategy_defined",
            "cutover_checkpoints_defined", "checksum_verification_process_defined",
            "sync_event_handlers_configured", "global_ledger_index_available",
            "outbox_event_bus_healthy",
        ]);
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}
