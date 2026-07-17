using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Core.Services
{
    public class LedgerMergeEngine : ILedgerMergeEngine
    {
        private readonly ILogger<LedgerMergeEngine> _logger;

        public LedgerMergeEngine(ILogger<LedgerMergeEngine> logger)
        {
            _logger = logger;
        }

        public async Task<MergeResult> MergeTransactionsAsync(
            List<TransactionUnified> transactions,
            CancellationToken ct = default)
        {
            var result = new MergeResult();
            var startTime = DateTime.UtcNow;

            _logger.LogInformation("Starting merge of {Count} transactions", transactions.Count);

            try
            {
                var grouped = GroupTransactionsByKey(transactions);

                foreach (var group in grouped)
                {
                    if (group.Value.Count == 1)
                    {
                        result.MergedTransactions.Add(group.Value[0]);
                    }
                    else
                    {
                        result.DuplicatesFound += group.Value.Count - 1;

                        var conflicts = await DetectConflictsAsync(group.Value, ct);
                        if (conflicts.Count > 0)
                        {
                            result.ConflictsDetected += conflicts.Count;

                            var resolved = await ResolveConflictsAsync(conflicts, ct);
                            if (resolved.All(r => r.Resolved))
                            {
                                result.ConflictsResolved += resolved.Count;
                                var mergedTx = MergeTransactionGroup(group.Value, resolved);
                                result.MergedTransactions.Add(mergedTx);
                            }
                            else
                            {
                                result.UnresolvedConflicts.AddRange(resolved.Where(r => !r.Resolved));
                                var mergedTx = MergeTransactionGroup(group.Value, resolved);
                                mergedTx.SourceConflicts.AddRange(conflicts.Select(c => c.Description));
                                result.MergedTransactions.Add(mergedTx);
                            }
                        }
                        else
                        {
                            var mergedTx = MergeTransactionGroup(group.Value, new List<ConflictResolution>());
                            result.MergedTransactions.Add(mergedTx);
                        }
                    }
                }

                result.Success = true;
                result.AuditTrail.Add($"Merged {transactions.Count} transactions into {result.MergedTransactions.Count} unique transactions");
                result.AuditTrail.Add($"Duplicates found: {result.DuplicatesFound}");
                result.AuditTrail.Add($"Conflicts detected: {result.ConflictsDetected}, resolved: {result.ConflictsResolved}");

                _logger.LogInformation(
                    "Merge completed. Input: {Input}, Output: {Output}, Duplicates: {Dups}, Conflicts: {Conflicts}",
                    transactions.Count, result.MergedTransactions.Count, result.DuplicatesFound, result.ConflictsDetected);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to merge transactions");
                result.Success = false;
                result.AuditTrail.Add($"Merge failed: {ex.Message}");
            }

            return result;
        }

        public async Task<TransactionUnified> ReconcileTransactionAsync(
            TransactionUnified primary,
            List<TransactionUnified> secondaries,
            CancellationToken ct = default)
        {
            var allTransactions = new List<TransactionUnified> { primary };
            allTransactions.AddRange(secondaries);

            var conflicts = await DetectConflictsAsync(allTransactions, ct);
            var resolutions = await ResolveConflictsAsync(conflicts, ct);

            var reconciled = MergeTransactionGroup(allTransactions, resolutions);

            reconciled.SourceSystems.Clear();
            foreach (var tx in allTransactions)
            {
                foreach (var source in tx.SourceSystems)
                {
                    if (!reconciled.SourceSystems.Contains(source))
                    {
                        reconciled.SourceSystems.Add(source);
                    }
                }
            }

            return reconciled;
        }

        public Task<List<TransactionConflict>> DetectConflictsAsync(
            List<TransactionUnified> transactions,
            CancellationToken ct = default)
        {
            var conflicts = new List<TransactionConflict>();

            if (transactions.Count < 2)
            {
                return Task.FromResult(conflicts); // Production: sync result wrapped
            }

            var amounts = transactions.Select(t => t.Amount).Distinct().ToList();
            if (amounts.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "Amount",
                    Description = $"Amount mismatch: {string.Join(", ", amounts)}",
                    Values = amounts.Select(a => a.ToString()).ToList(),
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.High
                });
            }

            var currencies = transactions.Select(t => t.Currency).Distinct().ToList();
            if (currencies.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "Currency",
                    Description = $"Currency mismatch: {string.Join(", ", currencies)}",
                    Values = currencies,
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.High
                });
            }

            var statuses = transactions.Select(t => t.Status).Distinct().ToList();
            if (statuses.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "Status",
                    Description = $"Status mismatch: {string.Join(", ", statuses)}",
                    Values = statuses.Select(s => s.ToString()).ToList(),
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.Medium
                });
            }

            var visibilityStates = transactions.Select(t => t.VisibilityState).Distinct().ToList();
            if (visibilityStates.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "VisibilityState",
                    Description = $"Visibility state mismatch: {string.Join(", ", visibilityStates)}",
                    Values = visibilityStates.Select(v => v.ToString()).ToList(),
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.Medium
                });
            }

            var senderAccounts = transactions.Select(t => t.SenderAccountId).Where(s => !string.IsNullOrEmpty(s)).Distinct().ToList();
            if (senderAccounts.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "SenderAccountId",
                    Description = $"Sender account mismatch: {string.Join(", ", senderAccounts)}",
                    Values = senderAccounts!,
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.Low
                });
            }

            var receiverAccounts = transactions.Select(t => t.ReceiverAccountId).Where(s => !string.IsNullOrEmpty(s)).Distinct().ToList();
            if (receiverAccounts.Count > 1)
            {
                conflicts.Add(new TransactionConflict
                {
                    Field = "ReceiverAccountId",
                    Description = $"Receiver account mismatch: {string.Join(", ", receiverAccounts)}",
                    Values = receiverAccounts!,
                    Sources = transactions.SelectMany(t => t.SourceSystems).Distinct().ToList(),
                    Severity = ConflictSeverity.Low
                });
            }

            return Task.FromResult(conflicts); // Production: sync result wrapped
        }

        public Task<List<ConflictResolution>> ResolveConflictsAsync(
            List<TransactionConflict> conflicts,
            CancellationToken ct = default)
        {
            var resolutions = new List<ConflictResolution>();

            foreach (var conflict in conflicts)
            {
                var resolution = new ConflictResolution
                {
                    Conflict = conflict,
                    Strategy = DetermineResolutionStrategy(conflict)
                };

                switch (resolution.Strategy)
                {
                    case ResolutionStrategy.UseHighestPriority:
                        resolution.ResolvedValue = ResolveBySourcePriority(conflict);
                        resolution.Resolved = true;
                        break;

                    case ResolutionStrategy.UseMostRecent:
                        resolution.ResolvedValue = conflict.Values.LastOrDefault() ?? string.Empty;
                        resolution.Resolved = true;
                        break;

                    case ResolutionStrategy.UseHighestValue:
                        if (conflict.Field == "Amount")
                        {
                            var maxAmount = conflict.Values
                                .Select(v => decimal.TryParse(v, out var d) ? d : 0)
                                .Max();
                            resolution.ResolvedValue = maxAmount.ToString();
                            resolution.Resolved = true;
                        }
                        break;

                    case ResolutionStrategy.UseHighestVisibility:
                        if (conflict.Field == "VisibilityState")
                        {
                            var states = conflict.Values
                                .Select(v => Enum.TryParse<VisibilityState>(v, out var s) ? s : VisibilityState.NotVisible)
                                .ToList();
                            var highest = states.Max();
                            resolution.ResolvedValue = highest.ToString();
                            resolution.Resolved = true;
                        }
                        break;

                    case ResolutionStrategy.UseHighestStatus:
                        if (conflict.Field == "Status")
                        {
                            var statuses = conflict.Values
                                .Select(v => Enum.TryParse<TransactionStatus>(v, out var s) ? s : TransactionStatus.Unknown)
                                .ToList();
                            var highest = GetHighestStatus(statuses);
                            resolution.ResolvedValue = highest.ToString();
                            resolution.Resolved = true;
                        }
                        break;

                    case ResolutionStrategy.ManualReview:
                        resolution.Resolved = false;
                        resolution.RequiresManualReview = true;
                        break;
                }

                resolution.Reason = $"Applied {resolution.Strategy} strategy for {conflict.Field}";
                resolutions.Add(resolution);
            }

            return Task.FromResult(resolutions); // Production: sync result wrapped
        }

        private Dictionary<string, List<TransactionUnified>> GroupTransactionsByKey(List<TransactionUnified> transactions)
        {
            var grouped = new Dictionary<string, List<TransactionUnified>>();

            foreach (var tx in transactions)
            {
                var key = GenerateTransactionKey(tx);

                if (!grouped.ContainsKey(key))
                {
                    grouped[key] = new List<TransactionUnified>();
                }
                grouped[key].Add(tx);
            }

            return grouped;
        }

        private string GenerateTransactionKey(TransactionUnified tx)
        {
            var keyParts = new List<string>();

            if (!string.IsNullOrEmpty(tx.Uetr))
            {
                keyParts.Add($"UETR:{tx.Uetr}");
            }
            else if (!string.IsNullOrEmpty(tx.KoreId))
            {
                keyParts.Add($"KOREID:{tx.KoreId}");
            }
            else if (!string.IsNullOrEmpty(tx.Trn))
            {
                keyParts.Add($"TRN:{tx.Trn}");
            }
            else if (!string.IsNullOrEmpty(tx.Reference))
            {
                keyParts.Add($"REF:{tx.Reference}");
            }
            else if (!string.IsNullOrEmpty(tx.BlockchainTxHash))
            {
                keyParts.Add($"TXHASH:{tx.BlockchainTxHash}");
            }
            else if (!string.IsNullOrEmpty(tx.GatewayTransactionId))
            {
                keyParts.Add($"GATEWAY:{tx.GatewayTransactionId}");
            }
            else
            {
                keyParts.Add($"AMOUNT:{tx.Amount}");
                keyParts.Add($"CURRENCY:{tx.Currency}");
                keyParts.Add($"DATE:{tx.CreatedAt:yyyyMMddHHmm}");
                if (!string.IsNullOrEmpty(tx.SenderAccountId))
                    keyParts.Add($"SENDER:{tx.SenderAccountId}");
                if (!string.IsNullOrEmpty(tx.ReceiverAccountId))
                    keyParts.Add($"RECEIVER:{tx.ReceiverAccountId}");
            }

            var keyString = string.Join("|", keyParts);
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(keyString));
            return Convert.ToBase64String(hash);
        }

        private TransactionUnified MergeTransactionGroup(
            List<TransactionUnified> transactions,
            List<ConflictResolution> resolutions)
        {
            var primary = transactions
                .OrderByDescending(t => GetSourcePriority(t.SourceSystems.FirstOrDefault() ?? ""))
                .ThenByDescending(t => t.ProcessedAt ?? t.CreatedAt)
                .First();

            var merged = new TransactionUnified
            {
                TransactionId = primary.TransactionId,
                Uetr = transactions.Select(t => t.Uetr).FirstOrDefault(u => !string.IsNullOrEmpty(u)),
                Trn = transactions.Select(t => t.Trn).FirstOrDefault(t => !string.IsNullOrEmpty(t)),
                KoreId = transactions.Select(t => t.KoreId).FirstOrDefault(k => !string.IsNullOrEmpty(k)),
                VaultId = transactions.Select(t => t.VaultId).FirstOrDefault(v => !string.IsNullOrEmpty(v)),
                EscrowAddress = transactions.Select(t => t.EscrowAddress).FirstOrDefault(e => !string.IsNullOrEmpty(e)),
                UllRid = transactions.Select(t => t.UllRid).FirstOrDefault(u => !string.IsNullOrEmpty(u)),
                Pid = transactions.Select(t => t.Pid).FirstOrDefault(p => !string.IsNullOrEmpty(p)),
                Ssi = transactions.Select(t => t.Ssi).FirstOrDefault(s => !string.IsNullOrEmpty(s)),
                Type = primary.Type,
                Direction = primary.Direction,
                Reference = transactions.Select(t => t.Reference).FirstOrDefault(r => !string.IsNullOrEmpty(r)),
                Narrative = transactions.Select(t => t.Narrative).FirstOrDefault(n => !string.IsNullOrEmpty(n)),
                CreatedAt = transactions.Min(t => t.CreatedAt),
                InitiatedAt = transactions.Select(t => t.InitiatedAt).Where(d => d.HasValue).Min(),
                ProcessedAt = transactions.Select(t => t.ProcessedAt).Where(d => d.HasValue).Max(),
                SettledAt = transactions.Select(t => t.SettledAt).Where(d => d.HasValue).Max(),
                CompletedAt = transactions.Select(t => t.CompletedAt).Where(d => d.HasValue).Max(),
                VisibleAt = transactions.Select(t => t.VisibleAt).Where(d => d.HasValue).Min(),
                DependableAt = transactions.Select(t => t.DependableAt).Where(d => d.HasValue).Min(),
                AvailableAt = transactions.Select(t => t.AvailableAt).Where(d => d.HasValue).Min(),
                SpendableAt = transactions.Select(t => t.SpendableAt).Where(d => d.HasValue).Min()
            };

            foreach (var resolution in resolutions.Where(r => r.Resolved))
            {
                ApplyResolution(merged, resolution);
            }

            if (!resolutions.Any(r => r.Conflict.Field == "Amount" && r.Resolved))
            {
                merged.Amount = primary.Amount;
            }
            if (!resolutions.Any(r => r.Conflict.Field == "Currency" && r.Resolved))
            {
                merged.Currency = primary.Currency;
            }
            if (!resolutions.Any(r => r.Conflict.Field == "Status" && r.Resolved))
            {
                merged.Status = GetHighestStatus(transactions.Select(t => t.Status).ToList());
            }
            if (!resolutions.Any(r => r.Conflict.Field == "VisibilityState" && r.Resolved))
            {
                merged.VisibilityState = transactions.Select(t => t.VisibilityState).Max();
            }

            CopyPartyDetails(merged, transactions);
            CopyBlockchainDetails(merged, transactions);
            CopyGatewayDetails(merged, transactions);
            CopyComplianceDetails(merged, transactions);
            CopyLickDetails(merged, transactions);
            CopyAnchorDetails(merged, transactions);

            foreach (var tx in transactions)
            {
                foreach (var source in tx.SourceSystems)
                {
                    if (!merged.SourceSystems.Contains(source))
                    {
                        merged.SourceSystems.Add(source);
                    }
                }

                foreach (var kvp in tx.SourceMetadata)
                {
                    if (!merged.SourceMetadata.ContainsKey(kvp.Key))
                    {
                        merged.SourceMetadata[kvp.Key] = kvp.Value;
                    }
                }
            }

            return merged;
        }

        private void ApplyResolution(TransactionUnified tx, ConflictResolution resolution)
        {
            switch (resolution.Conflict.Field)
            {
                case "Amount":
                    if (decimal.TryParse(resolution.ResolvedValue, out var amount))
                        tx.Amount = amount;
                    break;
                case "Currency":
                    tx.Currency = resolution.ResolvedValue ?? tx.Currency;
                    break;
                case "Status":
                    if (Enum.TryParse<TransactionStatus>(resolution.ResolvedValue, out var status))
                        tx.Status = status;
                    break;
                case "VisibilityState":
                    if (Enum.TryParse<VisibilityState>(resolution.ResolvedValue, out var visibility))
                        tx.VisibilityState = visibility;
                    break;
                case "SenderAccountId":
                    tx.SenderAccountId = resolution.ResolvedValue;
                    break;
                case "ReceiverAccountId":
                    tx.ReceiverAccountId = resolution.ResolvedValue;
                    break;
            }
        }

        private void CopyPartyDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            merged.SenderAccountId = transactions.Select(t => t.SenderAccountId).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderIban = transactions.Select(t => t.SenderIban).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderBic = transactions.Select(t => t.SenderBic).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderName = transactions.Select(t => t.SenderName).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderBankName = transactions.Select(t => t.SenderBankName).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderBankBic = transactions.Select(t => t.SenderBankBic).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderVaultId = transactions.Select(t => t.SenderVaultId).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SenderWalletAddress = transactions.Select(t => t.SenderWalletAddress).FirstOrDefault(s => !string.IsNullOrEmpty(s));

            merged.ReceiverAccountId = transactions.Select(t => t.ReceiverAccountId).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverIban = transactions.Select(t => t.ReceiverIban).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverBic = transactions.Select(t => t.ReceiverBic).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverName = transactions.Select(t => t.ReceiverName).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverBankName = transactions.Select(t => t.ReceiverBankName).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverBankBic = transactions.Select(t => t.ReceiverBankBic).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverVaultId = transactions.Select(t => t.ReceiverVaultId).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverWalletAddress = transactions.Select(t => t.ReceiverWalletAddress).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.ReceiverEmail = transactions.Select(t => t.ReceiverEmail).FirstOrDefault(s => !string.IsNullOrEmpty(s));
        }

        private void CopyBlockchainDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            merged.BlockchainNetwork = transactions.Select(t => t.BlockchainNetwork).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.BlockchainTxHash = transactions.Select(t => t.BlockchainTxHash).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.BlockNumber = transactions.Select(t => t.BlockNumber).FirstOrDefault(b => b > 0);
            merged.Confirmations = transactions.Select(t => t.Confirmations).Max();
        }

        private void CopyGatewayDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            merged.PaymentGateway = transactions.Select(t => t.PaymentGateway).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.GatewayTransactionId = transactions.Select(t => t.GatewayTransactionId).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.GatewayStatus = transactions.Select(t => t.GatewayStatus).FirstOrDefault(s => !string.IsNullOrEmpty(s));
        }

        private void CopyComplianceDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            merged.ComplianceValidated = transactions.Any(t => t.ComplianceValidated);
            merged.ComplianceStatus = transactions.Select(t => t.ComplianceStatus).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.AmlStatus = transactions.Select(t => t.AmlStatus).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.KycStatus = transactions.Select(t => t.KycStatus).FirstOrDefault(s => !string.IsNullOrEmpty(s));
            merged.SanctionsStatus = transactions.Select(t => t.SanctionsStatus).FirstOrDefault(s => !string.IsNullOrEmpty(s));

            foreach (var tx in transactions)
            {
                foreach (var flag in tx.ComplianceFlags)
                {
                    if (!merged.ComplianceFlags.Contains(flag))
                    {
                        merged.ComplianceFlags.Add(flag);
                    }
                }
            }
        }

        private void CopyLickDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            var signedTx = transactions.FirstOrDefault(t => t.LickSigned);
            if (signedTx != null)
            {
                merged.LickSigned = true;
                merged.LickSignature = signedTx.LickSignature;
                merged.LickSignerId = signedTx.LickSignerId;
                merged.LickSignedAt = signedTx.LickSignedAt;
                merged.LickLevel = signedTx.LickLevel;
            }
        }

        private void CopyAnchorDetails(TransactionUnified merged, List<TransactionUnified> transactions)
        {
            var anchoredTx = transactions.FirstOrDefault(t => !string.IsNullOrEmpty(t.AnchorHash));
            if (anchoredTx != null)
            {
                merged.AnchorHash = anchoredTx.AnchorHash;
                merged.AnchorBlockchain = anchoredTx.AnchorBlockchain;
                merged.AnchorTxHash = anchoredTx.AnchorTxHash;
                merged.AnchoredAt = anchoredTx.AnchoredAt;
            }

            var ullTx = transactions.FirstOrDefault(t => t.UllBroadcasted);
            if (ullTx != null)
            {
                merged.UllBroadcasted = true;
                merged.UllBroadcastedAt = ullTx.UllBroadcastedAt;
                foreach (var target in ullTx.UllBroadcastTargets)
                {
                    if (!merged.UllBroadcastTargets.Contains(target))
                    {
                        merged.UllBroadcastTargets.Add(target);
                    }
                }
            }
        }

        private ResolutionStrategy DetermineResolutionStrategy(TransactionConflict conflict)
        {
            return conflict.Field switch
            {
                "Amount" => conflict.Severity == ConflictSeverity.High ? ResolutionStrategy.ManualReview : ResolutionStrategy.UseHighestPriority,
                "Currency" => ResolutionStrategy.ManualReview,
                "Status" => ResolutionStrategy.UseHighestStatus,
                "VisibilityState" => ResolutionStrategy.UseHighestVisibility,
                "SenderAccountId" => ResolutionStrategy.UseHighestPriority,
                "ReceiverAccountId" => ResolutionStrategy.UseHighestPriority,
                _ => ResolutionStrategy.UseHighestPriority
            };
        }

        private string ResolveBySourcePriority(TransactionConflict conflict)
        {
            var priorityOrder = new[] { "KoreLedger", "KoreVault", "SwiftStore", "Bank_", "Paystack", "Stripe" };

            foreach (var priority in priorityOrder)
            {
                var matchingSource = conflict.Sources.FirstOrDefault(s => s.StartsWith(priority));
                if (matchingSource != null)
                {
                    var index = conflict.Sources.IndexOf(matchingSource);
                    if (index >= 0 && index < conflict.Values.Count)
                    {
                        return conflict.Values[index];
                    }
                }
            }

            return conflict.Values.FirstOrDefault() ?? string.Empty;
        }

        private int GetSourcePriority(string source)
        {
            if (source.StartsWith("KoreLedger")) return 100;
            if (source.StartsWith("KoreVault")) return 90;
            if (source.StartsWith("SwiftStore")) return 80;
            if (source.StartsWith("ISO20022")) return 75;
            if (source.StartsWith("Bank_")) return 70;
            if (source.StartsWith("Card_")) return 60;
            if (source.StartsWith("Paystack")) return 50;
            if (source.StartsWith("Stripe")) return 50;
            if (source.Contains("Chain")) return 40;
            if (source.StartsWith("AuditLog")) return 30;
            if (source.StartsWith("ServiceBus")) return 20;
            return 10;
        }

        private TransactionStatus GetHighestStatus(List<TransactionStatus> statuses)
        {
            var statusPriority = new Dictionary<TransactionStatus, int>
            {
                { TransactionStatus.Settled, 100 },
                { TransactionStatus.Completed, 90 },
                { TransactionStatus.Processing, 70 },
                { TransactionStatus.Pending, 60 },
                { TransactionStatus.OnHold, 50 },
                { TransactionStatus.Failed, 40 },
                { TransactionStatus.Cancelled, 30 },
                { TransactionStatus.Rejected, 20 },
                { TransactionStatus.Reversed, 10 },
                { TransactionStatus.Unknown, 0 }
            };

            return statuses.OrderByDescending(s => statusPriority.GetValueOrDefault(s, 0)).First();
        }
    }
}
