using Grpc.Core;
using KoreNet.JPM.Gateway.Handlers;

namespace KoreNet.JPM.Gateway.Services;

public class JPMGatewayGrpcService
{
    private readonly IJPMPaymentHandler _paymentHandler;
    private readonly IJPMSettlementHandler _settlementHandler;
    private readonly IJPMVisibilityHandler _visibilityHandler;
    private readonly IJPMRegulatorHandler _regulatorHandler;
    private readonly ILogger<JPMGatewayGrpcService> _logger;

    public JPMGatewayGrpcService(
        IJPMPaymentHandler paymentHandler,
        IJPMSettlementHandler settlementHandler,
        IJPMVisibilityHandler visibilityHandler,
        IJPMRegulatorHandler regulatorHandler,
        ILogger<JPMGatewayGrpcService> logger)
    {
        _paymentHandler = paymentHandler;
        _settlementHandler = settlementHandler;
        _visibilityHandler = visibilityHandler;
        _regulatorHandler = regulatorHandler;
        _logger = logger;
    }
}
