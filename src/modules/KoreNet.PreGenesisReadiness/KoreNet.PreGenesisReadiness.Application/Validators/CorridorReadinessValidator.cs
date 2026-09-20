using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 9 — Corridor Readiness.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.corridor_records</c> holds one row per required corridor with a
/// column for each property these checks assert. The validator previously reported all of them
/// as hardcoded passes without reading any of it.
/// </remarks>
public sealed class CorridorReadinessValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "corridor_records";
    private const string NameColumn = "corridor_name";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<CorridorReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.CorridorReadiness;
    public int Order => 8;

    private static readonly (CorrespondentInstitution Institution, string Name, string Record)[] RequiredCorridors =
    {
        (CorrespondentInstitution.FNB, "FNB", "STANLIB_FNB"),
        (CorrespondentInstitution.ABSA, "ABSA", "STANLIB_ABSA"),
        (CorrespondentInstitution.StandardBank, "Standard Bank", "STANLIB_STANDARD_BANK"),
        (CorrespondentInstitution.DeutscheBank, "Deutsche Bank", "STANLIB_DEUTSCHE_BANK"),
        (CorrespondentInstitution.Barclays, "Barclays", "STANLIB_BARCLAYS"),
        (CorrespondentInstitution.HSBC, "HSBC", "STANLIB_HSBC")
    };

    private static readonly PaymentRailType[] SupportedRails =
    {
        PaymentRailType.SwiftMT103,
        PaymentRailType.SwiftMT910,
        PaymentRailType.ISO20022Pacs008,
        PaymentRailType.RTGS
    };

    /// <summary>Each check and the corridor column that answers it.</summary>
    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("currency_route_defined", "currency_routes_json", ColumnCondition.NullOrEmptyJson, true),
        ("rail_types_configured", "supported_rails_json", ColumnCondition.NullOrEmptyJson, true),
        ("settlement_rule_defined", "settlement_rules_json", ColumnCondition.NullOrEmptyJson, true),
        ("compliance_profile_attached", "compliance_profile_json", ColumnCondition.NullOrEmptyJson, true),
        ("operating_windows_defined", "operating_windows_json", ColumnCondition.NullOrEmptyJson, false),
        ("account_mappings_complete", "account_mappings_json", ColumnCondition.NullOrEmptyJson, true),
        ("corridor_toggle_exists", "toggle_exists", ColumnCondition.NotTrue, true),
        ("corridor_activation_prerequisites", "activation_prerequisites_met", ColumnCondition.NotTrue, true),
        ("source_institution_mapped", "institution_id", ColumnCondition.NullOrBlank, true),
        ("destination_institution_mapped", "correspondent", ColumnCondition.NullOrBlank, true),
    };

    /// <summary>Per-corridor checks no column on this record answers.</summary>
    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("no_unresolved_dependency", true),
    };

    public CorridorReadinessValidator(
        ILogger<CorridorReadinessValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing corridor readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var (institution, name, record) in RequiredCorridors)
        {
            var entity = $"STANLIB<->{name}";

            if (_probe is null)
            {
                checks.Add(FailClosed($"corridor_entity_exists_{institution}", entity, $"Corridor {name}"));
                foreach (var (check, _, _, _) in FieldChecks)
                {
                    checks.Add(FailClosed($"{check}_{institution}", entity, $"{check} for {name}"));
                }
            }
            else
            {
                await EvaluateCorridorAsync(checks, institution, name, record, entity, ct)
                    .ConfigureAwait(false);
            }

            foreach (var (check, blocker) in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{institution}", entity, $"{check} for {name}", blocker));
            }

            // Rail validation is an interface exercise, not a property of the corridor record.
            foreach (var rail in SupportedRails)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"rail_{rail}_validated_{institution}", entity, $"Rail {rail} for {name}", false));
            }
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Corridor readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateCorridorAsync(
        List<CheckResult> checks,
        CorrespondentInstitution institution,
        string name,
        string record,
        string entity,
        CancellationToken ct)
    {
        long present;
        try
        {
            present = await _probe!
                .CountMatchingAsync(Schema, Table, NameColumn, record, ct)
                .ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored($"corridor_entity_exists_{institution}", entity, $"Corridor {name}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored($"{check}_{institution}", entity, $"{check} for {name}", ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult($"corridor_entity_exists_{institution}", entity,
                CheckStatus.Passed, $"Corridor {record} present", true,
                Evidence(new { corridor = record, matches = present, method = "count(*)" }))
            : new CheckResult($"corridor_entity_exists_{institution}", entity,
                CheckStatus.Failed, $"Corridor {record} absent from {Schema}.{Table}", true,
                Evidence(new { corridor = record, matches = 0, method = "count(*)" })));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            var checkName = $"{check}_{institution}";

            // A field on a corridor that does not exist is a failure, not an open question.
            if (present == 0)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{check}: corridor {record} does not exist", blocker,
                    Evidence(new { corridor = record, corridorExists = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(Schema, Table, NameColumn, record, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(checkName, entity,
                        CheckStatus.Passed, $"{check} satisfied for {name}", blocker,
                        Evidence(new { corridor = record, column, deficient = 0, method = "count(*)" }))
                    : new CheckResult(checkName, entity,
                        CheckStatus.Failed, $"{check}: {column} is not set on {record}", blocker,
                        Evidence(new { corridor = record, column, deficient, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(checkName, entity, $"{check} for {name}", ex));
            }
        }
    }

    private static CheckResult FailClosed(string checkName, string entity, string detail) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string entity, string detail, Exception ex) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}
