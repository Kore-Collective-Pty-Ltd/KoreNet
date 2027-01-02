using Microsoft.Bot.Builder;
using Microsoft.Bot.Schema;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Central factory for every outbound Teams message so that plain text and
/// Adaptive Card payloads use ONE consistent, schema-valid envelope.
///
/// Rules enforced here (previously duplicated and inconsistent across the
/// module — some cards were v1.4 with no <c>$schema</c> and no fallback, which
/// renders as "incompatible card" on clients that cannot handle the version):
/// <list type="bullet">
///   <item>Every Adaptive Card declares <c>$schema</c> and a single pinned
///   <c>version</c> (<see cref="AdaptiveCardVersion"/>).</item>
///   <item>Every Adaptive Card carries a top-level <c>fallbackText</c> — the
///   Adaptive Card schema's own plain-text fallback used when the client cannot
///   render the card version.</item>
///   <item>Every card-bearing activity ALSO sets <see cref="IMessageActivity.Summary"/>
///   to the plain-text representation, so notifications / accessibility / non-card
///   surfaces always have readable text (never a bare "incompatible card").</item>
///   <item>Cards request <c>msteams.width = Full</c> for consistent layout.</item>
/// </list>
/// </summary>
public static class KoreNetMessageFactory
{
    public const string AdaptiveCardSchema = "http://adaptivecards.io/schemas/adaptive-card.json";
    public const string AdaptiveCardVersion = "1.5";
    public const string AdaptiveCardContentType = "application/vnd.microsoft.card.adaptive";

    /// <summary>Build a schema-valid plain-text activity (text + speak).</summary>
    public static IActivity Text(string text)
    {
        var value = text ?? string.Empty;
        return MessageFactory.Text(value, value);
    }

    /// <summary>
    /// Wrap a raw Adaptive Card content object into a Bot Framework attachment.
    /// Prefer <see cref="BuildCard"/> for the standard title/body layout; use
    /// this only when a caller has already produced a schema-valid card object.
    /// </summary>
    public static Attachment CardAttachment(object cardContent)
        => new() { ContentType = AdaptiveCardContentType, Content = cardContent };

    /// <summary>
    /// Produce the standard KoreNet title/body Adaptive Card as a schema-valid
    /// content object (includes <c>$schema</c>, pinned version, <c>fallbackText</c>,
    /// and <c>msteams.width</c>).
    /// </summary>
    public static object BuildCard(string title, string body, string? footer = null)
    {
        body = Truncate(body ?? string.Empty, MaxBodyChars);
        var elements = new List<object>();
        if (!string.IsNullOrWhiteSpace(title))
        {
            elements.Add(new
            {
                type = "TextBlock",
                text = title,
                weight = "Bolder",
                size = "Large",
                color = "Accent",
                wrap = true,
            });
        }
        elements.AddRange(BodyElements(body));
        elements.Add(new
        {
            type = "TextBlock",
            text = footer ?? $"KoreNet v8.0.0 | {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC",
            size = "Small",
            isSubtle = true,
            wrap = true,
        });

        return new Dictionary<string, object?>
        {
            ["$schema"] = AdaptiveCardSchema,
            ["type"] = "AdaptiveCard",
            ["version"] = AdaptiveCardVersion,
            ["fallbackText"] = Truncate(PlainText(title, body), MaxFallbackChars),
            ["msteams"] = new Dictionary<string, object?> { ["width"] = "Full" },
            ["body"] = elements,
            ["actions"] = new object[]
            {
                new { type = "Action.OpenUrl", title = "Open inbox", url = InboxUrl },
                new { type = "Action.OpenUrl", title = "Process map (BPMN)", url = ProcessMapUrl },
            },
        };
    }

    public const string InboxUrl = "https://signing.korenet.cloud/";
    public const string ProcessMapUrl =
        "https://github.com/Kore-Collective-Pty-Ltd/KoreNet/blob/main/docs/architecture/approval-signing-process.md";

    // Teams rejects activities over ~28 KB, so long replies are cut rather than dropped.
    private const int MaxBodyChars = 10_000;
    private const int MaxFallbackChars = 2_000;

    private static string Truncate(string value, int max)
        => value.Length <= max ? value : value[..max] + "\n\n… (truncated)";

    /// <summary>
    /// Maps markdown that TextBlock cannot render onto elements that reflow on phones:
    /// headings, fenced code, and tables (one FactSet per row).
    /// </summary>
    private static List<object> BodyElements(string body)
    {
        var elements = new List<object>();
        var paragraph = new List<string>();
        var lines = body.Replace("\r\n", "\n").Split('\n');

        void Flush()
        {
            if (paragraph.Count > 0)
                elements.Add(new { type = "TextBlock", text = string.Join("\n", paragraph), wrap = true });
            paragraph.Clear();
        }

        for (var i = 0; i < lines.Length; i++)
        {
            var line = lines[i];
            var trimmed = line.Trim();

            if (trimmed.StartsWith("```"))
            {
                Flush();
                var code = new List<string>();
                while (++i < lines.Length && !lines[i].Trim().StartsWith("```"))
                    code.Add(lines[i]);
                if (code.Count > 0)
                    elements.Add(new { type = "TextBlock", text = string.Join("\n", code), fontType = "Monospace", wrap = true });
            }
            else if (trimmed.StartsWith('|') && i + 1 < lines.Length && IsTableDivider(lines[i + 1]))
            {
                Flush();
                var headers = Cells(trimmed);
                var rows = 0;
                for (i += 2; i < lines.Length && lines[i].Trim().StartsWith('|'); i++, rows++)
                {
                    var cells = Cells(lines[i].Trim());
                    elements.Add(new
                    {
                        type = "FactSet",
                        separator = true,
                        facts = headers.Select((h, c) => new { title = h, value = c < cells.Length ? cells[c] : string.Empty }).ToArray(),
                    });
                }
                i--;
                if (rows == 0)
                    elements.Add(new { type = "TextBlock", text = string.Join(" · ", headers), wrap = true });
            }
            else if (trimmed.StartsWith('#') && trimmed.TrimStart('#').StartsWith(' '))
            {
                Flush();
                elements.Add(new { type = "TextBlock", text = trimmed.TrimStart('#').Trim(), weight = "Bolder", size = "Medium", wrap = true });
            }
            else if (trimmed.Length == 0)
            {
                Flush();
            }
            else
            {
                paragraph.Add(line);
            }
        }

        Flush();
        return elements;
    }

    private static bool IsTableDivider(string line)
    {
        var trimmed = line.Trim();
        return trimmed.StartsWith('|') && trimmed.Contains('-') && trimmed.All(ch => ch is '|' or '-' or ':' or ' ');
    }

    private static string[] Cells(string row)
        => row.Trim().Trim('|').Split('|').Select(c => c.Trim()).ToArray();

    /// <summary>
    /// Build a standard KoreNet Adaptive Card activity with a plain-text fallback
    /// set on <see cref="IMessageActivity.Summary"/>.
    /// </summary>
    public static IActivity Card(string title, string body, string? footer = null)
        => CardFromContent(BuildCard(title, body, footer), Truncate(PlainText(title, body), MaxFallbackChars));

    /// <summary>
    /// Wrap a pre-built Adaptive Card content object into an activity, attaching a
    /// plain-text fallback via <see cref="IMessageActivity.Summary"/>.
    /// </summary>
    public static IActivity CardFromContent(object cardContent, string fallbackText)
    {
        var activity = MessageFactory.Attachment(CardAttachment(cardContent));
        if (!string.IsNullOrWhiteSpace(fallbackText))
        {
            activity.Summary = fallbackText;
        }
        return activity;
    }

    private static string PlainText(string? title, string? body)
    {
        var t = (title ?? string.Empty).Trim();
        var b = (body ?? string.Empty).Trim();
        if (t.Length == 0) return b;
        if (b.Length == 0) return t;
        return $"{t}\n\n{b}";
    }
}
