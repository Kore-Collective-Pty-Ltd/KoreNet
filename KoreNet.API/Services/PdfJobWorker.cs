using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class PdfJobWorker : BackgroundService
    {
        private readonly IPdfJobQueue _queue;
        private readonly IPdfConfirmationService _pdfService;
        private readonly ILogger<PdfJobWorker> _logger;

        public PdfJobWorker(IPdfJobQueue queue, IPdfConfirmationService pdfService, ILogger<PdfJobWorker> logger)
        {
            _queue = queue;
            _pdfService = pdfService;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            while (!stoppingToken.IsCancellationRequested)
            {
                if (_queue.TryDequeue(out var transferId))
                {
                    var delay = TimeSpan.FromSeconds(2);
                    for (var attempt = 1; attempt <= 3; attempt++)
                    {
                        try
                        {
                            await _pdfService.GenerateOrRegenerateAsync(transferId, stoppingToken);
                            break;
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "MT103 PDF generation failed for {TransferId} attempt {Attempt}", transferId, attempt);
                            if (attempt == 3) break;
                            await Task.Delay(delay, stoppingToken);
                            delay = TimeSpan.FromSeconds(delay.TotalSeconds * 2);
                        }
                    }
                }
                else
                {
                    // No jobs in queue, wait before checking again to avoid busy loop
                    await Task.Delay(TimeSpan.FromMilliseconds(100), stoppingToken);
                }
            }
        }
    }
}
