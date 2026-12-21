using System.Text.Json.Serialization;

namespace Sentinel.OmniView.Console.Models;

public class PlaybookRegistry
{
    [JsonPropertyName("version")]
    public string Version { get; set; } = "1.0.0";

    [JsonPropertyName("updated_at")]
    public DateTime UpdatedAt { get; set; }

    [JsonPropertyName("namespace")]
    public string Namespace { get; set; } = "Sentinel.OmniView.Playbooks";

    [JsonPropertyName("playbooks")]
    public List<Playbook> Playbooks { get; set; } = new();
}

public class Playbook
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("category")]
    public string Category { get; set; } = string.Empty;

    [JsonPropertyName("description")]
    public string Description { get; set; } = string.Empty;

    [JsonPropertyName("profile")]
    public string Profile { get; set; } = "STANDARD";

    [JsonPropertyName("role_minimum")]
    public string RoleMinimum { get; set; } = "SentinelOperator";

    [JsonPropertyName("confirmation_required")]
    public bool ConfirmationRequired { get; set; }

    [JsonPropertyName("confirmation_phrase")]
    public string? ConfirmationPhrase { get; set; }

    [JsonPropertyName("environment_restrictions")]
    public List<string> EnvironmentRestrictions { get; set; } = new();

    [JsonPropertyName("krpt_template")]
    public KrptTemplate KrptTemplate { get; set; } = new();

    [JsonPropertyName("ui")]
    public PlaybookUi? Ui { get; set; }
}

public class KrptTemplate
{
    [JsonPropertyName("krpt_type")]
    public string KrptType { get; set; } = "OMNIVIEW.UV.VISIBILITY.SWEEP";

    [JsonPropertyName("date_range_mode")]
    public string DateRangeMode { get; set; } = "RELATIVE";

    [JsonPropertyName("relative_from")]
    public string? RelativeFrom { get; set; }

    [JsonPropertyName("relative_to")]
    public string? RelativeTo { get; set; }

    [JsonPropertyName("date_from")]
    public string? DateFrom { get; set; }

    [JsonPropertyName("date_to")]
    public string? DateTo { get; set; }

    [JsonPropertyName("mode")]
    public string Mode { get; set; } = "ALL";

    [JsonPropertyName("accounts")]
    public List<string> Accounts { get; set; } = new();

    [JsonPropertyName("dry_run")]
    public bool DryRun { get; set; }

    [JsonPropertyName("enforce_visibility")]
    public bool EnforceVisibility { get; set; }

    [JsonPropertyName("profile")]
    public string Profile { get; set; } = "STANDARD";

    [JsonPropertyName("options")]
    public KrptTemplateOptions? Options { get; set; }
}

public class KrptTemplateOptions
{
    [JsonPropertyName("include_internal_ledgers")]
    public bool IncludeInternalLedgers { get; set; } = true;

    [JsonPropertyName("include_korevault")]
    public bool IncludeKorevault { get; set; } = true;

    [JsonPropertyName("include_korechain")]
    public bool IncludeKorechain { get; set; } = true;

    [JsonPropertyName("include_gateways")]
    public bool IncludeGateways { get; set; } = true;

    [JsonPropertyName("include_swift_iso")]
    public bool IncludeSwiftIso { get; set; } = true;

    [JsonPropertyName("include_bank_core_apis")]
    public bool IncludeBankCoreApis { get; set; } = true;

    [JsonPropertyName("include_open_banking")]
    public bool IncludeOpenBanking { get; set; } = true;

    [JsonPropertyName("include_card_processors")]
    public bool IncludeCardProcessors { get; set; } = true;

    [JsonPropertyName("anchor_all_transactions")]
    public bool AnchorAllTransactions { get; set; }

    [JsonPropertyName("emit_uv_events")]
    public bool EmitUvEvents { get; set; }

    [JsonPropertyName("emit_per_txn_krpt")]
    public bool EmitPerTxnKrpt { get; set; }

    [JsonPropertyName("bank_filter")]
    public List<string>? BankFilter { get; set; }

    [JsonPropertyName("region_filter")]
    public List<string>? RegionFilter { get; set; }

    [JsonPropertyName("currency_filter")]
    public List<string>? CurrencyFilter { get; set; }

    [JsonPropertyName("regulator_filter")]
    public List<string>? RegulatorFilter { get; set; }

    [JsonPropertyName("reporting_mode")]
    public string? ReportingMode { get; set; }

    [JsonPropertyName("deal_filter")]
    public List<string>? DealFilter { get; set; }

    [JsonPropertyName("counterparty_filter")]
    public List<string>? CounterpartyFilter { get; set; }
}

public class PlaybookUi
{
    [JsonPropertyName("group")]
    public string Group { get; set; } = string.Empty;

    [JsonPropertyName("icon")]
    public string Icon { get; set; } = "play";

    [JsonPropertyName("style")]
    public string Style { get; set; } = "secondary";

    [JsonPropertyName("hotkey")]
    public string? Hotkey { get; set; }

    [JsonPropertyName("sort_order")]
    public int SortOrder { get; set; }
}

public class UiActionsRegistry
{
    [JsonPropertyName("version")]
    public string Version { get; set; } = "1.0.0";

    [JsonPropertyName("updated_at")]
    public DateTime UpdatedAt { get; set; }

    [JsonPropertyName("page")]
    public UiActionsPage Page { get; set; } = new();
}

public class UiActionsPage
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = string.Empty;

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("route")]
    public string Route { get; set; } = string.Empty;

    [JsonPropertyName("sections")]
    public List<UiActionsSection> Sections { get; set; } = new();
}

public class UiActionsSection
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = string.Empty;

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("buttons")]
    public List<UiActionButton> Buttons { get; set; } = new();
}

public class UiActionButton
{
    [JsonPropertyName("button_id")]
    public string ButtonId { get; set; } = string.Empty;

    [JsonPropertyName("label")]
    public string Label { get; set; } = string.Empty;

    [JsonPropertyName("playbook_id")]
    public string PlaybookId { get; set; } = string.Empty;

    [JsonPropertyName("style")]
    public string Style { get; set; } = "secondary";

    [JsonPropertyName("icon")]
    public string Icon { get; set; } = "play";

    [JsonPropertyName("confirm_modal")]
    public ConfirmModal? ConfirmModal { get; set; }
}

public class ConfirmModal
{
    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("body")]
    public string Body { get; set; } = string.Empty;

    [JsonPropertyName("require_phrase")]
    public string? RequirePhrase { get; set; }
}

public class RunPlaybookRequest
{
    [JsonPropertyName("confirmation_phrase")]
    public string? ConfirmationPhrase { get; set; }

    [JsonPropertyName("overrides")]
    public PlaybookOverrides? Overrides { get; set; }

    [JsonPropertyName("god_mode_authorization")]
    public GodModeAuthorizationRequest? GodModeAuthorization { get; set; }
}

public class PlaybookOverrides
{
    [JsonPropertyName("date_from")]
    public DateTime? DateFrom { get; set; }

    [JsonPropertyName("date_to")]
    public DateTime? DateTo { get; set; }

    [JsonPropertyName("accounts")]
    public List<string>? Accounts { get; set; }

    [JsonPropertyName("dry_run")]
    public bool? DryRun { get; set; }

    [JsonPropertyName("deal_code")]
    public string? DealCode { get; set; }

    [JsonPropertyName("project_code")]
    public string? ProjectCode { get; set; }

    [JsonPropertyName("vault_ids")]
    public List<string>? VaultIds { get; set; }

    [JsonPropertyName("counterparties")]
    public List<string>? Counterparties { get; set; }
}

public class RunPlaybookResponse
{
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    [JsonPropertyName("message")]
    public string Message { get; set; } = string.Empty;

    [JsonPropertyName("playbook_id")]
    public string? PlaybookId { get; set; }

    [JsonPropertyName("playbook_name")]
    public string? PlaybookName { get; set; }

    [JsonPropertyName("job_run_id")]
    public string? JobRunId { get; set; }

    [JsonPropertyName("krpt_id")]
    public string? KrptId { get; set; }

    [JsonPropertyName("triggered_at")]
    public DateTime? TriggeredAt { get; set; }

    [JsonPropertyName("krpt_payload")]
    public object? KrptPayload { get; set; }
}
