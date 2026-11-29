using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 9 (Correspondent subset) — Correspondent Linkage.
/// </summary>
/// <remarks>
/// The correspondent side of a corridor is a string label, not a link.
/// <c>genesis_finalization.corridor_records</c> carries <c>institution_id</c> for STANLIB's own
/// side and a free-text <c>correspondent</c> for the other, with no foreign key. None of the six
/// labels matches an institution record or a nostro account by name, and
/// <c>public.correspondent_relationships</c> is empty.
/// </remarks>
public sealed class CorrespondentLinkageValidator : IReadinessValidator
{
    private const string CorridorSchema = "genesis_finalization";
    private const string CorridorTable = "corridor_records";
    private const string CorridorCorrespondentColumn = "correspondent";

    private const string NostroSchema = "public";
    private const string NostroTable = "nostro_accounts";
    private const string NostroBankColumn = "bank_name";

    private const string RelationshipSchema = "public";
    private const string RelationshipTable = "correspondent_relationships";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<CorrespondentLinkageValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.CorrespondentLinkage;
    public int Order => 9;

    /// <summary>Display name and the label the corridor record actually stores.</summary>
    private static readonly (string Name, string Label)[] Correspondents =
    {
        ("FNB", "FNB"),
        ("ABSA", "ABSA"),
        ("Standard Bank", "StandardBank"),
        ("Deutsche Bank", "DeutscheBank"),
        ("Barclays", "Barclays"),
        ("HSBC", "HSBC"),
    };

    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("routing_metadata_captured", true),
        ("counterparty_classification_valid", true),
        ("ledger_mapping_valid", true),
        ("treasury_linkage_valid", true),
        ("compliance_linkage_valid", true),
        ("settlement_path_resolvable", true),
    };

    public CorrespondentLinkageValidator(
        ILogger<CorrespondentLinkageValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing correspondent linkage readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var (name, label) in Correspondents)
        {
            var entity = $"Correspondent/{name}";

            if (_probe is null)
            {
                foreach (var check in new[]
                         {
                             "correspondent_institution_exists", "corridor_linkage_valid",
                             "correspondent_account_exists", "correspondent_relationship_registered",
                         })
                {
                    checks.Add(FailClosed($"{check}_{name}", entity, $"{check} for {name}"));
                }
            }
            else
            {
                await EvaluateAsync(checks, name, label, entity, ct).ConfigureAwait(false);
            }

            foreach (var (check, blocker) in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{name}", entity, $"{check} for {name}", blocker));
            }
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Correspondent linkage readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateAsync(
        List<CheckResult> checks, string name, string label, string entity, CancellationToken ct)
    {
        try
        {
            var onCorridor = await _probe!
                .CountMatchingAsync(CorridorSchema, CorridorTable, CorridorCorrespondentColumn, label, ct)
                .ConfigureAwait(false);

            checks.Add(onCorridor > 0
                ? new CheckResult($"correspondent_institution_exists_{name}", entity,
                    CheckStatus.Passed, $"{name} named as correspondent on {onCorridor} corridor(s)", true,
                    Evidence(new { correspondent = label, corridors = onCorridor, method = "count(*)" }))
                : new CheckResult($"correspondent_institution_exists_{name}", entity,
                    CheckStatus.Failed, $"{name} is not named as correspondent on any corridor", true,
                    Evidence(new { correspondent = label, corridors = 0, method = "count(*)" })));

            checks.Add(onCorridor > 0
                ? new CheckResult($"corridor_linkage_valid_{name}", entity,
                    CheckStatus.Passed, $"Corridor carries {name} as correspondent", true,
                    Evidence(new { correspondent = label, corridors = onCorridor, method = "count(*)" }))
                : new CheckResult($"corridor_linkage_valid_{name}", entity,
                    CheckStatus.Failed, $"No corridor carries {name} as correspondent", true,
                    Evidence(new { correspondent = label, corridors = 0, method = "count(*)" })));

            // The corridor stores a label; a nostro account is what the label would have to resolve to.
            var nostro = await _probe!
                .CountMatchingAsync(NostroSchema, NostroTable, NostroBankColumn, label, ct)
                .ConfigureAwait(false);

            checks.Add(nostro > 0
                ? new CheckResult($"correspondent_account_exists_{name}", entity,
                    CheckStatus.Passed, $"{nostro} nostro account(s) held with {name}", true,
                    Evidence(new { correspondent = label, relation = $"{NostroSchema}.{NostroTable}", accounts = nostro, method = "count(*)" }))
                : new CheckResult($"correspondent_account_exists_{name}", entity,
                    CheckStatus.Failed,
                    $"correspondent label {label} resolves to no account in {NostroSchema}.{NostroTable}", true,
                    Evidence(new { correspondent = label, relation = $"{NostroSchema}.{NostroTable}", accounts = 0, method = "count(*)" })));

            var relationships = await _probe!
                .InspectTableAsync(RelationshipSchema, RelationshipTable, ct).ConfigureAwait(false);

            checks.Add(relationships.Exists && relationships.RowCount > 0
                ? new CheckResult($"correspondent_relationship_registered_{name}", entity,
                    CheckStatus.Passed,
                    $"{relationships.QualifiedName} holds {relationships.RowCount} relationships", true,
                    Evidence(new { relation = relationships.QualifiedName, rowCount = relationships.RowCount, method = "count(*)" }))
                : new CheckResult($"correspondent_relationship_registered_{name}", entity,
                    CheckStatus.Failed,
                    $"{RelationshipSchema}.{RelationshipTable} is empty, so no correspondent relationship is registered", true,
                    Evidence(new { relation = $"{RelationshipSchema}.{RelationshipTable}", exists = relationships.Exists, rowCount = relationships.RowCount, method = "count(*)" })));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            foreach (var check in new[]
                     {
                         "correspondent_institution_exists", "corridor_linkage_valid",
                         "correspondent_account_exists", "correspondent_relationship_registered",
                     })
            {
                checks.Add(Errored($"{check}_{name}", entity, $"{check} for {name}", ex));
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
