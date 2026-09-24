using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreReconcile.Core.Validation;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class SnapshotReconciliationTests
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private static readonly DateTimeOffset Start = new(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);

    private static SnapshotComparisonRequest Request(
        IReadOnlyList<SnapshotRecord>? internalRecords = null,
        IReadOnlyList<SnapshotRecord>? externalRecords = null,
        string currency = "USD", string tolerance = "0.01")
    {
        var source = new ReconciliationSnapshot("tenant", "entity", "source", "internal-reference",
            Start, Start.AddDays(1), Start.AddDays(1), true, currency,
            internalRecords ?? [new("i1", "key", "10")]);
        return new("correlation", "cause", "tenant", "entity", currency, Start.AddDays(1),
            tolerance, "policy-v1", source, source with
            {
                SourceSystem = "other", EvidenceReference = "external-reference",
                Records = externalRecords ?? [new("e1", "key", "10")],
            });
    }

    private static string RepoRoot()
    {
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
            if (File.Exists(Path.Combine(directory.FullName, "services", "korerecon", "evidence.py")))
                return directory.FullName;
        throw new FileNotFoundException("Python comparison adapter source is required for parity tests.");
    }

    private static async Task<JsonArray> PythonResults(IReadOnlyList<SnapshotComparisonRequest> requests)
    {
        const string script = """
            import sys,json
            from datetime import datetime
            sys.path.insert(0,sys.argv[1])
            from evidence import ReconciliationRequest,SourceSnapshot,ReconciliationRecord,compare_snapshots
            def timestamp(value): return datetime.fromisoformat(value.replace('Z','+00:00'))
            def snapshot(value):
                return SourceSnapshot(value['organizationId'],value['entityId'],value['sourceSystem'],value['evidenceReference'],
                    timestamp(value['windowStartUtc']),timestamp(value['windowEndUtc']),timestamp(value['observedAtUtc']),
                    value['complete'],value['currency'],tuple(ReconciliationRecord(r['id'],r['key'],r['amount']) for r in value['records']))
            def request(value):
                return ReconciliationRequest(value['correlationId'],value['causationId'],value['organizationId'],value['entityId'],
                    value['currency'],timestamp(value['evaluatedAtUtc']),value['tolerance'],value['tolerancePolicyReference'],
                    snapshot(value['internal']),snapshot(value['external']))
            print(json.dumps([compare_snapshots(request(value))['result'] for value in json.load(sys.stdin)]))
            """;
        var start = new ProcessStartInfo(Environment.GetEnvironmentVariable("KRPT_TEST_PYTHON") ?? "python")
        {
            UseShellExecute = false, RedirectStandardInput = true, RedirectStandardOutput = true,
            RedirectStandardError = true, CreateNoWindow = true,
        };
        start.ArgumentList.Add("-c");
        start.ArgumentList.Add(script);
        start.ArgumentList.Add(Path.Combine(RepoRoot(), "services", "korerecon"));
        start.Environment["PYTHONIOENCODING"] = "utf-8";
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start Python parity test.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var output = process.StandardOutput.ReadToEndAsync(deadline.Token);
        var error = process.StandardError.ReadToEndAsync(deadline.Token);
        try
        {
            await process.StandardInput.WriteAsync(JsonSerializer.Serialize(requests, JsonOptions).AsMemory(), deadline.Token);
            process.StandardInput.Close();
            await process.WaitForExitAsync(deadline.Token);
            Assert.True(process.ExitCode == 0, await error);
            return JsonNode.Parse(await output)!.AsArray();
        }
        finally
        {
            if (!process.HasExited) process.Kill(entireProcessTree: true);
            using var cleanupDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            await process.WaitForExitAsync(cleanupDeadline.Token);
            try
            {
                await Task.WhenAll(output, error).WaitAsync(cleanupDeadline.Token);
            }
            catch (OperationCanceledException) when (deadline.IsCancellationRequested && !cleanupDeadline.IsCancellationRequested)
            {
                throw new OperationCanceledException("Python parity test deadline expired; child process terminated.", deadline.Token);
            }
        }
    }

    [Fact]
    public async Task Full_results_match_Python_for_currency_scales_ordering_and_large_values()
    {
        var requests = new List<SnapshotComparisonRequest>();
        var currencies = new[] { "USD", "EUR", "GBP", "ZAR", "AED", "CHF", "AUD", "CAD", "SGD", "HKD", "CNY",
            "NGN", "KES", "INR", "NZD", "SEK", "NOK", "DKK", "PLN", "MXN", "BRL", "JPY", "KRW", "BHD", "KWD", "OMR", "TND" };
        foreach (var currency in currencies)
        {
            requests.Add(Request([new("i2", "same", "12"), new("i1", "same", "10"), new("zero", "zero", "-0")],
                [new("e2", "same", "14"), new("e1", "same", "9"), new("negative-zero", "zero", "-0")], currency, "1"));
        }
        var large = new string('9', 90) + ".00";
        requests.Add(Request([new("large", "K", large), new("small", "L", "1.00")],
            [new("large-other", "K", large), new("small-other", "L", "1.00")]));
        requests.Add(Request([], [new("missing", "K", "1.00")]));
        requests.Add(Request([new("missing", "K", "1.00")], []));
        requests.Add(Request([new("\U00010000", "K", "1.00"), new("\uE000", "K", "1.00")],
            [new("\U00010000", "K", "1.00"), new("\uE000", "K", "1.00")]));
        requests.Add(Request([new("i1", "K", "0"), new("i2", "K", "0.00")],
            [new("lower", "K", "-1.00"), new("higher", "K", "1.00")], tolerance: "-0.00"));
        requests.Add(Request([new("a", "K", "1"), new("a\uE000", "K", "1"), new("a\U00010000", "K", "1")],
            [new("a\U00010000", "K", "1"), new("a", "K", "1")]));
        requests.Add(Request([new("i", "K", "-0.00")], [new("e", "K", "-0.00")], tolerance: "-0.00"));
        var random = new Random(461);
        for (var index = 0; index < 50; index++)
        {
            SnapshotRecord[] Records(string prefix) => Enumerable.Range(0, random.Next(1, 15))
                .Select(number => new SnapshotRecord(prefix + number, "key" + random.Next(3),
                    random.Next(-100, 101).ToString(System.Globalization.CultureInfo.InvariantCulture))).ToArray();
            requests.Add(Request(Records("i"), Records("e"), tolerance: "2"));
        }

        var expected = await PythonResults(requests);
        Assert.Equal(requests.Count, expected.Count);
        for (var index = 0; index < requests.Count; index++)
        {
            var before = JsonSerializer.Serialize(requests[index], JsonOptions);
            var actual = SnapshotReconciliation.Compare(requests[index]);
            Assert.True(JsonNode.DeepEquals(expected[index], JsonSerializer.SerializeToNode(actual.Result, JsonOptions)), $"Parity failed for case {index}");
            Assert.Equal(before, JsonSerializer.Serialize(requests[index], JsonOptions));
            var reversed = requests[index] with
            {
                Internal = requests[index].Internal with { Records = requests[index].Internal.Records.Reverse().ToArray() },
                External = requests[index].External with { Records = requests[index].External.Records.Reverse().ToArray() },
            };
            Assert.True(JsonNode.DeepEquals(expected[index], JsonSerializer.SerializeToNode(SnapshotReconciliation.Compare(reversed).Result, JsonOptions)));
            Assert.False(actual.SourceAuthenticityVerified);
            Assert.False(actual.SourceCompletenessVerified);
            Assert.False(actual.TolerancePolicyVerified);
            Assert.False(actual.SettlementVerified);
        }
    }

    [Theory]
    [InlineData("NaN")]
    [InlineData("Infinity")]
    [InlineData("1e2")]
    [InlineData("1.001")]
    [InlineData(" 1.00")]
    [InlineData("1.00\n")]
    public void Invalid_amounts_fail_without_echoing_input(string amount)
    {
        var error = Assert.Throws<SnapshotComparisonException>(() => SnapshotReconciliation.Compare(Request([new("i", "K", amount)])));
        Assert.DoesNotContain(amount, error.Message);
    }

    [Fact]
    public void Context_completeness_and_limits_fail_closed()
    {
        var request = Request();
        var invalid = new[]
        {
            request with { OrganizationId = "other" }, request with { Currency = "usd" },
            request with { Tolerance = "-0.01" }, request with { CorrelationId = "" },
            request with { Internal = request.Internal with { Complete = false } },
            request with { Internal = request.Internal with { Currency = "EUR" } },
            request with { Internal = request.Internal with { ObservedAtUtc = Start.AddDays(2) } },
            request with { Internal = request.Internal with { WindowStartUtc = Start.ToOffset(TimeSpan.FromHours(1)) } },
            request with { Internal = request.Internal with { WindowStartUtc = Start.AddTicks(1) } },
            request with { External = request.External with { EvidenceReference = request.Internal.EvidenceReference } },
            request with { External = request.External with { WindowStartUtc = Start.AddDays(-1) } },
            request with { Internal = request.Internal with { Records = [new("duplicate", "K", "1"), new("duplicate", "K", "2")] } },
            request with { Internal = request.Internal with { Records = [] }, External = request.External with { Records = [] } },
            request with { Internal = request.Internal with { Records = [new("i", "K", new string('9', 129))] } },
            request with { Internal = request.Internal with { Records = Enumerable.Repeat(new SnapshotRecord("i", "K", "1"), 10001).ToArray() } },
            request with { EntityId = "invalid\uD800" },
        };
        foreach (var input in invalid)
            Assert.Throws<SnapshotComparisonException>(() => SnapshotReconciliation.Compare(input));
    }

    [Fact]
    public void Cancellation_is_propagated_without_result()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var error = Assert.Throws<OperationCanceledException>(() => SnapshotReconciliation.Compare(Request(), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
    }
}