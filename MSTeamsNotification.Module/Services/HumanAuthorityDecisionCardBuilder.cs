using Microsoft.Bot.Builder;
using Microsoft.Bot.Schema;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Builds the owner-set "KoreNet Human Authority / AI Cooperation Decision"
/// Adaptive Card (docs/governance/human-authority-ai-cooperation.md). Every card
/// carries a bot-generated <c>decisionId</c> (idempotency key) and
/// <c>correlationId</c>; it never carries the decision-maker's identity, which
/// <see cref="HumanAuthorityDecisionInvokeHandler"/> binds from the
/// authenticated Teams activity.
/// </summary>
public static class HumanAuthorityDecisionCardBuilder
{
    public const string AcceptAdviceVerb = "korenet.humanAuthority.acceptAdvice";
    public const string DirectionVerb = "korenet.humanAuthority.direction";
    public const string CardVersion = "1.5";
    public const int MaxOrderLength = 4000;
    public const int MaxReasonLength = 4000;
    public const int MaxAffectedActionLength = 200;
    public const int MaxAdviceIdLength = 128;

    private static readonly (string Heading, string[] Paragraphs)[] Sections =
    [
        ("Human Authority", [
            "Bryan Maiden is the final human authority for all KoreNet ecosystem decisions and releases covered by this card. Approval, rejection, override, release, hold, continuation and GO LIVE decisions are human decisions made by Bryan Maiden. AI has no independent approval, veto, blocking, holding, gating or release authority."]),
        ("AI Full Cooperation and Assistance", [
            "AI will cooperate with and assist Bryan Maiden across the KoreNet ecosystem, using available authorized tools, information and evidence to prepare work, locate information, identify dependencies, validate inputs, prepare cards and artifacts, assist with configuration and deployment, prepare authorized transaction and crypto-broadcast workflows, locate transactions, reconcile results, document evidence and help finalize requested jobs.",
            "AI should proactively assist with authorized work rather than create unnecessary operational friction, and provide the shortest truthful and concise path toward completion."]),
        ("AI Advisory Boundary", [
            "AI findings on risks, missing evidence, errors, technical failures, security concerns or unavailable capabilities are advisory information for the human authority. They do not constitute an independent veto, approval gate, hold or blocking authority.",
            "Where a system, provider, network, credential, permission, API, dependency or required tool prevents completion, AI reports the specific technical condition and the shortest truthful path forward. That is a technical or external execution condition, not an AI decision."]),
        ("Operational Status and Evidence", [
            "PREPARED: materials, configuration or transaction instructions are ready. SUBMITTED: an authorized request was sent. EXECUTED: the applicable system reports execution. VERIFIED: authoritative runtime evidence confirms the result. TECHNICALLY BLOCKED: a system, provider, permission, credential, dependency or unavailable capability prevented execution; it grants AI no authority to veto, hold or gate a human decision."]),
        ("Execution and Evidence Boundary", [
            "Recording a decision establishes the decision to proceed. It does not by itself establish that a transaction was broadcast or confirmed, a payment settled, funds moved, a deployment completed, GO LIVE succeeded or any downstream operation completed. AI must never manufacture execution, evidence, receipts or completion status."])
    ];

    public static JObject Build(string? adviceId = null, Guid? correlationId = null, Guid? decisionId = null)
    {
        if (adviceId is not null && (adviceId.Length > MaxAdviceIdLength || string.IsNullOrWhiteSpace(adviceId)))
            throw new ArgumentException($"adviceId must be 1-{MaxAdviceIdLength} non-blank characters", nameof(adviceId));

        var correlation = (correlationId is { } c && c != Guid.Empty ? c : Guid.NewGuid()).ToString("D");
        var decision = (decisionId is { } d && d != Guid.Empty ? d : Guid.NewGuid()).ToString("D");

        var body = new JArray
        {
            Text("KoreNet Human Authority / AI Cooperation Decision", weight: "Bolder", size: "Large"),
            new JObject
            {
                ["type"] = "FactSet",
                ["facts"] = new JArray
                {
                    Fact("Human Authority", "Bryan Maiden"),
                    Fact("Authority Scope", "All KoreNet ecosystem decisions and releases covered by this card"),
                    Fact("AI Role", "Advisory, preparation, assistance, validation, evidence and execution support"),
                    Fact("AI Approval Authority", "None"),
                    Fact("AI Veto / Gate Authority", "None"),
                    Fact("Evidence Rule", "Human authorization controls the decision; runtime evidence proves execution results"),
                    Fact("Advice Reference", adviceId ?? "Not bound to specific advice"),
                    Fact("Decision ID", decision),
                    Fact("Correlation ID", correlation)
                }
            }
        };

        foreach (var (heading, paragraphs) in Sections)
        {
            body.Add(Text(heading, weight: "Bolder", spacing: "Medium"));
            foreach (var paragraph in paragraphs) body.Add(Text(paragraph, spacing: "Small"));
        }

        body.Add(Text("Written Human Direction / Override", weight: "Bolder", spacing: "Medium"));
        body.Add(Input("humanOverrideOrder", "Written human order / direction", "Enter Bryan Maiden's written human direction",
            MaxOrderLength, multiline: true, required: true, error: "A written direction is required."));
        body.Add(Input("overrideReason", "Reason / context", "Enter the reason or context for the human direction",
            MaxReasonLength, multiline: true, required: false, error: null));
        body.Add(Input("affectedAction", "Affected action",
            "Payment, crypto broadcast, deployment, configuration, GO LIVE, card operation, data update, etc.",
            MaxAffectedActionLength, multiline: false, required: true, error: "The affected action is required."));
        body.Add(Text("Bryan authorizes. AI assists. Systems execute. Evidence proves the result.", weight: "Bolder", spacing: "Medium"));

        var data = new JObject
        {
            ["decisionId"] = decision,
            ["correlationId"] = correlation,
            ["cardVersion"] = CardVersion
        };
        if (adviceId is not null) data["adviceId"] = adviceId;

        return new JObject
        {
            ["$schema"] = "http://adaptivecards.io/schemas/adaptive-card.json",
            ["type"] = "AdaptiveCard",
            ["version"] = CardVersion,
            ["body"] = body,
            ["actions"] = new JArray
            {
                new JObject
                {
                    ["type"] = "Action.Execute",
                    ["title"] = "Accept AI Advice",
                    ["style"] = "positive",
                    ["verb"] = AcceptAdviceVerb,
                    ["associatedInputs"] = "none",
                    ["data"] = data.DeepClone()
                },
                new JObject
                {
                    ["type"] = "Action.Execute",
                    ["title"] = "Submit Human Direction / Override",
                    ["verb"] = DirectionVerb,
                    ["associatedInputs"] = "auto",
                    ["data"] = data.DeepClone()
                }
            }
        };
    }

    public static IActivity BuildActivity(string? adviceId = null)
    {
        if (adviceId is not null && (adviceId.Length > MaxAdviceIdLength || string.IsNullOrWhiteSpace(adviceId)))
            return MessageFactory.Text($"Advice reference must be 1-{MaxAdviceIdLength} characters.");
        return MessageFactory.Attachment(new Attachment { ContentType = "application/vnd.microsoft.card.adaptive", Content = Build(adviceId) });
    }

    private static JObject Text(string text, string? weight = null, string? size = null, string? spacing = null)
    {
        var block = new JObject { ["type"] = "TextBlock", ["text"] = text, ["wrap"] = true };
        if (weight is not null) block["weight"] = weight;
        if (size is not null) block["size"] = size;
        if (spacing is not null) block["spacing"] = spacing;
        return block;
    }

    private static JObject Fact(string title, string value) => new() { ["title"] = title, ["value"] = value };

    private static JObject Input(string id, string label, string placeholder, int maxLength, bool multiline, bool required, string? error)
    {
        var input = new JObject
        {
            ["type"] = "Input.Text",
            ["id"] = id,
            ["label"] = label,
            ["placeholder"] = placeholder,
            ["isMultiline"] = multiline,
            ["maxLength"] = maxLength,
            ["isRequired"] = required
        };
        if (error is not null) input["errorMessage"] = error;
        return input;
    }
}
