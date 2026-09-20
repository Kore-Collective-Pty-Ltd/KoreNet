using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// Guards the defect where 33.2M readiness checks reported 99.81% "Passed" — including
/// <c>ledger_state_consistent_treasury</c> and <c>account_to_ledger_mappings_liquidity</c> —
/// against schemas holding zero rows, because no check ever queried anything.
/// </summary>
public sealed class LedgerIntegrityValidatorTests
{
    /// <summary>Row counts measured from korenet_fabric on 2026-09-20 via count(*).</summary>
    private static readonly Dictionary<string, long> MeasuredCounts = new(StringComparer.Ordinal)
    {
        ["public.TreasuryTransfers"] = 129,
        ["public.Vaults"] = 822,
        ["settlement.payment"] = 0,
        ["settlement.settlement_confirmation"] = 0,
    };

    private sealed class FakeProbe : IReadinessFactProbe
    {
        private readonly FakeFactProbe _inner;

        public FakeProbe(IReadOnlyDictionary<string, long> counts, Exception? throws = null)
        {
            _inner = new FakeFactProbe { Throws = throws };
            foreach (var (key, rows) in counts)
            {
                var parts = key.Split('.', 2);
                _inner.WithTable(parts[0], parts[1], rows);
            }
        }

        public Task<TableFact> InspectTableAsync(string schema, string table, CancellationToken ct = default) =>
            _inner.InspectTableAsync(schema, table, ct);

        public Task<SchemaFact> InspectSchemaAsync(string schema, CancellationToken ct = default) =>
            _inner.InspectSchemaAsync(schema, ct);

        public Task<long> CountWhereAsync(
            string schema, string table, string column, ColumnCondition condition, CancellationToken ct = default) =>
            _inner.CountWhereAsync(schema, table, column, condition, ct);

        public Task<long> CountMatchingAsync(
            string schema, string table, string column, string value, CancellationToken ct = default) =>
            _inner.CountMatchingAsync(schema, table, column, value, ct);

        public Task<long> CountMatchingWhereAsync(
            string schema, string table, string matchColumn, string matchValue,
            string conditionColumn, ColumnCondition condition, CancellationToken ct = default) =>
            _inner.CountMatchingWhereAsync(
                schema, table, matchColumn, matchValue, conditionColumn, condition, ct);

        public Task PingAsync(CancellationToken ct = default) => _inner.PingAsync(ct);
    }

    private static LedgerIntegrityValidator Validator(IReadinessFactProbe probe) =>
        new(probe, NullLogger<LedgerIntegrityValidator>.Instance);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task DataCheck_Fails_When_Relation_Is_Empty()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        Check(checks, "ledger_state_consistent_settlement").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "account_to_ledger_mappings_settlement").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "ledger_state_consistent_settlement").StatusDetail.Should().Contain("0 rows");
    }

    [Fact]
    public async Task StructuralCheck_Passes_On_Empty_Relation_But_DataCheck_Does_Not()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        // settlement.payment exists but holds no rows: structure is present, data is not.
        Check(checks, "ledger_schema_exists_settlement").Status.Should().Be(CheckStatus.Passed);
        Check(checks, "ledger_state_consistent_settlement").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task DataCheck_Passes_When_Relation_Is_Populated()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        var treasury = Check(checks, "ledger_state_consistent_treasury");
        treasury.Status.Should().Be(CheckStatus.Passed);
        treasury.EvidenceJson.Should().Contain("\"rowCount\":129");
    }

    [Fact]
    public async Task Unmapped_Scope_Is_Skipped_Never_Passed()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        foreach (var scope in new[] { "liquidity", "correspondent", "suspense" })
        {
            Check(checks, $"ledger_state_consistent_{scope}").Status.Should().Be(CheckStatus.Skipped);
            Check(checks, $"account_to_ledger_mappings_{scope}").Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var probe = new FakeProbe(MeasuredCounts, new InvalidOperationException("connection refused"));

        var checks = await RunAsync(probe);

        Check(checks, "ledger_state_consistent_treasury").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Missing_Relation_Fails()
    {
        var probe = new FakeProbe(new Dictionary<string, long>(StringComparer.Ordinal));

        var checks = await RunAsync(probe);

        var treasury = Check(checks, "ledger_schema_exists_treasury");
        treasury.Status.Should().Be(CheckStatus.Failed);
        treasury.StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task No_Check_Passes_Without_Recorded_Evidence()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        checks.Where(c => c.Status == CheckStatus.Passed)
              .Should().OnlyContain(c => c.EvidenceJson != null && c.EvidenceJson.Contains("count(*)"));
    }

    [Fact]
    public async Task Domain_Is_NotReady_While_Any_Blocker_Is_Unresolved()
    {
        var result = await Validator(new FakeProbe(MeasuredCounts))
            .ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
        result.Score.Should().BeLessThan(100);
    }

    /// <summary>
    /// The specific regression: against the real estate, this domain must not report a clean pass.
    /// </summary>
    [Fact]
    public async Task Does_Not_Report_Full_Pass_Against_Measured_Estate()
    {
        var checks = await RunAsync(new FakeProbe(MeasuredCounts));

        var passed = checks.Count(c => c.Status == CheckStatus.Passed);
        var passRate = (decimal)passed / checks.Count * 100;

        passRate.Should().BeLessThan(99.81m,
            "the pre-fix implementation reported 99.81% Passed against zero-row schemas");
        checks.Should().Contain(c => c.Status == CheckStatus.Failed);
    }
}
