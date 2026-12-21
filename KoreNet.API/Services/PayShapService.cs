using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IPayShapService
    {
        Task<PayShapPaymentResult> SendInstantPaymentAsync(PayShapPaymentRequest request, CancellationToken ct = default);
        Task<PayShapRtpResult> CreateRequestToPayAsync(PayShapRtpRequest request, CancellationToken ct = default);
        Task<PayShapProxyResult> ResolveProxyAsync(string proxyType, string proxyValue, CancellationToken ct = default);
        Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId, CancellationToken ct = default);
        Task<PayShapQrResult> GenerateQrCodeAsync(string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default);
        PayShapParticipantBank[] GetParticipatingBanks();
    }

    /// <summary>
    /// Production PayShap facade — delegates to <see cref="IPayShapApiConnector"/> (BankservAfrica switch).
    /// Avoids self-proxy loops through the KoreNet API gateway.
    /// </summary>
    public sealed class PayShapService : IPayShapService
    {
        private const decimal MaxTxnAmountZar = 56_000m;

        private static readonly PayShapParticipantBank[] ParticipatingBanks =
        {
            new("SBZAZAJJ", "Standard Bank",      "ZA", "0051"),
            new("ABSAZAJJ", "Absa Bank",           "ZA", "632005"),
            new("FIRNZAJJ", "First National Bank", "ZA", "250655"),
            new("NEDSZAJJ", "Nedbank",             "ZA", "198765"),
            new("CABORAJJ", "Capitec Bank",        "ZA", "470010"),
            new("IVESZAJJ", "Investec",            "ZA", "580105"),
            new("DISCZAJJ", "Discovery Bank",      "ZA", "679000"),
            new("CBZAZAJJ", "TymeBank",            "ZA", "678910"),
            new("ZERMZAJJ", "Bank Zero",           "ZA", "888000"),
            new("AFRIZAJJ", "African Bank",        "ZA", "430000"),
            new("BIDVZAJJ", "Bidvest Bank",        "ZA", "462005"),
            new("SASFZAJJ", "Sasfin Bank",         "ZA", "683000"),
            new("GRNDZAJJ", "Grindrod Bank",       "ZA", "584000"),
            new("SAPOZAJJ", "SA Post Bank",        "ZA", "460005"),
        };

        private readonly IPayShapApiConnector _connector;
        private readonly ILogger<PayShapService> _logger;
        private readonly IAuditTrail _auditTrail;

        public PayShapService(
            IPayShapApiConnector connector,
            ILogger<PayShapService> logger,
            IAuditTrail auditTrail)
        {
            _connector = connector;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public PayShapParticipantBank[] GetParticipatingBanks() => ParticipatingBanks;

        public async Task<PayShapPaymentResult> SendInstantPaymentAsync(
            PayShapPaymentRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0 || request.Amount > MaxTxnAmountZar)
                throw new ArgumentException(
                    $"PayShap amount must be > 0 and ≤ R{MaxTxnAmountZar:N0}. Got R{request.Amount:N2}.");

            _logger.LogInformation(
                "PayShap: credit push R{Amount} from {SenderBank} to {ReceiverBank}",
                request.Amount, request.SenderBic, request.ReceiverBic);

            await _auditTrail.LogAsync("PayShap.SendInstantPayment",
                new { amount = request.Amount, senderBic = request.SenderBic, receiverBic = request.ReceiverBic, reference = request.Reference });

            return await _connector.SubmitCreditTransferAsync(request, ct);
        }

        public async Task<PayShapRtpResult> CreateRequestToPayAsync(
            PayShapRtpRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0 || request.Amount > MaxTxnAmountZar)
                throw new ArgumentException($"PayShap RTP amount must be > 0 and ≤ R{MaxTxnAmountZar:N0}.");

            _logger.LogInformation("PayShap: RTP R{Amount} from payer proxy {PayerProxy}", request.Amount, request.PayerProxy);
            await _auditTrail.LogAsync("PayShap.CreateRTP", new { amount = request.Amount, payerProxy = request.PayerProxy });
            return await _connector.SubmitRequestToPayAsync(request, ct);
        }

        public Task<PayShapProxyResult> ResolveProxyAsync(string proxyType, string proxyValue, CancellationToken ct = default)
        {
            var validTypes = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "MOBILE", "ID", "EMAIL" };
            if (!validTypes.Contains(proxyType))
                throw new ArgumentException($"PayShap proxy type must be MOBILE, ID, or EMAIL. Got: {proxyType}");

            _logger.LogInformation("PayShap: resolving proxy {ProxyType}", proxyType.ToUpperInvariant());
            return _connector.ResolveProxyAsync(proxyType, proxyValue, ct);
        }

        public Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId, CancellationToken ct = default)
        {
            _logger.LogInformation("PayShap: fetching transaction status {TxnId}", txnId);
            return _connector.GetTransactionStatusAsync(txnId, ct);
        }

        public async Task<PayShapQrResult> GenerateQrCodeAsync(
            string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default)
        {
            if (amount > MaxTxnAmountZar)
                throw new ArgumentException($"PayShap QR amount must be ≤ R{MaxTxnAmountZar:N0}.");

            _logger.LogInformation("PayShap: generating QR R{Amount} for {BeneficiaryAccount}", amount, beneficiaryAccount);
            await _auditTrail.LogAsync("PayShap.GenerateQR", new { amount, beneficiaryAccount, reference });
            return await _connector.GenerateQrCodeAsync(beneficiaryAccount, beneficiaryBank, amount, reference, ct);
        }
    }

    public sealed class PayShapPaymentRequest
    {
        public string SenderBic { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string? SenderProxy { get; set; }
        public string ReceiverBic { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string? ReceiverProxy { get; set; }
        public decimal Amount { get; set; }
        public string? Reference { get; set; }
    }

    public sealed class PayShapRtpRequest
    {
        public string RequesterBic { get; set; } = string.Empty;
        public string RequesterAccount { get; set; } = string.Empty;
        public string? RequesterProxy { get; set; }
        public string PayerBic { get; set; } = string.Empty;
        public string PayerProxy { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Description { get; set; } = string.Empty;
        public int ExpiryMinutes { get; set; } = 30;
    }

    public sealed class PayShapPaymentResult
    {
        public string TxnId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public int SettlementTimeMs { get; set; }
        public string SealHash { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public sealed class PayShapRtpResult
    {
        public string RtpId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime ExpiresAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public sealed class PayShapProxyResult
    {
        public string ProxyType { get; set; } = string.Empty;
        public string ProxyValue { get; set; } = string.Empty;
        public string ResolvedBank { get; set; } = string.Empty;
        public string ResolvedBic { get; set; } = string.Empty;
        public string ResolvedAccount { get; set; } = string.Empty;
        public string ResolvedName { get; set; } = string.Empty;
        public bool Active { get; set; }
        public DateTime ResolvedAt { get; set; }
    }

    public sealed class PayShapTransactionStatus
    {
        public string TxnId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class PayShapQrResult
    {
        public string QrId { get; set; } = string.Empty;
        public string QrPayload { get; set; } = string.Empty;
        public string QrImageBase64 { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime ExpiresAt { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public sealed record PayShapParticipantBank(string Bic, string Name, string Country, string BranchCode);
}
