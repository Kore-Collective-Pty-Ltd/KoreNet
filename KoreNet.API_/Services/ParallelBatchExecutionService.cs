using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services;
using Common.Fabric.Services.UnifiedAccount;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using KoreNet.API.Helpers;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Real parallel batch execution engine backing /api/parallel10 and /api/parallel
    /// (Parallel30ExecutionController). Every item is executed through the same
    /// production services the single-shot endpoints use — FabricDbContext persistence,
    /// treasury transfer queueing, unified-account linking, vault pairing and the
    /// universal visibility fabric — with one DI scope (and therefore one
    /// FabricDbContext) per item so parallel work never shares an EF context.
    /// </summary>
    public interface IParallelBatchExecutionService
    {
        Task<ParallelBatchResult> RunTreasuryLinkBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelTreasuryLinkItem> items, string actor,
            CancellationToken ct = default);

        Task<ParallelBatchResult> RunVaultPairBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelVaultPairItem> items, string actor,
            CancellationToken ct = default);

        Task<ParallelBatchResult> RunTransferBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelTransferItem> items, string actor,
            CancellationToken ct = default);

        Task<ParallelBatchResult> RunVisibilitySyncBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelVisibilitySyncItem> items, string actor,
            CancellationToken ct = default);

        Task<ParallelOrchestrationBatchResult> RunOrchestrationBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelOrchestrationItem> items, string actor,
            CancellationToken ct = default);

        Task<ParallelBatchResult> RunDeploymentBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelDeploymentItem> items, string actor,
            CancellationToken ct = default);
    }

    public sealed class ParallelBatchExecutionService : IParallelBatchExecutionService
    {
        /// <summary>Hard ceiling on items per batch regardless of requested parallelism.</summary>
        public const int MaxItemsPerBatch = 500;

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly IConfiguration _configuration;
        private readonly ILogger<ParallelBatchExecutionService> _logger;

        public ParallelBatchExecutionService(
            IServiceScopeFactory scopeFactory,
            IConfiguration configuration,
            ILogger<ParallelBatchExecutionService> logger)
        {
            _scopeFactory = scopeFactory;
            _configuration = configuration;
            _logger = logger;
        }

        // ────────────────────────────────────────────────────────────────────
        // Public batch entry points
        // ────────────────────────────────────────────────────────────────────

        public Task<ParallelBatchResult> RunTreasuryLinkBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelTreasuryLinkItem> items, string actor,
            CancellationToken ct = default) =>
            ExecuteBatchAsync(surface, "TREASURY_LINK", maxParallelism, items, actor,
                LinkTreasuryAccountAsync, ct);

        public Task<ParallelBatchResult> RunVaultPairBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelVaultPairItem> items, string actor,
            CancellationToken ct = default) =>
            ExecuteBatchAsync(surface, "VAULT_PAIR", maxParallelism, items, actor,
                PairVaultAccountAsync, ct);

        public Task<ParallelBatchResult> RunTransferBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelTransferItem> items, string actor,
            CancellationToken ct = default) =>
            ExecuteBatchAsync(surface, "TRANSFER", maxParallelism, items, actor,
                QueueTransferAsync, ct);

        public Task<ParallelBatchResult> RunVisibilitySyncBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelVisibilitySyncItem> items, string actor,
            CancellationToken ct = default) =>
            ExecuteBatchAsync(surface, "VISIBILITY_SYNC", maxParallelism, items, actor,
                SyncVisibilityAsync, ct);

        public async Task<ParallelOrchestrationBatchResult> RunOrchestrationBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelOrchestrationItem> items, string actor,
            CancellationToken ct = default)
        {
            var batchId = NewBatchId(surface, "ORCHESTRATE");
            var capped = items.Take(MaxItemsPerBatch).ToList();
            var parallelism = ClampParallelism(maxParallelism);
            var results = new ConcurrentBag<ParallelOrchestrationItemResult>();
            var semaphore = new SemaphoreSlim(parallelism);
            var start = DateTime.UtcNow;

            var tasks = capped.Select(async (item, index) =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    using var scope = _scopeFactory.CreateScope();
                    var r = await RunOrchestrationItemAsync(
                        scope.ServiceProvider, surface, batchId, index, item, actor, ct);
                    results.Add(r);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[PARALLEL-BATCH] orchestration item {Index} failed", index);
                    results.Add(FailedOrchestration(surface, item, batchId, index, ex.Message));
                }
                finally { semaphore.Release(); }
            });

            await Task.WhenAll(tasks);
            var end = DateTime.UtcNow;

            await WriteBatchAuditAsync(surface, batchId, "ORCHESTRATE", capped.Count,
                results.Count(r => r.Success), results.Count(r => !r.Success), actor);

            var ordered = results.OrderBy(r => r.ItemIndex).ToList();
            return new ParallelOrchestrationBatchResult
            {
                BatchId = batchId,
                OperationType = "ORCHESTRATION",
                Surface = surface,
                TotalItems = capped.Count,
                Succeeded = ordered.Count(r => r.Success),
                Failed = ordered.Count(r => !r.Success),
                Parallelism = parallelism,
                MaxItemsPerBatch = MaxItemsPerBatch,
                ExecutionTimeMs = (end - start).TotalMilliseconds,
                Results = ordered,
                Timestamp = DateTime.UtcNow,
            };
        }

        public Task<ParallelBatchResult> RunDeploymentBatchAsync(
            string surface, int maxParallelism,
            IReadOnlyList<ParallelDeploymentItem> items, string actor,
            CancellationToken ct = default) =>
            ExecuteBatchAsync(surface, "DEPLOYMENT", maxParallelism, items, actor,
                DeployItemAsync, ct);

        // ────────────────────────────────────────────────────────────────────
        // Generic batch runner — one DI scope per item
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelBatchResult> ExecuteBatchAsync<TItem>(
            string surface, string operationType, int requestedParallelism,
            IReadOnlyList<TItem> items, string actor,
            Func<IServiceProvider, string, string, int, TItem, string, CancellationToken, Task<ParallelItemResult>> handler,
            CancellationToken ct)
        {
            var batchId = NewBatchId(surface, operationType);
            var capped = items.Take(MaxItemsPerBatch).ToList();
            var parallelism = ClampParallelism(requestedParallelism);
            var results = new ConcurrentBag<ParallelItemResult>();
            var semaphore = new SemaphoreSlim(parallelism);
            var start = DateTime.UtcNow;

            var tasks = capped.Select(async (item, index) =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    using var scope = _scopeFactory.CreateScope();
                    var r = await handler(scope.ServiceProvider, surface, batchId, index, item, actor, ct);
                    results.Add(r);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[PARALLEL-BATCH] {Op} item {Index} failed", operationType, index);
                    results.Add(new ParallelItemResult
                    {
                        ItemId = ItemKey(item),
                        OperationId = string.Empty,
                        Status = "FAILED",
                        Success = false,
                        Error = ex.Message,
                        CompletedAt = DateTime.UtcNow,
                    });
                }
                finally { semaphore.Release(); }
            });

            await Task.WhenAll(tasks);
            var end = DateTime.UtcNow;

            await WriteBatchAuditAsync(surface, batchId, operationType, capped.Count,
                results.Count(r => r.Success), results.Count(r => !r.Success), actor);

            var ordered = results.OrderBy(r => r.CompletedAt).ToList();
            return new ParallelBatchResult
            {
                BatchId = batchId,
                OperationType = operationType,
                Surface = surface,
                TotalItems = capped.Count,
                Succeeded = ordered.Count(r => r.Success),
                Failed = ordered.Count(r => !r.Success),
                Parallelism = parallelism,
                MaxItemsPerBatch = MaxItemsPerBatch,
                ExecutionTimeMs = (end - start).TotalMilliseconds,
                Results = ordered,
                Timestamp = DateTime.UtcNow,
            };
        }

        private static string NewBatchId(string surface, string op) =>
            $"BATCH-{surface.ToUpperInvariant()}-{op}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}";

        private static int ClampParallelism(int requested) =>
            Math.Max(1, Math.Min(requested <= 0 ? 10 : requested, 40));

        private static string ItemKey<TItem>(TItem item) => item switch
        {
            ParallelTreasuryLinkItem t => t.AccountNumber,
            ParallelVaultPairItem v => v.AccountNumber,
            ParallelTransferItem x => x.Reference,
            ParallelVisibilitySyncItem s => s.AccountId ?? s.VaultId,
            ParallelDeploymentItem d => d.ServiceName,
            _ => item?.ToString() ?? string.Empty,
        };

        private async Task WriteBatchAuditAsync(
            string surface, string batchId, string operationType,
            int total, int succeeded, int failed, string actor)
        {
            try
            {
                using var scope = _scopeFactory.CreateScope();
                var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
                SovereignPersistenceHelper.AddAuditEvent(
                    db,
                    $"PARALLEL_{operationType}_BATCH",
                    batchId,
                    surface,
                    "BATCH_COMPLETE",
                    new
                    {
                        batchId,
                        operationType,
                        surface,
                        totalItems = total,
                        succeeded,
                        failed,
                    },
                    actor);
                await db.SaveChangesAsync(CancellationToken.None);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PARALLEL-BATCH] failed to persist batch audit for {BatchId}", batchId);
            }
        }

        // ────────────────────────────────────────────────────────────────────
        // TREASURY LINK — persists LinkedBankAccountEntity via ILinkedBankAccountStore
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelItemResult> LinkTreasuryAccountAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelTreasuryLinkItem item, string actor, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(item.AccountNumber))
                return ItemFail(item.AccountNumber, "AccountNumber is required");
            if (string.IsNullOrWhiteSpace(item.AccountHolder))
                return ItemFail(item.AccountNumber, "AccountHolder is required");
            if (string.IsNullOrWhiteSpace(item.BankName))
                return ItemFail(item.AccountNumber, "BankName is required");
            // SwiftCode is optional: LinkedBankAccountEntity permits an empty value and
            // orchestration workflows may legitimately onboard accounts where the BIC is
            // resolved downstream. The value is persisted verbatim and audited.
            if (string.IsNullOrWhiteSpace(item.VaultId))
                return ItemFail(item.AccountNumber,
                    "VaultId is required — a treasury link binds a bank account to a KoreNet vault");

            var db = sp.GetRequiredService<FabricDbContext>();
            var store = sp.GetRequiredService<ILinkedBankAccountStore>();

            var vault = await db.Vaults.AsNoTracking()
                .FirstOrDefaultAsync(v => v.Id == item.VaultId, ct);
            if (vault is null)
                return ItemFail(item.AccountNumber, $"Vault '{item.VaultId}' not found");

            var koreId = !string.IsNullOrWhiteSpace(item.KoreId)
                ? item.KoreId
                : vault.OwnerId;
            if (string.IsNullOrWhiteSpace(koreId))
                return ItemFail(item.AccountNumber,
                    $"KoreId could not be resolved for vault '{item.VaultId}' (no OwnerId on vault record)");

            var existing = await store.GetByVaultIdAsync(item.VaultId, ct);
            if (existing is not null)
            {
                var same = string.Equals(existing.AccountNumber, item.AccountNumber, StringComparison.Ordinal)
                    && (string.IsNullOrWhiteSpace(item.SwiftCode)
                        || string.Equals(existing.SwiftCode, item.SwiftCode, StringComparison.OrdinalIgnoreCase));
                if (!same)
                    return ItemFail(item.AccountNumber,
                        $"Vault '{item.VaultId}' is already linked to a different bank account");
                return ItemOk(item.AccountNumber, existing.Id, "LINKED",
                    $"Vault already linked to this account (idempotent)");
            }

            var role = Enum.TryParse<AccountRole>(item.Role, true, out var parsedRole)
                ? parsedRole
                : AccountRole.Treasury;

            var linkId = await store.CreateAsync(new LinkedBankAccountEntry
            {
                VaultId = item.VaultId,
                KoreId = koreId,
                Role = role,
                AccountName = item.AccountHolder,
                BankName = item.BankName,
                SwiftCode = item.SwiftCode ?? string.Empty,
                AccountNumber = item.AccountNumber,
                Currency = string.IsNullOrWhiteSpace(item.Currency) ? "ZAR" : item.Currency,
                Jurisdiction = item.Jurisdiction ?? string.Empty,
                LinkedAt = DateTime.UtcNow,
                LinkedBy = actor,
            }, ct);

            SovereignPersistenceHelper.AddAuditEvent(
                db, "PARALLEL_TREASURY_LINK", linkId, "LINKED_BANK_ACCOUNT", "LINK",
                new
                {
                    batchId, surface, index,
                    vaultId = item.VaultId,
                    koreId,
                    accountNumber = item.AccountNumber,
                    bankName = item.BankName,
                    swiftCode = item.SwiftCode,
                    currency = item.Currency,
                    branchCode = item.BranchCode,
                },
                actor);
            await db.SaveChangesAsync(ct);

            return ItemOk(item.AccountNumber, linkId, "LINKED");
        }

        // ────────────────────────────────────────────────────────────────────
        // VAULT PAIR — persists BankAccountPairing via IBankAccountPairingRepository
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelItemResult> PairVaultAccountAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelVaultPairItem item, string actor, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(item.VaultId))
                return ItemFail(item.AccountNumber, "VaultId is required");
            if (string.IsNullOrWhiteSpace(item.AccountNumber))
                return ItemFail(item.VaultId, "AccountNumber is required");
            if (string.IsNullOrWhiteSpace(item.BankName))
                return ItemFail(item.AccountNumber, "BankName is required");

            var db = sp.GetRequiredService<FabricDbContext>();
            var repo = sp.GetRequiredService<IBankAccountPairingRepository>();

            var vaultExists = await db.Vaults.AsNoTracking()
                .AnyAsync(v => v.Id == item.VaultId, ct);
            if (!vaultExists)
                return ItemFail(item.AccountNumber, $"Vault '{item.VaultId}' not found");

            var existing = await repo.GetByVaultIdAsync(item.VaultId);
            if (existing is not null)
            {
                var same = string.Equals(existing.AccountNumber, item.AccountNumber, StringComparison.Ordinal)
                    && string.Equals(existing.SwiftCode, item.SwiftCode ?? string.Empty, StringComparison.OrdinalIgnoreCase);
                if (!same)
                    return ItemFail(item.AccountNumber,
                        $"Vault '{item.VaultId}' is already paired to a different bank account");
                return ItemOk(item.AccountNumber, existing.Id, "PAIRED",
                    "Vault already paired to this account (idempotent)");
            }

            var jurisdiction = JurisdictionType.SARB;
            if (!string.IsNullOrWhiteSpace(item.Jurisdiction)
                && !Enum.TryParse<JurisdictionType>(item.Jurisdiction, true, out jurisdiction))
            {
                return ItemFail(item.AccountNumber,
                    $"Unknown jurisdiction '{item.Jurisdiction}'");
            }

            var pairing = new BankAccountPairing
            {
                Id = $"PAIR-{surface.ToUpperInvariant()}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}",
                VaultId = item.VaultId,
                BankName = item.BankName,
                SwiftCode = item.SwiftCode ?? string.Empty,
                AccountNumber = item.AccountNumber,
                // AccountHolder is carried in the audit event; BankAccountPairing
                // has no holder column — AuthorizedSigners is not repurposed for it.
                Jurisdiction = jurisdiction,
                IsActive = true,
                BankAccepted = false, // internal provisioning is not bank acceptance
                CreatedAt = DateTime.UtcNow,
                LastModified = DateTime.UtcNow,
            };
            var created = await repo.CreateAsync(pairing);

            SovereignPersistenceHelper.AddAuditEvent(
                db, "PARALLEL_VAULT_PAIR", created.Id, "BANK_ACCOUNT_PAIRING", "PAIR",
                new
                {
                    batchId, surface, index,
                    vaultId = item.VaultId,
                    accountNumber = item.AccountNumber,
                    accountHolder = item.AccountHolder,
                    bankName = item.BankName,
                    swiftCode = item.SwiftCode,
                    bankAccepted = false,
                },
                actor);
            await db.SaveChangesAsync(ct);

            return ItemOk(item.AccountNumber, created.Id, "PAIRED");
        }

        // ────────────────────────────────────────────────────────────────────
        // TRANSFER — queues a real TreasuryTransfer via ITreasuryTransferService
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelItemResult> QueueTransferAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelTransferItem item, string actor, CancellationToken ct)
        {
            if (item.Amount <= 0)
                return ItemFail(item.Reference, "Amount must be greater than zero");
            if (string.IsNullOrWhiteSpace(item.SourceAccountNumber))
                return ItemFail(item.Reference, "SourceAccountNumber is required");
            if (string.IsNullOrWhiteSpace(item.DestinationAccountNumber))
                return ItemFail(item.Reference, "DestinationAccountNumber is required");
            if (string.IsNullOrWhiteSpace(item.Currency))
                return ItemFail(item.Reference, "Currency is required");

            var db = sp.GetRequiredService<FabricDbContext>();
            var transfers = sp.GetRequiredService<ITreasuryTransferService>();
            var recipients = sp.GetRequiredService<ITreasuryRecipientService>();

            // Resolve the funding vault: explicit SourceVaultId wins; otherwise the
            // linked-bank-account row that carries the source account number.
            string? fromVaultId = item.SourceVaultId;
            if (string.IsNullOrWhiteSpace(fromVaultId))
            {
                fromVaultId = await db.LinkedBankAccounts.AsNoTracking()
                    .Where(a => a.AccountNumber == item.SourceAccountNumber)
                    .OrderByDescending(a => a.LinkedAt)
                    .Select(a => a.VaultId)
                    .FirstOrDefaultAsync(ct);
            }
            if (string.IsNullOrWhiteSpace(fromVaultId))
                return ItemFail(item.Reference,
                    $"Source vault could not be resolved for account '{item.SourceAccountNumber}' — supply SourceVaultId or link the account first");

            // Resolve the beneficiary: explicit RecipientCode (validated against the
            // active-recipient registry), else the registered treasury recipient whose
            // external reference — or AccountIdentifier — is the destination account.
            string? recipientCode = null;
            if (!string.IsNullOrWhiteSpace(item.RecipientCode))
            {
                var byCode = await recipients.GetRecipientByCodeAsync(item.RecipientCode);
                if (byCode is not null && string.Equals(byCode.Status, "active", StringComparison.OrdinalIgnoreCase))
                    recipientCode = byCode.RecipientCode;
            }
            else
            {
                var byRef = await recipients.GetRecipientByExternalReferenceAsync(item.DestinationAccountNumber);
                recipientCode = byRef?.RecipientCode;
                if (string.IsNullOrWhiteSpace(recipientCode))
                {
                    // Second lookup path: recipients onboarded with the destination
                    // account held in AccountIdentifier rather than ExternalReference.
                    recipientCode = await db.TreasuryRecipients.AsNoTracking()
                        .Where(r => r.AccountIdentifier == item.DestinationAccountNumber
                            && r.Status == "active")
                        .Select(r => r.RecipientCode)
                        .FirstOrDefaultAsync(ct);
                }
            }
            if (string.IsNullOrWhiteSpace(recipientCode))
                return ItemFail(item.Reference,
                    $"Destination account '{item.DestinationAccountNumber}' is not a registered treasury recipient — register it before batching transfers");

            var destinationDetails = JsonSerializer.Serialize(new
            {
                destinationAccountNumber = item.DestinationAccountNumber,
                destinationAccountHolder = item.DestinationAccountHolder,
                reference = item.Reference,
            });

            var transfer = new TreasuryTransfer
            {
                FromVaultId = fromVaultId,
                ToRecipientCode = recipientCode,
                Amount = item.Amount,
                Currency = item.Currency,
                TransferType = "DOMESTIC_EFT",
                Provider = $"PARALLEL-{surface.ToUpperInvariant()}",
                Method = "BATCH_QUEUE",
                DestinationDetails = destinationDetails,
                Metadata = JsonSerializer.Serialize(new { batchId, surface, itemIndex = index }),
                InitiatedBy = actor,
            };

            var queued = await transfers.CreateBankTransferAsync(
                transfer, $"parallel-{surface}-{batchId}-{index}");

            SovereignPersistenceHelper.AddAuditEvent(
                db, "PARALLEL_TRANSFER_QUEUED", queued.TransferId, "TREASURY_TRANSFER", "QUEUE",
                new
                {
                    batchId, surface, index,
                    transferId = queued.TransferId,
                    fromVaultId,
                    recipientCode,
                    amount = item.Amount,
                    currency = item.Currency,
                    movementStatus = queued.MovementStatus,
                },
                actor);
            await db.SaveChangesAsync(ct);

            return new ParallelItemResult
            {
                ItemId = item.Reference,
                OperationId = queued.TransferId,
                Status = queued.Status,
                Success = true,
                Uetr = queued.Uetr,
                Details = new Dictionary<string, object?>
                {
                    ["queuedForDispatch"] = true,
                    ["movementStatus"] = queued.MovementStatus,
                    ["fromVaultId"] = fromVaultId,
                    ["recipientCode"] = recipientCode,
                },
                CompletedAt = DateTime.UtcNow,
            };
        }

        // ────────────────────────────────────────────────────────────────────
        // VISIBILITY SYNC — verifies the target exists, validates UV modes,
        // broadcasts the sync on the visibility fabric and persists audit.
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelItemResult> SyncVisibilityAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelVisibilitySyncItem item, string actor, CancellationToken ct)
        {
            var modes = (item.UvModes ?? Array.Empty<string>())
                .Where(m => !string.IsNullOrWhiteSpace(m))
                .ToArray();
            var unknown = modes
                .Where(m => !UniversalVisibilityService.SupportedModes.Contains(m, StringComparer.OrdinalIgnoreCase))
                .ToList();
            if (unknown.Count > 0)
                return ItemFail(item.AccountId ?? item.VaultId,
                    $"Unknown UV modes: {string.Join(", ", unknown)}");

            if (string.IsNullOrWhiteSpace(item.AccountId) && string.IsNullOrWhiteSpace(item.VaultId))
                return ItemFail("(no target)", "AccountId or VaultId is required");

            var db = sp.GetRequiredService<FabricDbContext>();
            var visibility = sp.GetRequiredService<IUniversalVisibilityService>();

            // The sync target must resolve to a real vault or linked account —
            // broadcasting visibility for a nonexistent target is refused.
            var targetFound = false;
            if (!string.IsNullOrWhiteSpace(item.VaultId))
            {
                targetFound = await db.Vaults.AsNoTracking()
                    .AnyAsync(v => v.Id == item.VaultId, ct);
            }
            if (!targetFound && !string.IsNullOrWhiteSpace(item.AccountId))
            {
                targetFound = await db.LinkedBankAccounts.AsNoTracking()
                    .AnyAsync(a => a.Id == item.AccountId || a.AccountNumber == item.AccountId, ct);
            }
            if (!targetFound)
                return ItemFail(item.AccountId ?? item.VaultId,
                    "Neither VaultId nor AccountId resolves to a known vault or linked bank account");

            var syncId = $"SYNC-{surface.ToUpperInvariant()}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}";
            var normalizedModes = modes
                .Select(m => UniversalVisibilityService.SupportedModes.First(s => string.Equals(s, m, StringComparison.OrdinalIgnoreCase)))
                .ToArray();

            await visibility.BroadcastOperationAsync("PARALLEL_VISIBILITY_SYNC", new Dictionary<string, object>
            {
                ["syncId"] = syncId,
                ["batchId"] = batchId,
                ["surface"] = surface,
                ["itemIndex"] = index,
                ["accountId"] = item.AccountId ?? string.Empty,
                ["vaultId"] = item.VaultId ?? string.Empty,
                ["uvModes"] = normalizedModes,
                ["actor"] = actor,
            });

            SovereignPersistenceHelper.AddAuditEvent(
                db, "PARALLEL_VISIBILITY_SYNC", syncId, "VISIBILITY_TARGET", "SYNC",
                new
                {
                    batchId, surface, index, syncId,
                    accountId = item.AccountId,
                    vaultId = item.VaultId,
                    uvModes = normalizedModes,
                },
                actor);
            await db.SaveChangesAsync(ct);

            return new ParallelItemResult
            {
                ItemId = item.AccountId ?? item.VaultId ?? syncId,
                OperationId = syncId,
                Status = "SYNCED",
                Success = true,
                Details = new Dictionary<string, object?>
                {
                    ["uvModes"] = normalizedModes,
                    ["broadcast"] = "PARALLEL_VISIBILITY_SYNC",
                },
                CompletedAt = DateTime.UtcNow,
            };
        }

        // ────────────────────────────────────────────────────────────────────
        // ORCHESTRATION — link → pair → transfer → sync per workflow, one scope
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelOrchestrationItemResult> RunOrchestrationItemAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelOrchestrationItem item, string actor, CancellationToken ct)
        {
            var phases = new List<string>();
            var result = new ParallelOrchestrationItemResult
            {
                ItemIndex = index,
                AccountNumber = item.AccountNumber,
                WorkflowId = $"WF-{surface.ToUpperInvariant()}-{batchId}-{index}",
                Status = "FAILED",
                Success = false,
            };

            if (string.IsNullOrWhiteSpace(item.VaultId))
            {
                result.Error = "VaultId is required";
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }

            // Phase 1 — treasury link (bind the external account to the vault)
            var linkItem = new ParallelTreasuryLinkItem
            {
                VaultId = item.VaultId,
                KoreId = item.KoreId,
                AccountNumber = item.AccountNumber,
                AccountHolder = item.AccountHolder,
                BankName = item.BankName,
                SwiftCode = item.SwiftCode,
                BranchCode = item.BranchCode,
                Currency = item.Currency,
            };
            var link = await LinkTreasuryAccountAsync(sp, surface, batchId, index, linkItem, actor, ct);
            phases.Add($"LINK:{(link.Success ? "OK" : "FAIL")}");
            result.LinkId = link.Success ? link.OperationId : string.Empty;
            if (!link.Success)
            {
                result.Error = $"link phase failed: {link.Error}";
                result.Phases = phases.ToArray();
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }

            // Phase 2 — vault pairing (pair the vault with the bank account)
            var pairItem = new ParallelVaultPairItem
            {
                VaultId = item.VaultId,
                AccountNumber = item.AccountNumber,
                AccountHolder = item.AccountHolder,
                BankName = item.BankName,
                SwiftCode = item.SwiftCode,
            };
            var pair = await PairVaultAccountAsync(sp, surface, batchId, index, pairItem, actor, ct);
            phases.Add($"PAIR:{(pair.Success ? "OK" : "FAIL")}");
            result.PairingId = pair.Success ? pair.OperationId : string.Empty;
            if (!pair.Success)
            {
                result.Error = $"pair phase failed: {pair.Error}";
                result.Phases = phases.ToArray();
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }

            // Phase 3 — transfer (queue the amount from the vault to the linked account)
            var transferItem = new ParallelTransferItem
            {
                Amount = item.TransferAmount,
                Currency = item.Currency,
                SourceVaultId = item.VaultId,
                DestinationAccountNumber = item.AccountNumber,
                DestinationAccountHolder = item.AccountHolder,
                Reference = $"{result.WorkflowId}-TRF",
            };
            var transfer = await QueueTransferAsync(sp, surface, batchId, index, transferItem, actor, ct);
            phases.Add($"TRANSFER:{(transfer.Success ? "OK" : "FAIL")}");
            result.TransactionId = transfer.Success ? transfer.OperationId : string.Empty;
            result.Uetr = transfer.Uetr ?? string.Empty;
            if (!transfer.Success)
            {
                result.Error = $"transfer phase failed: {transfer.Error}";
                result.Phases = phases.ToArray();
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }

            // Phase 4 — visibility sync
            var syncItem = new ParallelVisibilitySyncItem
            {
                VaultId = item.VaultId,
                UvModes = item.UvModes ?? Array.Empty<string>(),
            };
            var sync = await SyncVisibilityAsync(sp, surface, batchId, index, syncItem, actor, ct);
            phases.Add($"SYNC:{(sync.Success ? "OK" : "FAIL")}");
            result.SyncId = sync.Success ? sync.OperationId : string.Empty;
            if (!sync.Success)
            {
                result.Error = $"sync phase failed: {sync.Error}";
                result.Phases = phases.ToArray();
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }

            result.Status = "COMPLETED";
            result.Success = true;
            result.Phases = phases.ToArray();
            result.CompletedAt = DateTime.UtcNow;
            return result;
        }

        private static ParallelOrchestrationItemResult FailedOrchestration(
            string surface, ParallelOrchestrationItem item, string batchId, int index, string error) => new()
        {
            ItemIndex = index,
            AccountNumber = item.AccountNumber,
            WorkflowId = $"WF-{surface.ToUpperInvariant()}-{batchId}-{index}",
            Status = "FAILED",
            Success = false,
            Error = error,
            CompletedAt = DateTime.UtcNow,
        };

        // ────────────────────────────────────────────────────────────────────
        // DEPLOYMENT — config-driven external client, honest failure when the
        // deployment backend is not configured.
        // ────────────────────────────────────────────────────────────────────

        private async Task<ParallelItemResult> DeployItemAsync(
            IServiceProvider sp, string surface, string batchId, int index,
            ParallelDeploymentItem item, string actor, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(item.ServiceName))
                return ItemFail("(no service)", "ServiceName is required");

            var baseUrl = _configuration["Parallel:Deployment:ApiBaseUrl"]
                ?? Environment.GetEnvironmentVariable("PARALLEL_DEPLOYMENT_API_BASE");
            var apiKey = _configuration["Parallel:Deployment:ApiKey"]
                ?? Environment.GetEnvironmentVariable("PARALLEL_DEPLOYMENT_API_KEY");

            var db = sp.GetRequiredService<FabricDbContext>();

            if (string.IsNullOrWhiteSpace(baseUrl))
            {
                // Honest failure: no deployment backend is configured. The attempt
                // is still audited so the blocked batch is on the record.
                SovereignPersistenceHelper.AddAuditEvent(
                    db, "PARALLEL_DEPLOYMENT_BLOCKED", $"{batchId}-{index}", "DEPLOYMENT", "BLOCKED",
                    new
                    {
                        batchId, surface, index,
                        serviceName = item.ServiceName,
                        imageTag = item.ImageTag,
                        @namespace = item.Namespace,
                        reason = "Parallel:Deployment:ApiBaseUrl / PARALLEL_DEPLOYMENT_API_BASE is not configured",
                    },
                    actor);
                await db.SaveChangesAsync(ct);

                return ItemFail(item.ServiceName,
                    "Deployment backend is not configured (Parallel:Deployment:ApiBaseUrl / PARALLEL_DEPLOYMENT_API_BASE)");
            }

            try
            {
                using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                if (!string.IsNullOrWhiteSpace(apiKey))
                    http.DefaultRequestHeaders.Add("X-Api-Key", apiKey);

                var payload = new
                {
                    serviceName = item.ServiceName,
                    imageTag = item.ImageTag,
                    @namespace = item.Namespace,
                    chartPath = item.ChartPath,
                    batchId,
                    surface,
                    itemIndex = index,
                    requestedBy = actor,
                };

                var response = await http.PostAsJsonAsync(
                    $"{baseUrl.TrimEnd('/')}/v1/deployments", payload, ct);
                var body = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    SovereignPersistenceHelper.AddAuditEvent(
                        db, "PARALLEL_DEPLOYMENT_FAILED", $"{batchId}-{index}", "DEPLOYMENT", "FAILED",
                        new
                        {
                            batchId, surface, index,
                            serviceName = item.ServiceName,
                            httpStatus = (int)response.StatusCode,
                        },
                        actor);
                    await db.SaveChangesAsync(ct);

                    return ItemFail(item.ServiceName,
                        $"Deployment backend returned {(int)response.StatusCode}: {Truncate(body, 300)}");
                }

                string? deploymentId = null;
                try
                {
                    using var doc = JsonDocument.Parse(body);
                    var root = doc.RootElement;
                    if (root.TryGetProperty("deploymentId", out var d)) deploymentId = d.GetString();
                    else if (root.TryGetProperty("id", out var i)) deploymentId = i.GetString();
                }
                catch (JsonException) { /* body shape unknown — record raw status */ }

                var opId = deploymentId ?? $"DEPLOY-{surface.ToUpperInvariant()}-{Guid.NewGuid().ToString()[..8].ToUpperInvariant()}";

                SovereignPersistenceHelper.AddAuditEvent(
                    db, "PARALLEL_DEPLOYMENT_ACCEPTED", opId, "DEPLOYMENT", "ACCEPTED",
                    new
                    {
                        batchId, surface, index,
                        serviceName = item.ServiceName,
                        imageTag = item.ImageTag,
                        @namespace = item.Namespace,
                        deploymentId = deploymentId,
                    },
                    actor);
                await db.SaveChangesAsync(ct);

                return new ParallelItemResult
                {
                    ItemId = item.ServiceName,
                    OperationId = opId,
                    Status = "DEPLOYED",
                    Success = true,
                    Details = new Dictionary<string, object?>
                    {
                        ["backend"] = baseUrl,
                        ["deploymentId"] = deploymentId,
                    },
                    CompletedAt = DateTime.UtcNow,
                };
            }
            catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
            {
                SovereignPersistenceHelper.AddAuditEvent(
                    db, "PARALLEL_DEPLOYMENT_ERROR", $"{batchId}-{index}", "DEPLOYMENT", "ERROR",
                    new
                    {
                        batchId, surface, index,
                        serviceName = item.ServiceName,
                        error = ex.Message,
                    },
                    actor);
                await db.SaveChangesAsync(CancellationToken.None);

                return ItemFail(item.ServiceName, $"Deployment backend call failed: {ex.Message}");
            }
        }

        private static string Truncate(string value, int max) =>
            value.Length <= max ? value : value[..max];

        // ────────────────────────────────────────────────────────────────────
        // Result helpers
        // ────────────────────────────────────────────────────────────────────

        private static ParallelItemResult ItemOk(string itemId, string operationId, string status, string? note = null) =>
            new()
            {
                ItemId = itemId,
                OperationId = operationId,
                Status = status,
                Success = true,
                Details = note is null ? null : new Dictionary<string, object?> { ["note"] = note },
                CompletedAt = DateTime.UtcNow,
            };

        private static ParallelItemResult ItemFail(string itemId, string error) =>
            new()
            {
                ItemId = itemId ?? string.Empty,
                OperationId = string.Empty,
                Status = "FAILED",
                Success = false,
                Error = error,
                CompletedAt = DateTime.UtcNow,
            };
    }

    // ────────────────────────────────────────────────────────────────────────
    // Service-level request items (controllers map their wire DTOs onto these)
    // ────────────────────────────────────────────────────────────────────────

    public sealed class ParallelTreasuryLinkItem
    {
        public string VaultId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Role { get; set; }
        public string? Jurisdiction { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string? BankShort { get; set; }
        public string? SwiftCode { get; set; }
        public string? BranchCode { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public sealed class ParallelVaultPairItem
    {
        public string VaultId { get; set; } = string.Empty;
        public string? Jurisdiction { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string? SwiftCode { get; set; }
    }

    public sealed class ParallelTransferItem
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string? SourceVaultId { get; set; }
        public string? RecipientCode { get; set; }
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public string DestinationAccountHolder { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public sealed class ParallelVisibilitySyncItem
    {
        public string? AccountId { get; set; }
        public string? VaultId { get; set; }
        public string[] UvModes { get; set; } = Array.Empty<string>();
    }

    public sealed class ParallelOrchestrationItem
    {
        public string? KoreId { get; set; }
        public string? SwiftCode { get; set; }
        public string? BranchCode { get; set; }
        public string? Jurisdiction { get; set; }
        public string[]? UvModes { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal TransferAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public sealed class ParallelDeploymentItem
    {
        public string ServiceName { get; set; } = string.Empty;
        public string ImageTag { get; set; } = string.Empty;
        public string Namespace { get; set; } = string.Empty;
        public string ChartPath { get; set; } = string.Empty;
    }

    // ────────────────────────────────────────────────────────────────────────
    // Result DTOs
    // ────────────────────────────────────────────────────────────────────────

    public sealed class ParallelBatchResult
    {
        public string BatchId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string Surface { get; set; } = string.Empty;
        public int TotalItems { get; set; }
        public int Succeeded { get; set; }
        public int Failed { get; set; }
        public int Parallelism { get; set; }
        public int MaxItemsPerBatch { get; set; }
        public double ExecutionTimeMs { get; set; }
        public List<ParallelItemResult> Results { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public sealed class ParallelItemResult
    {
        public string ItemId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string? Uetr { get; set; }
        public Dictionary<string, object?>? Details { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public sealed class ParallelOrchestrationBatchResult
    {
        public string BatchId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string Surface { get; set; } = string.Empty;
        public int TotalItems { get; set; }
        public int Succeeded { get; set; }
        public int Failed { get; set; }
        public int Parallelism { get; set; }
        public int MaxItemsPerBatch { get; set; }
        public double ExecutionTimeMs { get; set; }
        public List<ParallelOrchestrationItemResult> Results { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public sealed class ParallelOrchestrationItemResult
    {
        public int ItemIndex { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string LinkId { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string SyncId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string[] Phases { get; set; } = Array.Empty<string>();
        public DateTime CompletedAt { get; set; }
    }
}
