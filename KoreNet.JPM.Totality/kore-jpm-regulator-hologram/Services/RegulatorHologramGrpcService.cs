using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.RegulatorHologram.Models;

namespace KoreNet.JPM.RegulatorHologram.Services
{
    public class RegulatorHologramGrpcService
    {
        private readonly ILogger<RegulatorHologramGrpcService> _logger;
        private readonly IRegulatorHologramService _hologramService;
        private readonly IComplianceValidationService _complianceService;
        private readonly IRegulatoryReportingService _reportingService;

        public RegulatorHologramGrpcService(
            ILogger<RegulatorHologramGrpcService> logger,
            IRegulatorHologramService hologramService,
            IComplianceValidationService complianceService,
            IRegulatoryReportingService reportingService)
        {
            _logger = logger;
            _hologramService = hologramService;
            _complianceService = complianceService;
            _reportingService = reportingService;
        }
    }
}
