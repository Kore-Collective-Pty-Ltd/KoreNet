using System.CommandLine;
using System.Text.Json;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using KoreNet.AccountsOrchestrator.Module.Orchestrator;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.AccountsOrchestrator.Module.CLI;

public static class BanksCommand
{
    public static Command CreateCommand(IServiceProvider serviceProvider)
    {
        var banksCommand = new Command("banks", "Bank orchestration commands");

        banksCommand.AddCommand(CreateRunParallelCommand(serviceProvider));
        banksCommand.AddCommand(CreateResumeCommand(serviceProvider));
        banksCommand.AddCommand(CreateStatusCommand(serviceProvider));
        banksCommand.AddCommand(CreateCreateCommand(serviceProvider));
        banksCommand.AddCommand(CreateAckCommand(serviceProvider));
        banksCommand.AddCommand(CreateIngestCommand(serviceProvider));

        return banksCommand;
    }

    private static Command CreateRunParallelCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("run-parallel", "Run parallel bank orchestration");

        var maxParallelOption = new Option<int>(
            "--max-parallel",
            getDefaultValue: () => 20,
            description: "Maximum parallel bank connections");

        var modeOption = new Option<string>(
            "--mode",
            getDefaultValue: () => "full",
            description: "Orchestration mode: discover, plan, generate, submit, full");

        command.AddOption(maxParallelOption);
        command.AddOption(modeOption);

        command.SetHandler(async (int maxParallel, string mode) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();
            
            var orchestratorMode = mode.ToLowerInvariant() switch
            {
                "discover" => OrchestratorMode.Discover,
                "plan" => OrchestratorMode.Plan,
                "generate" => OrchestratorMode.Generate,
                "submit" => OrchestratorMode.Submit,
                _ => OrchestratorMode.Full
            };

            Console.WriteLine($"Starting parallel orchestration in {orchestratorMode} mode with max {maxParallel} workers...");

            var results = await orchestrator.RunParallelAsync(orchestratorMode, maxParallel);

            Console.WriteLine($"\nOrchestration complete.");
            Console.WriteLine($"Total cases processed: {results.Count}");
            Console.WriteLine($"Completed: {results.Count(r => r.State == BankCaseState.COMPLETED)}");
            Console.WriteLine($"On Hold: {results.Count(r => r.State == BankCaseState.HOLD || r.State == BankCaseState.AWAITING_HUMAN_ACK)}");
            Console.WriteLine($"Errors: {results.Count(r => r.State == BankCaseState.ERROR)}");

        }, maxParallelOption, modeOption);

        return command;
    }

    private static Command CreateResumeCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("resume", "Resume pending bank orchestration");

        var maxParallelOption = new Option<int>(
            "--max-parallel",
            getDefaultValue: () => 20,
            description: "Maximum parallel bank connections");

        command.AddOption(maxParallelOption);

        command.SetHandler(async (int maxParallel) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();

            Console.WriteLine($"Resuming orchestration with max {maxParallel} workers...");

            var results = await orchestrator.ResumeAsync(maxParallel);

            Console.WriteLine($"\nResume complete.");
            Console.WriteLine($"Total cases processed: {results.Count}");

        }, maxParallelOption);

        return command;
    }

    private static Command CreateStatusCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("status", "Get orchestration status");

        var formatOption = new Option<string>(
            "--format",
            getDefaultValue: () => "dashboard",
            description: "Output format: dashboard, json");

        command.AddOption(formatOption);

        command.SetHandler(async (string format) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();
            var status = await orchestrator.GetStatusAsync();

            if (format.ToLowerInvariant() == "json")
            {
                Console.WriteLine(JsonSerializer.Serialize(status, new JsonSerializerOptions 
                { 
                    WriteIndented = true 
                }));
            }
            else
            {
                PrintDashboard(status);
            }

        }, formatOption);

        return command;
    }

    private static Command CreateCreateCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("create", "Create a new bank case");

        var bankNameOption = new Option<string>(
            "--bank-name",
            description: "Bank name") { IsRequired = true };

        var bicOption = new Option<string>(
            "--bic",
            description: "Bank BIC code") { IsRequired = true };

        var connectorOption = new Option<string>(
            "--connector",
            description: "Connector name") { IsRequired = true };

        command.AddOption(bankNameOption);
        command.AddOption(bicOption);
        command.AddOption(connectorOption);

        command.SetHandler(async (string bankName, string bic, string connector) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();

            Console.WriteLine($"Creating bank case for {bankName}...");

            var bankCase = await orchestrator.CreateBankCaseAsync(bankName, bic, connector);

            Console.WriteLine($"Bank case created: {bankCase.Id}");
            Console.WriteLine($"State: {bankCase.State}");
            Console.WriteLine($"Phase: {bankCase.CurrentPhase}");

        }, bankNameOption, bicOption, connectorOption);

        return command;
    }

    private static Command CreateAckCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("ack", "Provide HUMAN_ACK for a bank case");

        var caseIdOption = new Option<string>(
            "--case-id",
            description: "Bank case ID") { IsRequired = true };

        var acknowledgedByOption = new Option<string>(
            "--acknowledged-by",
            description: "Name of acknowledger") { IsRequired = true };

        command.AddOption(caseIdOption);
        command.AddOption(acknowledgedByOption);

        command.SetHandler(async (string caseId, string acknowledgedBy) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();

            Console.WriteLine($"Providing HUMAN_ACK for case {caseId}...");

            var bankCase = await orchestrator.ProvideHumanAckAsync(caseId, acknowledgedBy);

            Console.WriteLine($"HUMAN_ACK received.");
            Console.WriteLine($"State: {bankCase.State}");
            Console.WriteLine($"Acknowledged by: {bankCase.HumanAckBy}");
            Console.WriteLine($"Acknowledged at: {bankCase.HumanAckAt}");

        }, caseIdOption, acknowledgedByOption);

        return command;
    }

    private static Command CreateIngestCommand(IServiceProvider serviceProvider)
    {
        var command = new Command("ingest", "Ingest evidence for a bank case");

        var caseIdOption = new Option<string>(
            "--case-id",
            description: "Bank case ID") { IsRequired = true };

        var fileOption = new Option<string>(
            "--file",
            description: "Evidence file path") { IsRequired = true };

        var typeOption = new Option<string>(
            "--type",
            description: "Evidence type: MT940, MT950, CAMT053, CAMT054, JSON") { IsRequired = true };

        command.AddOption(caseIdOption);
        command.AddOption(fileOption);
        command.AddOption(typeOption);

        command.SetHandler(async (string caseId, string file, string type) =>
        {
            var orchestrator = serviceProvider.GetRequiredService<IAccountsOrchestrator>();
            var evidenceService = serviceProvider.GetRequiredService<IEvidenceIngestionService>();

            Console.WriteLine($"Ingesting evidence for case {caseId}...");

            var rawEvidence = await File.ReadAllBytesAsync(file);
            var sourceType = type.ToUpperInvariant() switch
            {
                "MT940" => EvidenceSourceType.MT940,
                "MT950" => EvidenceSourceType.MT950,
                "CAMT053" => EvidenceSourceType.ISO20022_CAMT_053,
                "CAMT054" => EvidenceSourceType.ISO20022_CAMT_054,
                _ => EvidenceSourceType.BankPortalExport
            };

            var evidence = await evidenceService.IngestEvidenceAsync(rawEvidence, sourceType, file);
            var bankCase = await orchestrator.IngestEvidenceAsync(caseId, evidence);

            Console.WriteLine($"Evidence ingested.");
            Console.WriteLine($"State: {bankCase.State}");
            Console.WriteLine($"Accounts found: {bankCase.BankConfirmation?.ConfirmedAccounts.Count ?? 0}");

        }, caseIdOption, fileOption, typeOption);

        return command;
    }

    private static void PrintDashboard(Models.OrchestratorStatus status)
    {
        Console.WriteLine("╔══════════════════════════════════════════════════════════════╗");
        Console.WriteLine("║           KORENET ACCOUNTS ORCHESTRATOR DASHBOARD            ║");
        Console.WriteLine("╠══════════════════════════════════════════════════════════════╣");
        Console.WriteLine($"║  Total Bank Cases:    {status.TotalBankCases,6}                              ║");
        Console.WriteLine($"║  Completed:           {status.CompletedCases,6}                              ║");
        Console.WriteLine($"║  Pending:             {status.PendingCases,6}                              ║");
        Console.WriteLine($"║  In Progress:         {status.InProgressCases,6}                              ║");
        Console.WriteLine($"║  On Hold:             {status.OnHoldCases,6}                              ║");
        Console.WriteLine($"║  Errors:              {status.ErrorCases,6}                              ║");
        Console.WriteLine("╠══════════════════════════════════════════════════════════════╣");
        Console.WriteLine("║  WORKER POOL STATUS                                          ║");
        Console.WriteLine($"║  Max Workers:         {status.WorkerPoolStatus?.MaxWorkers ?? 0,6}                              ║");
        Console.WriteLine($"║  Active Workers:      {status.WorkerPoolStatus?.ActiveWorkers ?? 0,6}                              ║");
        Console.WriteLine($"║  Available Workers:   {status.WorkerPoolStatus?.AvailableWorkers ?? 0,6}                              ║");
        Console.WriteLine("╠══════════════════════════════════════════════════════════════╣");
        Console.WriteLine("║  CASES BY PHASE                                              ║");
        
        foreach (var (phase, count) in status.CasesByPhase.OrderBy(p => p.Key))
        {
            var phaseName = phase.Length > 35 ? phase.Substring(0, 35) + "..." : phase;
            Console.WriteLine($"║  {phaseName,-38} {count,6}          ║");
        }

        Console.WriteLine("╚══════════════════════════════════════════════════════════════╝");
    }
}
