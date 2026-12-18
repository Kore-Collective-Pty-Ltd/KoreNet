using System.Text.Json.Serialization;

namespace KoreOps.PNR.Module.Models;

/// <summary>
/// QU.E.S.T. campaign live-fire arming request (accepts flat PNR fields or nested attestation shape).
/// </summary>
public sealed class CampaignArmRequest
{
  [JsonPropertyName("signedByName")]
  public string? SignedByName { get; set; }

  [JsonPropertyName("signedByRole")]
  public string? SignedByRole { get; set; }

  [JsonPropertyName("signedBy")]
  public CampaignSigner? SignedBy { get; set; }

  [JsonPropertyName("signature")]
  public string? Signature { get; set; }

  [JsonPropertyName("signedDate")]
  public string? SignedDate { get; set; }

  [JsonPropertyName("attestationPromptHash")]
  public string? AttestationPromptHash { get; set; }

  [JsonPropertyName("confirmShadowAttestation")]
  public bool ConfirmShadowAttestation { get; set; }

  [JsonPropertyName("shadowAttestation")]
  public CampaignShadowAttestation? ShadowAttestation { get; set; }

  [JsonPropertyName("campaignId")]
  public string? CampaignId { get; set; }

  [JsonPropertyName("drillAttestationRef")]
  public string? DrillAttestationRef { get; set; }
}

public sealed class CampaignSigner
{
  [JsonPropertyName("name")]
  public string? Name { get; set; }

  [JsonPropertyName("role")]
  public string? Role { get; set; }

  [JsonPropertyName("authority")]
  public string? Authority { get; set; }
}

public sealed class CampaignShadowAttestation
{
  [JsonPropertyName("completed")]
  public bool Completed { get; set; }

  [JsonPropertyName("teamsVisibilityPercent")]
  public int TeamsVisibilityPercent { get; set; }

  [JsonPropertyName("crmAnchoringPercent")]
  public int CrmAnchoringPercent { get; set; }
}

/// <summary>
/// QU.E.S.T. campaign arming response \x97 includes PNR control-plane outcome and sovereign attestation envelope.
/// </summary>
public sealed class CampaignArmResponse
{
  public bool Success { get; init; }
  public string? Error { get; init; }
  public bool Halted { get; init; }
  public string EventType { get; init; } = "pnr.go_live.armed";
  public string ArmingClass { get; init; } = "SOVEREIGN";
  public string? ArmingId { get; init; }
  public Guid? CorrelationId { get; init; }
  public Guid? CausationId { get; init; }
  public string? CampaignId { get; init; }
  public string? DrillAttestationRef { get; init; }
  public PnrGoLiveState State { get; init; }
  public DateTime? ArmedAtUtc { get; init; }
  public bool EventBusPublished { get; init; }
  public bool CrmAnchored { get; init; }
  public bool CorridorsUnlocked { get; init; }
  public IReadOnlyList<string> Domains { get; init; } = new[] { "Support", "Dev", "Payment", "Release" };
  public IReadOnlyList<string> OperatingLaw { get; init; } =
    new[] { "FAIL-CLOSED", "VISIBLE", "AUDITABLE", "REVOCABLE" };
}

public sealed class CampaignRevokeRequest
{
  [JsonPropertyName("revokedBy")]
  public string? RevokedBy { get; set; }

  [JsonPropertyName("reason")]
  public string? Reason { get; set; }
}
