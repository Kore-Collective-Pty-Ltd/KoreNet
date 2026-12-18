using System;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KorePulse.Module.Services
{
    public class PulseService
    {
        protected readonly IEncryptionService _encryption;
        protected readonly IAuditTrail _auditTrail;

        public PulseService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<double> CalculatePollingFrequencyAsync(int transactions24h, double alpha = 0.1)
        {
            var fMin = 1.0;
            var frequency = Math.Max(fMin, Math.Log(transactions24h + 1) / alpha);

            await _auditTrail.LogAsync("PollingFrequencyCalculated", new
            {
                transactions24h,
                alpha,
                frequency,
                timestamp = DateTime.UtcNow
            });

            return frequency;
        }

        public async Task ProcessIngestionAsync(string source, string data)
        {
            try
            {
                var dataHash = await _encryption.GenerateHashAsync(data);

                await _auditTrail.LogAsync("DataIngested", new
                {
                    source,
                    dataHash,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IngestionError", new { source, error = ex.Message });
                throw;
            }
        }
    }
}
