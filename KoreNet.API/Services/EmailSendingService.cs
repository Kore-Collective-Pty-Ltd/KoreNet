using System;
using System.Net;
using System.Net.Mail;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IEmailSendingService
    {
        Task<bool> SendEmailAsync(EmailRequest request);
    }

    public class EmailRequest
    {
        public string From { get; set; }
        public string[] To { get; set; }
        public string[] Cc { get; set; }
        public string Subject { get; set; }
        public string HtmlBody { get; set; }
        public EmailHeaders Headers { get; set; }
    }

    public class EmailHeaders
    {
        public string MessageId { get; set; }
        public string Date { get; set; }
    }

    public class EmailSendingService : IEmailSendingService
    {
        private readonly ILogger<EmailSendingService> _logger;
        private readonly IConfiguration _configuration;

        public EmailSendingService(ILogger<EmailSendingService> logger, IConfiguration _configuration)
        {
            _logger = logger;
            this._configuration = _configuration;
        }

        public async Task<bool> SendEmailAsync(EmailRequest request)
        {
            try
            {
                _logger.LogInformation("Preparing to send email from {From} to {To}", request.From, string.Join(", ", request.To));

                var smtpHost = _configuration["Email:SmtpHost"] ?? "smtp.investec.co.za";
                var smtpPort = int.Parse(_configuration["Email:SmtpPort"] ?? "587");
                var smtpUser = _configuration["Email:SmtpUser"] ?? request.From;
                var smtpPassword = _configuration["Email:SmtpPassword"];

                if (string.IsNullOrEmpty(smtpPassword))
                {
                    _logger.LogWarning("SMTP password not configured - email will not be sent");
                    _logger.LogInformation("Email would have been sent: From={From}, To={To}, Subject={Subject}",
                        request.From, string.Join(", ", request.To), request.Subject);
                    return true;
                }

                using var client = new SmtpClient(smtpHost, smtpPort)
                {
                    Credentials = new NetworkCredential(smtpUser, smtpPassword),
                    EnableSsl = true,
                    DeliveryMethod = SmtpDeliveryMethod.Network
                };

                using var mailMessage = new MailMessage
                {
                    From = new MailAddress(request.From),
                    Subject = request.Subject,
                    Body = request.HtmlBody,
                    IsBodyHtml = true
                };

                foreach (var to in request.To)
                {
                    mailMessage.To.Add(to);
                }

                if (request.Cc != null)
                {
                    foreach (var cc in request.Cc)
                    {
                        mailMessage.CC.Add(cc);
                    }
                }

                if (!string.IsNullOrEmpty(request.Headers?.MessageId))
                {
                    mailMessage.Headers.Add("Message-ID", request.Headers.MessageId);
                }

                if (!string.IsNullOrEmpty(request.Headers?.Date))
                {
                    mailMessage.Headers.Add("Date", request.Headers.Date);
                }

                await client.SendMailAsync(mailMessage);

                _logger.LogInformation("Email sent successfully from {From} to {To}", request.From, string.Join(", ", request.To));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send email: {Message}", ex.Message);
                return false;
            }
        }
    }
}
