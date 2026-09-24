using KoreOps.PNR.Module.Models;
using Xunit;
using KoreOps.PNR.Module.Services;

namespace KoreOps.PNR.Module.Tests;

public sealed class CampaignArmRequestMapperTests
{
  [Fact]
  public void ToPnrRequest_maps_flat_fields()
  {
    var (request, error) = CampaignArmRequestMapper.ToPnrRequest(new CampaignArmRequest
    {
      SignedByName = "Bryan Maiden",
      SignedByRole = "Chief Executive Officer",
      Signature = "BM-CEO-SOVEREIGN-2026-05-17",
      SignedDate = "2026-05-17",
      ConfirmShadowAttestation = true
    });

    Assert.Null(error);
    Assert.NotNull(request);
    Assert.Equal("Bryan Maiden", request!.SignedByName);
    Assert.Equal("Chief Executive Officer", request.SignedByRole);
    Assert.True(request.ConfirmShadowAttestation);
  }

  [Fact]
  public void ToPnrRequest_maps_nested_signedBy_and_shadowAttestation()
  {
    var (request, error) = CampaignArmRequestMapper.ToPnrRequest(new CampaignArmRequest
    {
      SignedBy = new CampaignSigner
      {
        Name = "Bryan Maiden",
        Role = "Chief Executive Officer",
        Authority = "Non-Delegable"
      },
      Signature = "BM-CEO-SOVEREIGN-2026-05-17",
      ShadowAttestation = new CampaignShadowAttestation { Completed = true }
    });

    Assert.Null(error);
    Assert.NotNull(request);
    Assert.Equal("Bryan Maiden", request!.SignedByName);
    Assert.True(request.ConfirmShadowAttestation);
  }

  [Fact]
  public void ToPnrRequest_returns_error_when_signature_missing()
  {
    var (_, error) = CampaignArmRequestMapper.ToPnrRequest(new CampaignArmRequest
    {
      SignedByName = "Bryan Maiden",
      SignedByRole = "CEO"
    });

    Assert.Equal("signature is required", error);
  }

  [Fact]
  public void ToCampaignResponse_maps_arming_result()
  {
    var correlationId = Guid.NewGuid();
    var response = CampaignArmRequestMapper.ToCampaignResponse(
      new PnrGoLiveArmingResult
      {
        Success = true,
        CorrelationId = correlationId,
        ArmingId = "PNR-GOLIVE-20260517024149",
        State = PnrGoLiveState.Armed,
        ArmedAtUtc = DateTime.UtcNow,
        CorridorsUnlocked = true
      },
      new CampaignArmRequest { CampaignId = "quest-camp-test" });

    Assert.True(response.Success);
    Assert.Equal(correlationId, response.CorrelationId);
    Assert.Equal("quest-camp-test", response.CampaignId);
    Assert.Equal("pnr.go_live.armed", response.EventType);
  }
}
