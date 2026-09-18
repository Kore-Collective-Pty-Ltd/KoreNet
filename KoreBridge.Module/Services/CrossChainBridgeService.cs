using System;
using System.Threading.Tasks;
using Company.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services
{
    public class CrossChainBridgeGrpcService : Company.Protos.CrossChainBridgeService.CrossChainBridgeServiceBase
    {
        private readonly ILogger<CrossChainBridgeGrpcService> _logger;

        public CrossChainBridgeGrpcService(ILogger<CrossChainBridgeGrpcService> logger)
        {
            _logger = logger;
        }

        /// <summary>
        /// Fails closed. This RPC previously minted a timestamp-derived
        /// transaction id and answered <c>Status="COMPLETED"</c> /
        /// "Cross-chain transfer completed successfully" without contacting the
        /// source chain, the destination chain, or any settlement component —
        /// a caller could not distinguish that reply from a real settled
        /// transfer. On a cross-chain bridge that is a fund-loss-class
        /// misreport, so the false success has been removed rather than
        /// reinterpreted.
        ///
        /// No lock/mint/burn/release path is implemented behind this RPC. Until
        /// one exists and can prove both legs on-chain, the correct answer is an
        /// explicit refusal. Callers requiring cross-chain execution must use
        /// the orchestration surface, which requires caller-supplied on-chain
        /// evidence.
        /// </summary>
        public override Task<BridgeTransferResponse> Transfer(
            BridgeTransferRequest request,
            ServerCallContext context)
        {
            _logger.LogWarning(
                "Transfer refused (unimplemented): {SourceChain} -> {DestChain}, Amount={Amount}. " +
                "No source-chain or destination-chain execution path is wired behind this RPC.",
                request.SourceChain?.ChainName,
                request.DestinationChain?.ChainName,
                request.Amount);

            throw new RpcException(new Status(
                StatusCode.Unimplemented,
                "CrossChainBridgeService.Transfer is not implemented. This RPC performs no " +
                "source-chain or destination-chain execution and therefore cannot report a " +
                "transfer outcome. It fails closed instead of returning an unverified COMPLETED."));
        }
    }
}
