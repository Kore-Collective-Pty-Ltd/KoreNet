using System.Reflection;
using System.Text.Json;
using Fabric.Data.Data.Models;
using KoreNet.API.Controllers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Workers;
using KoreNet.API.Workers.Rails;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Caching.Distributed;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Http;
using System.Security.Claims;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BankDispatcherTests
{
    [Theory]
    [InlineData("unbound")]
    [InlineData("wrong-vault")]
    [InlineData("incomplete-response")]
    [InlineData("http-failure")]
    [InlineData("timeout")]
    [InlineData("accepted")]
    public async Task WellsFargoRetainsEscrowOnUncertainSubmissionAndRejectsUnboundVaults(string scenario)
    {
        var configuration = new Microsoft.Extensions.Configuration.ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["WellsFargoApi:VaultSourceVaultId"] = scenario == "unbound" ? null
                    : scenario == "wrong-vault" ? "OTHER-VAULT" : "TEST-VAULT"
            }).Build();
        var secrets = new Mock<Azure.Security.KeyVault.Secrets.SecretClient>(MockBehavior.Strict);
        secrets.Setup(service => service.GetSecretAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string name, string version, CancellationToken token) => Azure.Response.FromValue(
                new Azure.Security.KeyVault.Secrets.KeyVaultSecret(name, "TEST-ONLY"), Mock.Of<Azure.Response>()));
        var escrow = new Mock<global::Common.Fabric.Services.IEscrowEngineService>(MockBehavior.Strict);
        escrow.Setup(service => service.CreateEscrowAsync(It.IsAny<global::Common.Fabric.Services.EscrowCreationRequest>()))
            .ReturnsAsync(new global::Common.Fabric.Models.EscrowCreationResult { Success = true, EscrowId = "TEST-ESCROW" });
        var handler = new Mock<HttpMessageHandler>();
        string? submittedUetr = null;
        Moq.Protected.ProtectedExtension.Protected(handler)
            .Setup<Task<HttpResponseMessage>>("SendAsync", Moq.Protected.ItExpr.IsAny<HttpRequestMessage>(),
                Moq.Protected.ItExpr.IsAny<CancellationToken>())
            .Returns(async (HttpRequestMessage message, CancellationToken token) =>
            {
                using var payload = JsonDocument.Parse(await message.Content!.ReadAsStringAsync(token));
                submittedUetr = payload.RootElement.GetProperty("paymentDetails").GetProperty("endToEndIdentification").GetString();
                if (scenario == "timeout") throw new HttpRequestException("Test timeout");
                return new HttpResponseMessage(scenario == "http-failure" ? System.Net.HttpStatusCode.BadGateway : System.Net.HttpStatusCode.OK)
                { Content = new StringContent(scenario == "accepted"
                    ? "{\"paymentId\":\"BANK-ID\",\"traceNumber\":\"BANK-TRACE\",\"status\":\"ACCEPTED\"}" : "{}") };
            });
        using var http = new HttpClient(handler.Object);
        var koreId = new Mock<global::Common.Fabric.Services.IKoreIdService>();
        koreId.Setup(service => service.GenerateEntityKoreId()).Returns("TEST-OPERATION-ID");
        var service = new WellsFargoAchService(http, configuration, NullLogger<WellsFargoAchService>.Instance,
            koreId.Object, Mock.Of<global::Common.Fabric.Audit.IAuditTrail>(), Mock.Of<KoreNet.API.Handlers.IVaultHandler>(),
            new Mock<IULLBroadcastService> { DefaultValue = DefaultValue.Mock }.Object,
            new Mock<global::Common.Fabric.Services.IUniversalLickService> { DefaultValue = DefaultValue.Mock }.Object,
            escrow.Object, secrets.Object);
        var request = new WellsFargoVaultToAccountRequest { VaultId = "TEST-VAULT", Amount = 12.34m,
            Currency = "USD", BeneficiaryName = "Test", BeneficiaryAccountNumber = "TEST-ACCOUNT",
            BeneficiaryRoutingNumber = "TEST-ROUTING" };
        if (scenario is "unbound" or "wrong-vault")
        {
            await Assert.ThrowsAsync<InvalidOperationException>(() => service.TransferVaultToAccountAsync(request));
            secrets.VerifyNoOtherCalls();
            escrow.VerifyNoOtherCalls();
        }
        else if (scenario == "timeout")
            await Assert.ThrowsAsync<HttpRequestException>(() => service.TransferVaultToAccountAsync(request));
        else
        {
            var result = await service.TransferVaultToAccountAsync(request);
            Assert.Equal(scenario == "accepted", result.Success);
            Assert.Equal(scenario == "accepted" ? "ACCEPTED" : "UNKNOWN", result.Status);
            Assert.Equal("TEST-ESCROW", result.EscrowId);
            if (scenario == "accepted")
            {
                Assert.False(string.IsNullOrWhiteSpace(submittedUetr));
                Assert.Equal(submittedUetr, result.Uetr);
                Assert.Equal("BANK-ID", result.PaymentId);
                Assert.Equal("BANK-TRACE", result.TraceNumber);
            }
        }
        escrow.Verify(service => service.ReleaseEscrowAsync(It.IsAny<global::Common.Fabric.Models.EscrowReleaseRequest>()), Times.Never());
    }

    [Theory]
    [InlineData("complete", true)]
    [InlineData("empty", false)]
    [InlineData("missing-bank", false)]
    [InlineData("missing-omega", false)]
    [InlineData("duplicate", false)]
    [InlineData("degraded", false)]
    [InlineData("failed", false)]
    [InlineData("conditional", false)]
    [InlineData("audit-unavailable", false)]
    public async Task SharedReleaseGateRequiresCompleteChecksAndDurableAudit(string scenario, bool allowed)
    {
        var banking = new List<IBankingLayer>();
        foreach (var name in new[] { "Liquidity", "ReserveIntegrity", "FinalSettlementIntegrity", "ComplianceSanctions" })
        {
            var layer = new Mock<IBankingLayer>();
            layer.SetupGet(service => service.Name).Returns(name);
            layer.Setup(service => service.EvaluateAsync(It.IsAny<TransactionContext>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(() => new LayerEvaluation { LayerName = name, Status = scenario switch
                {
                    "degraded" => LayerEvaluationStatus.Degraded,
                    "failed" => LayerEvaluationStatus.Fail,
                    "conditional" => LayerEvaluationStatus.ConditionalPass,
                    _ => LayerEvaluationStatus.Pass
                } });
            banking.Add(layer.Object);
        }
        var omega = new List<IOmegaLayer>();
        foreach (var name in new[] { "Reflexive", "SovereignFoundational", "Teleological" })
        {
            var layer = new Mock<IOmegaLayer>();
            layer.SetupGet(service => service.Name).Returns(name);
            layer.Setup(service => service.EvaluateAsync(It.IsAny<TransactionContext>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(() => new LayerEvaluation { LayerName = name, Status = LayerEvaluationStatus.Pass });
            omega.Add(layer.Object);
        }
        if (scenario == "empty") { banking.Clear(); omega.Clear(); }
        if (scenario == "missing-bank") banking.RemoveAt(0);
        if (scenario == "missing-omega") omega.RemoveAt(0);
        if (scenario == "duplicate") banking.Add(banking[0]);
        var audit = new Mock<IGovernanceAuditPersistence>();
        audit.Setup(service => service.PersistAuditRecordAsync(It.IsAny<GovernanceAuditRecord>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        if (scenario == "audit-unavailable")
            audit.Setup(service => service.PersistAuditRecordAsync(It.IsAny<GovernanceAuditRecord>(), It.IsAny<CancellationToken>()))
                .ThrowsAsync(new IOException("Audit unavailable"));
        var gate = new KoreNet.TransactionGate.SettlementReleaseGate(banking, omega, audit.Object,
            NullLogger<KoreNet.TransactionGate.SettlementReleaseGate>.Instance);
        // Unique TransactionId per scenario: the truth-guard decision ledger is
        // process-wide and durable per paymentId+scope — a second, different-shaped
        // decision for the same payment is a deliberate AUTHORITY_CONFLICTING fail-closed.
        var context = new TransactionContext { TransactionId = $"TEST-RELEASE-{scenario}", CorrelationId = $"TEST-CORRELATION-{scenario}" };
        if (scenario == "audit-unavailable")
            await Assert.ThrowsAsync<IOException>(() => gate.RevalidateBeforeReleaseAsync(context));
        else
        {
            var verdict = await gate.RevalidateBeforeReleaseAsync(context);
            Assert.True(allowed == verdict.Allowed,
                $"verdict allowed={verdict.Allowed} decision={verdict.Decision} code={verdict.ReasonCode} reason={verdict.ReasonDescription}");
            Assert.Equal(context.TransactionId, verdict.TransactionId);
            Assert.True(verdict.IsRevalidation);
        }
        audit.Verify(service => service.PersistAuditRecordAsync(It.IsAny<GovernanceAuditRecord>(), It.IsAny<CancellationToken>()), Times.Once());
    }

    [Fact]
    public async Task RepeatedReleaseRevalidationForSamePaymentReplaysIdempotently()
    {
        // Regression for the retry path: a failed dispatch is re-claimed and the
        // gate revalidates the same transferId. The truth-guard evidence ref must
        // hash decision-relevant content only — a materially unchanged verdict
        // replays as idempotent authorisation, not AUTHORITY_CONFLICTING.
        var banking = new List<IBankingLayer>();
        foreach (var name in new[] { "Liquidity", "ReserveIntegrity", "FinalSettlementIntegrity", "ComplianceSanctions" })
        {
            var layer = new Mock<IBankingLayer>();
            layer.SetupGet(service => service.Name).Returns(name);
            layer.Setup(service => service.EvaluateAsync(It.IsAny<TransactionContext>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(() => new LayerEvaluation { LayerName = name, Status = LayerEvaluationStatus.Pass });
            banking.Add(layer.Object);
        }
        var omega = new List<IOmegaLayer>();
        foreach (var name in new[] { "Reflexive", "SovereignFoundational", "Teleological" })
        {
            var layer = new Mock<IOmegaLayer>();
            layer.SetupGet(service => service.Name).Returns(name);
            layer.Setup(service => service.EvaluateAsync(It.IsAny<TransactionContext>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(() => new LayerEvaluation { LayerName = name, Status = LayerEvaluationStatus.Pass });
            omega.Add(layer.Object);
        }
        var audit = new Mock<IGovernanceAuditPersistence>();
        audit.Setup(service => service.PersistAuditRecordAsync(It.IsAny<GovernanceAuditRecord>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        var gate = new KoreNet.TransactionGate.SettlementReleaseGate(banking, omega, audit.Object,
            NullLogger<KoreNet.TransactionGate.SettlementReleaseGate>.Instance);
        var context = new TransactionContext { TransactionId = "TEST-RELEASE-RETRY", CorrelationId = "TEST-RETRY" };

        var first = await gate.RevalidateBeforeReleaseAsync(context);
        var second = await gate.RevalidateBeforeReleaseAsync(context);

        Assert.True(first.Allowed, $"first revalidation: {first.ReasonCode} {first.ReasonDescription}");
        Assert.True(second.Allowed,
            $"identical re-evaluation must replay idempotently, not conflict: {second.ReasonCode} {second.ReasonDescription}");
        Assert.Equal(GovernanceDecision.Allow, second.Decision);
    }

    [Theory]
    [InlineData("12.34", true, "/api/v1/bank/transfer")]
    [InlineData("12.34", true, "/api/v1/bank/transfer/")]
    [InlineData("12.34", true, "/API/V1/BANK/TRANSFER")]
    [InlineData("12.345", false, "/api/v1/bank/transfer")]
    public async Task BankEndpointQueuesAnExactInstructionWithCallerBoundIdempotency(string amountText, bool accepted, string path)
    {
        var store = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        store.Setup(service => service.CreateBankTransferAsync(It.Is<TreasuryTransfer>(transfer =>
            transfer.FromVaultId == "TEST-VAULT" && transfer.ToRecipientCode == "TEST-RECIPIENT"
            && transfer.Provider == "WellsFargo" && transfer.Method == "SWIFT" && transfer.InitiatedBy == "TEST-USER"
            && transfer.Amount == 12.34m), "TEST-APPROVAL"))
            .ReturnsAsync(new TreasuryTransfer { TransferId = "QUEUED-ID", MovementStatus = "PENDING" });
        var recipients = new Mock<ITreasuryRecipientService>();
        recipients.Setup(service => service.GetRecipientByCodeAsync("TEST-RECIPIENT")).ReturnsAsync(Recipient());
        var approvals = new Mock<IApprovalWorkflowService>();
        approvals.Setup(service => service.GetApprovalRequestAsync("TEST-APPROVAL")).ReturnsAsync(ApprovedInstruction());
        approvals.Setup(service => service.MarkApprovalExecutedAsync("TEST-APPROVAL", It.IsAny<CancellationToken>())).ReturnsAsync(true);
        var controller = new TreasuryTransfersController(store.Object, recipients.Object,
            Mock.Of<ITreasuryReservationService>(), approvals.Object, Entitled(), null!,
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(), Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>(),
            NullLogger<TreasuryTransfersController>.Instance);
        var http = new DefaultHttpContext();
        http.Request.Path = path;
        http.Request.Headers["Idempotency-Key"] = "TEST-KEY";
        http.User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.NameIdentifier, "TEST-USER"),
            new Claim("tenant", "TEST-TENANT") }, "TEST"));
        controller.ControllerContext = new ControllerContext { HttpContext = http };
        var result = await controller.CreateBankTransfer(new CreateTransferRequest { FromVaultId = "TEST-VAULT",
            ApprovalRequestId = "TEST-APPROVAL",
            ToRecipientCode = "TEST-RECIPIENT", Amount = decimal.Parse(amountText, System.Globalization.CultureInfo.InvariantCulture),
            Currency = "USD", TransferType = "standard", Destination = new TransferDestination { Provider = "WellsFargo", Method = "SWIFT" } });
        if (accepted)
        {
            var response = Assert.IsType<AcceptedAtActionResult>(result);
            Assert.Equal(nameof(TreasuryTransfersController.GetTransferStatus), response.ActionName);
            var payload = System.Text.Json.JsonSerializer.SerializeToElement(response.Value);
            Assert.Equal("PENDING", payload.GetProperty("status").GetString());
            Assert.False(payload.GetProperty("glPosted").GetBoolean());
            Assert.Equal("QUEUED-ID", payload.GetProperty("transferId").GetString());
            store.VerifyAll();
        }
        else
        {
            Assert.IsType<BadRequestObjectResult>(result);
            store.VerifyNoOtherCalls();
        }
    }

    [Theory]
    [InlineData("fence-refused")]
    [InlineData("timeout")]
    [InlineData("unknown")]
    [InlineData("unclassified-failure")]
    [InlineData("ack-missing")]
    [InlineData("accepted")]
    [InlineData("gate-denied")]
    [InlineData("gate-unavailable")]
    [InlineData("gate-wrong-context")]
    [InlineData("gate-conditional")]
    [InlineData("gate-stale")]
    [InlineData("gate-future")]
    [InlineData("gate-not-revalidated")]
    [InlineData("gate-wrong-correlation")]
    [InlineData("gate-outstanding-conditions")]
    public async Task WorkerDispatchesOnceOnlyAfterFenceAndNeverRetriesAmbiguousResults(string scenario)
    {
        var transfer = Transfer();
        var store = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        store.Setup(service => service.TryBeginBankDispatchAsync(transfer.TransferId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(scenario != "fence-refused");
        store.Setup(service => service.MarkDispatchUnknownAsync(transfer.TransferId, It.IsAny<CancellationToken>())).ReturnsAsync(transfer);
        store.Setup(service => service.RecordBankDispatchAsync(transfer.TransferId, "BANK-UETR", "BANK-ID", "TEST-BANK", "SWIFT",
            It.IsAny<CancellationToken>())).ReturnsAsync(transfer);
        var recipients = new Mock<ITreasuryRecipientService>();
        recipients.Setup(service => service.GetRecipientByCodeAsync(transfer.ToRecipientCode)).ReturnsAsync(Recipient());
        var rail = new Mock<IMovementRailProvider>();
        rail.Setup(provider => provider.CanHandle(transfer)).Returns(true);
        rail.SetupGet(provider => provider.ProviderKey).Returns("TEST-BANK");
        if (scenario == "timeout")
            rail.Setup(provider => provider.DispatchAsync(transfer, It.IsAny<TreasuryRecipient>(), It.IsAny<CancellationToken>()))
                .ThrowsAsync(new TimeoutException("Test bank timeout"));
        else
            rail.Setup(provider => provider.DispatchAsync(transfer, It.IsAny<TreasuryRecipient>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new RailDispatchResult { Success = scenario is not "unknown" and not "unclassified-failure", OutcomeUnknown = scenario == "unknown",
                    Uetr = scenario == "accepted" ? "BANK-UETR" : null, ProviderRef = "BANK-ID", Provider = "TEST-BANK", Rail = "SWIFT" });
        var events = new Mock<IEventPublisher>();
        events.Setup(publisher => publisher.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        var worker = new MovementOrchestratorWorker(Mock.Of<IServiceScopeFactory>(), events.Object,
            Options.Create(new MovementOrchestratorOptions()), NullLogger<MovementOrchestratorWorker>.Instance);
        var gate = new Mock<ISettlementReleaseGate>(MockBehavior.Strict);
        gate.Setup(service => service.RevalidateBeforeReleaseAsync(It.Is<TransactionContext>(context =>
            context.TransactionId == transfer.TransferId && context.CorrelationId == transfer.TransferId
            && context.Amount == transfer.Amount && context.Currency == transfer.Currency
            && context.SourceVaultId == transfer.FromVaultId && context.CounterpartyId == transfer.ToRecipientCode
            && context.DestinationAccountId == "TEST-ACCOUNT" && context.IsRevalidation), It.IsAny<CancellationToken>()))
            .ReturnsAsync(() => new GovernanceVerdict { Allowed = scenario != "gate-denied",
                IsRevalidation = scenario != "gate-not-revalidated",
                Decision = scenario == "gate-conditional" ? GovernanceDecision.AllowWithConditions : GovernanceDecision.Allow,
                Conditions = scenario == "gate-outstanding-conditions" ? new() { new GovernanceCondition() } : new(),
                EvaluatedAtUtc = scenario == "gate-stale" ? DateTimeOffset.UtcNow.AddMinutes(-1)
                    : scenario == "gate-future" ? DateTimeOffset.UtcNow.AddMinutes(1) : DateTimeOffset.UtcNow,
                TransactionId = scenario == "gate-wrong-context" ? "OTHER" : transfer.TransferId,
                CorrelationId = scenario == "gate-wrong-correlation" ? "OTHER" : transfer.TransferId });
        if (scenario == "gate-unavailable")
            gate.Setup(service => service.RevalidateBeforeReleaseAsync(It.IsAny<TransactionContext>(), It.IsAny<CancellationToken>()))
                .ThrowsAsync(new HttpRequestException("Gate unavailable"));
        var gateRefused = scenario.StartsWith("gate-", StringComparison.Ordinal);
        if (gateRefused)
            store.Setup(service => service.RecordDispatchFailureAsync(transfer.TransferId, It.IsAny<string>(),
                It.IsAny<int>(), It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>())).ReturnsAsync(transfer);
        var dispatch = typeof(MovementOrchestratorWorker).GetMethod("DispatchOneAsync", BindingFlags.NonPublic | BindingFlags.Instance)!;
        await (Task)dispatch.Invoke(worker, new object[] { transfer, store.Object, recipients.Object,
            new[] { rail.Object }, gate.Object, Mock.Of<ISettlementLedgerPostingService>(),
            TimeSpan.FromMinutes(2), CancellationToken.None })!;
        rail.Verify(provider => provider.DispatchAsync(transfer, It.IsAny<TreasuryRecipient>(), It.IsAny<CancellationToken>()),
            scenario == "fence-refused" || gateRefused ? Times.Never() : Times.Once());
        store.Verify(service => service.MarkDispatchUnknownAsync(transfer.TransferId, It.IsAny<CancellationToken>()),
            scenario is "timeout" or "unknown" or "ack-missing" or "unclassified-failure" ? Times.Once() : Times.Never());
        store.Verify(service => service.RecordDispatchFailureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<int>(),
            It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>()), gateRefused ? Times.Once() : Times.Never());
        if (gateRefused)
        {
            store.Verify(service => service.TryBeginBankDispatchAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never());
            events.Verify(publisher => publisher.PublishAsync("korenet-payment-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Once());
        }
    }

    private static TreasuryTransfer Transfer() => new()
    {
        TransferId = "TEST-DISPATCH-001", FromVaultId = "TEST-VAULT", ToRecipientCode = "TEST-RECIPIENT",
        Amount = 12.34m, Currency = "USD", TransferType = "standard", Provider = "WellsFargo", Method = "SWIFT",
        DestinationDetails = "{\"Details\":{\"routingNumber\":\"TEST-ROUTING\"}}"
    };

    private static TreasuryRecipient Recipient() => new()
    {
        RecipientCode = "TEST-RECIPIENT", Name = "Test Recipient", AccountIdentifier = "TEST-ACCOUNT"
    };

    [Fact]
    public async Task OneApprovalCannotBeSpentTwiceUnderDifferentIdempotencyKeys()
    {
        var seeds = new List<string>();
        var store = new Mock<ITreasuryTransferService>();
        store.Setup(service => service.CreateBankTransferAsync(It.IsAny<TreasuryTransfer>(), It.IsAny<string>()))
            .ReturnsAsync((TreasuryTransfer _, string seed) =>
            {
                seeds.Add(seed);
                return new TreasuryTransfer { TransferId = "QUEUED-ID", MovementStatus = "PENDING" };
            });
        var recipients = new Mock<ITreasuryRecipientService>();
        recipients.Setup(service => service.GetRecipientByCodeAsync("TEST-RECIPIENT")).ReturnsAsync(Recipient());
        var approvals = new Mock<IApprovalWorkflowService>();
        approvals.Setup(service => service.GetApprovalRequestAsync("TEST-APPROVAL")).ReturnsAsync(ApprovedInstruction());
        // Consumption fails, so the approval-derived transfer key is the only thing preventing a second spend.
        approvals.Setup(service => service.MarkApprovalExecutedAsync("TEST-APPROVAL", It.IsAny<CancellationToken>())).ReturnsAsync(false);
        var controller = new TreasuryTransfersController(store.Object, recipients.Object,
            Mock.Of<ITreasuryReservationService>(), approvals.Object, Entitled(), null!,
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(), Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>(),
            NullLogger<TreasuryTransfersController>.Instance);

        foreach (var key in new[] { "KEY-ONE", "KEY-TWO" })
        {
            var http = new DefaultHttpContext();
            http.Request.Path = "/api/v1/bank/transfer";
            http.Request.Headers["Idempotency-Key"] = key;
            http.User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.NameIdentifier, "TEST-USER"),
                new Claim("tenant", "TEST-TENANT") }, "TEST"));
            controller.ControllerContext = new ControllerContext { HttpContext = http };
            var result = await controller.CreateBankTransfer(new CreateTransferRequest { FromVaultId = "TEST-VAULT",
                ApprovalRequestId = "TEST-APPROVAL", ToRecipientCode = "TEST-RECIPIENT", Amount = 12.34m,
                Currency = "USD", TransferType = "standard",
                Destination = new TransferDestination { Provider = "WellsFargo", Method = "SWIFT" } });
            Assert.IsType<AcceptedAtActionResult>(result);
        }

        // Both attempts key on the approval, so the transfer primary key collapses them to one transfer.
        Assert.Equal(new[] { "TEST-APPROVAL", "TEST-APPROVAL" }, seeds);
    }

    private static IConfiguration IntegrityConfiguration(string? key = "test-approval-integrity-key") =>
        new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Approvals:RecordIntegrityKey"] = key }).Build();

    [Theory]
    [InlineData("tampered")]
    [InlineData("unsigned")]
    [InlineData("wrong-key")]
    public async Task ForgedOrTamperedApprovalRecordsAreRefused(string scenario)
    {
        var cache = new Microsoft.Extensions.Caching.Distributed.MemoryDistributedCache(
            Microsoft.Extensions.Options.Options.Create(
                new Microsoft.Extensions.Caching.Memory.MemoryDistributedCacheOptions()));
        var approved = ApprovedInstruction();
        var payload = System.Text.Json.JsonSerializer.Serialize(approved);
        string stored;
        if (scenario == "unsigned")
            stored = payload;
        else
        {
            var macKey = scenario == "wrong-key" ? "attacker-key" : "test-approval-integrity-key";
            using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(macKey));
            var mac = Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
            var body = scenario == "tampered" ? payload.Replace("12.34", "99999.99") : payload;
            stored = System.Text.Json.JsonSerializer.Serialize(new { Payload = body, Mac = mac });
        }
        await cache.SetStringAsync($"approval:request:{approved.RequestId}", stored);

        var service = new ApprovalWorkflowService(Mock.Of<global::Common.Fabric.Audit.IAuditTrail>(),
            Mock.Of<global::Common.Fabric.Security.IEncryptionService>(),
            Mock.Of<global::Common.Fabric.Messaging.IMessageBus>(), cache,
            NullLogger<ApprovalWorkflowService>.Instance, IntegrityConfiguration());

        await Assert.ThrowsAsync<KeyNotFoundException>(
            () => service.GetApprovalRequestAsync(approved.RequestId));
    }

    [Fact]
    public async Task ApprovalsCannotBeStoredWithoutAnIntegrityKey()
    {
        var cache = new Microsoft.Extensions.Caching.Distributed.MemoryDistributedCache(
            Microsoft.Extensions.Options.Options.Create(
                new Microsoft.Extensions.Caching.Memory.MemoryDistributedCacheOptions()));
        var service = new ApprovalWorkflowService(Mock.Of<global::Common.Fabric.Audit.IAuditTrail>(),
            Mock.Of<global::Common.Fabric.Security.IEncryptionService>(),
            Mock.Of<global::Common.Fabric.Messaging.IMessageBus>(), cache,
            NullLogger<ApprovalWorkflowService>.Instance, IntegrityConfiguration(null));

        var covered = new KoreBankTransferReviewRequest
        {
            Amount = 50_000m, Currency = "USD", ApprovalAmountZar = 900_000m, FxRateToZar = 18m,
            BeneficiaryAccount = "TEST-ACCOUNT", BeneficiaryName = "Test", Originator = "TEST-USER",
            Rail = "SWIFT", Reference = "TEST"
        };

        var error = await Assert.ThrowsAnyAsync<InvalidOperationException>(
            () => service.CreateKoreBankTransferReviewAsync(covered));
        Assert.Contains("APPROVAL_INTEGRITY_KEY_MISSING", error.Message);
    }

    private static IVaultEntitlementStore Entitled(bool entitled = true, bool beneficiaryAllowed = true)
    {
        var store = new Mock<IVaultEntitlementStore>();
        store.Setup(service => service.IsEntitledAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<decimal>(), It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(entitled);
        store.Setup(service => service.IsBeneficiaryAllowedAsync(It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(beneficiaryAllowed);
        return store.Object;
    }

    [Theory]
    [InlineData("not-entitled")]
    [InlineData("no-tenant")]
    [InlineData("beneficiary-not-allowed")]
    public async Task BankQueueRefusesCallersWithoutAVaultEntitlement(string scenario)
    {
        var store = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        var recipients = new Mock<ITreasuryRecipientService>();
        recipients.Setup(service => service.GetRecipientByCodeAsync("TEST-RECIPIENT")).ReturnsAsync(Recipient());
        var approvals = new Mock<IApprovalWorkflowService>(MockBehavior.Strict);
        var controller = new TreasuryTransfersController(store.Object, recipients.Object,
            Mock.Of<ITreasuryReservationService>(), approvals.Object,
            Entitled(scenario != "not-entitled", scenario != "beneficiary-not-allowed"), null!,
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(), Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>(),
            NullLogger<TreasuryTransfersController>.Instance);
        var claims = new List<Claim> { new(ClaimTypes.NameIdentifier, "TEST-USER") };
        if (scenario != "no-tenant") claims.Add(new Claim("tenant", "TEST-TENANT"));
        var http = new DefaultHttpContext();
        http.Request.Path = "/api/v1/bank/transfer";
        http.Request.Headers["Idempotency-Key"] = "TEST-KEY";
        http.User = new ClaimsPrincipal(new ClaimsIdentity(claims, "TEST"));
        controller.ControllerContext = new ControllerContext { HttpContext = http };

        var result = await controller.CreateBankTransfer(new CreateTransferRequest { FromVaultId = "TEST-VAULT",
            ApprovalRequestId = "TEST-APPROVAL", ToRecipientCode = "TEST-RECIPIENT", Amount = 12.34m,
            Currency = "USD", TransferType = "standard",
            Destination = new TransferDestination { Provider = "WellsFargo", Method = "SWIFT" } });

        Assert.Equal(403, Assert.IsType<ObjectResult>(result).StatusCode);
        approvals.VerifyNoOtherCalls();
        store.VerifyNoOtherCalls();
    }

    private static ApprovalRequest ApprovedInstruction() => new()
    {
        RequestId = "TEST-APPROVAL", Status = ApprovalStatus.Approved, InitiatedBy = "TEST-USER",
        RequiredApprovalCount = 2, Amount = 12.34m, Currency = "USD", FromVaultId = "TEST-VAULT",
        ToAddress = "TEST-ACCOUNT", ExpiresAt = DateTime.UtcNow.AddHours(1)
    };

    [Fact]
    public async Task PaymentWithNoDelegatedAuthorityRuleIsRefusedInsteadOfAutoApproved()
    {
        var cache = new Microsoft.Extensions.Caching.Distributed.MemoryDistributedCache(
            Microsoft.Extensions.Options.Options.Create(
                new Microsoft.Extensions.Caching.Memory.MemoryDistributedCacheOptions()));
        var service = new ApprovalWorkflowService(Mock.Of<global::Common.Fabric.Audit.IAuditTrail>(),
            Mock.Of<global::Common.Fabric.Security.IEncryptionService>(),
            Mock.Of<global::Common.Fabric.Messaging.IMessageBus>(), cache,
            NullLogger<ApprovalWorkflowService>.Instance, IntegrityConfiguration());

        // Below every default rule band, so no rule covers it.
        var uncovered = new PaymentInitiationRequest
        {
            ConsentId = "test", DebtorAccountId = "TEST-VAULT", CreditorAccountId = "TEST-ACCOUNT",
            Amount = 1m, Currency = "USD"
        };

        await Assert.ThrowsAsync<ApprovalRuleRequiredException>(
            () => service.InitiatePaymentApprovalAsync(uncovered, "TEST-USER"));
    }

    [Theory]
    [InlineData("missing-reference")]
    [InlineData("unknown-approval")]
    [InlineData("not-approved")]
    [InlineData("other-maker")]
    [InlineData("self-approved")]
    [InlineData("expired")]
    [InlineData("amount-mismatch")]
    [InlineData("vault-mismatch")]
    [InlineData("beneficiary-mismatch")]
    public async Task BankQueueRefusesInstructionsWithoutAnExactlyMatchingApproval(string scenario)
    {
        var store = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        var recipients = new Mock<ITreasuryRecipientService>();
        recipients.Setup(service => service.GetRecipientByCodeAsync("TEST-RECIPIENT")).ReturnsAsync(Recipient());
        var approval = ApprovedInstruction();
        switch (scenario)
        {
            case "not-approved": approval.Status = ApprovalStatus.Pending; break;
            case "other-maker": approval.InitiatedBy = "OTHER-USER"; break;
            case "self-approved": approval.RequiredApprovalCount = 0; break;
            case "expired": approval.ExpiresAt = DateTime.UtcNow.AddMinutes(-1); break;
            case "amount-mismatch": approval.Amount = 99.99m; break;
            case "vault-mismatch": approval.FromVaultId = "OTHER-VAULT"; break;
            case "beneficiary-mismatch": approval.ToAddress = "OTHER-ACCOUNT"; break;
        }
        var approvals = new Mock<IApprovalWorkflowService>();
        if (scenario == "unknown-approval")
            approvals.Setup(service => service.GetApprovalRequestAsync(It.IsAny<string>()))
                .ThrowsAsync(new KeyNotFoundException("missing"));
        else
            approvals.Setup(service => service.GetApprovalRequestAsync("TEST-APPROVAL")).ReturnsAsync(approval);
        approvals.Setup(service => service.MarkApprovalExecutedAsync("TEST-APPROVAL", It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var controller = new TreasuryTransfersController(store.Object, recipients.Object,
            Mock.Of<ITreasuryReservationService>(), approvals.Object, Entitled(), null!,
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(), Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>(),
            NullLogger<TreasuryTransfersController>.Instance);
        var http = new DefaultHttpContext();
        http.Request.Path = "/api/v1/bank/transfer";
        http.Request.Headers["Idempotency-Key"] = "TEST-KEY";
        http.User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.NameIdentifier, "TEST-USER"),
            new Claim("tenant", "TEST-TENANT") }, "TEST"));
        controller.ControllerContext = new ControllerContext { HttpContext = http };

        var result = await controller.CreateBankTransfer(new CreateTransferRequest { FromVaultId = "TEST-VAULT",
            ApprovalRequestId = scenario == "missing-reference" ? null : "TEST-APPROVAL",
            ToRecipientCode = "TEST-RECIPIENT", Amount = 12.34m, Currency = "USD", TransferType = "standard",
            Destination = new TransferDestination { Provider = "WellsFargo", Method = "SWIFT" } });

        Assert.Equal(403, Assert.IsType<ObjectResult>(result).StatusCode);
        store.VerifyNoOtherCalls();
    }

    [Fact]
    public void BankRouteUsesAuthenticatedTreasuryQueueNotAnonymousCompatibilityStub()
    {
        var action = typeof(TreasuryTransfersController).GetMethod(nameof(TreasuryTransfersController.CreateBankTransfer))!;
        Assert.Contains(action.GetCustomAttributes<HttpPostAttribute>(), attribute => attribute.Template == "~/api/v1/bank/transfer");
        Assert.NotEmpty(typeof(TreasuryTransfersController).GetCustomAttributes<AuthorizeAttribute>());
        Assert.Empty(action.GetCustomAttributes<AllowAnonymousAttribute>());
        Assert.DoesNotContain(typeof(V1CompatibilityController).GetMethods(), method =>
            method.GetCustomAttributes<HttpPostAttribute>().Any(attribute => attribute.Template == "bank/transfer"));
    }

    [Fact]
    public async Task BankAdapterSendsExactMappedInstructionAndReturnsOnlyBankIdentifiers()
    {
        var bank = new Mock<IWellsFargoAchService>(MockBehavior.Strict);
        var transfer = Transfer();
        bank.Setup(service => service.TransferVaultToAccountAsync(It.Is<WellsFargoVaultToAccountRequest>(request =>
            request.VaultId == transfer.FromVaultId && request.BeneficiaryAccountNumber == "TEST-ACCOUNT"
            && request.BeneficiaryRoutingNumber == "TEST-ROUTING" && request.Amount == 12.34m
            && request.Currency == "USD" && request.RemittanceInfo == "KORENET:TEST-DISPATCH-001")))
            .ReturnsAsync(new WellsFargoVaultToAccountResult { Success = true, Uetr = "BANK-UETR", PaymentId = "BANK-ID" });
        var provider = new WellsFargoRailProvider(bank.Object, NullLogger<WellsFargoRailProvider>.Instance);
        var result = await provider.DispatchAsync(transfer, Recipient(), CancellationToken.None);
        Assert.True(result.Success);
        Assert.False(result.OutcomeUnknown);
        Assert.Equal("BANK-UETR", result.Uetr);
        Assert.Equal("BANK-ID", result.ProviderRef);
        bank.VerifyAll();
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task BankResponseWithoutAcknowledgementIsUnknownNotInvented(bool success)
    {
        var bank = new Mock<IWellsFargoAchService>();
        bank.Setup(service => service.TransferVaultToAccountAsync(It.IsAny<WellsFargoVaultToAccountRequest>()))
            .ReturnsAsync(new WellsFargoVaultToAccountResult { Success = success, PaymentId = "BANK-ID" });
        var provider = new WellsFargoRailProvider(bank.Object, NullLogger<WellsFargoRailProvider>.Instance);
        var result = await provider.DispatchAsync(Transfer(), Recipient(), CancellationToken.None);
        Assert.False(result.Success);
        Assert.True(result.OutcomeUnknown);
        Assert.Null(result.Uetr);
        bank.Verify(service => service.TransferVaultToAccountAsync(It.IsAny<WellsFargoVaultToAccountRequest>()), Times.Once);
    }

    [Fact]
    public async Task MissingAccountNeverFallsBackToRecipientCode()
    {
        var bank = new Mock<IWellsFargoAchService>(MockBehavior.Strict);
        var recipient = Recipient();
        recipient.AccountIdentifier = null;
        var provider = new WellsFargoRailProvider(bank.Object, NullLogger<WellsFargoRailProvider>.Instance);
        var result = await provider.DispatchAsync(Transfer(), recipient, CancellationToken.None);
        Assert.False(result.Success);
        bank.VerifyNoOtherCalls();
    }

    [Fact]
    public void ExplicitOtherBankCannotFallThroughToWellsFargo()
    {
        var transfer = Transfer();
        transfer.Provider = "OTHER-BANK";
        var provider = new WellsFargoRailProvider(Mock.Of<IWellsFargoAchService>(), NullLogger<WellsFargoRailProvider>.Instance);
        Assert.False(provider.CanHandle(transfer));
    }
}