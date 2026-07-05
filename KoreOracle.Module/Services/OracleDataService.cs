using System;
using System.Threading.Tasks;
using Company.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreOracle.Module.Services
{
    public class OracleDataService : Company.Protos.OracleDataService.OracleDataServiceBase
    {
        private readonly ILogger<OracleDataService> _logger;

        public OracleDataService(ILogger<OracleDataService> logger)
        {
            _logger = logger;
        }

        public override async Task<OracleQueryResponse> Query(
            OracleQueryRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "Query called for query_id={QueryId}, source={Source}",
                    request.QueryId,
                    request.Source?.SourceName);

                var result = new OracleResult
                {
                    Status = "SUCCESS",
                    Data = $"Oracle data for query {request.QueryId}"
                };

                var response = new OracleQueryResponse
                {
                    Result = result,
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                _logger.LogInformation(
                    "Oracle query completed successfully: query_id={QueryId}",
                    request.QueryId);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing oracle query: {Message}", ex.Message);

                return new OracleQueryResponse
                {
                    Result = new OracleResult
                    {
                        Status = "FAILED",
                        Data = $"Query failed: {ex.Message}"
                    },
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
            }
        }
    }
}
