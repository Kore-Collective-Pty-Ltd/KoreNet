using Xunit;
using LogicApps.Core;
using LogicApps.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace LogicApps.UnitTests;

public class BankArtifactTests
{
    [Fact]
    public void CreateRequest_GeneratesValidRequest()
    {
        var svc = new BankArtifactAutomation(NullLogger<BankArtifactAutomation>.Instance);
        var req = svc.CreateRequest("INST001", "MT940Statement", new[] { "MT940", "BalanceConfirmation" });
        Assert.Equal("Created", req.Status);
        Assert.Equal(2, req.RequiredDocuments.Count);
        Assert.True(req.SlaDeadline > req.CreatedAt);
    }

    [Fact]
    public void ChaseService_StandardReminder_WhenNotUrgent()
    {
        var chase = new ArtifactChaseService(NullLogger<ArtifactChaseService>.Instance);
        var request = new BankArtifactRequest
        {
            RequestId = "REQ001", InstitutionId = "INST001", RequestType = "MT940",
            RequiredDocuments = new[] { "MT940" }, Status = "Created",
            CreatedAt = DateTimeOffset.UtcNow, SlaDeadline = DateTimeOffset.UtcNow.AddDays(5)
        };
        var result = chase.Chase(request);
        Assert.Equal("StandardReminder", result.Action);
        Assert.False(result.IsOverdue);
    }

    [Fact]
    public void ChaseService_Escalate_WhenOverdue()
    {
        var chase = new ArtifactChaseService(NullLogger<ArtifactChaseService>.Instance);
        var request = new BankArtifactRequest
        {
            RequestId = "REQ001", InstitutionId = "INST001", RequestType = "MT940",
            RequiredDocuments = new[] { "MT940" }, Status = "Created",
            CreatedAt = DateTimeOffset.UtcNow.AddDays(-10), SlaDeadline = DateTimeOffset.UtcNow.AddDays(-1)
        };
        var result = chase.Chase(request);
        Assert.Equal("Escalate", result.Action);
        Assert.True(result.IsOverdue);
    }

    [Fact]
    public void ResponseIngestion_CreatesHashedResult()
    {
        var svc = new ResponseIngestionService(NullLogger<ResponseIngestionService>.Instance);
        var content = System.Text.Encoding.UTF8.GetBytes("MT940 statement content");
        var result = svc.Ingest("REQ001", "MT940", content, "bank-ops");
        Assert.Equal("Ingested", result.Status);
        Assert.NotEmpty(result.DocumentHash);
        Assert.Equal(content.Length, result.DocumentSize);
    }

    [Fact]
    public void ResponseIngestion_ThrowsOnEmptyContent()
    {
        var svc = new ResponseIngestionService(NullLogger<ResponseIngestionService>.Instance);
        Assert.Throws<ArgumentException>(() => svc.Ingest("REQ001", "MT940", Array.Empty<byte>(), "bank-ops"));
    }
}
