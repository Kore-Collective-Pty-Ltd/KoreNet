using KoreOps.PNR.Module.Models;

namespace KoreOps.PNR.Module.Services;

public static class CampaignArmRequestMapper
{
  public static (PnrGoLiveArmingRequest? Request, string? ValidationError) ToPnrRequest(CampaignArmRequest? source)
  {
    if (source is null)
      return (null, "Request body is required");

    var name = FirstNonEmpty(source.SignedByName, source.SignedBy?.Name);
    var role = FirstNonEmpty(source.SignedByRole, source.SignedBy?.Role);
    var signature = source.Signature?.Trim();
    var signedDate = FirstNonEmpty(source.SignedDate, DateTime.UtcNow.ToString("yyyy-MM-dd"));

    if (string.IsNullOrWhiteSpace(name))
      return (null, "signedByName or signedBy.name is required");

    if (string.IsNullOrWhiteSpace(role))
      return (null, "signedByRole or signedBy.role is required");

    if (string.IsNullOrWhiteSpace(signature))
      return (null, "signature is required");

    var confirmShadow = source.ConfirmShadowAttestation
      || (source.ShadowAttestation?.Completed ?? false);

    return (new PnrGoLiveArmingRequest
    {
      SignedByName = name,
      SignedByRole = role,
      Signature = signature,
      SignedDate = signedDate!,
      AttestationPromptHash = source.AttestationPromptHash,
      ConfirmShadowAttestation = confirmShadow
    }, null);
  }

  public static CampaignArmResponse ToCampaignResponse(
    PnrGoLiveArmingResult result,
    CampaignArmRequest? source)
  {
    return new CampaignArmResponse
    {
      Success = result.Success,
      Error = result.Error,
      Halted = result.Halted,
      ArmingId = result.ArmingId,
      CorrelationId = result.CorrelationId,
      CausationId = result.CausationId,
      CampaignId = source?.CampaignId,
      DrillAttestationRef = source?.DrillAttestationRef,
      State = result.State,
      ArmedAtUtc = result.ArmedAtUtc,
      EventBusPublished = result.EventBusPublished,
      CrmAnchored = result.CrmAnchored,
      CorridorsUnlocked = result.CorridorsUnlocked
    };
  }

  private static string? FirstNonEmpty(params string?[] values)
  {
    foreach (var value in values)
    {
      if (!string.IsNullOrWhiteSpace(value))
        return value.Trim();
    }

    return null;
  }
}
