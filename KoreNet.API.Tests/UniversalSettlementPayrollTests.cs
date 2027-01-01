using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using ApiComprehensiveSettlementRequest = KoreNet.API.Models.ComprehensiveSettlementRequest;
using ApiComprehensiveSettlementResult = KoreNet.API.Models.ComprehensiveSettlementResult;

namespace KoreNet.API.Tests
{
    public class UniversalSettlementPayrollTests
    {
        [Theory]
        [InlineData(null)]
        [InlineData("")]
        [InlineData("SHADOW")]
        [InlineData("DRY_RUN")]
        [InlineData("SANDBOX")]
        public async Task RejectUnverifiedModeBeforeAnyEscrowCall(string? mode)
        {
            var (sut, escrow, orchestrator) = BuildSuccess();
            var request = PayrollRequest();
            request.Mode = mode;
            Assert.IsType<BadRequestObjectResult>(await sut.ExecuteUniversalSettlement(request));
            Assert.Null(escrow.LastRequest);
            Assert.Null(orchestrator.LastRequest);
        }

        [Fact]
        public async Task PayrollSettlement_UsesEscrowIdentityAndUetrForPreSettlement()
        {
            var (sut, escrow, orchestrator) = BuildSuccess();

            var result = await sut.ExecuteUniversalSettlement(PayrollRequest());

            var ok = Assert.IsType<OkObjectResult>(result);
            var payload = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("PRESETTLED_PENDING_DUAL_SIGNOFF_AND_BANK_CREDIT_POSTING", payload);
            Assert.NotNull(escrow.LastRequest);
            Assert.False(escrow.LastRequest!.AutoApproval);
            Assert.False(escrow.LastRequest.PreExecutionChecks.AutoApproved);
            Assert.NotNull(orchestrator.LastRequest);
            Assert.Equal("ESCROW-1", orchestrator.LastRequest!.SettlementId);
            Assert.Equal("UETR-1", orchestrator.LastRequest.Uetr);
            Assert.Equal("EMP-ACCOUNT-1", orchestrator.LastRequest.BeneficiaryAccount);
            Assert.Equal("Employee One", orchestrator.LastRequest.BeneficiaryName);
            Assert.Equal("IVESZAJJ", orchestrator.LastRequest.DebtorAgentBic);
            Assert.Equal("FNBZAJS1", orchestrator.LastRequest.CreditorAgentBic);
        }

        [Fact]
        public async Task PayrollSettlement_WithoutPreSettlementEvidence_IsRejected()
        {
            var (sut, _, _) = BuildSuccess(new ApiComprehensiveSettlementResult
            {
                Success = true,
                Status = "completed"
            });

            var result = await sut.ExecuteUniversalSettlement(PayrollRequest());

            var obj = Assert.IsType<ObjectResult>(result);
            Assert.Equal(502, obj.StatusCode);
            var payload = System.Text.Json.JsonSerializer.Serialize(obj.Value);
            Assert.Contains("PAYROLL_PRESETTLEMENT_REQUIRED", payload);
        }

        private static (UniversalSettlementController Sut, CapturingEscrow Escrow, CapturingOrchestrator Orchestrator) BuildSuccess(
            ApiComprehensiveSettlementResult? settlementResult = null)
        {
            var escrow = new CapturingEscrow();
            var orchestrator = new CapturingOrchestrator();
            settlementResult ??= new ApiComprehensiveSettlementResult
            {
                Success = true,
                Status = "completed",
                BankSideSettlement = new BankSideSettlementInfo
                {
                    PresettlementKind = BankSideOpKinds.Presettlement,
                    PresettlementChannel = "CORE_BANKING",
                    PresettlementPostingId = "POST-001",
                    PresettlementReference = "BANK-REF-001"
                }
            };

            var escrowMock = new Mock<IEscrowSettlementService>();
            escrowMock.Setup(s => s.InitiateEscrowSettlementAsync(It.IsAny<EscrowSettlementRequest>(), It.IsAny<CancellationToken>()))
                .Callback<EscrowSettlementRequest, CancellationToken>((request, _) => escrow.LastRequest = request)
                .ReturnsAsync(new EscrowSettlementResult
                {
                    Success = true,
                    EscrowId = "ESCROW-1",
                    Uetr = "UETR-1",
                    FinalStatus = "INITIATED_AWAITING_BANK_CONFIRMATION"
                });

            var orchestratorMock = new Mock<ISettlementOrchestrator>();
            orchestratorMock.Setup(s => s.ExecuteAsync(It.IsAny<ComprehensiveSettlementRequest>(), It.IsAny<CancellationToken>()))
                .Callback<ComprehensiveSettlementRequest, CancellationToken>((request, _) => orchestrator.LastRequest = request)
                .ReturnsAsync(settlementResult);

            var sut = new UniversalSettlementController(
                NullLogger<UniversalSettlementController>.Instance,
                escrowMock.Object,
                new Mock<IKoreIdService>().Object,
                new Mock<IUniversalLickService>().Object,
                new Mock<IUniversalVisibilityService>().Object,
                orchestratorMock.Object);
            return (sut, escrow, orchestrator);
        }

        private static UniversalSettlementRequest PayrollRequest() => new()
        {
            Mode = "PRODUCTION",
            Amount = 1000m,
            Currency = "ZAR",
            Purpose = "PAYROLL 2026-12 EMP-001",
            Workflow = "FORCED_RELEASE_T0",
            KoreId = "KORE-PAYROLL-2026-12-EMP-001",
            PreExecutionChecks = new PreExecutionChecks
            {
                KycDocId = "KYC-BATCH-001",
                SanctionsScreeningResult = "CLEARED-BATCH-001",
                SourceOfFundsDocId = "SOF-BATCH-001",
                TreasuryBalanceProofId = "TBP-BATCH-001",
                BoardApprovalDocId = "BA-BATCH-001",
                CorrespondentBankConfirmed = true,
                AutoApproved = false
            },
            Beneficiary = new BeneficiaryDetails
            {
                AccountNumber = "EMP-ACCOUNT-1",
                AccountName = "Employee One",
                SwiftCode = "FNBZAJS1"
            },
            OrderingCustomer = new OrderingCustomerDetails
            {
                Swift = "IVESZAJJ"
            }
        };

        private sealed class CapturingEscrow
        {
            public EscrowSettlementRequest? LastRequest { get; set; }
        }

        private sealed class CapturingOrchestrator
        {
            public ApiComprehensiveSettlementRequest? LastRequest { get; set; }
        }
    }
}
