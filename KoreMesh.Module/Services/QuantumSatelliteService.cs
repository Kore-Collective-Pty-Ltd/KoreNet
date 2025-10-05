using System;
using System.Threading.Tasks;
using Company.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreMesh.Module.Services
{
    public class QuantumSatelliteService : Company.Protos.QuantumSatelliteService.QuantumSatelliteServiceBase
    {
        private readonly ILogger<QuantumSatelliteService> _logger;

        public QuantumSatelliteService(ILogger<QuantumSatelliteService> logger)
        {
            _logger = logger;
        }

        public override async Task<QuantumSignalResponse> SendQuantumSignal(
            QuantumSignalRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "SendQuantumSignal called for satellite_id={SatelliteId}",
                    request.SatelliteId);

                var response = new QuantumSignalResponse
                {
                    Status = "RECEIVED",
                    ReceivedTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                _logger.LogInformation(
                    "Quantum signal received successfully at timestamp={Timestamp}",
                    response.ReceivedTimestamp);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing quantum signal: {Message}", ex.Message);

                return new QuantumSignalResponse
                {
                    Status = "FAILED",
                    ReceivedTimestamp = 0
                };
            }
        }
    }
}
