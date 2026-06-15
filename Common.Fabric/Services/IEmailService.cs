using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IEmailService
    {
        Task<EmailServiceResult> SendEmailAsync(
            string from,
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            string[]? cc = null,
            string[]? bcc = null,
            CancellationToken ct = default);

        Task<EmailServiceResult> SendOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default);

        Task<EmailServiceResult> SendTreasuryOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default);

        Task<EmailServiceResult> SendBankOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default);
    }

    public class EmailServiceResult
    {
        public bool Success { get; set; }
        public string? MessageId { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime SentAt { get; set; } = DateTime.UtcNow;
        public string? Provider { get; set; }
    }
}
