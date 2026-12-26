using System.Text.Json;
using KoreNet.Teams.Services;
using KoreNet.Shared.Teams.DTOs;
using Microsoft.Extensions.Logging.Abstractions;
using System.Security.Claims;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Moq;
using Teams.Integration.Module.Controllers;
using Teams.Integration.Module.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public sealed class R1ActivationBindingTests
{
    internal static JsonElement Parameters(bool execute = false, string resourceVersion = "123") => JsonSerializer.SerializeToElement(new
    {
        image = "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:" + new string('a', 64),
        expectedDeploymentUid = "11111111-1111-4111-8111-111111111111", expectedResourceVersion = resourceVersion,
        bindingSha256 = new string('b', 64), credentialProjectionSha256 = new string('c', 64),
        execute, bootstrapMissing = false,
        executionIntentObject = new { runbookId = R1ActivationBinding.RunbookId,
            requestedAction = R1ActivationBinding.ActionName, financialExecution = false }
    });

    [Fact]
    public async Task HandoffRequiresApprovedUnexpiredExactParametersAndNeverExecutes()
    {
        var actor = Guid.NewGuid().ToString();
        var review = R1ActivationBinding.Validate(Parameters());
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = Guid.NewGuid(),
            CorrelationId = Guid.NewGuid(), ActionName = R1ActivationBinding.ActionName,
            Status = 1, ExpiresAt = DateTime.UtcNow.AddMinutes(5) };
        approval.ActionHash = R1ActivationBinding.ComputeActionHash(approval.CaseId, approval.CorrelationId, review);
        var approvals = new Mock<IApprovalService>();
        approvals.Setup(service => service.GetApprovalAsync(approval.Id, It.IsAny<CancellationToken>())).ReturnsAsync(approval);
        var rbac = new Mock<IRbacEvaluator>();
        rbac.Setup(service => service.EvaluateAsync(actor, It.IsAny<IEnumerable<string>>(), "APPROVER_TREASURY", It.IsAny<string>()))
            .ReturnsAsync(new RbacEvaluationResponse { IsAuthorized = true });
        var controller = new R1ApprovalController(approvals.Object, Mock.Of<ICaseService>(), Mock.Of<IAuditWriter>(),
            Mock.Of<IProactiveMessagingService>(), rbac.Object)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
            { User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("oid", actor) }, "test")) } }
        };
        var response = Assert.IsType<OkObjectResult>(await controller.Handoff(approval.Id, Parameters(), CancellationToken.None));
        var result = JsonSerializer.SerializeToElement(response.Value);
        Assert.False(result.GetProperty("executionPerformed").GetBoolean());
        Assert.True(result.GetProperty("requiresFreshSignedEnvelope").GetBoolean());
        Assert.Equal(review.ParametersSha256, result.GetProperty("ParametersSha256").GetString());
        Assert.IsType<ConflictObjectResult>(await controller.Handoff(approval.Id, Parameters(true), CancellationToken.None));
        approval.Status = 0;
        Assert.IsType<ConflictObjectResult>(await controller.Handoff(approval.Id, Parameters(), CancellationToken.None));
        approval.Status = 1;
        approval.ExpiresAt = DateTime.UtcNow.AddSeconds(-1);
        Assert.IsType<ConflictObjectResult>(await controller.Handoff(approval.Id, Parameters(), CancellationToken.None));
    }

    [Fact]
    public void CardDisplaysExactReviewAndRejectsAlteredContext()
    {
        var review = R1ActivationBinding.Validate(Parameters());
        var caseDto = new TeamsCaseDto { Id = Guid.NewGuid() };
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = caseDto.Id,
            CorrelationId = Guid.NewGuid(), ActionName = R1ActivationBinding.ActionName,
            ReviewContextJson = JsonSerializer.Serialize(review) };
        approval.ActionHash = R1ActivationBinding.ComputeActionHash(caseDto.Id, approval.CorrelationId, review);
        var factory = new AdaptiveCardFactory(NullLogger<AdaptiveCardFactory>.Instance);
        var card = factory.CreateApprovalCard(caseDto, approval, "test-token");
        Assert.Contains(review.ParametersSha256, card);
        Assert.Contains(review.Image, card);
        approval.ReviewContextJson = JsonSerializer.Serialize(R1ActivationBinding.Validate(Parameters(true)));
        Assert.Throws<InvalidOperationException>(() => factory.CreateApprovalCard(caseDto, approval, "test-token"));
    }

    [Theory]
    [InlineData("korenet_fabric", "true", "false", true)]
    [InlineData("wrong_database", "true", "false", false)]
    [InlineData("korenet_fabric", "false", "false", false)]
    [InlineData("korenet_fabric", "true", "true", false)]
    public void PersistenceRequiresApprovedDatabaseAndVerifiedTls(string database, string encrypt, string trustServerCertificate, bool valid)
    {
        var connection = $"Server=database.example.invalid;Initial Catalog={database};User ID=test;Password=test;Encrypt={encrypt};TrustServerCertificate={trustServerCertificate}";
        if (valid) TeamsApprovalDatabaseTarget.Validate(connection, "korenet_fabric");
        else Assert.Throws<InvalidOperationException>(() => TeamsApprovalDatabaseTarget.Validate(connection, "korenet_fabric"));
    }

    [Fact]
    public void ExactParametersAndExecutionModeAreBound()
    {
        var review = R1ActivationBinding.Validate(Parameters());
        Assert.Equal("2896170f009c668ee97f4e8c8b696c53b71093b71251498e125fc632c5a0dfe9", review.ParametersSha256);
        Assert.NotEqual(review.ParametersSha256, R1ActivationBinding.Validate(Parameters(true)).ParametersSha256);
        Assert.NotEqual(review.ParametersSha256, R1ActivationBinding.Validate(Parameters(resourceVersion: "124")).ParametersSha256);
        Assert.Equal(64, review.ParametersSha256.Length);
        var reversed = JsonSerializer.SerializeToElement(Parameters().EnumerateObject().Reverse()
            .ToDictionary(property => property.Name, property => property.Value));
        Assert.Equal(review.ParametersSha256, R1ActivationBinding.Validate(reversed).ParametersSha256);
    }

    [Theory]
    [InlineData("\"execute\":false", "\"execute\":true,\"execute\":false")]
    [InlineData("\"financialExecution\":false", "\"financialExecution\":true")]
    [InlineData("\"bootstrapMissing\":false,", "")]
    [InlineData("\"execute\":false", "\"execute\":\"false\"")]
    public void AmbiguousOrOutOfScopeParametersAreRejected(string original, string replacement)
    {
        using var invalid = JsonDocument.Parse(Parameters().GetRawText().Replace(original, replacement));
        Assert.Throws<ArgumentException>(() => R1ActivationBinding.Validate(invalid.RootElement));
    }
}
