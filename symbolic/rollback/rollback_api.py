#!/usr/bin/env python3
"""
Rollback gRPC Service for KoreNet Integration
Exposes SymbolicRollbackSystem via gRPC for C# integration
"""

import grpc
from concurrent import futures
import asyncio
import logging
import json
from datetime import datetime
from symbolic.rollback.rollback_system import SymbolicRollbackSystem

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("RollbackGrpcService")

try:
    from symbolic.rollback import rollback_pb2
    from symbolic.rollback import rollback_pb2_grpc
except ImportError:
    logger.warning("gRPC proto files not generated. Run: python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. symbolic/rollback/rollback.proto")
    import sys
    sys.exit(1)

class RollbackServicer(rollback_pb2_grpc.RollbackServiceServicer):
    def __init__(self):
        self.rollback_system = SymbolicRollbackSystem()
        
    def CreateRollbackPoint(self, request, context):
        try:
            logger.info(f"Creating rollback point for component: {request.component}")
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            state_data = json.loads(request.state_data_json)
            dependencies = list(request.dependencies) if request.dependencies else []
            
            rollback_point = loop.run_until_complete(
                self.rollback_system.create_rollback_point(
                    component=request.component,
                    version=request.version,
                    description=request.description,
                    state_data=state_data,
                    dependencies=dependencies
                )
            )
            
            loop.close()
            
            logger.info(f"Rollback point created: {rollback_point.rollback_id}")
            
            return rollback_pb2.RollbackPointResponse(
                success=True,
                rollback_id=rollback_point.rollback_id,
                version=rollback_point.version,
                description=rollback_point.description,
                component=rollback_point.component,
                timestamp=rollback_point.timestamp,
                state_hash=rollback_point.state_hash,
                verification_proof=rollback_point.verification_proof or ""
            )
            
        except Exception as e:
            logger.error(f"Failed to create rollback point: {str(e)}")
            return rollback_pb2.RollbackPointResponse(
                success=False,
                error_message=str(e)
            )
    
    def ExecuteRollback(self, request, context):
        try:
            logger.info(f"Executing rollback: {request.rollback_id} (type: {request.rollback_type})")
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            result = loop.run_until_complete(
                self.rollback_system.execute_rollback(
                    rollback_id=request.rollback_id,
                    rollback_type=request.rollback_type or 'soft',
                    verify=request.verify
                )
            )
            
            loop.close()
            
            logger.info(f"Rollback executed: {request.rollback_id}")
            
            return rollback_pb2.RollbackExecutionResponse(
                success=result.get('success', False),
                rollback_id=request.rollback_id,
                operations_executed=result.get('operations_executed', 0),
                message=result.get('message', 'Rollback completed')
            )
            
        except Exception as e:
            logger.error(f"Failed to execute rollback: {str(e)}")
            return rollback_pb2.RollbackExecutionResponse(
                success=False,
                error_message=str(e)
            )
    
    def GetRollbackStatus(self, request, context):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            status = loop.run_until_complete(self.rollback_system.get_status())
            
            loop.close()
            
            return rollback_pb2.RollbackStatusResponse(
                is_healthy=True,
                total_rollback_points=status.get('total_rollback_points', 0),
                successful_rollbacks=status.get('successful_rollbacks', 0),
                failed_rollbacks=status.get('failed_rollbacks', 0),
                status_json=json.dumps(status)
            )
            
        except Exception as e:
            logger.error(f"Failed to get rollback status: {str(e)}")
            return rollback_pb2.RollbackStatusResponse(
                is_healthy=False,
                error_message=str(e)
            )

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    rollback_pb2_grpc.add_RollbackServiceServicer_to_server(
        RollbackServicer(), server
    )
    server.add_insecure_port('[::]:50051')
    server.start()
    logger.info("Symbolic Rollback gRPC Service started on port 50051")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
