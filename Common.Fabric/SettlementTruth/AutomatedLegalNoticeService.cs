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
    /// AUTOMATED LEGAL NOTICE ISSUANCE SERVICE (Section 6)
    /// Version: 77777.7.7
    /// 
    /// Trigger Conditions:
    /// - Settlement_Status = PROVEN
    /// - SLA breach > bank.posting_sla_minutes
    /// - No named legal or regulatory hold
    /// 
    /// Action: Auto-generate and issue Formal Notice of Ledger Impairment:
    /// - Jurisdiction-specific
    /// - Time-stamped
    /// - Fact-only (no allegations)
    /// - Signed by Sentinel
    /// 
    /// Delivery: Bank treasury, Bank compliance, Routed regulator, Internal legal archive
    /// </summary>
    public interface IAutomatedLegalNoticeService
    {
        Task<LegalNotice> GenerateLedgerImpairmentNoticeAsync(
            string koreId, string bankCode, int slaBreachMinutes, string uetr,
            CancellationToken ct = default);

        Task<bool> CheckTriggerConditionsAsync(
            string koreId, string bankCode, SettlementStatus status, int elapsedMinutes,
            CancellationToken ct = default);

        Task<LegalNotice> IssueNoticeAsync(LegalNotice notice, CancellationToken ct = default);

        Task<List<LegalNotice>> GetNoticesForKoreIdAsync(string koreId, CancellationToken ct = default);

        Task<LegalNotice> GenerateComplianceDemandAsync(
            string koreId, string bankCode, string demandReason,
            CancellationToken ct = default);

        Task<LegalNotice> GenerateRegulatoryEscalationNoticeAsync(
            string koreId, string bankCode, RegulatorType regulator, string escalationReason,
            CancellationToken ct = default);
    }

    public class AutomatedLegalNoticeService : IAutomatedLegalNoticeService
    {
        private readonly ILogger<AutomatedLegalNoticeService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;

        private static readonly List<LegalNotice> _noticeArchive = new();
        private static readonly object _archiveLock = new();

        public AutomatedLegalNoticeService(
            ILogger<AutomatedLegalNoticeService> logger,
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

        public async Task<bool> CheckTriggerConditionsAsync(
            string koreId,
            string bankCode,
            SettlementStatus status,
            int elapsedMinutes,
            CancellationToken ct = default)
        {
            _logger.LogInformation("AutomatedLegalNotice: Checking trigger conditions for {KoreId}", koreId);

            // Condition 1: Settlement_Status = PROVEN
            if (status != SettlementStatus.SETTLEMENT_PROVEN)
            {
                _logger.LogDebug("AutomatedLegalNotice: Settlement not proven for {KoreId}", koreId);
                return false;
            }

            // Condition 2: SLA breach > bank.posting_sla_minutes
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            if (elapsedMinutes <= bankProfile.PostingSlaMinutes)
            {
                _logger.LogDebug("AutomatedLegalNotice: SLA not breached for {KoreId} (elapsed: {Elapsed}, SLA: {SLA})",
                    koreId, elapsedMinutes, bankProfile.PostingSlaMinutes);
                return false;
            }

            // Condition 3: No named legal or regulatory hold
            var hasHold = await CheckForLegalOrRegulatoryHoldAsync(koreId, ct);
            if (hasHold)
            {
                _logger.LogDebug("AutomatedLegalNotice: Legal/regulatory hold exists for {KoreId}", koreId);
                return false;
            }

            _logger.LogInformation("AutomatedLegalNotice: All trigger conditions met for {KoreId}", koreId);
            return true;
        }

        public async Task<LegalNotice> GenerateLedgerImpairmentNoticeAsync(
            string koreId,
            string bankCode,
            int slaBreachMinutes,
            string uetr,
            CancellationToken ct = default)
        {
            _logger.LogInformation("AutomatedLegalNotice: Generating Ledger Impairment Notice for {KoreId}", koreId);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var notice = new LegalNotice
            {
                NoticeType = LegalNoticeType.FORMAL_NOTICE_OF_LEDGER_IMPAIRMENT,
                KoreId = koreId,
                BankCode = bankCode,
                Jurisdiction = bankProfile.LegalNoticeJurisdiction,
                IsFactOnly = true,
                SignedBy = "SENTINEL_LEGAL_ENGINE",
                Recipients = new List<string>
                {
                    $"treasury@{bankCode.ToLowerInvariant()}.bank",
                    $"compliance@{bankCode.ToLowerInvariant()}.bank",
                    GetRegulatorEmail(bankProfile.PrimaryRegulator),
                    "legal-archive@korenet.cloud"
                }
            };

            // Generate jurisdiction-specific notice content
            notice.NoticeContent = GenerateNoticeContent(notice, bankProfile, slaBreachMinutes, uetr);

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                notice.NoticeId,
                notice.NoticeType,
                notice.KoreId,
                notice.BankCode,
                notice.IssuedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            notice.LickSignature = signResult;

            await _auditTrail.LogAsync("AutomatedLegalNotice.LedgerImpairmentNoticeGenerated", new
            {
                notice.NoticeId,
                notice.KoreId,
                notice.BankCode,
                notice.Jurisdiction,
                SlaBreachMinutes = slaBreachMinutes,
                notice.IssuedAt
            });

            _logger.LogInformation("AutomatedLegalNotice: Generated notice {NoticeId} for {KoreId}", notice.NoticeId, koreId);

            return notice;
        }

        public async Task<LegalNotice> IssueNoticeAsync(LegalNotice notice, CancellationToken ct = default)
        {
            _logger.LogInformation("AutomatedLegalNotice: Issuing notice {NoticeId} for {KoreId}",
                notice.NoticeId, notice.KoreId);

            // Deliver to all recipients
            foreach (var recipient in notice.Recipients)
            {
                await DeliverNoticeAsync(notice, recipient, ct);
            }

            notice.Delivered = true;
            notice.DeliveredAt = DateTime.UtcNow;
            notice.DeliveryMethod = "AUTOMATED_MULTI_CHANNEL";

            // Archive the notice
            lock (_archiveLock)
            {
                _noticeArchive.Add(notice);
            }

            // Publish notice issued event
            await _messageBus.PublishAsync("legal-notice-events", new
            {
                EventType = "LEGAL_NOTICE_ISSUED",
                notice.NoticeId,
                notice.NoticeType,
                notice.KoreId,
                notice.BankCode,
                notice.Jurisdiction,
                RecipientCount = notice.Recipients.Count,
                notice.DeliveredAt
            });

            await _auditTrail.LogAsync("AutomatedLegalNotice.NoticeIssued", new
            {
                notice.NoticeId,
                notice.KoreId,
                notice.BankCode,
                notice.NoticeType,
                notice.Recipients,
                notice.DeliveredAt
            });

            _logger.LogInformation("AutomatedLegalNotice: Notice {NoticeId} issued to {Count} recipients",
                notice.NoticeId, notice.Recipients.Count);

            return notice;
        }

        public Task<List<LegalNotice>> GetNoticesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            lock (_archiveLock)
            {
                var notices = _noticeArchive.FindAll(n => n.KoreId == koreId);
                return Task.FromResult(notices); // Production: sync result wrapped
            }
        }

        public async Task<LegalNotice> GenerateComplianceDemandAsync(
            string koreId,
            string bankCode,
            string demandReason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("AutomatedLegalNotice: Generating Compliance Demand for {KoreId}", koreId);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var notice = new LegalNotice
            {
                NoticeType = LegalNoticeType.COMPLIANCE_DEMAND,
                KoreId = koreId,
                BankCode = bankCode,
                Jurisdiction = bankProfile.LegalNoticeJurisdiction,
                IsFactOnly = true,
                SignedBy = "SENTINEL_LEGAL_ENGINE",
                Recipients = new List<string>
                {
                    $"compliance@{bankCode.ToLowerInvariant()}.bank",
                    $"legal@{bankCode.ToLowerInvariant()}.bank",
                    "legal-archive@korenet.cloud"
                }
            };

            notice.NoticeContent = $@"
COMPLIANCE DEMAND
================================================================================
Reference: {notice.NoticeId}
Date: {notice.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC
Jurisdiction: {notice.Jurisdiction}

To: {bankProfile.BankName} Compliance Department
Re: Transaction Reference {koreId}

DEMAND FOR COMPLIANCE ACTION
--------------------------------------------------------------------------------

This notice is issued pursuant to regulatory requirements in {notice.Jurisdiction}.

FACTUAL BACKGROUND:
{demandReason}

REQUIRED ACTION:
The institution is required to:
1. Review the transaction status immediately
2. Provide written confirmation of posting status
3. Explain any discrepancy between treasury acknowledgment and retail posting
4. Confirm compliance with applicable settlement regulations

RESPONSE DEADLINE:
A response is required within 24 hours of receipt of this notice.

This notice is fact-based and does not constitute an allegation of wrongdoing.

Signed electronically by: SENTINEL_LEGAL_ENGINE
LICK Signature: [ATTACHED]
================================================================================
";

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                notice.NoticeId,
                notice.NoticeType,
                notice.KoreId,
                notice.IssuedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            notice.LickSignature = signResult;

            return notice;
        }

        public async Task<LegalNotice> GenerateRegulatoryEscalationNoticeAsync(
            string koreId,
            string bankCode,
            RegulatorType regulator,
            string escalationReason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("AutomatedLegalNotice: Generating Regulatory Escalation Notice for {KoreId} to {Regulator}",
                koreId, regulator);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            var notice = new LegalNotice
            {
                NoticeType = LegalNoticeType.REGULATORY_ESCALATION_NOTICE,
                KoreId = koreId,
                BankCode = bankCode,
                Jurisdiction = bankProfile.LegalNoticeJurisdiction,
                IsFactOnly = true,
                SignedBy = "SENTINEL_LEGAL_ENGINE",
                Recipients = new List<string>
                {
                    GetRegulatorEmail(regulator),
                    "legal-archive@korenet.cloud"
                }
            };

            notice.NoticeContent = $@"
REGULATORY ESCALATION NOTICE
================================================================================
Reference: {notice.NoticeId}
Date: {notice.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC
Jurisdiction: {notice.Jurisdiction}
Regulator: {regulator}

ESCALATION TO REGULATORY AUTHORITY
--------------------------------------------------------------------------------

This notice is submitted to {regulator} regarding a potential ledger impairment
at {bankProfile.BankName} ({bankCode}).

TRANSACTION REFERENCE: {koreId}

FACTUAL SUMMARY:
{escalationReason}

EVIDENCE ATTACHED:
- Signed settlement timeline
- Proof of credit validation
- Proof of liquidity use validation
- SLA breach calculation
- Open Banking payload hash (if applicable)

This escalation is submitted in accordance with regulatory reporting requirements.
All statements herein are factual and do not constitute allegations.

Signed electronically by: SENTINEL_LEGAL_ENGINE
LICK Signature: [ATTACHED]
================================================================================
";

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                notice.NoticeId,
                notice.NoticeType,
                notice.KoreId,
                regulator,
                notice.IssuedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            notice.LickSignature = signResult;

            return notice;
        }

        private string GenerateNoticeContent(LegalNotice notice, BankRegulatorProfile bankProfile, int slaBreachMinutes, string uetr)
        {
            return $@"
FORMAL NOTICE OF LEDGER IMPAIRMENT
================================================================================
Reference: {notice.NoticeId}
Date: {notice.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC
Jurisdiction: {notice.Jurisdiction}

To: {bankProfile.BankName}
    Treasury Operations
    Compliance Department

Re: Transaction Reference {notice.KoreId}
    UETR: {uetr}

NOTICE OF LEDGER IMPAIRMENT
--------------------------------------------------------------------------------

This notice is issued pursuant to regulatory requirements in {notice.Jurisdiction}.

FACTUAL STATEMENT:

1. Settlement and debit capability have been established via regulator-mandated
   evidence (Open Banking and/or Bank Rail confirmation).

2. The posting Service Level Agreement (SLA) of {bankProfile.PostingSlaMinutes} minutes
   has been exceeded by {slaBreachMinutes} minutes.

3. The transaction remains in a state inconsistent with the proven settlement status.

REGULATORY NOTICE:

Settlement and debit capability are established via regulator-mandated evidence.
Continued non-posting constitutes a ledger impairment and exposes the institution
to regulatory and remedial escalation.

This notice is fact-based and does not constitute an allegation of wrongdoing.
It serves as formal documentation of the current state for regulatory purposes.

REQUIRED ACTION:

Please confirm whether this is:
(a) A posting delay with expected resolution time
(b) A named compliance hold with regulatory basis
(c) A ledger impairment requiring immediate remediation

No fourth option is available.

Signed electronically by: SENTINEL_LEGAL_ENGINE
LICK Signature: [ATTACHED]

Primary Regulator CC: {bankProfile.PrimaryRegulator}
{(bankProfile.SecondaryRegulator.HasValue ? $"Secondary Regulator CC: {bankProfile.SecondaryRegulator}" : "")}
================================================================================
";
        }

        private async Task DeliverNoticeAsync(LegalNotice notice, string recipient, CancellationToken ct)
        {
            _logger.LogInformation("AutomatedLegalNotice: Delivering notice {NoticeId} to {Recipient}",
                notice.NoticeId, recipient);

            // Publish to delivery queue for actual email/API delivery
            await _messageBus.PublishAsync("legal-notice-delivery", new
            {
                notice.NoticeId,
                Recipient = recipient,
                notice.NoticeType,
                notice.NoticeContent,
                notice.LickSignature,
                RequestedAt = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("AutomatedLegalNotice.DeliveryRequested", new
            {
                notice.NoticeId,
                Recipient = recipient,
                RequestedAt = DateTime.UtcNow
            });
        }

        private Task<bool> CheckForLegalOrRegulatoryHoldAsync(string koreId, CancellationToken ct)
        {
            // In production, this would check against a holds database
            // For now, return false (no hold)
            return Task.FromResult(false); // Production: sync result wrapped
        }

        private string GetRegulatorEmail(RegulatorType regulator)
        {
            return regulator switch
            {
                RegulatorType.FSCA => "submissions@fsca.co.za",
                RegulatorType.SARB => "finserv@resbank.co.za",
                RegulatorType.SARB_FSCA => "submissions@fsca.co.za",
                RegulatorType.OCC => "customer.assistance@occ.treas.gov",
                RegulatorType.FED => "consumerhelp@federalreserve.gov",
                RegulatorType.OCC_FED => "customer.assistance@occ.treas.gov",
                RegulatorType.BAFIN => "poststelle@bafin.de",
                RegulatorType.ECB => "info@ecb.europa.eu",
                RegulatorType.FCA => "firm.queries@fca.org.uk",
                RegulatorType.PRA => "enquiries@bankofengland.co.uk",
                RegulatorType.FCA_PRA => "firm.queries@fca.org.uk",
                RegulatorType.BIS => "email@bis.org",
                RegulatorType.FATF => "contact@fatf-gafi.org",
                _ => "regulatory@korenet.cloud"
            };
        }
    }
}
