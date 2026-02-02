using System;
using System.Collections.Generic;
using System.CommandLine;
using System.CommandLine.Invocation;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using CsvHelper;
using CsvHelper.Configuration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Detectors;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Evidence;
using MLG.AnomalyHunt.Module.Ingestion;
using MLG.AnomalyHunt.Module.Models;
using MLG.AnomalyHunt.Module.Services;
using System.Security.Cryptography;

namespace MLG.AnomalyHunt.Module.CLI
{
    /// <summary>
    /// CLI commands for MLG Banking Anomaly Hunt
    /// Commands: ingest, detect, build-case-packs, export-index
    /// </summary>
    public class MLGAnomalyHuntCLI
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly ILogger<MLGAnomalyHuntCLI> _logger;

        public MLGAnomalyHuntCLI(IServiceProvider serviceProvider, ILogger<MLGAnomalyHuntCLI> logger)
        {
            _serviceProvider = serviceProvider;
            _logger = logger;
        }

        public RootCommand BuildRootCommand()
        {
            var rootCommand = new RootCommand("MLG Banking Anomaly Hunt CLI - Detect and document banking anomalies");

            rootCommand.AddCommand(BuildIngestCommand());
            rootCommand.AddCommand(BuildDetectCommand());
            rootCommand.AddCommand(BuildBuildCasePacksCommand());
            rootCommand.AddCommand(BuildExportIndexCommand());
            rootCommand.AddCommand(BuildGenerateSampleDataCommand());

            return rootCommand;
        }

        private Command BuildGenerateSampleDataCommand()
        {
            var command = new Command("generate-sample-data", "Generate sample test data for demonstration");

            command.SetHandler(async () =>
            {
                await RunGenerateSampleDataAsync();
            });

            return command;
        }

        private Command BuildIngestCommand()
        {
            var command = new Command("ingest", "Ingest bank statements and payment messages");

            var bankOption = new Option<string>("--bank", "Bank code (ABSA, FNB, CAPITEC, BOA, CIRCLE_ONE)") { IsRequired = true };
            var pathOption = new Option<string>("--path", "Path to source file or directory") { IsRequired = true };
            var sourceTypeOption = new Option<string>("--source-type", () => "CSV", "Source type (CSV, SWIFT_GPI, FEDWIRE, ACH, KORENET)");
            var windowStartOption = new Option<DateTime?>("--window-start", "Start of time window (default: 18 months ago)");
            var windowEndOption = new Option<DateTime?>("--window-end", "End of time window (default: now)");

            command.AddOption(bankOption);
            command.AddOption(pathOption);
            command.AddOption(sourceTypeOption);
            command.AddOption(windowStartOption);
            command.AddOption(windowEndOption);

            command.SetHandler(async (string bank, string path, string sourceType, DateTime? windowStart, DateTime? windowEnd) =>
            {
                await RunIngestAsync(bank, path, sourceType, windowStart, windowEnd);
            }, bankOption, pathOption, sourceTypeOption, windowStartOption, windowEndOption);

            return command;
        }

        private Command BuildDetectCommand()
        {
            var command = new Command("detect", "Run anomaly detection on ingested data");

            var windowOption = new Option<string>("--window", "Time window in format YYYY-MM-DD..YYYY-MM-DD") { IsRequired = true };
            var bankOption = new Option<string?>("--bank", "Filter by bank code (optional)");
            var scenarioOption = new Option<string?>("--scenario", "Filter by scenario (IOLTA_LIMBO, SILENT_CREDIT_REJECT)");

            command.AddOption(windowOption);
            command.AddOption(bankOption);
            command.AddOption(scenarioOption);

            command.SetHandler(async (string window, string? bank, string? scenario) =>
            {
                await RunDetectAsync(window, bank, scenario);
            }, windowOption, bankOption, scenarioOption);

            return command;
        }

        private Command BuildBuildCasePacksCommand()
        {
            var command = new Command("build-case-packs", "Generate evidence packs for detected cases");

            var caseIdOption = new Option<string?>("--case-id", "Specific case ID to build pack for (optional, builds all if not specified)");
            var forceOption = new Option<bool>("--force", () => false, "Force rebuild even if pack exists");

            command.AddOption(caseIdOption);
            command.AddOption(forceOption);

            command.SetHandler(async (string? caseId, bool force) =>
            {
                await RunBuildCasePacksAsync(caseId, force);
            }, caseIdOption, forceOption);

            return command;
        }

        private Command BuildExportIndexCommand()
        {
            var command = new Command("export-index", "Export case index to CSV");

            var outputOption = new Option<string>("--output", () => "case_index.csv", "Output file path");
            var windowStartOption = new Option<DateTime?>("--window-start", "Filter by detection date start");
            var windowEndOption = new Option<DateTime?>("--window-end", "Filter by detection date end");
            var bankOption = new Option<string?>("--bank", "Filter by bank code");
            var severityOption = new Option<int?>("--min-severity", "Minimum severity level (1-5)");

            command.AddOption(outputOption);
            command.AddOption(windowStartOption);
            command.AddOption(windowEndOption);
            command.AddOption(bankOption);
            command.AddOption(severityOption);

            command.SetHandler(async (string output, DateTime? windowStart, DateTime? windowEnd, string? bank, int? severity) =>
            {
                await RunExportIndexAsync(output, windowStart, windowEnd, bank, severity);
            }, outputOption, windowStartOption, windowEndOption, bankOption, severityOption);

            return command;
        }

        private async Task RunIngestAsync(string bank, string path, string sourceType, DateTime? windowStart, DateTime? windowEnd)
        {
            _logger.LogInformation("Starting ingestion: bank={Bank}, path={Path}, sourceType={SourceType}", bank, path, sourceType);

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<MLGAnomalyHuntDbContext>();

            IIngestionAdapter? adapter = sourceType.ToUpperInvariant() switch
            {
                "CSV" => scope.ServiceProvider.GetRequiredService<CSVStatementAdapter>(),
                "SWIFT_GPI" => scope.ServiceProvider.GetRequiredService<SwiftGpiAdapter>(),
                "FEDWIRE" => scope.ServiceProvider.GetRequiredService<FedwireAdapter>(),
                "ACH" or "NACHA" => scope.ServiceProvider.GetRequiredService<ACHAdapter>(),
                "KORENET" => scope.ServiceProvider.GetRequiredService<KoreNetEventsAdapter>(),
                _ => null
            };

            if (adapter == null)
            {
                Console.WriteLine($"ERROR: Unknown source type: {sourceType}");
                return;
            }

            if (!adapter.CanHandle(bank, sourceType, path))
            {
                Console.WriteLine($"ERROR: Adapter cannot handle source: bank={bank}, type={sourceType}, path={path}");
                return;
            }

            var config = scope.ServiceProvider.GetRequiredService<MLGAnomalyHuntConfig>();
            var request = new IngestionRequest
            {
                BankCode = bank,
                SourceType = sourceType,
                SourcePath = path,
                WindowStart = windowStart ?? DateTime.UtcNow.AddMonths(-config.TimeWindow.DefaultMonths),
                WindowEnd = windowEnd ?? DateTime.UtcNow
            };

            Console.WriteLine($"Ingesting from {path}...");
            var result = await adapter.IngestAsync(request);

            Console.WriteLine($"Ingestion completed:");
            Console.WriteLine($"  Job ID: {result.JobId}");
            Console.WriteLine($"  Status: {result.Status}");
            Console.WriteLine($"  Records processed: {result.RecordsProcessed}");
            Console.WriteLine($"  Records failed: {result.RecordsFailed}");

            if (result.Errors.Any())
            {
                Console.WriteLine($"  Errors:");
                foreach (var error in result.Errors.Take(10))
                {
                    Console.WriteLine($"    - {error}");
                }
                if (result.Errors.Count > 10)
                {
                    Console.WriteLine($"    ... and {result.Errors.Count - 10} more errors");
                }
            }
        }

        private async Task RunDetectAsync(string window, string? bank, string? scenario)
        {
            var windowParts = window.Split("..");
            if (windowParts.Length != 2)
            {
                Console.WriteLine("ERROR: Invalid window format. Use YYYY-MM-DD..YYYY-MM-DD");
                return;
            }

            if (!DateTime.TryParse(windowParts[0], out var windowStart) ||
                !DateTime.TryParse(windowParts[1], out var windowEnd))
            {
                Console.WriteLine("ERROR: Invalid date format in window. Use YYYY-MM-DD");
                return;
            }

            _logger.LogInformation("Starting detection: window={Start}..{End}, bank={Bank}, scenario={Scenario}",
                windowStart, windowEnd, bank, scenario);

            using var scope = _serviceProvider.CreateScope();
            var orchestrator = scope.ServiceProvider.GetRequiredService<IDetectionOrchestrator>();

            MLGScenarioType? scenarioFilter = null;
            if (!string.IsNullOrEmpty(scenario) && Enum.TryParse<MLGScenarioType>(scenario, true, out var parsedScenario))
            {
                scenarioFilter = parsedScenario;
            }

            var request = new DetectionRequest
            {
                WindowStart = windowStart,
                WindowEnd = windowEnd,
                BankCodeFilter = bank,
                ScenarioFilter = scenarioFilter
            };

            Console.WriteLine($"Running detection for {windowStart:yyyy-MM-dd} to {windowEnd:yyyy-MM-dd}...");
            var result = await orchestrator.RunDetectionAsync(request);

            Console.WriteLine($"\nDetection completed:");
            Console.WriteLine($"  Run ID: {result.RunId}");
            Console.WriteLine($"  Total cases detected: {result.TotalCasesDetected}");
            Console.WriteLine($"  IOLTA Limbo cases: {result.IOLTALimboCasesDetected}");
            Console.WriteLine($"  Silent Credit-Reject cases: {result.SilentCreditRejectCasesDetected}");
            Console.WriteLine($"  Duration: {(result.CompletedAt - result.StartedAt)?.TotalSeconds:F1} seconds");

            if (result.DetectedCases.Any())
            {
                Console.WriteLine($"\nDetected cases:");
                foreach (var caseEntity in result.DetectedCases.OrderByDescending(c => c.Severity).Take(20))
                {
                    Console.WriteLine($"  [{caseEntity.Severity}] {caseEntity.CaseId} - {caseEntity.ScenarioType} - {caseEntity.BankName} - {caseEntity.Amount:N2} {caseEntity.Currency}");
                }

                if (result.DetectedCases.Count > 20)
                {
                    Console.WriteLine($"  ... and {result.DetectedCases.Count - 20} more cases");
                }
            }

            if (result.Errors.Any())
            {
                Console.WriteLine($"\nErrors:");
                foreach (var error in result.Errors)
                {
                    Console.WriteLine($"  - {error}");
                }
            }
        }

        private async Task RunBuildCasePacksAsync(string? caseId, bool force)
        {
            _logger.LogInformation("Building case packs: caseId={CaseId}, force={Force}", caseId, force);

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<MLGAnomalyHuntDbContext>();
            var evidencePackGenerator = scope.ServiceProvider.GetRequiredService<IEvidencePackGenerator>();
            var sentinelPublisher = scope.ServiceProvider.GetRequiredService<ISentinelEventPublisher>();

            IQueryable<MLGCaseEntity> query = dbContext.Cases;

            if (!string.IsNullOrEmpty(caseId))
            {
                query = query.Where(c => c.CaseId == caseId);
            }

            if (!force)
            {
                query = query.Where(c => string.IsNullOrEmpty(c.CaseFolderPath));
            }

            var cases = await query.ToListAsync();

            if (!cases.Any())
            {
                Console.WriteLine("No cases found to build packs for.");
                return;
            }

            Console.WriteLine($"Building evidence packs for {cases.Count} case(s)...");

            int success = 0;
            int failed = 0;

            foreach (var caseEntity in cases)
            {
                try
                {
                    Console.WriteLine($"  Building pack for {caseEntity.CaseId}...");
                    var pack = await evidencePackGenerator.GenerateEvidencePackAsync(caseEntity);

                    await sentinelPublisher.PublishEvidencePackCreatedAsync(caseEntity, pack);

                    await dbContext.SaveChangesAsync();

                    Console.WriteLine($"    Pack created: {pack.PackId} ({pack.Artifacts.Count} artifacts)");
                    success++;
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"    ERROR: {ex.Message}");
                    failed++;
                }
            }

            Console.WriteLine($"\nCompleted: {success} success, {failed} failed");
        }

        private async Task RunExportIndexAsync(string output, DateTime? windowStart, DateTime? windowEnd, string? bank, int? minSeverity)
        {
            _logger.LogInformation("Exporting case index: output={Output}", output);

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<MLGAnomalyHuntDbContext>();

            IQueryable<MLGCaseEntity> query = dbContext.Cases.AsNoTracking();

            if (windowStart.HasValue)
                query = query.Where(c => c.DetectedAt >= windowStart.Value);

            if (windowEnd.HasValue)
                query = query.Where(c => c.DetectedAt <= windowEnd.Value);

            if (!string.IsNullOrEmpty(bank))
                query = query.Where(c => c.BankCode == bank);

            if (minSeverity.HasValue)
                query = query.Where(c => c.Severity >= minSeverity.Value);

            var cases = await query
                .OrderByDescending(c => c.Severity)
                .ThenByDescending(c => c.DetectedAt)
                .ToListAsync();

            Console.WriteLine($"Exporting {cases.Count} cases to {output}...");

            var entries = cases.Select(c => new CaseIndexEntry
            {
                CaseId = c.CaseId,
                BankCode = c.BankCode,
                BankName = c.BankName,
                ScenarioType = c.ScenarioType,
                Severity = c.Severity,
                Status = c.Status,
                Amount = c.Amount,
                Currency = c.Currency,
                DetectedAt = c.DetectedAt,
                UETR = c.UETR,
                ACHTraceNumber = c.ACHTraceNumber,
                MT103Reference = c.MT103Reference,
                CaseFolderPath = c.CaseFolderPath,
                ExplanationSummary = c.ExplanationSummary
            }).ToList();

            using var writer = new StreamWriter(output);
            using var csv = new CsvWriter(writer, new CsvConfiguration(CultureInfo.InvariantCulture));

            await csv.WriteRecordsAsync(entries);

            Console.WriteLine($"Exported {entries.Count} cases to {output}");

            var summary = entries.GroupBy(e => e.BankCode)
                .Select(g => new { Bank = g.Key, Count = g.Count(), TotalAmount = g.Sum(e => e.Amount) })
                .OrderByDescending(x => x.Count);

            Console.WriteLine("\nSummary by bank:");
            foreach (var s in summary)
            {
                Console.WriteLine($"  {s.Bank}: {s.Count} cases, total amount: {s.TotalAmount:N2}");
            }

            var severitySummary = entries.GroupBy(e => e.Severity)
                .Select(g => new { Severity = g.Key, Count = g.Count() })
                .OrderByDescending(x => x.Severity);

            Console.WriteLine("\nSummary by severity:");
            foreach (var s in severitySummary)
            {
                Console.WriteLine($"  Level {s.Severity}: {s.Count} cases");
            }
        }

        private async Task RunGenerateSampleDataAsync()
        {
            Console.WriteLine("MLG Banking Anomaly Hunt - Sample Data Generator");
            Console.WriteLine("================================================");

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<MLGAnomalyHuntDbContext>();

            // Ensure database is created
            await dbContext.Database.EnsureCreatedAsync();

            var random = new Random(42); // Fixed seed for reproducibility
            var baseDate = DateTime.UtcNow.AddMonths(-6);

            Console.WriteLine("Creating sample accounts...");

            // Create accounts
            var accounts = new List<MLGAccountEntity>
            {
                new MLGAccountEntity
                {
                    AccountId = "MLG-IOLTA-ABSA-001",
                    BankName = "ABSA Bank",
                    BankCode = "ABSA",
                    EntityName = "Media Law Group IOLTA Trust",
                    AccountToken = "IOLTA-****4521",
                    AccountType = "IOLTA",
                    Currency = "ZAR",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow.AddMonths(-18)
                },
                new MLGAccountEntity
                {
                    AccountId = "MLG-IOLTA-FNB-001",
                    BankName = "First National Bank",
                    BankCode = "FNB",
                    EntityName = "Media Law Group IOLTA Trust",
                    AccountToken = "IOLTA-****7832",
                    AccountType = "IOLTA",
                    Currency = "ZAR",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow.AddMonths(-18)
                },
                new MLGAccountEntity
                {
                    AccountId = "MLG-IOLTA-BOA-001",
                    BankName = "Bank of America",
                    BankCode = "BOA",
                    EntityName = "Media Law Group IOLTA Trust",
                    AccountToken = "IOLTA-****9156",
                    AccountType = "IOLTA",
                    Currency = "USD",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow.AddMonths(-12)
                },
                new MLGAccountEntity
                {
                    AccountId = "MLG-IOLTA-CAPITEC-001",
                    BankName = "Capitec Bank",
                    BankCode = "CAPITEC",
                    EntityName = "Media Law Group IOLTA Trust",
                    AccountToken = "IOLTA-****3344",
                    AccountType = "IOLTA",
                    Currency = "ZAR",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow.AddMonths(-6)
                },
                new MLGAccountEntity
                {
                    AccountId = "MLG-IOLTA-CIRCLE-001",
                    BankName = "Circle One Credit Union",
                    BankCode = "CIRCLE_ONE",
                    EntityName = "Media Law Group IOLTA Trust",
                    AccountToken = "IOLTA-****5567",
                    AccountType = "IOLTA",
                    Currency = "USD",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow.AddMonths(-9)
                }
            };

            dbContext.Accounts.AddRange(accounts);
            await dbContext.SaveChangesAsync();
            Console.WriteLine($"  Created {accounts.Count} accounts");

            Console.WriteLine("Creating sample transactions...");

            var transactions = new List<MLGTransactionEntity>();

            // Scenario A: IOLTA Limbo cases
            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-ABSA-LIMBO-001",
                AccountId = accounts[0].Id,
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 2500000.00m,
                Currency = "ZAR",
                ValueDate = baseDate.AddDays(10),
                BookingDate = baseDate.AddDays(10),
                Narrative = "SETTLEMENT PAYMENT - CASE REF MLG-2024-1547 - PROPERTY TRANSFER",
                CounterpartyName = "STANDARD BANK / PROPERTY SELLER TRUST",
                UETR = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                MT103Reference = $"MT103-ABSA-{baseDate:yyyyMMdd}-001",
                InternalTxnId = $"INT-ABSA-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(10)
            });

            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-FNB-LIMBO-001",
                AccountId = accounts[1].Id,
                BankCode = "FNB",
                Direction = "CREDIT",
                Amount = 850000.00m,
                Currency = "ZAR",
                ValueDate = baseDate.AddDays(25),
                BookingDate = baseDate.AddDays(25),
                Narrative = "CLIENT TRUST DEPOSIT - ESTATE MATTER REF EST-2024-892",
                CounterpartyName = "NEDBANK / ESTATE EXECUTOR",
                UETR = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                MT103Reference = $"MT103-FNB-{baseDate:yyyyMMdd}-002",
                InternalTxnId = $"INT-FNB-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(25)
            });

            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-BOA-LIMBO-001",
                AccountId = accounts[2].Id,
                BankCode = "BOA",
                Direction = "CREDIT",
                Amount = 175000.00m,
                Currency = "USD",
                ValueDate = baseDate.AddDays(45),
                BookingDate = baseDate.AddDays(45),
                Narrative = "INTERNATIONAL SETTLEMENT - CROSS-BORDER LITIGATION AWARD",
                CounterpartyName = "HSBC UK / DEFENDANT SOLICITORS",
                UETR = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                IMAD = $"20240{random.Next(100, 999)}MMQFMP{random.Next(100000, 999999)}",
                OMAD = $"20240{random.Next(100, 999)}MMQFMP{random.Next(100000, 999999)}",
                MT103Reference = $"MT103-BOA-{baseDate:yyyyMMdd}-003",
                InternalTxnId = $"INT-BOA-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(45)
            });

            // Scenario B: Silent Credit-Reject cases
            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-CAPITEC-SILENT-001",
                AccountId = accounts[3].Id,
                BankCode = "CAPITEC",
                Direction = "CREDIT",
                Amount = 125000.00m,
                Currency = "ZAR",
                ValueDate = baseDate.AddDays(60),
                BookingDate = baseDate.AddDays(60),
                Narrative = "EFT CREDIT - CLIENT RETAINER PAYMENT",
                CounterpartyName = "INVESTEC / CLIENT COMPANY",
                ACHTraceNumber = $"ACH{random.Next(100000000, 999999999)}",
                InternalTxnId = $"INT-CAP-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(60)
            });

            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-CIRCLE-SILENT-001",
                AccountId = accounts[4].Id,
                BankCode = "CIRCLE_ONE",
                Direction = "CREDIT",
                Amount = 45000.00m,
                Currency = "USD",
                ValueDate = baseDate.AddDays(75),
                BookingDate = baseDate.AddDays(75),
                Narrative = "CHECK DEPOSIT - SETTLEMENT PAYMENT CASE 2024-MLG-445",
                CounterpartyName = "WELLS FARGO / INSURANCE COMPANY",
                ACHTraceNumber = $"ACH{random.Next(100000000, 999999999)}",
                InternalTxnId = $"INT-CIR-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(75)
            });

            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-ABSA-SILENT-001",
                AccountId = accounts[0].Id,
                BankCode = "ABSA",
                Direction = "CREDIT",
                Amount = 3200000.00m,
                Currency = "ZAR",
                ValueDate = baseDate.AddDays(90),
                BookingDate = baseDate.AddDays(90),
                Narrative = "SWIFT TRANSFER - COMMERCIAL LITIGATION SETTLEMENT",
                CounterpartyName = "CITIBANK NY / DEFENDANT CORPORATION",
                UETR = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                MT103Reference = $"MT103-ABSA-{baseDate:yyyyMMdd}-004",
                InternalTxnId = $"INT-ABSA-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(90)
            });

            // Normal transaction (no anomaly)
            transactions.Add(new MLGTransactionEntity
            {
                TransactionId = "TXN-FNB-NORMAL-001",
                AccountId = accounts[1].Id,
                BankCode = "FNB",
                Direction = "CREDIT",
                Amount = 50000.00m,
                Currency = "ZAR",
                ValueDate = baseDate.AddDays(100),
                BookingDate = baseDate.AddDays(100),
                Narrative = "NORMAL CLIENT PAYMENT - PROPERLY PROCESSED",
                CounterpartyName = "STANDARD BANK / REGULAR CLIENT",
                UETR = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                InternalTxnId = $"INT-FNB-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                CreatedAt = baseDate.AddDays(100)
            });

            dbContext.Transactions.AddRange(transactions);
            await dbContext.SaveChangesAsync();
            Console.WriteLine($"  Created {transactions.Count} transactions");

            Console.WriteLine("Creating status events, credits, rejections, and notifications...");

            // Create status events
            foreach (var txn in transactions)
            {
                dbContext.StatusEvents.Add(new MLGStatusEventEntity
                {
                    TransactionId = txn.Id,
                    Source = txn.BankCode,
                    EventType = "RECEIVED",
                    EventTimeUtc = txn.CreatedAt,
                    RawPayloadHash = ComputeHash($"RECEIVED-{txn.TransactionId}"),
                    RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/received.json"
                });

                if (txn.TransactionId.Contains("LIMBO"))
                {
                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "COMPLIANCE_HOLD",
                        EventTimeUtc = txn.CreatedAt.AddHours(2),
                        RawPayloadHash = ComputeHash($"HOLD-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/hold.json"
                    });

                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "PENDING_REVIEW",
                        EventTimeUtc = txn.CreatedAt.AddHours(48),
                        RawPayloadHash = ComputeHash($"PENDING-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/pending.json"
                    });

                    dbContext.Credits.Add(new MLGCreditEntity
                    {
                        TransactionId = txn.Id,
                        CreditTimeUtc = txn.CreatedAt.AddHours(1),
                        CreditType = "PROVISIONAL",
                        Source = txn.BankCode,
                        RawPayloadHash = ComputeHash($"CREDIT-PROV-{txn.TransactionId}")
                    });
                }

                if (txn.TransactionId.Contains("SILENT"))
                {
                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "CREDITED",
                        EventTimeUtc = txn.CreatedAt.AddHours(1),
                        RawPayloadHash = ComputeHash($"CREDITED-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/credited.json"
                    });

                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "REJECTED",
                        EventTimeUtc = txn.CreatedAt.AddHours(72),
                        RawPayloadHash = ComputeHash($"REJECTED-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/rejected.json"
                    });

                    dbContext.Credits.Add(new MLGCreditEntity
                    {
                        TransactionId = txn.Id,
                        CreditTimeUtc = txn.CreatedAt.AddHours(1),
                        CreditType = "POSTED",
                        Source = txn.BankCode,
                        RawPayloadHash = ComputeHash($"CREDIT-POST-{txn.TransactionId}")
                    });

                    var rejectCode = txn.BankCode switch
                    {
                        "CAPITEC" => "R10",
                        "CIRCLE_ONE" => "R09",
                        "ABSA" => "RECALL",
                        _ => "R99"
                    };

                    dbContext.Rejections.Add(new MLGRejectionEntity
                    {
                        TransactionId = txn.Id,
                        RejectTimeUtc = txn.CreatedAt.AddHours(72),
                        RejectCode = rejectCode,
                        RejectReason = $"Rejection for {txn.TransactionId}",
                        Source = txn.BankCode,
                        RawPayloadHash = ComputeHash($"REJECT-{txn.TransactionId}")
                    });
                }

                if (txn.TransactionId.Contains("NORMAL"))
                {
                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "CREDITED",
                        EventTimeUtc = txn.CreatedAt.AddHours(1),
                        RawPayloadHash = ComputeHash($"CREDITED-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/credited.json"
                    });

                    dbContext.StatusEvents.Add(new MLGStatusEventEntity
                    {
                        TransactionId = txn.Id,
                        Source = txn.BankCode,
                        EventType = "POSTED",
                        EventTimeUtc = txn.CreatedAt.AddHours(4),
                        RawPayloadHash = ComputeHash($"POSTED-{txn.TransactionId}"),
                        RawPayloadLocation = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/posted.json"
                    });

                    dbContext.Credits.Add(new MLGCreditEntity
                    {
                        TransactionId = txn.Id,
                        CreditTimeUtc = txn.CreatedAt.AddHours(1),
                        CreditType = "POSTED",
                        Source = txn.BankCode,
                        RawPayloadHash = ComputeHash($"CREDIT-POST-{txn.TransactionId}")
                    });

                    dbContext.Notifications.Add(new MLGNotificationEntity
                    {
                        TransactionId = txn.Id,
                        AccountId = txn.AccountId,
                        Channel = "EMAIL",
                        NotifyTimeUtc = txn.CreatedAt.AddHours(2),
                        NotifyType = "CREDIT",
                        EvidencePointer = $"s3://mlg-evidence/{txn.BankCode}/{txn.TransactionId}/notification.eml"
                    });
                }
            }

            await dbContext.SaveChangesAsync();

            Console.WriteLine("\nSample data generation complete!");
            Console.WriteLine("\nSummary:");
            Console.WriteLine($"  - 5 IOLTA accounts across ABSA, FNB, BOA, Capitec, Circle One");
            Console.WriteLine($"  - 3 IOLTA Limbo scenarios (funds held without notification)");
            Console.WriteLine($"  - 3 Silent Credit-Reject scenarios (credit then reject without notice)");
            Console.WriteLine($"  - 1 Normal transaction (for comparison)");
            Console.WriteLine($"\nTotal amounts at risk:");
            Console.WriteLine($"  - IOLTA Limbo: R2,500,000 + R850,000 + $175,000 = ~R6.5M");
            Console.WriteLine($"  - Silent Credit-Reject: R125,000 + $45,000 + R3,200,000 = ~R4.1M");
            Console.WriteLine("\nRun detection with:");
            Console.WriteLine("  dotnet run -- detect --window 2024-01-01..2026-01-09");
        }

        private static string ComputeHash(string input)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var bytes = System.Text.Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
    }
}
