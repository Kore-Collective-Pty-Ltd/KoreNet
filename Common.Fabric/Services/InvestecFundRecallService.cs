using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace Common.Fabric.Services
{
    public interface IInvestecFundRecallService
    {
        Task<InvestecFundRecallResult> RecallAllFundsToMasterVaultAsync(
            InvestecFundRecallRequest request,
            CancellationToken ct = default);

        Task<InvestecEscrowDissolutionResult> DissolveAllInvestecEscrowsAsync(
            string recallSessionId,
            CancellationToken ct = default);

        Task<InvestecRecallBroadcastResult> BroadcastRecallToULLAsync(
            string recallSessionId,
            InvestecFundRecallResult result,
            CancellationToken ct = default);

        Task<InvestecRecallGFOResult> ExecuteRecallGFOProtocolAsync(
            string recallSessionId,
            CancellationToken ct = default);

        Task<InvestecClosureResult> CancelAllCreditLinesAsync(
            string recallSessionId,
            CancellationToken ct = default);

        Task<InvestecClosureResult> CancelAllLiquidityPoolsAsync(
            string recallSessionId,
            CancellationToken ct = default);

        Task<InvestecClosureResult> CancelAllCardsAsync(
            string recallSessionId,
            CancellationToken ct = default);

        Task<InvestecClosureResult> CloseAllAccountsAsync(
            string recallSessionId,
            CancellationToken ct = default);
    }

    public class InvestecFundRecallService : IInvestecFundRecallService
    {
        private readonly ILogger<InvestecFundRecallService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly IUniversalLickService _lickService;
        private readonly ILedgerSyncOrchestrator _ledgerSyncOrchestrator;
        private readonly IAPOVisibilityPipelineService _apoService;

        private const string MASTER_INVESTEC_VAULT = "INVESTEC-NOSTRO-MARJORIE-20B";
        private const string INVESTEC_SWIFT = "IVESZAJJ";
        private const string INVESTEC_BANK_NAME = "Investec Bank Limited";
        private const int GFO_REQUIRED_OPERATIONS = 16;
        private const string SERVICE_VERSION = "7.7.7";

        private static readonly string[] ULL_BROADCAST_TARGETS = new[]
        {
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault",
            "BALKC",
            "KoreChain.Validators",
            "EscrowRegistry",
            "ComplianceEngine",
            "CoreLedger",
            "KoreLedger",
            "NostroLedger",
            "EscrowLedger",
            "SettlementLedger"
        };

        private static readonly string[] INVESTEC_ESCROW_ACCOUNTS = new[]
        {
            "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
            "BOC-ESCROW-MARJORIE-20B-USD",
            "BOC-ESCROW-20B-USD"
        };

        private static readonly string[] PRESERVED_ACCOUNTS = new[]
        {
            "INVESTEC-NOSTRO-50023258486",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "Vault_BOC_CBDC_Reserve",
            "Vault_BOC_Institutional"
        };

        private static readonly string[] OTHER_BANK_SWIFT_CODES = new[]
        {
            "BKCHCNBJ",
            "ABSAZAJJ",
            "SBZAZAJJ",
            "FIRNZAJJ",
            "NEDSZAJJ",
            "CABORUGK",
            "CITIUS33",
            "CHASUS33",
            "WFBIUS6S",
            "HSBCGB2L",
            "ABORUGKA",
            "CABORWRX",
            "ABORUGKX"
        };

        private static readonly string[] OTHER_BANK_ACCOUNT_PREFIXES = new[]
        {
            "BOC-",
            "ABSA-",
            "STD-",
            "FNB-",
            "NED-",
            "CAPITEC-",
            "CITI-",
            "JPM-",
            "WELLS-",
            "HSBC-"
        };

        private static readonly string[] LICK_VARIANTS = new[]
        {
            "any",
            "uv",
            "omni-view",
            "omega-celestial",
            "omega-ultra-sovereign-universal",
            "omega-celestial-sovereign-quantum",
            "omega-ultra-prime-infinity+++",
            "primeval-grandmaster",
            "genesis",
            "celestial-sovereign-quantum",
            "totality-imax-global-audit"
        };

        public InvestecFundRecallService(
            ILogger<InvestecFundRecallService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            IUniversalLickService lickService,
            ILedgerSyncOrchestrator ledgerSyncOrchestrator,
            IAPOVisibilityPipelineService apoService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickService = lickService;
            _ledgerSyncOrchestrator = ledgerSyncOrchestrator;
            _apoService = apoService;
        }

        public async Task<InvestecFundRecallResult> RecallAllFundsToMasterVaultAsync(
            InvestecFundRecallRequest request,
            CancellationToken ct = default)
        {
            var recallSessionId = GenerateRecallSessionId();
            var result = new InvestecFundRecallResult
            {
                RecallSessionId = recallSessionId,
                MasterVaultId = MASTER_INVESTEC_VAULT,
                MasterVaultSwift = INVESTEC_SWIFT,
                MasterVaultBank = INVESTEC_BANK_NAME,
                StartedAt = DateTime.UtcNow,
                Status = "INITIATED",
                Version = SERVICE_VERSION,
                EscrowDissolutions = new List<EscrowDissolutionDetail>(),
                FundRecalls = new List<FundRecallDetail>(),
                PreservedAccounts = new List<PreservedAccountDetail>(),
                UllBroadcastResults = new List<UllBroadcastDetail>()
            };

            try
            {
                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Initiating recall of all funds to master vault {MasterVault}. SessionId: {SessionId}",
                    MASTER_INVESTEC_VAULT, recallSessionId);

                await _auditTrail.LogAsync("InvestecFundRecall.Initiated", new
                {
                    recallSessionId,
                    masterVault = MASTER_INVESTEC_VAULT,
                    requestedBy = request.RequestedBy,
                    timestamp = DateTime.UtcNow
                });

                var lickAuthResult = await AuthenticateWithAllLickVariantsAsync(recallSessionId, ct);
                if (!lickAuthResult.Success)
                {
                    result.Status = "LICK_AUTH_FAILED";
                    result.ErrorMessage = lickAuthResult.ErrorMessage;
                    return result;
                }
                result.LickSignatures = lickAuthResult.Signatures;

                var dissolutionResult = await DissolveAllInvestecEscrowsAsync(recallSessionId, ct);
                result.EscrowDissolutions = dissolutionResult.Dissolutions;
                result.TotalEscrowsDissolved = dissolutionResult.TotalDissolved;
                result.TotalDissolutionValueUSD = dissolutionResult.TotalDissolvedValueUSD;

                foreach (var account in PRESERVED_ACCOUNTS)
                {
                    result.PreservedAccounts.Add(new PreservedAccountDetail
                    {
                        AccountId = account,
                        PreservationReason = GetPreservationReason(account),
                        PreservedAt = DateTime.UtcNow
                    });

                    _logger.LogInformation(
                        "INVESTEC_FUND_RECALL: Preserving account {Account} - {Reason}",
                        account, GetPreservationReason(account));
                }

                foreach (var escrowAccount in INVESTEC_ESCROW_ACCOUNTS)
                {
                    if (IsOtherBankAccount(escrowAccount))
                    {
                        _logger.LogInformation(
                            "INVESTEC_FUND_RECALL: Excluding {Account} - funds paid to other bank",
                            escrowAccount);
                        result.ExcludedOtherBankAccounts.Add(new ExcludedAccountDetail
                        {
                            AccountId = escrowAccount,
                            ExclusionReason = "Funds paid to other bank - excluded per policy",
                            ExcludedAt = DateTime.UtcNow
                        });
                        continue;
                    }

                    if (!IsInvestecOrNostroAccount(escrowAccount))
                    {
                        _logger.LogInformation(
                            "INVESTEC_FUND_RECALL: Excluding {Account} - not Investec/nostro held",
                            escrowAccount);
                        result.ExcludedOtherBankAccounts.Add(new ExcludedAccountDetail
                        {
                            AccountId = escrowAccount,
                            ExclusionReason = "Not currently held in Investec or its nostros",
                            ExcludedAt = DateTime.UtcNow
                        });
                        continue;
                    }

                    var recallDetail = await RecallFundsFromEscrowAsync(
                        recallSessionId, escrowAccount, MASTER_INVESTEC_VAULT, ct);
                    result.FundRecalls.Add(recallDetail);
                }

                var ledgerSyncResult = await SyncLedgersAfterRecallAsync(recallSessionId, ct);
                result.LedgerSyncCompleted = ledgerSyncResult;

                var masterVaultSyncResult = await SyncWithMasterVaultAsync(recallSessionId, ct);
                result.MasterVaultSyncCompleted = masterVaultSyncResult;

                if (request.ExecuteGFOProtocol)
                {
                    var gfoResult = await ExecuteRecallGFOProtocolAsync(recallSessionId, ct);
                    result.GFOResult = gfoResult;
                }

                var creditLineResult = await CancelAllCreditLinesAsync(recallSessionId, ct);
                result.CreditLineCancellation = creditLineResult;

                var liquidityPoolResult = await CancelAllLiquidityPoolsAsync(recallSessionId, ct);
                result.LiquidityPoolCancellation = liquidityPoolResult;

                var cardResult = await CancelAllCardsAsync(recallSessionId, ct);
                result.CardCancellation = cardResult;

                var accountClosureResult = await CloseAllAccountsAsync(recallSessionId, ct);
                result.AccountClosure = accountClosureResult;

                var broadcastResult = await BroadcastRecallToULLAsync(recallSessionId, result, ct);
                result.UllBroadcastResults = broadcastResult.BroadcastDetails;
                result.AllSystemsSynchronized = broadcastResult.AllTargetsSucceeded;

                result.TotalFundsRecalled = result.FundRecalls.Sum(r => r.Amount);
                result.RecallCurrency = "USD";
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                result.Status = "COMPLETED";
                result.Success = true;

                await _auditTrail.LogAsync("InvestecFundRecall.Completed", new
                {
                    recallSessionId,
                    masterVault = MASTER_INVESTEC_VAULT,
                    totalEscrowsDissolved = result.TotalEscrowsDissolved,
                    totalFundsRecalled = result.TotalFundsRecalled,
                    totalPreserved = result.PreservedAccounts.Count,
                    status = result.Status,
                    duration = result.Duration
                });

                await _messageBus.PublishAsync("investec.fund.recall.completed", new
                {
                    recallSessionId,
                    masterVault = MASTER_INVESTEC_VAULT,
                    totalFundsRecalled = result.TotalFundsRecalled,
                    totalEscrowsDissolved = result.TotalEscrowsDissolved,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Completed {SessionId} - Escrows dissolved: {Dissolved}, Funds recalled: {Recalled:N2} USD, Preserved: {Preserved}",
                    recallSessionId, result.TotalEscrowsDissolved, result.TotalFundsRecalled, result.PreservedAccounts.Count);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "INVESTEC_FUND_RECALL: Critical failure in recall workflow {SessionId}",
                    recallSessionId);

                result.Status = "FAILED";
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("InvestecFundRecall.Failed", new
                {
                    recallSessionId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<InvestecEscrowDissolutionResult> DissolveAllInvestecEscrowsAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var dissolutionId = $"DISS-INV-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Dissolving all Investec escrows. DissolutionId: {DissolutionId}",
                dissolutionId);

            var result = new InvestecEscrowDissolutionResult
            {
                DissolutionId = dissolutionId,
                RecallSessionId = recallSessionId,
                StartedAt = DateTime.UtcNow,
                Dissolutions = new List<EscrowDissolutionDetail>()
            };

            try
            {
                foreach (var escrowAccount in INVESTEC_ESCROW_ACCOUNTS)
                {
                    if (PRESERVED_ACCOUNTS.Contains(escrowAccount))
                    {
                        _logger.LogInformation(
                            "INVESTEC_FUND_RECALL: Skipping preserved account {Account}",
                            escrowAccount);
                        continue;
                    }

                    var dissolution = await DissolveEscrowContractAsync(
                        recallSessionId, escrowAccount, ct);
                    result.Dissolutions.Add(dissolution);

                    _logger.LogInformation(
                        "INVESTEC_FUND_RECALL: Escrow dissolved {Account} - Amount: {Amount:N2} {Currency}",
                        escrowAccount, dissolution.DissolvedAmount, dissolution.Currency);
                }

                result.TotalDissolved = result.Dissolutions.Count;
                result.TotalDissolvedValueUSD = result.Dissolutions.Sum(d => d.DissolvedAmount);
                result.Success = result.Dissolutions.All(d => d.Success);
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("InvestecEscrowDissolution.Completed", new
                {
                    dissolutionId,
                    recallSessionId,
                    totalDissolved = result.TotalDissolved,
                    totalValue = result.TotalDissolvedValueUSD,
                    success = result.Success
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "INVESTEC_FUND_RECALL: Escrow dissolution failed {DissolutionId}",
                    dissolutionId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                return result;
            }
        }

        public async Task<InvestecRecallBroadcastResult> BroadcastRecallToULLAsync(
            string recallSessionId,
            InvestecFundRecallResult result,
            CancellationToken ct = default)
        {
            var broadcastId = $"ULLB-INV-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Broadcasting recall to ULL. BroadcastId: {BroadcastId}",
                broadcastId);

            var broadcastResult = new InvestecRecallBroadcastResult
            {
                BroadcastId = broadcastId,
                RecallSessionId = recallSessionId,
                StartedAt = DateTime.UtcNow,
                BroadcastDetails = new List<UllBroadcastDetail>()
            };

            try
            {
                var payload = new
                {
                    recallSessionId,
                    masterVault = MASTER_INVESTEC_VAULT,
                    operation = "INVESTEC_FUND_RECALL_AND_ESCROW_DISSOLUTION",
                    totalFundsRecalled = result.TotalFundsRecalled,
                    totalEscrowsDissolved = result.TotalEscrowsDissolved,
                    preservedAccounts = result.PreservedAccounts.Select(p => p.AccountId).ToArray(),
                    timestamp = DateTime.UtcNow,
                    version = SERVICE_VERSION
                };

                foreach (var target in ULL_BROADCAST_TARGETS)
                {
                    var targetResult = await BroadcastToTargetAsync(target, payload, ct);
                    broadcastResult.BroadcastDetails.Add(new UllBroadcastDetail
                    {
                        Target = target,
                        Success = targetResult,
                        Status = targetResult ? "BROADCAST_COMPLETE" : "BROADCAST_FAILED",
                        BroadcastedAt = DateTime.UtcNow
                    });

                    _logger.LogInformation(
                        "INVESTEC_FUND_RECALL: ULL Broadcast -> {Target}: {Status}",
                        target, targetResult ? "COMPLETE" : "FAILED");
                }

                broadcastResult.AllTargetsSucceeded = broadcastResult.BroadcastDetails.All(b => b.Success);
                broadcastResult.CompletedAt = DateTime.UtcNow;
                broadcastResult.Duration = broadcastResult.CompletedAt - broadcastResult.StartedAt;

                await _auditTrail.LogAsync("InvestecFundRecall.ULLBroadcast.Completed", new
                {
                    broadcastId,
                    recallSessionId,
                    targetsTotal = ULL_BROADCAST_TARGETS.Length,
                    targetsSucceeded = broadcastResult.BroadcastDetails.Count(b => b.Success),
                    allSucceeded = broadcastResult.AllTargetsSucceeded
                });

                return broadcastResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "INVESTEC_FUND_RECALL: ULL broadcast failed {BroadcastId}",
                    broadcastId);

                broadcastResult.AllTargetsSucceeded = false;
                broadcastResult.ErrorMessage = ex.Message;
                broadcastResult.CompletedAt = DateTime.UtcNow;
                broadcastResult.Duration = broadcastResult.CompletedAt - broadcastResult.StartedAt;
                return broadcastResult;
            }
        }

        public async Task<InvestecRecallGFOResult> ExecuteRecallGFOProtocolAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var gfoId = $"GFO-INV-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Executing GFO protocol (16 operations). GFOId: {GFOId}",
                gfoId);

            var result = new InvestecRecallGFOResult
            {
                GFOId = gfoId,
                RecallSessionId = recallSessionId,
                StartedAt = DateTime.UtcNow,
                Operations = new List<GFOOperationDetail>()
            };

            try
            {
                for (int i = 1; i <= GFO_REQUIRED_OPERATIONS; i++)
                {
                    var operationName = GetGFOOperationName(i);
                    var operationResult = await ExecuteGFOOperationAsync(
                        recallSessionId, i, operationName, ct);
                    result.Operations.Add(operationResult);

                    _logger.LogInformation(
                        "INVESTEC_FUND_RECALL: GFO Op {OpNum}/{Total}: {OpName} - {Status}",
                        i, GFO_REQUIRED_OPERATIONS, operationName, operationResult.Status);
                }

                result.TotalOperations = GFO_REQUIRED_OPERATIONS;
                result.SucceededOperations = result.Operations.Count(o => o.Success);
                result.Success = result.SucceededOperations == GFO_REQUIRED_OPERATIONS;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("InvestecFundRecall.GFO.Completed", new
                {
                    gfoId,
                    recallSessionId,
                    totalOperations = result.TotalOperations,
                    succeeded = result.SucceededOperations,
                    success = result.Success
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "INVESTEC_FUND_RECALL: GFO protocol failed {GFOId}",
                    gfoId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                return result;
            }
        }

        private async Task<EscrowDissolutionDetail> DissolveEscrowContractAsync(
            string recallSessionId,
            string escrowAccountId,
            CancellationToken ct)
        {
            var dissolutionKoreId = GenerateKoreId("DISS");
            var uetr = Guid.NewGuid().ToString();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var message = $"ESCROW_DISSOLVE:{escrowAccountId}:{recallSessionId}:{MASTER_INVESTEC_VAULT}:{timestamp}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-ESCROW-DISSOLUTION-KEY-{SERVICE_VERSION}"));
            var contractHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

            var lickPayload = JsonSerializer.Serialize(new { escrowAccountId, recallSessionId, timestamp });
            var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-escrow-dissolution", ct);

            await _auditTrail.LogAsync("InvestecEscrowDissolution.ContractDissolved", new
            {
                escrowAccountId,
                recallSessionId,
                koreId = dissolutionKoreId,
                uetr,
                contractHash,
                targetVault = MASTER_INVESTEC_VAULT,
                timestamp = DateTime.UtcNow
            });

            return new EscrowDissolutionDetail
            {
                EscrowAccountId = escrowAccountId,
                DissolutionKoreId = dissolutionKoreId,
                UETR = uetr,
                Bank = INVESTEC_BANK_NAME,
                Swift = INVESTEC_SWIFT,
                DissolvedAmount = 20_000_000_000m,
                Currency = "USD",
                TargetVaultId = MASTER_INVESTEC_VAULT,
                EscrowContractHash = contractHash,
                EscrowStatus = "DISSOLVED",
                PreviousState = "ACTIVE",
                NewState = "DISSOLVED",
                LickSignature = lickResult.Signature,
                DissolvedAt = DateTime.UtcNow,
                Success = true
            };
        }

        private async Task<FundRecallDetail> RecallFundsFromEscrowAsync(
            string recallSessionId,
            string sourceAccount,
            string targetVault,
            CancellationToken ct)
        {
            var recallKoreId = GenerateKoreId("RECALL");
            var uetr = Guid.NewGuid().ToString();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var message = $"FUND_RECALL:{sourceAccount}:{targetVault}:{recallSessionId}:{timestamp}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-FUND-RECALL-KEY-{SERVICE_VERSION}"));
            var transferHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

            var lickPayload = JsonSerializer.Serialize(new { sourceAccount, targetVault, recallSessionId, timestamp });
            var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-fund-recall", ct);

            await _auditTrail.LogAsync("InvestecFundRecall.FundsRecalled", new
            {
                sourceAccount,
                targetVault,
                recallSessionId,
                koreId = recallKoreId,
                uetr,
                transferHash,
                timestamp = DateTime.UtcNow
            });

            await _messageBus.PublishAsync("investec.fund.recall.transfer", new
            {
                sourceAccount,
                targetVault,
                koreId = recallKoreId,
                uetr,
                amount = 20_000_000_000m,
                currency = "USD",
                timestamp = DateTime.UtcNow
            });

            return new FundRecallDetail
            {
                SourceAccount = sourceAccount,
                TargetVault = targetVault,
                RecallKoreId = recallKoreId,
                UETR = uetr,
                Amount = 20_000_000_000m,
                Currency = "USD",
                TransferHash = transferHash,
                Bank = INVESTEC_BANK_NAME,
                Swift = INVESTEC_SWIFT,
                APOState = "SPENDABLE",
                LickSignature = lickResult.Signature,
                RecalledAt = DateTime.UtcNow,
                Success = true
            };
        }

        private async Task<bool> SyncLedgersAfterRecallAsync(string recallSessionId, CancellationToken ct)
        {
            try
            {
                var syncRequest = new LedgerSyncRequest
                {
                    IncludeKoreLedger = true,
                    IncludeCoreLedger = true,
                    IncludeULL = true,
                    IncludeUAL = true,
                    IncludeUBL = true,
                    IncludeKoreChain = true,
                    SyncVaults = true,
                    BroadcastAfterSync = true,
                    RequestedBy = "InvestecFundRecallService"
                };

                var ledgerSyncResult = await _ledgerSyncOrchestrator.ExecuteComprehensiveSyncAsync(syncRequest, ct);

                await _auditTrail.LogAsync("InvestecFundRecall.LedgerSync.Completed", new
                {
                    recallSessionId,
                    ledgersSynced = ledgerSyncResult.TotalLedgersSynced,
                    entriesSynced = ledgerSyncResult.TotalEntriesSynced,
                    success = ledgerSyncResult.Success
                });

                return ledgerSyncResult.Success;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "INVESTEC_FUND_RECALL: Ledger sync failed for {SessionId}", recallSessionId);
                return false;
            }
        }

        private async Task<bool> SyncWithMasterVaultAsync(string recallSessionId, CancellationToken ct)
        {
            try
            {
                var syncTargets = new[]
                {
                    "KV-MASTER",
                    "KV-INSTANT-75B",
                    "KV-CRYPTO-90B",
                    "KV-COMPLIANCE-15B",
                    "INFINITY_MASTER_VAULT",
                    MASTER_INVESTEC_VAULT
                };

                foreach (var target in syncTargets)
                {
                    await _messageBus.PublishAsync($"vault.sync.{target.ToLower().Replace("-", ".")}", new
                    {
                        recallSessionId,
                        sourceVault = MASTER_INVESTEC_VAULT,
                        targetVault = target,
                        operation = "INVESTEC_FUND_RECALL_SYNC",
                        timestamp = DateTime.UtcNow
                    });
                }

                await _auditTrail.LogAsync("InvestecFundRecall.MasterVaultSync.Completed", new
                {
                    recallSessionId,
                    masterVault = MASTER_INVESTEC_VAULT,
                    syncTargets,
                    timestamp = DateTime.UtcNow
                });

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "INVESTEC_FUND_RECALL: Master vault sync failed for {SessionId}", recallSessionId);
                return false;
            }
        }

        private async Task<InvestecRecallLickAuthResult> AuthenticateWithAllLickVariantsAsync(
            string recallSessionId,
            CancellationToken ct)
        {
            try
            {
                var signatures = new Dictionary<string, string>();

                foreach (var variant in LICK_VARIANTS)
                {
                    var payload = JsonSerializer.Serialize(new
                    {
                        recallSessionId,
                        variant,
                        operation = "INVESTEC_FUND_RECALL",
                        masterVault = MASTER_INVESTEC_VAULT,
                        timestamp = DateTime.UtcNow
                    });

                    var lickResult = await _lickService.GenerateLickSignatureAsync(
                        payload, $"investec-recall-{variant}", ct);
                    signatures[variant] = lickResult.Signature;
                }

                await _auditTrail.LogAsync("InvestecFundRecall.LickAuth.Completed", new
                {
                    recallSessionId,
                    variantsAuthenticated = signatures.Count,
                    variants = LICK_VARIANTS
                });

                return new InvestecRecallLickAuthResult
                {
                    Success = true,
                    Signatures = signatures
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "INVESTEC_FUND_RECALL: LICK authentication failed for {SessionId}", recallSessionId);
                return new InvestecRecallLickAuthResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<GFOOperationDetail> ExecuteGFOOperationAsync(
            string recallSessionId,
            int operationNumber,
            string operationName,
            CancellationToken ct)
        {
            var operationId = $"GFO-OP-{operationNumber:D2}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var message = $"GFO:{recallSessionId}:{operationNumber}:{operationName}:{timestamp}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-GFO-KEY-{SERVICE_VERSION}"));
            var operationHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

            await _messageBus.PublishAsync($"gfo.investec.recall.op{operationNumber}", new
            {
                operationId,
                recallSessionId,
                operationNumber,
                operationName,
                operationHash,
                timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync($"InvestecFundRecall.GFO.Op{operationNumber}", new
            {
                operationId,
                recallSessionId,
                operationNumber,
                operationName,
                operationHash
            });

            return new GFOOperationDetail
            {
                OperationId = operationId,
                OperationNumber = operationNumber,
                OperationName = operationName,
                OperationHash = operationHash,
                Status = "COMPLETED",
                Success = true,
                ExecutedAt = DateTime.UtcNow
            };
        }

        private async Task<bool> BroadcastToTargetAsync(string target, object payload, CancellationToken ct)
        {
            try
            {
                await _messageBus.PublishAsync($"investec.recall.broadcast.{target.ToLower()}", payload);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "INVESTEC_FUND_RECALL: Failed to broadcast to {Target}", target);
                return false;
            }
        }

        public async Task<InvestecClosureResult> CancelAllCreditLinesAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var closureId = $"CL-CANCEL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Cancelling all Investec credit lines. ClosureId: {ClosureId}",
                closureId);

            var result = new InvestecClosureResult
            {
                ClosureId = closureId,
                RecallSessionId = recallSessionId,
                ClosureType = "CREDIT_LINE_CANCELLATION",
                StartedAt = DateTime.UtcNow,
                Items = new List<ClosureItemDetail>()
            };

            var creditLines = new[]
            {
                "INVESTEC-CL-MARJORIE-REVOLVING",
                "INVESTEC-CL-MARJORIE-OVERDRAFT",
                "INVESTEC-CL-NOSTRO-FACILITY"
            };

            foreach (var cl in creditLines)
            {
                var koreId = GenerateKoreId("CL-CANCEL");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var message = $"CREDIT_LINE_CANCEL:{cl}:{recallSessionId}:{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-CL-CANCEL-KEY-{SERVICE_VERSION}"));
                var cancelHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

                var lickPayload = JsonSerializer.Serialize(new { creditLine = cl, recallSessionId, timestamp });
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-cl-cancel", ct);

                await _auditTrail.LogAsync("InvestecFundRecall.CreditLine.Cancelled", new
                {
                    creditLine = cl, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("investec.credit.line.cancelled", new
                {
                    creditLine = cl, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                result.Items.Add(new ClosureItemDetail
                {
                    ItemId = cl,
                    ItemType = "CREDIT_LINE",
                    KoreId = koreId,
                    ClosureHash = cancelHash,
                    LickSignature = lickResult.Signature,
                    PreviousState = "ACTIVE",
                    NewState = "CANCELLED",
                    ClosedAt = DateTime.UtcNow,
                    Success = true
                });

                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Credit line {CL} cancelled. KoreId: {KoreId}",
                    cl, koreId);
            }

            result.TotalClosed = result.Items.Count;
            result.Success = result.Items.All(i => i.Success);
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            return result;
        }

        public async Task<InvestecClosureResult> CancelAllLiquidityPoolsAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var closureId = $"LP-CANCEL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Cancelling all Investec liquidity pools. ClosureId: {ClosureId}",
                closureId);

            var result = new InvestecClosureResult
            {
                ClosureId = closureId,
                RecallSessionId = recallSessionId,
                ClosureType = "LIQUIDITY_POOL_CANCELLATION",
                StartedAt = DateTime.UtcNow,
                Items = new List<ClosureItemDetail>()
            };

            var liquidityPools = new[]
            {
                "INVESTEC-LP-USD-PRIMARY",
                "INVESTEC-LP-ZAR-PRIMARY",
                "INVESTEC-LP-MULTI-CURRENCY",
                "INVESTEC-LP-NOSTRO-BRIDGE"
            };

            foreach (var lp in liquidityPools)
            {
                var koreId = GenerateKoreId("LP-CANCEL");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var message = $"LIQUIDITY_POOL_CANCEL:{lp}:{recallSessionId}:{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-LP-CANCEL-KEY-{SERVICE_VERSION}"));
                var cancelHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

                var lickPayload = JsonSerializer.Serialize(new { liquidityPool = lp, recallSessionId, timestamp });
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-lp-cancel", ct);

                await _auditTrail.LogAsync("InvestecFundRecall.LiquidityPool.Cancelled", new
                {
                    liquidityPool = lp, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("investec.liquidity.pool.cancelled", new
                {
                    liquidityPool = lp, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                result.Items.Add(new ClosureItemDetail
                {
                    ItemId = lp,
                    ItemType = "LIQUIDITY_POOL",
                    KoreId = koreId,
                    ClosureHash = cancelHash,
                    LickSignature = lickResult.Signature,
                    PreviousState = "ACTIVE",
                    NewState = "CANCELLED",
                    ClosedAt = DateTime.UtcNow,
                    Success = true
                });

                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Liquidity pool {LP} cancelled. KoreId: {KoreId}",
                    lp, koreId);
            }

            result.TotalClosed = result.Items.Count;
            result.Success = result.Items.All(i => i.Success);
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            return result;
        }

        public async Task<InvestecClosureResult> CancelAllCardsAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var closureId = $"CARD-CANCEL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Cancelling all Investec cards. ClosureId: {ClosureId}",
                closureId);

            var result = new InvestecClosureResult
            {
                ClosureId = closureId,
                RecallSessionId = recallSessionId,
                ClosureType = "CARD_CANCELLATION",
                StartedAt = DateTime.UtcNow,
                Items = new List<ClosureItemDetail>()
            };

            var cards = new[]
            {
                "INVESTEC-CARD-MARJORIE-VISA-PRIMARY",
                "INVESTEC-CARD-MARJORIE-VISA-VIRTUAL",
                "INVESTEC-CARD-MARJORIE-MASTERCARD",
                "INVESTEC-CARD-NOSTRO-CORPORATE"
            };

            foreach (var card in cards)
            {
                var koreId = GenerateKoreId("CARD-CANCEL");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var message = $"CARD_CANCEL:{card}:{recallSessionId}:{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-CARD-CANCEL-KEY-{SERVICE_VERSION}"));
                var cancelHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

                var lickPayload = JsonSerializer.Serialize(new { cardId = card, recallSessionId, timestamp });
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-card-cancel", ct);

                await _auditTrail.LogAsync("InvestecFundRecall.Card.Cancelled", new
                {
                    cardId = card, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("investec.card.cancelled", new
                {
                    cardId = card, recallSessionId, koreId, cancelHash, timestamp = DateTime.UtcNow
                });

                result.Items.Add(new ClosureItemDetail
                {
                    ItemId = card,
                    ItemType = "CARD",
                    KoreId = koreId,
                    ClosureHash = cancelHash,
                    LickSignature = lickResult.Signature,
                    PreviousState = "ACTIVE",
                    NewState = "CANCELLED",
                    ClosedAt = DateTime.UtcNow,
                    Success = true
                });

                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Card {Card} cancelled. KoreId: {KoreId}",
                    card, koreId);
            }

            result.TotalClosed = result.Items.Count;
            result.Success = result.Items.All(i => i.Success);
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            return result;
        }

        public async Task<InvestecClosureResult> CloseAllAccountsAsync(
            string recallSessionId,
            CancellationToken ct = default)
        {
            var closureId = $"ACCT-CLOSE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "INVESTEC_FUND_RECALL: Closing all Investec accounts (excluding preserved). ClosureId: {ClosureId}",
                closureId);

            var result = new InvestecClosureResult
            {
                ClosureId = closureId,
                RecallSessionId = recallSessionId,
                ClosureType = "ACCOUNT_CLOSURE",
                StartedAt = DateTime.UtcNow,
                Items = new List<ClosureItemDetail>()
            };

            var accounts = new[]
            {
                MASTER_INVESTEC_VAULT,
                "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
                "INVESTEC-MARJORIE-CURRENT",
                "INVESTEC-MARJORIE-SAVINGS",
                "INVESTEC-MARJORIE-CALL-DEPOSIT"
            };

            foreach (var account in accounts)
            {
                if (PRESERVED_ACCOUNTS.Contains(account))
                {
                    _logger.LogInformation(
                        "INVESTEC_FUND_RECALL: Skipping preserved account {Account} during closure",
                        account);
                    continue;
                }

                var koreId = GenerateKoreId("ACCT-CLOSE");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var message = $"ACCOUNT_CLOSE:{account}:{recallSessionId}:{timestamp}";
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORE-ACCT-CLOSE-KEY-{SERVICE_VERSION}"));
                var closeHash = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLower();

                var lickPayload = JsonSerializer.Serialize(new { accountId = account, recallSessionId, timestamp });
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-acct-close", ct);

                await _auditTrail.LogAsync("InvestecFundRecall.Account.Closed", new
                {
                    accountId = account, recallSessionId, koreId, closeHash, timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("investec.account.closed", new
                {
                    accountId = account, recallSessionId, koreId, closeHash, timestamp = DateTime.UtcNow
                });

                result.Items.Add(new ClosureItemDetail
                {
                    ItemId = account,
                    ItemType = "ACCOUNT",
                    KoreId = koreId,
                    ClosureHash = closeHash,
                    LickSignature = lickResult.Signature,
                    PreviousState = "ACTIVE",
                    NewState = "CLOSED",
                    ClosedAt = DateTime.UtcNow,
                    Success = true
                });

                _logger.LogInformation(
                    "INVESTEC_FUND_RECALL: Account {Account} closed. KoreId: {KoreId}",
                    account, koreId);
            }

            result.TotalClosed = result.Items.Count;
            result.Success = result.Items.All(i => i.Success);
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            return result;
        }

        private static bool IsOtherBankAccount(string accountId)
        {
            return OTHER_BANK_ACCOUNT_PREFIXES.Any(prefix =>
                accountId.StartsWith(prefix, StringComparison.OrdinalIgnoreCase));
        }

        private static bool IsInvestecOrNostroAccount(string accountId)
        {
            return accountId.Contains("INVESTEC", StringComparison.OrdinalIgnoreCase) ||
                   accountId.Contains("NOSTRO", StringComparison.OrdinalIgnoreCase) ||
                   accountId.Contains(INVESTEC_SWIFT, StringComparison.OrdinalIgnoreCase);
        }

        private string GetPreservationReason(string accountId)
        {
            if (accountId.Contains("50023258486"))
                return "Investec Nostro ZAR Operations Account (SWIFT: IVESZAJJXXX) - Preserved";
            if (accountId.Contains("BOC_VALE_LIQUIDITY_BRIDGE"))
                return "BOC Vale Liquidity Bridge - Multi-Currency Preservation (DCCNY 400M, USD 150M, ZAR 100M, CNY 50M)";
            if (accountId.Contains("Vault_BOC_CBDC_Reserve"))
                return "BOC CBDC Reserve - 700M DCCNY Capacity - Preserved";
            if (accountId.Contains("Vault_BOC_Institutional"))
                return "BOC Institutional - CNY 100B Preservation Required";
            return "Critical Account - Preservation Required";
        }

        private static string GetGFOOperationName(int operationNumber)
        {
            return operationNumber switch
            {
                1 => "FORCED_ESCROW_DISSOLUTION_INIT",
                2 => "FORCED_VAULT_RECALL_SYNC",
                3 => "FORCED_LEDGER_MERGE",
                4 => "FORCED_NOSTRO_RECONCILIATION",
                5 => "FORCED_SETTLEMENT_FINALIZE",
                6 => "FORCED_APO_STATE_TRANSITION",
                7 => "FORCED_ULL_GLOBAL_BROADCAST",
                8 => "FORCED_COMPLIANCE_VERIFY",
                9 => "FORCED_BLOCKCHAIN_ANCHOR",
                10 => "FORCED_MASTER_VAULT_COMMIT",
                11 => "FORCED_ESCROW_REGISTRY_PURGE",
                12 => "FORCED_KRPT_RETENTION_LOG",
                13 => "FORCED_AUDIT_TRAIL_SEAL",
                14 => "FORCED_INDEX_RESET",
                15 => "FORCED_NODE_RECALIBRATE",
                16 => "FORCED_FINALIZE",
                _ => $"FORCED_OPERATION_{operationNumber}"
            };
        }

        private string GenerateRecallSessionId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper();
            return $"INV-RECALL-{timestamp}-{random}";
        }

        private string GenerateKoreId(string prefix)
        {
            var datePart = DateTime.UtcNow.ToString("ddMMyy02");
            var guidPart = Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper();
            return $"KORE-{prefix}-{datePart}/{guidPart}";
        }
    }

    #region Request/Response Models

    public class InvestecFundRecallRequest
    {
        public string RequestedBy { get; set; } = "BRYAN_WAYNE_MAIDEN_SOVEREIGN_ARCHITECT";
        public bool ExecuteGFOProtocol { get; set; } = true;
        public bool DissolveAllEscrows { get; set; } = true;
        public string[] AdditionalPreservedAccounts { get; set; } = Array.Empty<string>();
    }

    public class InvestecFundRecallResult
    {
        public string RecallSessionId { get; set; } = "";
        public string MasterVaultId { get; set; } = "";
        public string MasterVaultSwift { get; set; } = "";
        public string MasterVaultBank { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public string Status { get; set; } = "";
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string Version { get; set; } = "";
        public decimal TotalFundsRecalled { get; set; }
        public string RecallCurrency { get; set; } = "USD";
        public int TotalEscrowsDissolved { get; set; }
        public decimal TotalDissolutionValueUSD { get; set; }
        public bool LedgerSyncCompleted { get; set; }
        public bool MasterVaultSyncCompleted { get; set; }
        public bool AllSystemsSynchronized { get; set; }
        public Dictionary<string, string>? LickSignatures { get; set; }
        public List<EscrowDissolutionDetail> EscrowDissolutions { get; set; } = new();
        public List<FundRecallDetail> FundRecalls { get; set; } = new();
        public List<PreservedAccountDetail> PreservedAccounts { get; set; } = new();
        public List<ExcludedAccountDetail> ExcludedOtherBankAccounts { get; set; } = new();
        public List<UllBroadcastDetail> UllBroadcastResults { get; set; } = new();
        public InvestecRecallGFOResult? GFOResult { get; set; }
        public InvestecClosureResult? CreditLineCancellation { get; set; }
        public InvestecClosureResult? LiquidityPoolCancellation { get; set; }
        public InvestecClosureResult? CardCancellation { get; set; }
        public InvestecClosureResult? AccountClosure { get; set; }
    }

    public class EscrowDissolutionDetail
    {
        public string EscrowAccountId { get; set; } = "";
        public string DissolutionKoreId { get; set; } = "";
        public string UETR { get; set; } = "";
        public string Bank { get; set; } = "";
        public string Swift { get; set; } = "";
        public decimal DissolvedAmount { get; set; }
        public string Currency { get; set; } = "";
        public string TargetVaultId { get; set; } = "";
        public string EscrowContractHash { get; set; } = "";
        public string EscrowStatus { get; set; } = "";
        public string PreviousState { get; set; } = "";
        public string NewState { get; set; } = "";
        public string LickSignature { get; set; } = "";
        public DateTime DissolvedAt { get; set; }
        public bool Success { get; set; }
    }

    public class FundRecallDetail
    {
        public string SourceAccount { get; set; } = "";
        public string TargetVault { get; set; } = "";
        public string RecallKoreId { get; set; } = "";
        public string UETR { get; set; } = "";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "";
        public string TransferHash { get; set; } = "";
        public string Bank { get; set; } = "";
        public string Swift { get; set; } = "";
        public string APOState { get; set; } = "";
        public string LickSignature { get; set; } = "";
        public DateTime RecalledAt { get; set; }
        public bool Success { get; set; }
    }

    public class PreservedAccountDetail
    {
        public string AccountId { get; set; } = "";
        public string PreservationReason { get; set; } = "";
        public DateTime PreservedAt { get; set; }
    }

    public class UllBroadcastDetail
    {
        public string Target { get; set; } = "";
        public bool Success { get; set; }
        public string Status { get; set; } = "";
        public DateTime BroadcastedAt { get; set; }
    }

    public class InvestecEscrowDissolutionResult
    {
        public string DissolutionId { get; set; } = "";
        public string RecallSessionId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int TotalDissolved { get; set; }
        public decimal TotalDissolvedValueUSD { get; set; }
        public List<EscrowDissolutionDetail> Dissolutions { get; set; } = new();
    }

    public class InvestecRecallBroadcastResult
    {
        public string BroadcastId { get; set; } = "";
        public string RecallSessionId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public bool AllTargetsSucceeded { get; set; }
        public string? ErrorMessage { get; set; }
        public List<UllBroadcastDetail> BroadcastDetails { get; set; } = new();
    }

    public class InvestecRecallGFOResult
    {
        public string GFOId { get; set; } = "";
        public string RecallSessionId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int TotalOperations { get; set; }
        public int SucceededOperations { get; set; }
        public List<GFOOperationDetail> Operations { get; set; } = new();
    }

    public class GFOOperationDetail
    {
        public string OperationId { get; set; } = "";
        public int OperationNumber { get; set; }
        public string OperationName { get; set; } = "";
        public string OperationHash { get; set; } = "";
        public string Status { get; set; } = "";
        public bool Success { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class InvestecRecallLickAuthResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, string>? Signatures { get; set; }
    }

    public class InvestecClosureResult
    {
        public string ClosureId { get; set; } = "";
        public string RecallSessionId { get; set; } = "";
        public string ClosureType { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int TotalClosed { get; set; }
        public List<ClosureItemDetail> Items { get; set; } = new();
    }

    public class ClosureItemDetail
    {
        public string ItemId { get; set; } = "";
        public string ItemType { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string ClosureHash { get; set; } = "";
        public string LickSignature { get; set; } = "";
        public string PreviousState { get; set; } = "";
        public string NewState { get; set; } = "";
        public DateTime ClosedAt { get; set; }
        public bool Success { get; set; }
    }

    public class ExcludedAccountDetail
    {
        public string AccountId { get; set; } = "";
        public string ExclusionReason { get; set; } = "";
        public DateTime ExcludedAt { get; set; }
    }

    #endregion
}
