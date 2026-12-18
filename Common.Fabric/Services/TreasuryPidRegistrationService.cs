using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface ITreasuryPidRegistrationService
    {
        Task<bool> RegisterSasfinTreasuryPidCodesAsync();
        Task<List<string>> GetActivePidCodesAsync(string operation);
    }

    public class TreasuryPidRegistrationService : ITreasuryPidRegistrationService
    {
        private readonly IAuditTrail _auditTrail;

        public TreasuryPidRegistrationService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
        }

        public async Task<bool> RegisterSasfinTreasuryPidCodesAsync()
        {
            var pidCodes = new List<string>
            {
                "HSBC345689879",
                "HB-34568-W-6173-37588", 
                "IJ 64584-68433",
                "436257B890",
                "8K BARC GB 22",
                "BARCGB57772141840/875567843255445",
                "52727Y2788",
                "0U7095",
                "3547N65682T25",
                "G942-5640-1834-G9424-4676-505",
                "AMPTN4421/AG20200512A256",
                "B14561.1771.V16436"
            };

            await _auditTrail.LogAsync("SASFIN_TREASURY_PID_REGISTRATION", new 
            { 
                pidCount = pidCodes.Count,
                operation = "SASFIN_DISSOLUTION",
                institutions = new[] { "HSBC", "First Swiss" },
                amountLimit = "500B EUR",
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<List<string>> GetActivePidCodesAsync(string operation)
        {
            return new List<string>(); // Production: empty list return
        }
    }
}
