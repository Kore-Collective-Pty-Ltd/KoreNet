using Common.Fabric.Services;
using Xunit;

namespace Common.Fabric.Tests.Services;

public sealed class SettlementEvidenceParserTests
{
    [Theory]
    [InlineData("{\"isCompliant\":true,\"proofHash\":\"proof-1\"}", "proof-1")]
    [InlineData("{\"compliant\":true,\"complianceProof\":\"proof-2\"}", "proof-2")]
    [InlineData("{\"success\":true,\"proof\":\"proof-3\"}", "proof-3")]
    public void Compliance_RequiresExplicitApprovalAndProof(string json, string expectedProof)
    {
        Assert.True(SettlementEvidenceParser.TryParseCompliance(json, out var proof));
        Assert.Equal(expectedProof, proof);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("{\"success\":true}")]
    [InlineData("{\"success\":false,\"proofHash\":\"proof\"}")]
    [InlineData("{\"success\":true,\"proofHash\":\"\"}")]
    [InlineData("not-json")]
    public void Compliance_RejectsAmbiguousOrMalformedEvidence(string json)
    {
        Assert.False(SettlementEvidenceParser.TryParseCompliance(json, out var proof));
        Assert.Empty(proof);
    }

    [Theory]
    [InlineData("{\"success\":true,\"transaction_hash\":\"hash-1\"}", "hash-1")]
    [InlineData("{\"executed\":true,\"transactionHash\":\"hash-2\"}", "hash-2")]
    [InlineData("{\"settled\":true,\"settlementReference\":\"hash-3\"}", "hash-3")]
    public void Transaction_RequiresExplicitSuccessAndReference(string json, string expectedHash)
    {
        Assert.True(SettlementEvidenceParser.TryParseTransaction(json, out var transactionHash));
        Assert.Equal(expectedHash, transactionHash);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("{\"success\":true}")]
    [InlineData("{\"success\":false,\"transaction_hash\":\"hash\"}")]
    [InlineData("{\"transaction_hash\":\"hash\"}")]
    public void Transaction_RejectsIncompleteEvidence(string json)
    {
        Assert.False(SettlementEvidenceParser.TryParseTransaction(json, out var transactionHash));
        Assert.Empty(transactionHash);
    }

    [Theory]
    [InlineData("{\"delivered\":true,\"broadcastId\":\"broadcast-1\"}", "broadcast-1")]
    [InlineData("{\"success\":true,\"delivery_id\":\"delivery-2\"}", "delivery-2")]
    public void Broadcast_RequiresExplicitDeliveryAndReference(string json, string expectedId)
    {
        Assert.True(SettlementEvidenceParser.TryParseBroadcast(json, out var broadcastId));
        Assert.Equal(expectedId, broadcastId);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("{\"delivered\":true}")]
    [InlineData("{\"delivered\":false,\"broadcastId\":\"broadcast\"}")]
    public void Broadcast_RejectsIncompleteEvidence(string json)
    {
        Assert.False(SettlementEvidenceParser.TryParseBroadcast(json, out var broadcastId));
        Assert.Empty(broadcastId);
    }

    [Theory]
    [InlineData("{\"confirmed\":true,\"status\":\"CONFIRMED\",\"transaction_hash\":\"hash-1\"}", "CONFIRMED", "hash-1")]
    [InlineData("{\"isConfirmed\":true,\"status\":\"FINAL\",\"transactionHash\":\"hash-2\"}", "FINAL", "hash-2")]
    public void SettlementStatus_RequiresExplicitConfirmationAndHash(
        string json,
        string expectedStatus,
        string expectedHash)
    {
        Assert.True(SettlementEvidenceParser.TryParseSettlementStatus(json, out var status, out var transactionHash));
        Assert.Equal(expectedStatus, status);
        Assert.Equal(expectedHash, transactionHash);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("{\"confirmed\":true,\"status\":\"CONFIRMED\"}")]
    [InlineData("{\"confirmed\":false,\"status\":\"CONFIRMED\",\"transaction_hash\":\"hash\"}")]
    public void SettlementStatus_RejectsIncompleteEvidence(string json)
    {
        Assert.False(SettlementEvidenceParser.TryParseSettlementStatus(json, out var status, out var transactionHash));
        Assert.Empty(status);
        Assert.Empty(transactionHash);
    }

    [Theory]
    [InlineData("{\"reserved\":true}", "reserved")]
    [InlineData("{\"success\":true}", "success")]
    [InlineData("{\"delivered\":true}", "delivered")]
    public void PositiveEvidence_RequiresExplicitTrue(string json, string propertyName)
    {
        Assert.True(SettlementEvidenceParser.TryParsePositive(json, propertyName));
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("{\"success\":false}")]
    [InlineData("{\"success\":\"true\"}")]
    [InlineData("")]
    public void PositiveEvidence_RejectsMissingFalseOrNonBoolean(string json)
    {
        Assert.False(SettlementEvidenceParser.TryParsePositive(json, "success"));
    }
}