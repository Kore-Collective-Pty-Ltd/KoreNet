using Xunit;
using LogicApps.Core;
using LogicApps.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace LogicApps.IntegrationTests;

public class ArtifactWorkflowTests
{
    [Fact]
    public void FullArtifactLifecycle_Create_Chase_Ingest()
    {
        var automation = new BankArtifactAutomation(NullLogger<BankArtifactAutomation>.Instance);
        var chase = new ArtifactChaseService(NullLogger<ArtifactChaseService>.Instance);
        var ingestion = new ResponseIngestionService(NullLogger<ResponseIngestionService>.Instance);

        var request = automation.CreateRequest("INST001", "MT940Statement", new[] { "MT940" });
        Assert.Equal("Created", request.Status);

        var chaseResult = chase.Chase(request);
        Assert.Equal("StandardReminder", chaseResult.Action);

        var content = System.Text.Encoding.UTF8.GetBytes("MT940 data");
        var ingestResult = ingestion.Ingest(request.RequestId, "MT940", content, "bank-ops");
        Assert.Equal("Ingested", ingestResult.Status);
    }
}
