using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class ReconciliationReadinessValidatorTests
{
    private const string Schema = "reconcile";
    private const string Config = "reconcile_corridor_configuration";
    private const string Reports = "reconciliation_reports";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*). Reconciliation runs daily and
    /// reconciles nothing. Every operational relation under reconcile is empty —
    /// reconcile_transaction, reconcile_leg, reconcile_poll_run, reconcile_evidence,
    /// reconcile_incident, reconcile_incident_history and reconcile_duplicate_guard all 0 — while
    /// public.reconciliation_reports holds 267 DAILY reports spanning 2026-04-27 to 2026-09-19,
    /// of which ZERO scanned a single transaction. The six corridor configurations carry SLAs,
    /// business hours and circuit breakers, but message_ack_connector, nostro_connector,
    /// gpi_connector and inbound_visibility_connector are NULL on all six, as are all three
    /// escalation channels.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe()
            .WithTable(Schema, Config, 6)
            .WithTable(Schema, "reconcile_transaction", 0)
            .WithTable(Schema, "reconcile_poll_run", 0)
            .WithTable(Schema, "reconcile_evidence", 0)
            .WithTable(Schema, "reconcile_incident", 0)
            .WithTable("public", Reports, 267)
            .WithConditionCount(Schema, Config, "sla_total_max_minutes", ColumnCondition.NonZero, 6)
            .WithConditionCount("public", Reports, "total_transactions_scanned", ColumnCondition.NonZero, 0);

        foreach (var column in new[]
                 {
                     "message_ack_connector", "nostro_connector", "gpi_connector",
                     "inbound_visibility_connector", "escalation_email",
                     "escalation_webhook_url", "escalation_teams_channel",
                 })
        {
            probe.WithConditionCount(Schema, Config, column, ColumnCondition.NullOrBlank, 6);
        }

        return probe;
    }

    private static FakeFactProbe HealthyEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Config, 6)
            .WithTable(Schema, "reconcile_transaction", 4210)
            .WithTable(Schema, "reconcile_poll_run", 900)
            .WithTable(Schema, "reconcile_evidence", 4210)
            .WithTable(Schema, "reconcile_incident", 3)
            .WithTable("public", Reports, 267)
            .WithConditionCount(Schema, Config, "sla_total_max_minutes", ColumnCondition.NonZero, 6)
            .WithConditionCount("public", Reports, "total_transactions_scanned", ColumnCondition.NonZero, 267);

    private static ReconciliationReadinessValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<ReconciliationReadinessValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    /// <summary>The headline: reports are produced daily and each one reconciles nothing.</summary>
    [Fact]
    public async Task Every_Report_Scanned_Zero_Transactions()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "recon_reports_scanned_transactions");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("all 267");
        check.StatusDetail.Should().Contain("scanned zero transactions");
    }

    [Fact]
    public async Task Reporting_Configured_Passes_While_Nothing_Is_Reconciled()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "recon_reporting_configured").Status.Should().Be(CheckStatus.Passed);
        Check(checks, "recon_reports_scanned_transactions").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Never_Run_Engine_Fails_Baselines_Workers_And_Audit()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "recon_baselines_captured").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "recon_workers_available").StatusDetail.Should().Contain("no reconciliation poll");
        Check(checks, "recon_audit_trail_active").StatusDetail.Should().Contain("recorded no evidence");
    }

    [Fact]
    public async Task Unwired_Connectors_Fail()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "recon_connectors_configured");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("all 6 corridors");
        check.StatusDetail.Should().Contain("no connector to read through");
    }

    /// <summary>One connector set anywhere is enough to stop claiming the engine reads nothing.</summary>
    [Fact]
    public async Task One_Connector_Set_Passes()
    {
        var probe = MeasuredEstate()
            .WithConditionCount(Schema, Config, "nostro_connector", ColumnCondition.NullOrBlank, 5);

        Check(await RunAsync(probe), "recon_connectors_configured").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Unwired_Escalation_Fails_Without_Blocking_Genesis()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "recon_escalation_channel_configured");

        check.Status.Should().Be(CheckStatus.Failed);
        check.IsGenesisBlocker.Should().BeFalse();
    }

    /// <summary>An empty incident queue is correct, so only its absence is a failure.</summary>
    [Fact]
    public async Task Empty_Incident_Queue_Passes_But_A_Missing_One_Fails()
    {
        Check(await RunAsync(MeasuredEstate()), "recon_exception_queues_configured")
            .Status.Should().Be(CheckStatus.Passed);

        var probe = new FakeFactProbe().WithTable(Schema, Config, 6);
        Check(await RunAsync(probe), "recon_exception_queues_configured")
            .Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Thresholds_Pass_When_Every_Corridor_Carries_An_Sla()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "recon_tolerance_thresholds_set");

        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("sla_total_max_minutes");
    }

    [Fact]
    public async Task Missing_Sla_Fails()
    {
        var probe = MeasuredEstate()
            .WithConditionCount(Schema, Config, "sla_total_max_minutes", ColumnCondition.NonZero, 4);

        var check = Check(await RunAsync(probe), "recon_tolerance_thresholds_set");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("2 of 6");
    }

    [Fact]
    public async Task Healthy_Estate_Passes_The_Probed_Checks()
    {
        var checks = await RunAsync(HealthyEstate());

        foreach (var name in new[]
                 {
                     "recon_engine_registered", "recon_baselines_captured", "recon_workers_available",
                     "recon_exception_queues_configured", "recon_reporting_configured",
                     "recon_audit_trail_active", "recon_reports_scanned_transactions",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Passed);
        }
    }

    [Fact]
    public async Task Absent_Configuration_Fails_Rather_Than_Skips()
    {
        var checks = await RunAsync(new FakeFactProbe());

        Check(checks, "recon_engine_registered").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "recon_connectors_configured").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "recon_tolerance_thresholds_set").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "recon_engine_registered").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "recon_engine_registered").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Unbacked_Check_Is_Skipped()
    {
        Check(await RunAsync(MeasuredEstate()), "recon_match_rules_defined")
            .Status.Should().Be(CheckStatus.Skipped);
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
            "recon_engine_registered", "recon_baselines_captured", "recon_workers_available",
            "recon_exception_queues_configured", "recon_match_rules_defined",
            "recon_tolerance_thresholds_set", "recon_reporting_configured",
            "recon_audit_trail_active",
        ]);
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}
