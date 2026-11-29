using System.Security.Cryptography;
using System.Text;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase5SubmissionHandler : IPhase5SubmissionHandler
{
    private readonly ILogger<Phase5SubmissionHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IBankConnectorService _bankConnectorService;
    private readonly BankConnectorRegistry _connectorRegistry;

    public BankCasePhase Phase => BankCasePhase.Phase5_Submission;

    public Phase5SubmissionHandler(
        ILogger<Phase5SubmissionHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IBankConnectorService bankConnectorService,
        IOptions<BankConnectorRegistry> connectorRegistry)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _bankConnectorService = bankConnectorService;
        _connectorRegistry = connectorRegistry.Value;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.SUBMISSION_IN_PROGRESS &&
                         bankCase.HumanAckReceived &&
                         !string.IsNullOrEmpty(bankCase.LickSignature);
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 5: Starting submission for bank {BankName}", bankCase.BankName);

        bankCase.CurrentPhase = BankCasePhase.Phase5_Submission;

        try
        {
            var connectorConfig = _connectorRegistry.Banks.FirstOrDefault(b => 
                b.BankName.Equals(bankCase.BankName, StringComparison.OrdinalIgnoreCase));

            var submission = new SubmissionRecord
            {
                SubmittedAt = DateTime.UtcNow,
                SubmittedBy = bankCase.HumanAckBy
            };

            var supportsApiSubmission = bankCase.CapabilityProof?.Introspection.SupportsAccountOpening == true;

            if (supportsApiSubmission && bankCase.GeneratedPack?.AccountOpeningRequest != null)
            {
                _logger.LogInformation("Phase 5: Submitting via API for bank {BankName}", bankCase.BankName);

                var apiResponseId = await _bankConnectorService.SubmitAccountOpeningRequestAsync(
                    bankCase.BankName,
                    bankCase.GeneratedPack.AccountOpeningRequest,
                    cancellationToken);

                if (!string.IsNullOrEmpty(apiResponseId))
                {
                    submission.Channel = SubmissionChannel.API;
                    submission.ApiResponseId = apiResponseId;
                    submission.ReceiptId = apiResponseId;
                    submission.SubmissionEvidence["api_response_id"] = apiResponseId;
                    submission.SubmissionEvidence["submission_timestamp"] = DateTime.UtcNow.ToString("O");
                }
                else
                {
                    supportsApiSubmission = false;
                }
            }

            if (!supportsApiSubmission)
            {
                // Empty list means unconfigured: apply the default fallback ordering here
                // rather than in the config class, where pre-populated defaults would be
                // shadow-configured by the configuration binder's append behavior.
                var fallbackChannels = connectorConfig?.SubmissionChannelFallback;
                if (fallbackChannels == null || fallbackChannels.Count == 0)
                {
                    fallbackChannels = new List<SubmissionChannel> { SubmissionChannel.Portal, SubmissionChannel.RMEmail };
                }

                var selectedChannel = fallbackChannels.FirstOrDefault();
                submission.Channel = selectedChannel;

                _logger.LogInformation("Phase 5: API not supported, using fallback channel {Channel} for bank {BankName}", 
                    selectedChannel, bankCase.BankName);

                var instructions = GenerateSubmissionInstructions(bankCase, selectedChannel);
                submission.SubmissionEvidence["instructions"] = instructions;
                submission.SubmissionEvidence["fallback_channel"] = selectedChannel.ToString();

                if (bankCase.GeneratedPack?.PackagePdf != null)
                {
                    using var sha256 = SHA256.Create();
                    var hash = sha256.ComputeHash(bankCase.GeneratedPack.PackagePdf);
                    submission.SubmissionEvidence["package_hash"] = Convert.ToHexString(hash).ToLowerInvariant();
                }

                submission.TicketNumber = $"MANUAL-{bankCase.BankName.ToUpperInvariant()}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }

            bankCase.Submission = submission;
            bankCase.State = BankCaseState.SUBMITTED;
            bankCase.CurrentPhase = BankCasePhase.Phase6_BankConfirmationIngest;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitSubmittedAsync(bankCase, cancellationToken);
            await _uvEventService.EmitAwaitingBankConfirmationAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 5: Submission complete for bank {BankName} via {Channel}", 
                bankCase.BankName, submission.Channel);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 5: Error during submission for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }

    private string GenerateSubmissionInstructions(BankCase bankCase, SubmissionChannel channel)
    {
        var sb = new StringBuilder();
        sb.AppendLine($"=== SUBMISSION INSTRUCTIONS FOR {bankCase.BankName.ToUpperInvariant()} ===");
        sb.AppendLine($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine($"Bank Case ID: {bankCase.Id}");
        sb.AppendLine($"LICK Signature: {bankCase.LickSignature}");
        sb.AppendLine();

        switch (channel)
        {
            case SubmissionChannel.Portal:
                sb.AppendLine("PORTAL SUBMISSION:");
                sb.AppendLine("1. Log in to the bank's business portal");
                sb.AppendLine("2. Navigate to Account Services > New Account Request");
                sb.AppendLine("3. Upload the generated package PDF");
                sb.AppendLine("4. Complete the online form with the following details:");
                sb.AppendLine($"   - Entity Name: Kore Collective Pty Ltd");
                sb.AppendLine($"   - Request Type: Account Opening/Amendment");
                sb.AppendLine("5. Submit and note the reference number");
                break;

            case SubmissionChannel.RMEmail:
                sb.AppendLine("RM EMAIL SUBMISSION:");
                sb.AppendLine("1. Compose email to Relationship Manager");
                sb.AppendLine("2. Subject: Account Opening Request - Kore Collective Pty Ltd");
                sb.AppendLine("3. Attach the generated package PDF");
                sb.AppendLine("4. Include the LICK signature in the email body");
                sb.AppendLine("5. Request confirmation of receipt and reference number");
                break;

            case SubmissionChannel.SwiftRMA:
                sb.AppendLine("SWIFT RMA SUBMISSION:");
                sb.AppendLine("1. Initiate RMA exchange via SWIFT network");
                sb.AppendLine("2. Include package reference in MT798 message");
                sb.AppendLine("3. Await RMA confirmation");
                break;
        }

        sb.AppendLine();
        sb.AppendLine("REQUIRED BANK RESPONSE:");
        sb.AppendLine("- CIF / Customer Profile ID");
        sb.AppendLine("- Account Numbers / IBAN");
        sb.AppendLine("- Mandate IDs");
        sb.AppendLine("- Beneficiary IDs (if applicable)");
        sb.AppendLine("- Facility IDs (if applicable)");

        return sb.ToString();
    }
}
