using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of Adaptive Card factory for Teams.
/// Creates JSON cards for trace, escalate, approval, and execute actions.
/// </summary>
public sealed partial class AdaptiveCardFactory : IAdaptiveCardFactory
{
    private readonly ILogger<AdaptiveCardFactory> _logger;

    [GeneratedRegex(@"\$\{(\w+)\}", RegexOptions.Compiled)]
    private static partial Regex VariablePattern();

    public AdaptiveCardFactory(ILogger<AdaptiveCardFactory> logger)
    {
        _logger = logger;
    }

    /// <inheritdoc />
    public string CreateTraceCard(TeamsCaseDto caseDto, string cardToken, Guid correlationId)
    {
        var variables = new Dictionary<string, string>
        {
            { "caseId", caseDto.Id.ToString() },
            { "bank", caseDto.Bank },
            { "koreId", caseDto.KoreId.ToString() },
            { "uetr", caseDto.Uetr?.ToString() ?? "n/a" },
            { "trn", caseDto.Trn ?? "n/a" },
            { "correlationId", correlationId.ToString() },
            { "cardToken", cardToken }
        };

        return SubstituteVariables(TraceCardTemplate, variables);
    }

    /// <inheritdoc />
    public string CreateEscalateCard(TeamsCaseDto caseDto, string cardToken, Guid correlationId)
    {
        var variables = new Dictionary<string, string>
        {
            { "caseId", caseDto.Id.ToString() },
            { "bank", caseDto.Bank },
            { "koreId", caseDto.KoreId.ToString() },
            { "uetr", caseDto.Uetr?.ToString() ?? "n/a" },
            { "trn", caseDto.Trn ?? "n/a" },
            { "correlationId", correlationId.ToString() },
            { "cardToken", cardToken }
        };

        return SubstituteVariables(EscalateCardTemplate, variables);
    }

    /// <inheritdoc />
    public string CreateApprovalCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken)
    {
        return CreateApprovalCard(caseDto, approvalDto, cardToken, approvalDto.CorrelationId);
    }

    /// <inheritdoc />
    public string CreateApprovalCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken,
        Guid correlationId)
    {
        var variables = new Dictionary<string, string>
        {
            { "caseId", caseDto.Id.ToString() },
            { "bank", caseDto.Bank },
            { "approvalId", approvalDto.Id.ToString() },
            { "actionName", approvalDto.ActionName },
            { "actionHash", approvalDto.ActionHash },
            { "actionHashShort", approvalDto.ActionHashShort },
            { "correlationId", correlationId.ToString() },
            { "cardToken", cardToken }
        };

        var cardJson = SubstituteVariables(ApprovalCardTemplate, variables);
        if (approvalDto.ActionName != R1ActivationBinding.ActionName) return cardJson;
        var review = JsonSerializer.Deserialize<R1ActivationReview>(approvalDto.ReviewContextJson
          ?? throw new InvalidOperationException("R1 review context is required"))
          ?? throw new InvalidOperationException("R1 review context is invalid");
        if (review.RunbookId != R1ActivationBinding.RunbookId
          || approvalDto.ActionHash != R1ActivationBinding.ComputeActionHash(caseDto.Id, approvalDto.CorrelationId, review))
          throw new InvalidOperationException("R1 review context does not match the approval hash");
        var card = JsonNode.Parse(cardJson)!;
        var body = card["body"]!.AsArray();
        body.Insert(3, JsonSerializer.SerializeToNode(new { type = "FactSet", facts = new[]
        {
          new { title = "Runbook", value = review.RunbookId },
          new { title = "Parameters SHA-256", value = review.ParametersSha256 },
          new { title = "Image", value = review.Image },
          new { title = "Deployment UID", value = review.ExpectedDeploymentUid },
          new { title = "Resource version", value = review.ExpectedResourceVersion },
          new { title = "Binding SHA-256", value = review.BindingSha256 },
          new { title = "Credential projection SHA-256", value = review.CredentialProjectionSha256 },
          new { title = "Mode", value = review.Execute ? "Configuration activation" : "Dry-run" }
        } }));
        return card.ToJsonString();
    }

    /// <inheritdoc />
    public string CreateExecuteCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken,
        Guid correlationId)
    {
        var variables = new Dictionary<string, string>
        {
            { "caseId", caseDto.Id.ToString() },
            { "bank", caseDto.Bank },
            { "actionName", approvalDto.ActionName },
            { "actionHash", approvalDto.ActionHash },
            { "approvalStatus", approvalDto.StatusString },
            { "correlationId", correlationId.ToString() },
            { "cardToken", cardToken }
        };

        return SubstituteVariables(ExecuteCardTemplate, variables);
    }

    /// <inheritdoc />
    public string CreateCaseSummaryCard(TeamsCaseDto caseDto)
    {
        var variables = new Dictionary<string, string>
        {
            { "caseId", caseDto.Id.ToString() },
            { "caseIdShort", caseDto.Id.ToString("N")[..8].ToUpperInvariant() },
            { "bank", caseDto.Bank },
            { "koreId", caseDto.KoreId.ToString() },
            { "uetr", caseDto.Uetr?.ToString() ?? "n/a" },
            { "trn", caseDto.Trn ?? "n/a" },
            { "state", caseDto.StateString },
            { "milestone", caseDto.CurrentMilestone ?? "UNKNOWN" },
            { "amount", $"{caseDto.Amount:N2} {caseDto.Currency}" },
            { "summary", caseDto.HumanSummary ?? "No summary available" },
            { "caseUrl", caseDto.CaseUrl ?? "#" }
        };

        return SubstituteVariables(CaseSummaryCardTemplate, variables);
    }

    /// <inheritdoc />
    public string CreateErrorCard(string errorMessage, Guid? caseId, Guid correlationId)
    {
        var variables = new Dictionary<string, string>
        {
            { "errorMessage", errorMessage },
            { "caseId", caseId?.ToString() ?? "n/a" },
            { "correlationId", correlationId.ToString() }
        };

        return SubstituteVariables(ErrorCardTemplate, variables);
    }

    /// <inheritdoc />
    public string CreateSuccessCard(string message, Guid? caseId, string? details = null)
    {
        var variables = new Dictionary<string, string>
        {
            { "message", message },
            { "caseId", caseId?.ToString() ?? "n/a" },
            { "details", details ?? "" }
        };

        return SubstituteVariables(SuccessCardTemplate, variables);
    }

    /// <inheritdoc />
    public bool ValidateCard(string cardJson)
    {
        try
        {
            var doc = JsonDocument.Parse(cardJson);
            var root = doc.RootElement;

            // Check required properties
            if (!root.TryGetProperty("type", out var typeElement) ||
                typeElement.GetString() != "AdaptiveCard")
            {
                return false;
            }

            if (!root.TryGetProperty("version", out _))
            {
                return false;
            }

            return true;
        }
        catch (JsonException ex)
        {
            _logger.LogWarning(ex, "Invalid Adaptive Card JSON");
            return false;
        }
    }

    /// <inheritdoc />
    public string SubstituteVariables(string template, IDictionary<string, string> variables)
    {
        return VariablePattern().Replace(template, match =>
        {
            var variableName = match.Groups[1].Value;
            return variables.TryGetValue(variableName, out var value) ? value : match.Value;
        });
    }

    #region Card Templates

    private const string TraceCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": "Trace & Evidence Pack" },
        { "type": "TextBlock", "wrap": true, "text": "Generate the trace bundle and map the internal ledger stage for this case." },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" },
            { "title": "Bank", "value": "${bank}" },
            { "title": "KoreId", "value": "${koreId}" },
            { "title": "UETR", "value": "${uetr}" }
          ]
        }
      ],
      "actions": [
        {
          "type": "Action.Submit",
          "title": "Generate Trace Pack",
          "data": {
            "action": "trace",
            "caseId": "${caseId}",
            "bank": "${bank}",
            "koreId": "${koreId}",
            "uetr": "${uetr}",
            "trn": "${trn}",
            "correlationId": "${correlationId}",
            "cardToken": "${cardToken}"
          }
        }
      ]
    }
    """;

    private const string EscalateCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": "Bank Escalation Pack" },
        { "type": "TextBlock", "wrap": true, "text": "Generate the bank technician pack and route it to the correct bank escalation lane." },
        {
          "type": "Input.ChoiceSet",
          "id": "bankTarget",
          "label": "Target bank lane",
          "isMultiSelect": false,
          "style": "compact",
          "choices": [
            { "title": "FNB", "value": "FNB" },
            { "title": "Capitec", "value": "CAPITEC" },
            { "title": "ABSA", "value": "ABSA" },
            { "title": "Standard Bank", "value": "STANDARDBANK" },
            { "title": "Nedbank", "value": "NEDBANK" }
          ],
          "value": "${bank}"
        },
        {
          "type": "Input.Text",
          "id": "escalationNote",
          "label": "Escalation note (optional)",
          "isMultiline": true,
          "production": "Add any context for the bank technician..."
        },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" },
            { "title": "KoreId", "value": "${koreId}" },
            { "title": "UETR", "value": "${uetr}" }
          ]
        }
      ],
      "actions": [
        {
          "type": "Action.Submit",
          "title": "Generate & Route Pack",
          "data": {
            "action": "escalate",
            "caseId": "${caseId}",
            "bank": "${bank}",
            "koreId": "${koreId}",
            "uetr": "${uetr}",
            "trn": "${trn}",
            "correlationId": "${correlationId}",
            "cardToken": "${cardToken}"
          }
        }
      ]
    }
    """;

    private const string ApprovalCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.5",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": "Approval Required" },
        { "type": "TextBlock", "wrap": true, "text": "Approve or reject the release workflow. Dual-control policy applies." },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" },
            { "title": "Bank", "value": "${bank}" },
            { "title": "Action", "value": "${actionName}" },
            { "title": "Action Hash", "value": "${actionHashShort}" }
          ]
        },
        {
          "type": "Input.Text",
          "id": "reason",
          "label": "Reason (optional)",
          "isMultiline": true,
          "placeholder": "Add justification or rejection reason..."
        }
      ],
      "actions": [
        {
          "type": "Action.Execute",
          "verb": "approve",
          "title": "Approve",
          "style": "positive",
          "data": {
            "action": "approve",
            "decision": "APPROVE",
            "caseId": "${caseId}",
            "approvalId": "${approvalId}",
            "bank": "${bank}",
            "actionName": "${actionName}",
            "actionHash": "${actionHash}",
            "correlationId": "${correlationId}",
            "cardToken": "${cardToken}"
          }
        },
        {
          "type": "Action.Execute",
          "verb": "reject",
          "title": "Reject",
          "style": "destructive",
          "data": {
            "action": "reject",
            "decision": "REJECT",
            "caseId": "${caseId}",
            "approvalId": "${approvalId}",
            "bank": "${bank}",
            "actionName": "${actionName}",
            "actionHash": "${actionHash}",
            "correlationId": "${correlationId}",
            "cardToken": "${cardToken}"
          }
        }
      ]
    }
    """;

    private const string ExecuteCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": "Execute Release (Sentinel)" },
        { "type": "TextBlock", "wrap": true, "text": "Execution is allowed only after dual approval AND valid LICK signature verification." },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" },
            { "title": "Bank", "value": "${bank}" },
            { "title": "Action", "value": "${actionName}" },
            { "title": "Approval", "value": "${approvalStatus}" }
          ]
        },
        {
          "type": "Input.Text",
          "id": "lickSignature",
          "label": "LICK signature (required)",
          "isMultiline": true,
          "production": "Paste the signed payload or signature token..."
        }
      ],
      "actions": [
        {
          "type": "Action.Submit",
          "title": "Execute",
          "style": "positive",
          "data": {
            "action": "execute",
            "caseId": "${caseId}",
            "bank": "${bank}",
            "actionName": "${actionName}",
            "actionHash": "${actionHash}",
            "correlationId": "${correlationId}",
            "cardToken": "${cardToken}"
          }
        }
      ]
    }
    """;

    private const string CaseSummaryCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": "Case Summary: ${caseIdShort}" },
        {
          "type": "FactSet",
          "facts": [
            { "title": "Bank", "value": "${bank}" },
            { "title": "KoreId", "value": "${koreId}" },
            { "title": "UETR", "value": "${uetr}" },
            { "title": "TRN", "value": "${trn}" },
            { "title": "State", "value": "${state}" },
            { "title": "Milestone", "value": "${milestone}" },
            { "title": "Amount", "value": "${amount}" }
          ]
        },
        { "type": "TextBlock", "wrap": true, "text": "${summary}" }
      ],
      "actions": [
        {
          "type": "Action.OpenUrl",
          "title": "View Case",
          "url": "${caseUrl}"
        }
      ]
    }
    """;

    private const string ErrorCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "color": "Attention", "text": "Error" },
        { "type": "TextBlock", "wrap": true, "text": "${errorMessage}" },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" },
            { "title": "CorrelationId", "value": "${correlationId}" }
          ]
        }
      ]
    }
    """;

    private const string SuccessCardTemplate = """
    {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "size": "Medium", "weight": "Bolder", "color": "Good", "text": "Success" },
        { "type": "TextBlock", "wrap": true, "text": "${message}" },
        {
          "type": "FactSet",
          "facts": [
            { "title": "CaseId", "value": "${caseId}" }
          ]
        },
        { "type": "TextBlock", "wrap": true, "text": "${details}", "isSubtle": true }
      ]
    }
    """;

    #endregion
}
