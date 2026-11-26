namespace Sentinel.OmniView.Console.Shared;

/// <summary>Presentation helpers shared by the SuperNode Command Center pages.</summary>
public static class SuperNodeUi
{
    public static string CellClass(string? value) => value switch
    {
        "PASS" => "cell-pass",
        "PARTIAL" => "cell-partial",
        "INTERNAL_ASSERTION" => "cell-internal",
        "FAIL" => "cell-fail",
        "NOT_EVIDENCED" => "cell-none",
        "N/A" => "cell-na",
        _ => "cell-none",
    };

    public static string CellLabel(string? value) => value switch
    {
        "PASS" => "PASS",
        "PARTIAL" => "PART",
        "INTERNAL_ASSERTION" => "INT",
        "FAIL" => "FAIL",
        "NOT_EVIDENCED" => "—",
        "N/A" => "n/a",
        _ => "?",
    };

    public static string ApprovalClass(string? state) => state switch
    {
        "APPROVED" => "badge-pass",
        "READY_FOR_HUMAN_REVIEW" => "badge-partial",
        _ => "badge-fail",
    };

    public static string Humanize(string? value) =>
        string.IsNullOrEmpty(value) ? "—" : value.Replace('_', ' ');

    public static string NodeHref(string nodeId) => $"supernodes/{Uri.EscapeDataString(nodeId)}";
}
