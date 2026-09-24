"""
KoreNet Microservice Communication Chaincode
Handles all inter-microservice communication through Hyperledger Fabric
"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any
from hyperledger.fabric_shim import ChaincodeBase, ChaincodeStub


class MicroserviceCommunicationChaincode(ChaincodeBase):
    """
    Chaincode for handling microservice communication via Fabric
    All microservice calls are routed through this chaincode
    """

    def __init__(self):
        super().__init__()
        self.logger = logging.getLogger(self.__name__)

    async def Init(self, stub: ChaincodeStub) -> bytes:
        """Initialize the chaincode"""
        try:
            self.logger.info(
                "Initializing KoreNet Microservice Communication Chaincode"
            )

            # Initialize chaincode state
            await stub.put_state(
                "initialized",
                json.dumps(
                    {
                        "initialized": True,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "version": "1.0.0",
                    }
                ).encode(),
            )

            return self.success()

        except Exception as e:
            self.logger.error(f"Failed to initialize chaincode: {e}")
            return self.error(str(e))

    async def Invoke(self, stub: ChaincodeStub) -> bytes:
        """Handle chaincode invocations"""
        try:
            function, args = stub.get_function_and_parameters()

            # Route function calls
            if function == "InvokeMicroservice":
                return await self.invoke_microservice(stub, args)
            elif function == "PublishServiceEvent":
                return await self.publish_service_event(stub, args)
            elif function == "RegisterMicroservice":
                return await self.register_microservice(stub, args)
            elif function == "GetMicroserviceStatus":
                return await self.get_microservice_status(stub, args)
            elif function == "QueryServiceRegistry":
                return await self.query_service_registry(stub, args)
            elif function == "BroadcastMessage":
                return await self.broadcast_message(stub, args)
            else:
                return self.error(f"Unknown function: {function}")

        except Exception as e:
            self.logger.error(f"Invoke failed: {e}")
            return self.error(str(e))

    async def invoke_microservice(self, stub: ChaincodeStub, args: List[str]) -> bytes:
        """
        Route microservice function invocations through Fabric
        Args: [payload_json]
        """
        try:
            if len(args) != 1:
                return self.error(
                    "invoke_microservice requires 1 argument: payload_json"
                )

            payload = json.loads(args[0])

            target_service = payload.get("target_service")
            function = payload.get("function")
            function_args = payload.get("args", [])
            request_id = payload.get("request_id")
            source_service = payload.get("source_service", "unknown")

            # Log the microservice invocation
            invocation_record = {
                "type": "microservice_invocation",
                "request_id": request_id,
                "source_service": source_service,
                "target_service": target_service,
                "function": function,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "initiated",
            }

            # Store invocation record
            invocation_key = f"invocation:{request_id}"
            await stub.put_state(invocation_key, json.dumps(invocation_record).encode())

            # Create service event for the target microservice
            service_event = {
                "event_type": "microservice_request",
                "request_id": request_id,
                "target_service": target_service,
                "function": function,
                "args": function_args,
                "source_service": source_service,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Emit event for target service to pick up
            await stub.set_event(
                "MicroserviceRequest", json.dumps(service_event).encode()
            )

            # Store routing information
            routing_key = f"routing:{target_service}:{request_id}"
            routing_info = {
                "request_id": request_id,
                "target_service": target_service,
                "function": function,
                "status": "routed",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await stub.put_state(routing_key, json.dumps(routing_info).encode())

            self.logger.info(
                f"Microservice invocation routed: {source_service} -> {target_service}.{function}"
            )

            return self.success(
                json.dumps(
                    {
                        "request_id": request_id,
                        "status": "routed",
                        "message": f"Request routed to {target_service}",
                    }
                ).encode()
            )

        except Exception as e:
            self.logger.error(f"Failed to invoke microservice: {e}")
            return self.error(str(e))

    async def publish_service_event(
        self, stub: ChaincodeStub, args: List[str]
    ) -> bytes:
        """
        Publish service events for other microservices to consume
        Args: [event_payload_json]
        """
        try:
            if len(args) != 1:
                return self.error(
                    "publish_service_event requires 1 argument: event_payload_json"
                )

            event_payload = json.loads(args[0])

            event_id = event_payload.get("event_id")
            event_type = event_payload.get("event_type")
            source_service = event_payload.get("source_service")
            event_data = event_payload.get("event_data", {})

            # Store event in ledger
            event_key = f"event:{event_id}"
            event_record = {
                "event_id": event_id,
                "event_type": event_type,
                "source_service": source_service,
                "event_data": event_data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "published",
            }

            await stub.put_state(event_key, json.dumps(event_record).encode())

            # Emit Fabric event for subscribers
            await stub.set_event(
                f"ServiceEvent_{event_type}", json.dumps(event_payload).encode()
            )

            # Update event metrics
            metrics_key = f"metrics:events:{source_service}"
            metrics_data = await self.get_or_create_metrics(stub, metrics_key)
            metrics_data["events_published"] = (
                metrics_data.get("events_published", 0) + 1
            )
            metrics_data["last_event_time"] = datetime.now(timezone.utc).isoformat()

            await stub.put_state(metrics_key, json.dumps(metrics_data).encode())

            self.logger.info(
                f"Service event published: {source_service} -> {event_type}"
            )

            return self.success(
                json.dumps(
                    {
                        "event_id": event_id,
                        "status": "published",
                        "message": f"Event {event_type} published successfully",
                    }
                ).encode()
            )

        except Exception as e:
            self.logger.error(f"Failed to publish service event: {e}")
            return self.error(str(e))

    async def register_microservice(
        self, stub: ChaincodeStub, args: List[str]
    ) -> bytes:
        """
        Register a microservice in the Fabric service registry
        Args: [service_registration_json]
        """
        try:
            if len(args) != 1:
                return self.error(
                    "register_microservice requires 1 argument: service_registration_json"
                )

            registration = json.loads(args[0])

            service_name = registration.get("service_name")
            service_version = registration.get("service_version")
            service_endpoints = registration.get("endpoints", [])
            service_capabilities = registration.get("capabilities", [])

            # Create service registry entry
            registry_key = f"service_registry:{service_name}"
            registry_entry = {
                "service_name": service_name,
                "service_version": service_version,
                "endpoints": service_endpoints,
                "capabilities": service_capabilities,
                "status": "active",
                "registered_at": datetime.now(timezone.utc).isoformat(),
                "last_heartbeat": datetime.now(timezone.utc).isoformat(),
            }

            await stub.put_state(registry_key, json.dumps(registry_entry).encode())

            # Emit service registration event
            registration_event = {
                "event_type": "service_registered",
                "service_name": service_name,
                "service_version": service_version,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await stub.set_event(
                "ServiceRegistered", json.dumps(registration_event).encode()
            )

            self.logger.info(
                f"Microservice registered: {service_name} v{service_version}"
            )

            return self.success(
                json.dumps(
                    {
                        "service_name": service_name,
                        "status": "registered",
                        "message": f"Service {service_name} registered successfully",
                    }
                ).encode()
            )

        except Exception as e:
            self.logger.error(f"Failed to register microservice: {e}")
            return self.error(str(e))

    async def get_microservice_status(
        self, stub: ChaincodeStub, args: List[str]
    ) -> bytes:
        """
        Get status of a registered microservice
        Args: [service_name]
        """
        try:
            if len(args) != 1:
                return self.error(
                    "get_microservice_status requires 1 argument: service_name"
                )

            service_name = args[0]
            registry_key = f"service_registry:{service_name}"

            service_data = await stub.get_state(registry_key)
            if not service_data:
                return self.error(f"Service not found: {service_name}")

            service_info = json.loads(service_data.decode())

            # Get recent metrics
            metrics_key = f"metrics:service:{service_name}"
            metrics_data = await stub.get_state(metrics_key)

            if metrics_data:
                service_info["metrics"] = json.loads(metrics_data.decode())

            return self.success(json.dumps(service_info).encode())

        except Exception as e:
            self.logger.error(f"Failed to get microservice status: {e}")
            return self.error(str(e))

    async def query_service_registry(
        self, stub: ChaincodeStub, args: List[str]
    ) -> bytes:
        """
        Query the service registry for available microservices
        Args: [] (optional filter criteria)
        """
        try:
            # Get all services from registry
            iterator = await stub.get_state_by_partial_composite_key(
                "service_registry", []
            )

            services = []
            async for result in iterator:
                if result.key and result.value:
                    service_data = json.loads(result.value.decode())
                    services.append(service_data)

            await iterator.close()

            registry_info = {
                "total_services": len(services),
                "services": services,
                "query_timestamp": datetime.now(timezone.utc).isoformat(),
            }

            return self.success(json.dumps(registry_info).encode())

        except Exception as e:
            self.logger.error(f"Failed to query service registry: {e}")
            return self.error(str(e))

    async def broadcast_message(self, stub: ChaincodeStub, args: List[str]) -> bytes:
        """
        Broadcast message to all registered microservices
        Args: [message_json]
        """
        try:
            if len(args) != 1:
                return self.error("broadcast_message requires 1 argument: message_json")

            message_data = json.loads(args[0])

            message_id = message_data.get(
                "message_id", str(datetime.now(timezone.utc).timestamp())
            )
            message_type = message_data.get("message_type")
            message_content = message_data.get("content", {})
            source_service = message_data.get("source_service", "system")

            # Store broadcast record
            broadcast_key = f"broadcast:{message_id}"
            broadcast_record = {
                "message_id": message_id,
                "message_type": message_type,
                "content": message_content,
                "source_service": source_service,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "broadcasted",
            }

            await stub.put_state(broadcast_key, json.dumps(broadcast_record).encode())

            # Emit broadcast event
            broadcast_event = {
                "event_type": "broadcast_message",
                "message_id": message_id,
                "message_type": message_type,
                "content": message_content,
                "source_service": source_service,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await stub.set_event(
                "BroadcastMessage", json.dumps(broadcast_event).encode()
            )

            self.logger.info(
                f"Message broadcasted: {message_type} from {source_service}"
            )

            return self.success(
                json.dumps(
                    {
                        "message_id": message_id,
                        "status": "broadcasted",
                        "message": f"Message {message_type} broadcasted successfully",
                    }
                ).encode()
            )

        except Exception as e:
            self.logger.error(f"Failed to broadcast message: {e}")
            return self.error(str(e))

    async def get_or_create_metrics(
        self, stub: ChaincodeStub, metrics_key: str
    ) -> Dict[str, Any]:
        """Get existing metrics or create new metrics record"""
        try:
            metrics_data = await stub.get_state(metrics_key)

            if metrics_data:
                return json.loads(metrics_data.decode())
            else:
                # Create new metrics record
                return {
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                }

        except Exception:
            return {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

    def success(self, payload: bytes = None) -> bytes:
        """Return success response"""
        if payload is None:
            payload = json.dumps({"status": "success"}).encode()
        return payload

    def error(self, message: str) -> bytes:
        """Return error response"""
        error_response = {
            "status": "error",
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return json.dumps(error_response).encode()


def main():
    """Main function to start the chaincode"""
    chaincode = MicroserviceCommunicationChaincode()
    chaincode.start()


if __name__ == "__main__":
    main()
