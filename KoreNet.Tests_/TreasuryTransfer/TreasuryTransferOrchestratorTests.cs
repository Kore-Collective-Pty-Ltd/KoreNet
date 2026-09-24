using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;
using Common.Fabric.Services.TreasuryTransfer;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.ULL;

namespace KoreNet.Tests.TreasuryTransfer
{
    /// <summary>
    /// Unit tests for TreasuryTransferOrchestrator.
    /// Tests all execution profiles and rail types.
    /// </summary>
    public class TreasuryTransferOrchestratorTests
    {
        private readonly Mock<ILogger<TreasuryTransferOrchestrator>> _loggerMock;
        private readonly Mock<IAuditTrail> _auditTrailMock;
        private readonly Mock<IUniversalLickService> _lickServiceMock;
        private readonly Mock<IOmniviewVisibilityService> _omniviewServiceMock;
        private readonly Mock<ILedgerSyncOrchestrator> _ledgerSyncMock;
        private readonly Mock<IRegulatoryComplianceEngine> _complianceEngineMock;
        private readonly Mock<IKoreIdService> _koreIdServiceMock;
        private readonly Mock<IULLComplianceBroadcastService> _ullBroadcastMock;
        private readonly Mock<ISwiftMessageGenerationService> _swiftServiceMock;
        private readonly Mock<IBankTreasuryConnectorFactory> _connectorFactoryMock;
        private readonly Mock<ITreasuryTransferRepository> _repositoryMock;
        private readonly Mock<IBankTreasuryConnector> _connectorMock;

        public TreasuryTransferOrchestratorTests()
        {
            _loggerMock = new Mock<ILogger<TreasuryTransferOrchestrator>>();
            _auditTrailMock = new Mock<IAuditTrail>();
            _lickServiceMock = new Mock<IUniversalLickService>();
            _omniviewServiceMock = new Mock<IOmniviewVisibilityService>();
            _ledgerSyncMock = new Mock<ILedgerSyncOrchestrator>();
            _complianceEngineMock = new Mock<IRegulatoryComplianceEngine>();
            _koreIdServiceMock = new Mock<IKoreIdService>();
            _ullBroadcastMock = new Mock<IULLComplianceBroadcastService>();
            _swiftServiceMock = new Mock<ISwiftMessageGenerationService>();
            _connectorFactoryMock = new Mock<IBankTreasuryConnectorFactory>();
            _repositoryMock = new Mock<ITreasuryTransferRepository>();
            _connectorMock = new Mock<IBankTreasuryConnector>();

            SetupDefaultMocks();
        }

        private void SetupDefaultMocks()
        {
            _auditTrailMock.Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);

            _lickServiceMock.Setup(x => x.GenerateLickSignatureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LickSignatureResult
                {
                    Success = true,
                    Signature = "test-signature",
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(),
                    Nonce = Guid.Empty.ToString("N"),
                    SignerId = "test-signer",
                    SignatureAlgorithm = "HMAC-SHA256"
                });

            _lickServiceMock.Setup(x => x.ValidateLickSignatureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LickValidationResult { IsValid = true });

            _lickServiceMock.Setup(x => x.ValidateMultiSignatureAsync(It.IsAny<List<LickSignature>>(), It.IsAny<int>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new MultiSignatureValidationResult { IsValid = true, ValidSignatures = 2 });

            _omniviewServiceMock.Setup(x => x.GetOmniviewAsync(It.IsAny<OmniviewRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new OmniviewReport
                {
                    ReportId = "test-report",
                    Mode = "STANDARD",
                    GeneratedAt = DateTime.UtcNow,
                    LickStatus = new LickStatusReport { OverallStatus = "HEALTHY" }
                });

            _complianceEngineMock.Setup(x => x.ScreenForAMLAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new AMLScreeningResult { IsCleared = true });

            _complianceEngineMock.Setup(x => x.ScreenSanctionsAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new SanctionsScreeningResult { IsCleared = true });

            _koreIdServiceMock.Setup(x => x.GenerateKoreId(It.IsAny<string>()))
                .Returns($"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 24).ToUpper());

            _swiftServiceMock.Setup(x => x.GetRiskAssessmentClassification(It.IsAny<string>()))
                .Returns("domestic");

            _swiftServiceMock.Setup(x => x.GenerateMT103Async(It.IsAny<SwiftMT103Request>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new SwiftMessageResult { Success = true, MessageContent = "MT103 Content" });

            _swiftServiceMock.Setup(x => x.GeneratePACS008Async(It.IsAny<SwiftPACS008Request>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new SwiftMessageResult { Success = true, MessageContent = "PACS008 Content" });

            _connectorMock.Setup(x => x.ValidateInstructionAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BankConnectorValidationResult { IsValid = true });

            _connectorMock.Setup(x => x.ConfirmBeneficiaryAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BeneficiaryConfirmationResult { Success = true, AccountConfirmed = true, NameMatched = true });

            _connectorMock.Setup(x => x.ExecuteIntrabankAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BankConnectorResult { Success = true, BankReference = "INTRA-REF-001" });

            _connectorMock.Setup(x => x.ExecuteDomesticAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BankConnectorResult { Success = true, BankReference = "DOM-REF-001" });

            _connectorMock.Setup(x => x.ExecuteSwiftMt103Async(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BankConnectorResult { Success = true, BankReference = "SWIFT-REF-001$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"

            _connectorFactoryMock.Setup(x => x.GetConnector(It.IsAny<string>()))
                .Returns(_connectorMock.Object);

            _ledgerSyncMock.Setup(x => x.ExecuteComprehensiveSyncAsync(It.IsAny<LedgerSyncRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LedgerSyncResult { Success = true, SyncId = "SYNC-001" });

            _ledgerSyncMock.Setup(x => x.BroadcastToAllChannelsAsync(It.IsAny<BroadcastRequest>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);

            _ullBroadcastMock.Setup(x => x.BroadcastComplianceEventAsync(It.IsAny<ULLComplianceBroadcastRequest>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);

            _repositoryMock.Setup(x => x.SaveInstructionAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);

            _repositoryMock.Setup(x => x.UpdateInstructionAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);

            _repositoryMock.Setup(x => x.SaveAuditArtifactAsync(It.IsAny<TreasuryTransferAuditArtifact>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);

            _repositoryMock.Setup(x => x.FindByIdempotencyKeyAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync((TreasuryTransferInstruction?)null);
        }

        private TreasuryTransferOrchestrator CreateOrchestrator()
        {
            return new TreasuryTransferOrchestrator(
                _loggerMock.Object,
                _auditTrailMock.Object,
                _lickServiceMock.Object,
                _omniviewServiceMock.Object,
                _ledgerSyncMock.Object,
                _complianceEngineMock.Object,
                _koreIdServiceMock.Object,
                _ullBroadcastMock.Object,
                _swiftServiceMock.Object,
                _connectorFactoryMock.Object,
                _repositoryMock.Object);
        }

        private TreasuryTransferRequest CreateValidRequest(ExecutionProfile profile = ExecutionProfile.STANDARD)
        {
            return new TreasuryTransferRequest
            {
                IssuingBankName = "Standard Bank",
                IssuingBankCountry = "ZA",
                IssuingBankTreasuryAccountRef = "TREASURY-ZAR-001",
                RailPreference = RailPreference.AUTO,
                Amount = 1000000.00m,
                Currency = "ZAR",
                ValueDate = DateTime.UtcNow.Date,
                Beneficiary = new TreasuryBeneficiary
                {
                    Name = "Kore Collective Pty Ltd",
                    BankName = "Investec",
                    AccountType = "Current",
                    AccountNumberOrIban = "50023258486",
                    BranchCodeOrSortCodeOrRouting = "580105",
                    BankBicSwift = "IVESZAJJXXX",
                    BeneficiaryCountry = "ZA"
                },
                ReferenceLine = "Treasury Transfer Test",
                SuspensiveConditions = new SuspensiveConditions
                {
                    RequireAccountConfirmation = true,
                    RequireNameMatch = true,
                    AllowPartial = false,
                    MaxRetries = 3
                },
                Approvals = new ApprovalRequirements
                {
                    RequiredApprovers = 2
                },
                ComplianceTags = new ComplianceTags
                {
                    PurposeOfPayment = "Treasury Management",
                    AmlScreeningRequired = true
                },
                ExecutionProfile = profile,
                RequestedBy = "test-user"
            };
        }

        #region Validation Tests

        [Fact]
        public async Task ValidateTransferAsync_ValidRequest_ReturnsValid()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.True(result.IsValid);
            Assert.Empty(result.Errors);
            Assert.NotEmpty(result.IdempotencyKey);
        }

        [Fact]
        public async Task ValidateTransferAsync_MissingBankName_ReturnsInvalid()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.IssuingBankName = "";

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.False(result.IsValid);
            Assert.Contains(result.Errors, e => e.Contains("IssuingBankName"));
        }

        [Fact]
        public async Task ValidateTransferAsync_ZeroAmount_ReturnsInvalid()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.Amount = 0;

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.False(result.IsValid);
            Assert.Contains(result.Errors, e => e.Contains("Amount"));
        }

        [Fact]
        public async Task ValidateTransferAsync_DuplicateTransfer_ReturnsWarning()
        {
            // Arrange
            var existingInstruction = new TreasuryTransferInstruction { TransferId = "EXISTING-001" };
            _repositoryMock.Setup(x => x.FindByIdempotencyKeyAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(existingInstruction);

            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.True(result.IsDuplicate);
            Assert.Contains(result.Warnings, w => w.Contains("Duplicate"));
        }

        #endregion

        #region Rail Determination Tests

        [Fact]
        public async Task ValidateTransferAsync_SameBank_DeterminesIntrabank()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.Beneficiary.BankName = "Standard Bank"; // Same as issuing bank

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.Equal(RailPreference.INTRABANK, result.DeterminedRail);
        }

        [Fact]
        public async Task ValidateTransferAsync_SameCountry_DeterminesDomestic()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.Beneficiary.BeneficiaryCountry = "ZA"; // Same as issuing country

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.Equal(RailPreference.DOMESTIC, result.DeterminedRail);
        }

        [Fact]
        public async Task ValidateTransferAsync_DifferentCountry_DeterminesSwift()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.Beneficiary.BeneficiaryCountry = "US"; // Different country

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.Equal(RailPreference.SWIFT, result.DeterminedRail);
        }

        [Fact]
        public async Task ValidateTransferAsync_ExplicitRailPreference_UsesSpecified()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.RailPreference = RailPreference.SWIFT;

            // Act
            var result = await orchestrator.ValidateTransferAsync(request);

            // Assert
            Assert.Equal(RailPreference.SWIFT, result.DeterminedRail);
        }

        #endregion

        #region Execution Tests

        [Fact]
        public async Task ExecuteTransferAsync_StandardProfile_CompletesSuccessfully()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest(ExecutionProfile.STANDARD);

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.True(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.COMPLETED, receipt.Status);
            Assert.NotEmpty(receipt.TransferId);
            Assert.NotNull(receipt.EventTimeline);
            Assert.True(receipt.EventTimeline.Count > 0);
        }

        [Fact]
        public async Task ExecuteTransferAsync_OmegaUltraProfile_CompletesSuccessfully()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest(ExecutionProfile.OMEGA_ULTRA);

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.True(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.COMPLETED, receipt.Status);
            Assert.NotNull(receipt.PreSnapshot);
            Assert.NotNull(receipt.PostSnapshot);
        }

        [Fact]
        public async Task ExecuteTransferAsync_CelestialQuantumProfile_CompletesSuccessfully()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest(ExecutionProfile.CELESTIAL_QUANTUM);

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.True(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.COMPLETED, receipt.Status);
            Assert.NotEmpty(receipt.AuditPackHash ?? "");
        }

        [Fact]
        public async Task ExecuteTransferAsync_ValidationFails_ReturnsFailure()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();
            request.IssuingBankName = ""; // Invalid

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.False(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.FAILED, receipt.Status);
            Assert.NotEmpty(receipt.ErrorMessage ?? "");
        }

        [Fact]
        public async Task ExecuteTransferAsync_ComplianceFails_ReturnsFailure()
        {
            // Arrange
            _complianceEngineMock.Setup(x => x.ScreenForAMLAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<decimal>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new AMLScreeningResult { IsCleared = false, Flags = new List<string> { "High risk" } });

            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.False(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.FAILED, receipt.Status);
        }

        [Fact]
        public async Task ExecuteTransferAsync_LickSigningFails_ReturnsFailure()
        {
            // Arrange
            _lickServiceMock.Setup(x => x.GenerateLickSignatureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LickSignatureResult { Success = false, ErrorMessage = "Signing failed" });

            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.False(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.FAILED, receipt.Status);
        }

        [Fact]
        public async Task ExecuteTransferAsync_BankExecutionRequiresManualIntervention_ReturnsManualStatus()
        {
            // Arrange
            _connectorMock.Setup(x => x.ExecuteDomesticAsync(It.IsAny<TreasuryTransferInstruction>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new BankConnectorResult
                {
                    Success = false,
                    RequiresManualIntervention = true,
                    OpsNote = new BankOpsNote { NoteId = "OPS-001" }
                });

            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.Equal(TreasuryTransferStatus.MANUAL_INTERVENTION_REQUIRED, receipt.Status);
        }

        #endregion

        #region Status Query Tests

        [Fact]
        public async Task GetTransferStatusAsync_ExistingTransfer_ReturnsStatus()
        {
            // Arrange
            var instruction = new TreasuryTransferInstruction
            {
                TransferId = "TEST-001",
                CorrelationId = "CORR-001",
                Status = TreasuryTransferStatus.COMPLETED,
                Amount = 1000000,
                Currency = "ZAR",
                CreatedAt = DateTime.UtcNow
            };

            _repositoryMock.Setup(x => x.GetInstructionAsync("TEST-001", It.IsAny<CancellationToken>()))
                .ReturnsAsync(instruction);

            _repositoryMock.Setup(x => x.GetEventsAsync("TEST-001", It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<TreasuryTransferEvent>());

            var orchestrator = CreateOrchestrator();

            // Act
            var status = await orchestrator.GetTransferStatusAsync("TEST-001");

            // Assert
            Assert.Equal("TEST-001", status.TransferId);
            Assert.Equal(TreasuryTransferStatus.COMPLETED, status.Status);
        }

        [Fact]
        public async Task GetTransferStatusAsync_NonExistingTransfer_ReturnsNotFound()
        {
            // Arrange
            _repositoryMock.Setup(x => x.GetInstructionAsync("NONEXISTENT", It.IsAny<CancellationToken>()))
                .ReturnsAsync((TreasuryTransferInstruction?)null);

            var orchestrator = CreateOrchestrator();

            // Act
            var status = await orchestrator.GetTransferStatusAsync("NONEXISTENT");

            // Assert
            Assert.Equal(TreasuryTransferStatus.FAILED, status.Status);
            Assert.Contains("not found", status.ErrorMessage ?? "");
        }

        #endregion

        #region KRPT Trigger Tests

        [Fact]
        public async Task ProcessKRPTTriggerAsync_ValidTrigger_ExecutesTransfer()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var trigger = KRPTTreasuryTransferSamples.CreateStandardSample();
            trigger.LickSignature = "valid-signature";

            // Act
            var receipt = await orchestrator.ProcessKRPTTriggerAsync(trigger);

            // Assert
            Assert.True(receipt.Success);
            Assert.Equal(TreasuryTransferStatus.COMPLETED, receipt.Status);
        }

        [Fact]
        public async Task ProcessKRPTTriggerAsync_InvalidLickSignature_ReturnsFailure()
        {
            // Arrange
            _lickServiceMock.Setup(x => x.ValidateLickSignatureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new LickValidationResult { IsValid = false, ErrorMessage = "Invalid signature" });

            var orchestrator = CreateOrchestrator();
            var trigger = KRPTTreasuryTransferSamples.CreateStandardSample();

            // Act
            var receipt = await orchestrator.ProcessKRPTTriggerAsync(trigger);

            // Assert
            Assert.False(receipt.Success);
            Assert.Contains("LICK authentication failed", receipt.ErrorMessage ?? "");
        }

        #endregion

        #region Audit Trail Tests

        [Fact]
        public async Task ExecuteTransferAsync_GeneratesAuditPack()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.NotEmpty(receipt.AuditPackHash ?? "");
            _repositoryMock.Verify(x => x.SaveAuditArtifactAsync(It.IsAny<TreasuryTransferAuditArtifact>(), It.IsAny<CancellationToken>()), Times.AtLeast(1));
        }

        [Fact]
        public async Task ExecuteTransferAsync_LogsAllSteps()
        {
            // Arrange
            var orchestrator = CreateOrchestrator();
            var request = CreateValidRequest();

            // Act
            var receipt = await orchestrator.ExecuteTransferAsync(request);

            // Assert
            Assert.True(receipt.EventTimeline.Count >= 10); // At least S0-S10 events
            Assert.Contains(receipt.EventTimeline, e => e.Step == "S0");
            Assert.Contains(receipt.EventTimeline, e => e.Step == "S10");
        }

        #endregion
    }
}
