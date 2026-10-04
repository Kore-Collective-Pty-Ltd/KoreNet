using SovereignDomains.Module.Data;

namespace SovereignDomains.Module.Services;

/// <summary>
/// Fleet reliability — SLI registry and uptime computation from real
/// measurement rows recorded per service.
/// </summary>
public sealed class ReliabilityService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS reliability;
        CREATE TABLE IF NOT EXISTS reliability.measurements(
            measurement_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            service text NOT NULL,
            window_utc timestamptz NOT NULL DEFAULT now(),
            ok boolean NOT NULL,
            latency_ms integer NULL);
        CREATE TABLE IF NOT EXISTS reliability.sli_targets(
            service text PRIMARY KEY,
            target numeric(6,4) NOT NULL DEFAULT 0.999);";

    private readonly SovereignDb _db;
    public ReliabilityService(SovereignDb db) => _db = db;

    public async Task RecordAsync(string service, bool ok, int? latencyMs, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reliability", Ddl, ct);
        await _db.ExecuteAsync(
            "INSERT INTO reliability.measurements(service,ok,latency_ms) VALUES(@s,@o,@l)",
            ct, ("s", service), ("o", ok), ("l", latencyMs));
    }

    public async Task<object> SloAsync(string service, int hours, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reliability", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"SELECT count(*) FILTER (WHERE ok) AS ok_n, count(*) AS total,
                     percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95
              FROM reliability.measurements WHERE service=@s AND window_utc > now() - (@h || ' hours')::interval",
            ct, ("s", service), ("h", hours.ToString()));
        var target = await _db.QueryAsync(
            "SELECT target FROM reliability.sli_targets WHERE service=@s", ct, ("s", service));
        var r = rows[0];
        var total = Convert.ToInt64(r["total"]);
        var avail = total == 0 ? 0m : (decimal)Convert.ToInt64(r["ok_n"]) / total;
        var tgt = target.Count > 0 ? Convert.ToDecimal(target[0]["target"]) : 0.999m;
        return new
        {
            service, windowHours = hours, samples = total,
            availability = Math.Round(avail, 6),
            p95LatencyMs = r["p95"],
            sloTarget = tgt,
            withinSlo = avail >= tgt,
        };
    }
}

/// <summary>
/// Auto-heal telemetry — remediation events, outcomes and policy state.
/// The service records; it never executes remediation itself.
/// </summary>
public sealed class AutoHealService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS autoheal;
        CREATE TABLE IF NOT EXISTS autoheal.events(
            event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            workload text NOT NULL,
            symptom text NOT NULL,
            action text NOT NULL,
            outcome text NOT NULL,
            detail jsonb NOT NULL DEFAULT '{}',
            at_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public AutoHealService(SovereignDb db) => _db = db;

    public async Task<long> RecordAsync(string workload, string symptom, string action, string outcome, string? detailJson, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("autoheal", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"INSERT INTO autoheal.events(workload,symptom,action,outcome,detail)
              VALUES(@w,@s,@a,@o,@d::jsonb) RETURNING event_id",
            ct, ("w", workload), ("s", symptom), ("a", action), ("o", outcome), ("d", detailJson ?? "{}"));
        return Convert.ToInt64(rows[0]["event_id"]);
    }

    public async Task<List<Dictionary<string, object?>>> RecentAsync(int limit, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("autoheal", Ddl, ct);
        return await _db.QueryAsync(
            "SELECT * FROM autoheal.events ORDER BY at_utc DESC LIMIT @l", ct, ("l", Math.Clamp(limit, 1, 500)));
    }
}

/// <summary>
/// Sentinel comms — operator thread over Sentinel alerts: post a message
/// attached to an alert/incident and query the thread.
/// </summary>
public sealed class SentinelChatService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS sentinel_chat;
        CREATE TABLE IF NOT EXISTS sentinel_chat.messages(
            message_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            incident_ref text NOT NULL,
            author text NOT NULL,
            body text NOT NULL,
            at_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public SentinelChatService(SovereignDb db) => _db = db;

    public async Task<long> PostAsync(string incidentRef, string author, string body, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(body) || body.Length > 4000)
            throw new ArgumentException("body required (<=4000 chars)");
        await _db.EnsureSchemaAsync("sentinel_chat", Ddl, ct);
        var rows = await _db.QueryAsync(
            "INSERT INTO sentinel_chat.messages(incident_ref,author,body) VALUES(@r,@a,@b) RETURNING message_id",
            ct, ("r", incidentRef), ("a", author), ("b", body));
        return Convert.ToInt64(rows[0]["message_id"]);
    }

    public async Task<List<Dictionary<string, object?>>> ThreadAsync(string incidentRef, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("sentinel_chat", Ddl, ct);
        return await _db.QueryAsync(
            "SELECT * FROM sentinel_chat.messages WHERE incident_ref=@r ORDER BY at_utc", ct, ("r", incidentRef));
    }
}

/// <summary>
/// Shadow balancing — read-side projection of ledger pairs with variance
/// computation between expected and observed balances.
/// </summary>
public sealed class ShadowBalancingService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS shadow_balancing;
        CREATE TABLE IF NOT EXISTS shadow_balancing.pairs(
            pair_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            account_ref text NOT NULL,
            expected_amount numeric(38,6) NOT NULL,
            observed_amount numeric(38,6) NOT NULL,
            currency char(3) NOT NULL,
            observed_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public ShadowBalancingService(SovereignDb db) => _db = db;

    public async Task<long> ObserveAsync(string accountRef, decimal expected, decimal observed, string currency, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("shadow_balancing", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"INSERT INTO shadow_balancing.pairs(account_ref,expected_amount,observed_amount,currency)
              VALUES(@r,@e,@o,@c) RETURNING pair_id",
            ct, ("r", accountRef), ("e", expected), ("o", observed), ("c", currency.ToUpperInvariant()));
        return Convert.ToInt64(rows[0]["pair_id"]);
    }

    public async Task<List<Dictionary<string, object?>>> VarianceAsync(decimal minAbsVariance, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("shadow_balancing", Ddl, ct);
        return await _db.QueryAsync(
            @"SELECT DISTINCT ON (account_ref) account_ref, expected_amount, observed_amount,
                     (observed_amount - expected_amount) AS variance, currency, observed_utc
              FROM shadow_balancing.pairs
              WHERE ABS(observed_amount - expected_amount) >= @v
              ORDER BY account_ref, observed_utc DESC",
            ct, ("v", minAbsVariance));
    }
}

/// <summary>
/// Reporting platform — report definitions plus asynchronous generation-job
/// ledger; completion stamps a content hash for evidence integrity.
/// </summary>
public sealed class ReportingPlatformService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS reporting;
        CREATE TABLE IF NOT EXISTS reporting.definitions(
            report_code text PRIMARY KEY,
            title text NOT NULL,
            schedule_cron text NULL,
            active boolean NOT NULL DEFAULT true);
        CREATE TABLE IF NOT EXISTS reporting.jobs(
            job_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            report_code text NOT NULL REFERENCES reporting.definitions(report_code),
            status text NOT NULL DEFAULT 'queued',
            content_sha256 text NULL,
            queued_utc timestamptz NOT NULL DEFAULT now(),
            completed_utc timestamptz NULL);";

    private readonly SovereignDb _db;
    public ReportingPlatformService(SovereignDb db) => _db = db;

    public async Task DefineAsync(string code, string title, string? cron, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reporting", Ddl, ct);
        await _db.ExecuteAsync(
            _db.IsSqlServer
                ? @"MERGE reporting.definitions WITH (HOLDLOCK) AS T
                    USING (SELECT @c AS report_code) S ON T.report_code = S.report_code
                    WHEN MATCHED THEN UPDATE SET title=@t, schedule_cron=@s
                    WHEN NOT MATCHED THEN INSERT (report_code,title,schedule_cron) VALUES (@c,@t,@s);"
                : @"INSERT INTO reporting.definitions(report_code,title,schedule_cron) VALUES(@c,@t,@s)
              ON CONFLICT(report_code) DO UPDATE SET title=@t,schedule_cron=@s",
            ct, ("c", code), ("t", title), ("s", cron));
    }

    public async Task<long> EnqueueAsync(string code, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reporting", Ddl, ct);
        var rows = await _db.QueryAsync(
            "INSERT INTO reporting.jobs(report_code) VALUES(@c) RETURNING job_id", ct, ("c", code));
        return Convert.ToInt64(rows[0]["job_id"]);
    }

    public async Task<bool> CompleteAsync(long jobId, string contentSha256, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reporting", Ddl, ct);
        return await _db.ExecuteAsync(
            @"UPDATE reporting.jobs SET status='done',content_sha256=@h,completed_utc=now()
              WHERE job_id=@j AND status='queued'",
            ct, ("h", contentSha256), ("j", jobId)) > 0;
    }

    public async Task<List<Dictionary<string, object?>>> JobsAsync(string? code, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("reporting", Ddl, ct);
        return code is null
            ? await _db.QueryAsync("SELECT * FROM reporting.jobs ORDER BY job_id DESC LIMIT 200", ct)
            : await _db.QueryAsync("SELECT * FROM reporting.jobs WHERE report_code=@c ORDER BY job_id DESC", ct, ("c", code));
    }
}

/// <summary>
/// RememberMe — KoreNation memorial & record registry: durable records of
/// people/entities honoured by the platform.
/// </summary>
public sealed class RememberMeService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS rememberme;
        CREATE TABLE IF NOT EXISTS rememberme.records(
            record_id uuid PRIMARY KEY,
            subject text NOT NULL,
            category text NOT NULL,
            tribute jsonb NOT NULL DEFAULT '{}',
            recorded_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public RememberMeService(SovereignDb db) => _db = db;

    public async Task<Guid> RecordAsync(string subject, string category, string? tributeJson, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("rememberme", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO rememberme.records(record_id,subject,category,tribute) VALUES(@i,@s,@c,@t::jsonb)",
            ct, ("i", id), ("s", subject), ("c", category), ("t", tributeJson ?? "{}"));
        return id;
    }

    public async Task<List<Dictionary<string, object?>>> SearchAsync(string? category, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("rememberme", Ddl, ct);
        return category is null
            ? await _db.QueryAsync("SELECT * FROM rememberme.records ORDER BY recorded_utc DESC LIMIT 200", ct)
            : await _db.QueryAsync("SELECT * FROM rememberme.records WHERE category=@c ORDER BY recorded_utc DESC", ct, ("c", category));
    }
}
