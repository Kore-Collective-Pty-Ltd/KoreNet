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
        elements.Add(new { type = "TextBlock", text = body ?? string.Empty, wrap = true });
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
            ["fallbackText"] = PlainText(title, body),
            ["msteams"] = new Dictionary<string, object?> { ["width"] = "Full" },
            ["body"] = elements,
        };
    }

    /// <summary>
    /// Build a standard KoreNet Adaptive Card activity with a plain-text fallback
    /// set on <see cref="IMessageActivity.Summary"/>.
    /// </summary>
    public static IActivity Card(string title, string body, string? footer = null)
        => CardFromContent(BuildCard(title, body, footer), PlainText(title, body));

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
