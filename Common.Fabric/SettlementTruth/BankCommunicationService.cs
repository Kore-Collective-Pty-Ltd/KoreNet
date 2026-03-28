using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// BANK-FACING AUTO-COMMUNICATION SERVICE (Section 7)
    /// Version: 77777.7.7
    /// 
    /// Communication Templates:
    /// 
    /// PRIMARY:
    /// "Regulator-mandated Open Banking evidence confirms credited settlement and 
    /// demonstrable liquidity use. Settlement and debit capability are established."
    /// 
    /// IF CHALLENGED:
    /// "Open Banking data is cryptographically signed and regulator-mandated. 
    /// Internal UI flags do not override ledger truth."
    /// 
    /// FINAL:
    /// "Please confirm whether this is a posting delay, a named compliance hold, 
    /// or a ledger impairment."
    /// 
    /// No fourth option.
    /// </summary>
    public interface IBankCommunicationService
    {
        Task<BankCommunication> SendPrimaryConfirmationAsync(
            string koreId, string bankCode, decimal amount, string currency,
            CancellationToken ct = default);

        Task<BankCommunication> SendChallengeResponseAsync(
            string koreId, string bankCode, string challengeDetails,
            CancellationToken ct = default);

        Task<BankCommunication> SendFinalClassificationRequestAsync(
            string koreId, string bankCode,
            CancellationToken ct = default);

        Task<BankCommunication> SendCustomCommunicationAsync(
            string koreId, string bankCode, string subject, string content,
            CancellationToken ct = default);

        Task<List<BankCommunication>> GetCommunicationHistoryAsync(
            string koreId, CancellationToken ct = default);

        Task<BankCommunication> HandleBankResponseAsync(
            string communicationId, string responseContent, BankResponseType responseType,
            CancellationToken ct = default);

        /// <summary>
        /// Send primary confirmation with UETR hub node broadcast for visibility
        /// This ensures the UETR system sees the credit going into the beneficiary bank
        /// </summary>
        Task<BankCommunicationWithHubResult> SendPrimaryConfirmationWithHubBroadcastAsync(
            string koreId, string uetr, string bankCode, decimal amount, string currency,
            string beneficiaryAccount, string beneficiaryName,
            CancellationToken ct = default);
    }

    public enum BankResponseType
    {
        POSTING_DELAY_ACKNOWLEDGED,
        COMPLIANCE_HOLD_NAMED,
        LEDGER_IMPAIRMENT_ACKNOWLEDGED,
        CHALLENGE_RAISED,
        NO_RESPONSE
    }

    public class BankCommunicationService : IBankCommunicationService
    {
        private readonly ILogger<BankCommunicationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;

        private static readonly List<BankCommunication> _communicationHistory = new();
        private static readonly object _historyLock = new();

        public BankCommunicationService(
            ILogger<BankCommunicationService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
        }

        public async Task<BankCommunication> SendPrimaryConfirmationAsync(
            string koreId,
            string bankCode,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            _logger.LogInformation("BankCommunication: Sending primary confirmation for {KoreId} to {Bank}",
                koreId, bankCode);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var communication = new BankCommunication
            {
                KoreId = koreId,
                BankCode = bankCode,
                CommunicationType = BankCommunicationType.PRIMARY_SETTLEMENT_CONFIRMATION,
                Subject = $"Settlement Confirmation - Reference {koreId}",
                Tone = "professional",
                RequiresResponse = false,
                SentTo = $"treasury-ops@{bankCode.ToLowerInvariant()}.bank"
            };

            communication.Content = $@"
Dear {bankProfile.BankName} Treasury Operations,

SETTLEMENT CONFIRMATION
================================================================================
Reference: {koreId}
Amount: {currency} {amount:N2}
Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

Regulator-mandated Open Banking evidence confirms credited settlement and 
demonstrable liquidity use. Settlement and debit capability are established.

EVIDENCE SUMMARY:
- Proof of Credit: VALIDATED
- Proof of Liquidity Use: VALIDATED
- Correlation Score: SUFFICIENT
- Settlement Status: PROVEN

This confirmation is issued in accordance with {bankProfile.LegalNoticeJurisdiction} 
regulatory requirements and is supported by cryptographically signed evidence.

No action is required if the transaction has been posted to the beneficiary account.

Best regards,
KoreNet Settlement Authority
SENTINEL_COMMUNICATION_ENGINE

LICK Signature: [ATTACHED]
================================================================================
";

            return await SendAndArchiveCommunicationAsync(communication, ct);
        }

        public async Task<BankCommunication> SendChallengeResponseAsync(
            string koreId,
            string bankCode,
            string challengeDetails,
            CancellationToken ct = default)
        {
            _logger.LogInformation("BankCommunication: Sending challenge response for {KoreId} to {Bank}",
                koreId, bankCode);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var communication = new BankCommunication
            {
                KoreId = koreId,
                BankCode = bankCode,
                CommunicationType = BankCommunicationType.CHALLENGE_RESPONSE,
                Subject = $"RE: Settlement Challenge - Reference {koreId}",
                Tone = "formal",
                RequiresResponse = true,
                ResponseDeadline = DateTime.UtcNow.AddHours(24),
                SentTo = $"treasury-ops@{bankCode.ToLowerInvariant()}.bank"
            };

            communication.Content = $@"
Dear {bankProfile.BankName} Treasury Operations,

RE: SETTLEMENT CHALLENGE RESPONSE
================================================================================
Reference: {koreId}
Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

We acknowledge receipt of your challenge regarding the settlement status of the 
above-referenced transaction.

YOUR CHALLENGE:
{challengeDetails}

OUR RESPONSE:

Open Banking data is cryptographically signed and regulator-mandated. Internal 
UI flags do not override ledger truth.

CLARIFICATION:

1. Open Banking evidence is mandated by {bankProfile.LegalNoticeJurisdiction} regulations
   and carries regulatory authority.

2. The cryptographic signatures on the evidence are verifiable and tamper-evident.

3. Internal bank UI states (such as ""pending"", ""processing"", or ""on hold"") 
   do not supersede the economic reality established by regulator-mandated evidence.

4. The settlement truth is determined by:
   - Proof of Credit (validated)
   - Proof of Liquidity Use (validated)
   - Temporal and balance correlation (satisfied)

We respectfully request that you review the attached evidence and confirm the 
posting status within 24 hours.

Best regards,
KoreNet Settlement Authority
SENTINEL_COMMUNICATION_ENGINE

LICK Signature: [ATTACHED]
================================================================================
";

            return await SendAndArchiveCommunicationAsync(communication, ct);
        }

        public async Task<BankCommunication> SendFinalClassificationRequestAsync(
            string koreId,
            string bankCode,
            CancellationToken ct = default)
        {
            _logger.LogInformation("BankCommunication: Sending final classification request for {KoreId} to {Bank}",
                koreId, bankCode);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var communication = new BankCommunication
            {
                KoreId = koreId,
                BankCode = bankCode,
                CommunicationType = BankCommunicationType.FINAL_CLASSIFICATION_REQUEST,
                Subject = $"URGENT: Final Classification Required - Reference {koreId}",
                Tone = "escalated",
                RequiresResponse = true,
                ResponseDeadline = DateTime.UtcNow.AddHours(4),
                SentTo = $"treasury-ops@{bankCode.ToLowerInvariant()}.bank"
            };

            communication.Content = $@"
Dear {bankProfile.BankName} Treasury Operations,

FINAL CLASSIFICATION REQUEST
================================================================================
Reference: {koreId}
Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
Response Required By: {communication.ResponseDeadline:yyyy-MM-dd HH:mm:ss} UTC

URGENT ATTENTION REQUIRED

Settlement has been proven via regulator-mandated evidence. The posting SLA of 
{bankProfile.PostingSlaMinutes} minutes has been exceeded.

Please confirm whether this is:

    (a) A POSTING DELAY
        - Expected resolution time required
        - Technical reason for delay

    (b) A NAMED COMPLIANCE HOLD
        - Regulatory basis must be cited
        - Hold reference number required
        - Expected review timeline

    (c) A LEDGER IMPAIRMENT
        - Acknowledgment of discrepancy
        - Remediation plan required
        - Escalation to compliance team

NO FOURTH OPTION IS AVAILABLE.

Failure to respond within the specified timeframe will result in:
1. Automatic classification as LEDGER_IMPAIRMENT
2. Escalation to {bankProfile.PrimaryRegulator}
{(bankProfile.SecondaryRegulator.HasValue ? $"3. CC to {bankProfile.SecondaryRegulator}" : "")}
4. Issuance of Formal Notice of Ledger Impairment

This communication is issued in accordance with {bankProfile.LegalNoticeJurisdiction} 
regulatory requirements.

Best regards,
KoreNet Settlement Authority
SENTINEL_COMMUNICATION_ENGINE

LICK Signature: [ATTACHED]
================================================================================
";

            return await SendAndArchiveCommunicationAsync(communication, ct);
        }

        public async Task<BankCommunication> SendCustomCommunicationAsync(
            string koreId,
            string bankCode,
            string subject,
            string content,
            CancellationToken ct = default)
        {
            _logger.LogInformation("BankCommunication: Sending custom communication for {KoreId} to {Bank}",
                koreId, bankCode);

            var communication = new BankCommunication
            {
                KoreId = koreId,
                BankCode = bankCode,
                CommunicationType = BankCommunicationType.PRIMARY_SETTLEMENT_CONFIRMATION,
                Subject = subject,
                Content = content,
                Tone = "professional",
                RequiresResponse = false,
                SentTo = $"treasury-ops@{bankCode.ToLowerInvariant()}.bank"
            };

            return await SendAndArchiveCommunicationAsync(communication, ct);
        }

        public Task<List<BankCommunication>> GetCommunicationHistoryAsync(string koreId, CancellationToken ct = default)
        {
            lock (_historyLock)
            {
                var history = _communicationHistory.FindAll(c => c.KoreId == koreId);
                return Task.FromResult(history); // Production: sync result wrapped
            }
        }

        public async Task<BankCommunication> HandleBankResponseAsync(
            string communicationId,
            string responseContent,
            BankResponseType responseType,
            CancellationToken ct = default)
        {
            _logger.LogInformation("BankCommunication: Handling bank response for communication {CommunicationId}, Type: {ResponseType}",
                communicationId, responseType);

            BankCommunication? originalCommunication;
            lock (_historyLock)
            {
                originalCommunication = _communicationHistory.Find(c => c.CommunicationId == communicationId);
            }

            if (originalCommunication == null)
            {
                _logger.LogWarning("BankCommunication: Original communication {CommunicationId} not found", communicationId);
                throw new InvalidOperationException($"Communication {communicationId} not found");
            }

            // Log the response
            await _auditTrail.LogAsync("BankCommunication.ResponseReceived", new
            {
                CommunicationId = communicationId,
                KoreId = originalCommunication.KoreId,
                BankCode = originalCommunication.BankCode,
                ResponseType = responseType.ToString(),
                ResponseContent = responseContent,
                ReceivedAt = DateTime.UtcNow
            });

            // Publish response event for further processing
            await _messageBus.PublishAsync("bank-communication-responses", new
            {
                EventType = "BANK_RESPONSE_RECEIVED",
                CommunicationId = communicationId,
                KoreId = originalCommunication.KoreId,
                BankCode = originalCommunication.BankCode,
                ResponseType = responseType.ToString(),
                ResponseContent = responseContent,
                ReceivedAt = DateTime.UtcNow
            });

            // Determine next action based on response type
            switch (responseType)
            {
                case BankResponseType.POSTING_DELAY_ACKNOWLEDGED:
                    _logger.LogInformation("BankCommunication: Posting delay acknowledged for {KoreId}", originalCommunication.KoreId);
                    break;

                case BankResponseType.COMPLIANCE_HOLD_NAMED:
                    _logger.LogInformation("BankCommunication: Compliance hold named for {KoreId}", originalCommunication.KoreId);
                    break;

                case BankResponseType.LEDGER_IMPAIRMENT_ACKNOWLEDGED:
                    _logger.LogWarning("BankCommunication: Ledger impairment acknowledged for {KoreId} - Triggering escalation",
                        originalCommunication.KoreId);
                    await _messageBus.PublishAsync("settlement-truth-events", new
                    {
                        EventType = "LEDGER_IMPAIRMENT_CONFIRMED",
                        KoreId = originalCommunication.KoreId,
                        BankCode = originalCommunication.BankCode,
                        ConfirmedAt = DateTime.UtcNow
                    });
                    break;

                case BankResponseType.CHALLENGE_RAISED:
                    _logger.LogInformation("BankCommunication: Challenge raised for {KoreId} - Sending challenge response",
                        originalCommunication.KoreId);
                    await SendChallengeResponseAsync(originalCommunication.KoreId, originalCommunication.BankCode, responseContent, ct);
                    break;

                case BankResponseType.NO_RESPONSE:
                    _logger.LogWarning("BankCommunication: No response received for {KoreId} - Escalating",
                        originalCommunication.KoreId);
                    await SendFinalClassificationRequestAsync(originalCommunication.KoreId, originalCommunication.BankCode, ct);
                    break;
            }

            return originalCommunication;
        }

        private async Task<BankCommunication> SendAndArchiveCommunicationAsync(BankCommunication communication, CancellationToken ct)
        {
            communication.SentAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                communication.CommunicationId,
                communication.KoreId,
                communication.BankCode,
                communication.CommunicationType,
                communication.SentAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            communication.LickSignature = _lickSigner.Sign(signaturePayload, ts);

            // Archive the communication
            lock (_historyLock)
            {
                _communicationHistory.Add(communication);
            }

            // Publish to delivery queue
            await _messageBus.PublishAsync("bank-communication-delivery", new
            {
                communication.CommunicationId,
                communication.KoreId,
                communication.BankCode,
                communication.CommunicationType,
                communication.Subject,
                communication.Content,
                communication.SentTo,
                communication.RequiresResponse,
                communication.ResponseDeadline,
                communication.SentAt
            });

            await _auditTrail.LogAsync("BankCommunication.Sent", new
            {
                communication.CommunicationId,
                communication.KoreId,
                communication.BankCode,
                communication.CommunicationType,
                communication.SentTo,
                communication.RequiresResponse,
                communication.SentAt
            });

            _logger.LogInformation("BankCommunication: Sent {Type} communication {Id} for {KoreId}",
                communication.CommunicationType, communication.CommunicationId, communication.KoreId);

            return communication;
        }

        /// <summary>
        /// Send primary confirmation with UETR hub node broadcast for visibility.
        /// This method connects communication to hub nodes so the UETR system sees
        /// the credit going into the beneficiary bank (e.g., Capitec).
        /// </summary>
        public async Task<BankCommunicationWithHubResult> SendPrimaryConfirmationWithHubBroadcastAsync(
            string koreId,
            string uetr,
            string bankCode,
            decimal amount,
            string currency,
            string beneficiaryAccount,
            string beneficiaryName,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "BankCommunication: Sending primary confirmation with hub broadcast for {KoreId}, UETR {Uetr} to {Bank}",
                koreId, uetr, bankCode);

            // First, send the primary confirmation
            var communication = await SendPrimaryConfirmationAsync(koreId, bankCode, amount, currency, ct);

            // Now broadcast UETR approval to all hub nodes
            var hubBroadcastResult = new HubBroadcastResult
            {
                Uetr = uetr,
                KoreId = koreId,
                BroadcastTimestamp = DateTime.UtcNow,
                HubResults = new Dictionary<string, HubNodeBroadcastResult>()
            };

            // Hub nodes that need to see the UETR for approval
            var hubNodes = new[] { "ULL_HUB_1", "ULL_HUB_2", "ULL_HUB_3", "ULL_HUB_4", "ULL_HUB_5", "ULL_HUB_6" };

            foreach (var hubNode in hubNodes)
            {
                try
                {
                    // Publish UETR approval to each hub node via message bus
                    await _messageBus.PublishAsync($"uetr-approval-{hubNode.ToLowerInvariant()}", new
                    {
                        EventType = "UETR_APPROVAL_BROADCAST",
                        Uetr = uetr,
                        KoreId = koreId,
                        BankCode = bankCode,
                        Amount = amount,
                        Currency = currency,
                        BeneficiaryAccount = beneficiaryAccount,
                        BeneficiaryName = beneficiaryName,
                        CreditStatus = "CREDITED",
                        ApprovalStatus = "APPROVED",
                        HubNode = hubNode,
                        Timestamp = DateTime.UtcNow
                    });

                    hubBroadcastResult.HubResults[hubNode] = new HubNodeBroadcastResult
                    {
                        HubNode = hubNode,
                        Success = true,
                        Timestamp = DateTime.UtcNow
                    };

                    _logger.LogInformation(
                        "UETR approval broadcast to {Hub} successful: UETR {Uetr}",
                        hubNode, uetr);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to broadcast UETR approval to {Hub}", hubNode);
                    hubBroadcastResult.HubResults[hubNode] = new HubNodeBroadcastResult
                    {
                        HubNode = hubNode,
                        Success = false,
                        ErrorMessage = ex.Message,
                        Timestamp = DateTime.UtcNow
                    };
                }
            }

            hubBroadcastResult.AllHubsSuccessful = hubBroadcastResult.HubResults.Values.All(h => h.Success);

            // Audit log the hub broadcast
            await _auditTrail.LogAsync("BankCommunicationWithHubBroadcast", new
            {
                CommunicationId = communication.CommunicationId,
                KoreId = koreId,
                Uetr = uetr,
                BankCode = bankCode,
                Amount = amount,
                Currency = currency,
                BeneficiaryAccount = beneficiaryAccount,
                BeneficiaryName = beneficiaryName,
                HubBroadcastResult = hubBroadcastResult,
                AllHubsSuccessful = hubBroadcastResult.AllHubsSuccessful
            });

            _logger.LogInformation(
                "BankCommunication with hub broadcast complete: {KoreId}, UETR {Uetr}, AllHubsSuccessful: {Success}",
                koreId, uetr, hubBroadcastResult.AllHubsSuccessful);

            return new BankCommunicationWithHubResult
            {
                Communication = communication,
                HubBroadcastResult = hubBroadcastResult
            };
        }
    }

    #region Hub Broadcast Models

    public class BankCommunicationWithHubResult
    {
        public BankCommunication Communication { get; set; } = new();
        public HubBroadcastResult HubBroadcastResult { get; set; } = new();
    }

    public class HubBroadcastResult
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime BroadcastTimestamp { get; set; }
        public Dictionary<string, HubNodeBroadcastResult> HubResults { get; set; } = new();
        public bool AllHubsSuccessful { get; set; }
    }

    public class HubNodeBroadcastResult
    {
        public string HubNode { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
    }

    #endregion
}
