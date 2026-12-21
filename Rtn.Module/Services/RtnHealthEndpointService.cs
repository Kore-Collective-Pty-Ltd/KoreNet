using System.Net;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Rtn.Module.Services
{
    /// <summary>Minimal HTTP listener exposing /health on the port the
    /// deployment probes expect (default 8780). Readiness/liveness only —
    /// it answers 200 while the host is alive and nothing else.</summary>
    public sealed class RtnHealthEndpointService : BackgroundService
    {
        private readonly ILogger<RtnHealthEndpointService> _logger;
        private readonly int _port;

        public RtnHealthEndpointService(IConfiguration configuration,
            ILogger<RtnHealthEndpointService> logger)
        {
            _logger = logger;
            _port = int.TryParse(configuration["Rtn:HealthPort"], out var p) ? p : 8780;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            using var listener = new HttpListener();
            listener.Prefixes.Add($"http://+:{_port}/");
            try { listener.Start(); }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTN health listener failed to bind :{Port}", _port);
                return;
            }
            _logger.LogInformation("RTN service (OMEGA_FINAL) on http://0.0.0.0:{Port}", _port);
            var ok = Encoding.UTF8.GetBytes("{\"status\":\"healthy\"}");
            while (!stoppingToken.IsCancellationRequested)
            {
                HttpListenerContext ctx;
                try { ctx = await listener.GetContextAsync(); }
                catch (Exception) when (stoppingToken.IsCancellationRequested) { break; }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "RTN health listener accept failed");
                    continue;
                }
                _ = Task.Run(() =>
                {
                    try
                    {
                        ctx.Response.StatusCode = ctx.Request.Url?.AbsolutePath == "/health" ? 200 : 404;
                        ctx.Response.ContentType = "application/json";
                        ctx.Response.OutputStream.Write(ok, 0, ok.Length);
                        ctx.Response.OutputStream.Close();
                    }
                    catch { /* client gone — nothing to do */ }
                }, stoppingToken);
            }
        }
    }
}
