#!/usr/bin/env python3
"""
SWIFT Alliance Access (SAA) and SWIFTNet Link (SNL) Connector
Production-ready integration with SWIFT Alliance Gateway

This module provides secure connectivity to SWIFT's Alliance Gateway
for real-time message transmission and reception.
"""

import asyncio
import ssl
import socket
import logging
import json
import time
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import base64

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConnectionStatus(Enum):
    """SWIFT connection status enumeration"""
    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    AUTHENTICATED = "AUTHENTICATED"
    READY = "READY"
    ERROR = "ERROR"

class MessageType(Enum):
    """SWIFT message types"""
    MT103 = "MT103"  # Customer Credit Transfer
    MT910 = "MT910"  # Confirmation of Credit
    MT199 = "MT199"  # Free Format Message
    MT192 = "MT192"  # Request for Cancellation
    MT196 = "MT196"  # Advice of Non-Payment
    MT202 = "MT202"  # General Financial Institution Transfer
    MT210 = "MT210"  # Notice to Receive

@dataclass
class SWIFTMessage:
    """SWIFT message data structure"""
    message_type: str
    sender_bic: str
    receiver_bic: str
    message_content: str
    uetr: str  # Unique End-to-end Transaction Reference
    priority: str = "N"  # N=Normal, U=Urgent, S=System
    delivery_monitoring: str = "1"  # 1=Non-delivery warning, 2=Delivery notification, 3=Both
    obsolescence_period: str = "003"  # 3 hours
    created_at: str = None
    message_id: str = None

@dataclass
class SWIFTConnection:
    """SWIFT connection configuration"""
    host: str
    port: int
    username: str
    password: str
    certificate_path: str
    private_key_path: str
    ca_cert_path: str
    connection_timeout: int = 30
    read_timeout: int = 60
    max_retries: int = 3
    retry_delay: int = 5

class SWIFTAllianceConnector:
    """SWIFT Alliance Access and SWIFTNet Link connector"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connection_config = SWIFTConnection(**config['connection'])
        self.status = ConnectionStatus.DISCONNECTED
        self.socket = None
        self.ssl_context = None
        self.message_handlers: Dict[str, Callable] = {}
        self.acknowledgment_handlers: Dict[str, Callable] = {}
        self.connection_retry_count = 0
        self.last_heartbeat = None
        self.heartbeat_interval = 30  # seconds
        
    def setup_ssl_context(self) -> ssl.SSLContext:
        """Setup SSL context for secure connection"""
        try:
            context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
            context.load_cert_chain(
                self.connection_config.certificate_path,
                self.connection_config.private_key_path
            )
            context.load_verify_locations(self.connection_config.ca_cert_path)
            context.check_hostname = False  # SWIFT uses certificate-based authentication
            context.verify_mode = ssl.CERT_REQUIRED
            
            logger.info("SSL context configured successfully")
            return context
            
        except Exception as e:
            logger.error(f"Failed to setup SSL context: {str(e)}")
            raise
    
    async def connect(self) -> bool:
        """Establish connection to SWIFT Alliance Gateway"""
        try:
            self.status = ConnectionStatus.CONNECTING
            logger.info(f"Connecting to SWIFT Alliance Gateway: {self.connection_config.host}:{self.connection_config.port}")
            
            # Setup SSL context
            self.ssl_context = self.setup_ssl_context()
            
            # Create socket connection
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(self.connection_config.connection_timeout)
            
            # Connect to SWIFT Gateway
            await asyncio.get_event_loop().run_in_executor(
                None, 
                self.socket.connect, 
                (self.connection_config.host, self.connection_config.port)
            )
            
            # Wrap with SSL
            self.socket = self.ssl_context.wrap_socket(
                self.socket, 
                server_hostname=self.connection_config.host
            )
            
            self.status = ConnectionStatus.CONNECTED
            logger.info("Connected to SWIFT Alliance Gateway")
            
            # Authenticate
            if await self.authenticate():
                self.status = ConnectionStatus.AUTHENTICATED
                logger.info("Authenticated with SWIFT Alliance Gateway")
                
                # Start heartbeat and message processing
                asyncio.create_task(self.heartbeat_loop())
                asyncio.create_task(self.message_processing_loop())
                
                self.status = ConnectionStatus.READY
                self.connection_retry_count = 0
                logger.info("SWIFT connection ready for message processing")
                return True
            else:
                raise Exception("Authentication failed")
                
        except Exception as e:
            logger.error(f"Connection failed: {str(e)}")
            self.status = ConnectionStatus.ERROR
            await self.disconnect()
            return False
    
    async def authenticate(self) -> bool:
        """Authenticate with SWIFT Alliance Gateway"""
        try:
            # Send authentication message
            auth_message = self._build_auth_message()
            await self._send_message(auth_message)
            
            # Wait for authentication response
            response = await self._receive_message()
            
            if self._validate_auth_response(response):
                logger.info("Authentication successful")
                return True
            else:
                logger.error("Authentication failed")
                return False
                
        except Exception as e:
            logger.error(f"Authentication error: {str(e)}")
            return False
    
    def _build_auth_message(self) -> str:
        """Build authentication message"""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        nonce = hashlib.sha256(f"{timestamp}{self.connection_config.username}".encode()).hexdigest()[:16]
        
        auth_data = {
            "username": self.connection_config.username,
            "timestamp": timestamp,
            "nonce": nonce,
            "version": "1.0"
        }
        
        # Create HMAC signature
        signature = hmac.new(
            self.connection_config.password.encode(),
            json.dumps(auth_data, sort_keys=True).encode(),
            hashlib.sha256
        ).hexdigest()
        
        auth_data["signature"] = signature
        
        return json.dumps(auth_data)
    
    def _validate_auth_response(self, response: str) -> bool:
        """Validate authentication response"""
        try:
            response_data = json.loads(response)
            return response_data.get("status") == "AUTHENTICATED"
        except:
            return False
    
    async def send_message(self, message: SWIFTMessage) -> bool:
        """Send SWIFT message"""
        try:
            if self.status != ConnectionStatus.READY:
                raise Exception("Connection not ready")
            
            # Build SWIFT message
            swift_message = self._build_swift_message(message)
            
            # Send message
            await self._send_message(swift_message)
            
            # Wait for acknowledgment
            ack_received = await self._wait_for_acknowledgment(message.message_id)
            
            if ack_received:
                logger.info(f"Message sent successfully: {message.message_id}")
                return True
            else:
                logger.error(f"Message acknowledgment timeout: {message.message_id}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to send message: {str(e)}")
            return False
    
    def _build_swift_message(self, message: SWIFTMessage) -> str:
        """Build SWIFT message in proper format"""
        # Generate message ID if not provided
        if not message.message_id:
            message.message_id = f"{message.sender_bic}{int(time.time())}"
        
        # Set creation timestamp
        if not message.created_at:
            message.created_at = datetime.now(timezone.utc).isoformat() + "Z"
        
        # Build SWIFT message structure
        swift_data = {
            "header": {
                "message_id": message.message_id,
                "message_type": message.message_type,
                "sender_bic": message.sender_bic,
                "receiver_bic": message.receiver_bic,
                "priority": message.priority,
                "delivery_monitoring": message.delivery_monitoring,
                "obsolescence_period": message.obsolescence_period,
                "created_at": message.created_at
            },
            "body": {
                "uetr": message.uetr,
                "content": message.message_content
            }
        }
        
        return json.dumps(swift_data)
    
    async def _send_message(self, message: str) -> None:
        """Send raw message to SWIFT Gateway"""
        try:
            # Add message length header
            message_bytes = message.encode('utf-8')
            length_header = f"{len(message_bytes):08d}"
            full_message = length_header + message
            
            # Send message
            await asyncio.get_event_loop().run_in_executor(
                None,
                self.socket.sendall,
                full_message.encode('utf-8')
            )
            
            logger.debug(f"Message sent: {len(message_bytes)} bytes")
            
        except Exception as e:
            logger.error(f"Failed to send message: {str(e)}")
            raise
    
    async def _receive_message(self) -> str:
        """Receive message from SWIFT Gateway"""
        try:
            # Read message length
            length_data = await asyncio.get_event_loop().run_in_executor(
                None,
                self.socket.recv,
                8
            )
            
            if not length_data:
                raise Exception("Connection closed by server")
            
            message_length = int(length_data.decode('utf-8'))
            
            # Read message content
            message_data = b""
            while len(message_data) < message_length:
                chunk = await asyncio.get_event_loop().run_in_executor(
                    None,
                    self.socket.recv,
                    message_length - len(message_data)
                )
                if not chunk:
                    raise Exception("Connection closed while receiving message")
                message_data += chunk
            
            message = message_data.decode('utf-8')
            logger.debug(f"Message received: {len(message)} bytes")
            return message
            
        except Exception as e:
            logger.error(f"Failed to receive message: {str(e)}")
            raise
    
    async def _wait_for_acknowledgment(self, message_id: str, timeout: int = 30) -> bool:
        """Wait for message acknowledgment"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if message_id in self.acknowledgment_handlers:
                # Check if acknowledgment was received
                if hasattr(self, '_acknowledgments') and message_id in self._acknowledgments:
                    return self._acknowledgments[message_id]
            
            await asyncio.sleep(0.1)
        
        return False
    
    async def heartbeat_loop(self) -> None:
        """Maintain connection heartbeat"""
        while self.status == ConnectionStatus.READY:
            try:
                await self._send_heartbeat()
                self.last_heartbeat = datetime.now(timezone.utc)
                await asyncio.sleep(self.heartbeat_interval)
            except Exception as e:
                logger.error(f"Heartbeat failed: {str(e)}")
                await self.disconnect()
                break
    
    async def _send_heartbeat(self) -> None:
        """Send heartbeat message"""
        heartbeat_message = {
            "type": "heartbeat",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }
        
        await self._send_message(json.dumps(heartbeat_message))
    
    async def message_processing_loop(self) -> None:
        """Process incoming messages"""
        while self.status == ConnectionStatus.READY:
            try:
                message = await self._receive_message()
                await self._process_incoming_message(message)
            except Exception as e:
                logger.error(f"Message processing error: {str(e)}")
                await self.disconnect()
                break
    
    async def _process_incoming_message(self, message: str) -> None:
        """Process incoming message"""
        try:
            message_data = json.loads(message)
            message_type = message_data.get("type")
            
            if message_type == "acknowledgment":
                await self._handle_acknowledgment(message_data)
            elif message_type == "swift_message":
                await self._handle_swift_message(message_data)
            elif message_type == "heartbeat_response":
                logger.debug("Heartbeat response received")
            else:
                logger.warning(f"Unknown message type: {message_type}")
                
        except Exception as e:
            logger.error(f"Failed to process incoming message: {str(e)}")
    
    async def _handle_acknowledgment(self, ack_data: Dict[str, Any]) -> None:
        """Handle message acknowledgment"""
        message_id = ack_data.get("message_id")
        status = ack_data.get("status")
        
        if message_id:
            if not hasattr(self, '_acknowledgments'):
                self._acknowledgments = {}
            self._acknowledgments[message_id] = status == "ACCEPTED"
            
            logger.info(f"Acknowledgment received for {message_id}: {status}")
    
    async def _handle_swift_message(self, message_data: Dict[str, Any]) -> None:
        """Handle incoming SWIFT message"""
        message_type = message_data.get("header", {}).get("message_type")
        
        if message_type in self.message_handlers:
            try:
                await self.message_handlers[message_type](message_data)
            except Exception as e:
                logger.error(f"Error handling {message_type} message: {str(e)}")
        else:
            logger.warning(f"No handler for message type: {message_type}")
    
    def register_message_handler(self, message_type: str, handler: Callable) -> None:
        """Register message handler for specific message type"""
        self.message_handlers[message_type] = handler
        logger.info(f"Registered handler for {message_type}")
    
    def register_acknowledgment_handler(self, message_id: str, handler: Callable) -> None:
        """Register acknowledgment handler for specific message"""
        self.acknowledgment_handlers[message_id] = handler
        logger.info(f"Registered acknowledgment handler for {message_id}")
    
    async def disconnect(self) -> None:
        """Disconnect from SWIFT Alliance Gateway"""
        try:
            if self.socket:
                self.socket.close()
                self.socket = None
            
            self.status = ConnectionStatus.DISCONNECTED
            logger.info("Disconnected from SWIFT Alliance Gateway")
            
        except Exception as e:
            logger.error(f"Error during disconnect: {str(e)}")
    
    async def reconnect(self) -> bool:
        """Reconnect to SWIFT Alliance Gateway"""
        if self.connection_retry_count >= self.connection_config.max_retries:
            logger.error("Maximum reconnection attempts reached")
            return False
        
        self.connection_retry_count += 1
        logger.info(f"Reconnection attempt {self.connection_retry_count}")
        
        await asyncio.sleep(self.connection_config.retry_delay)
        return await self.connect()
    
    def get_connection_status(self) -> Dict[str, Any]:
        """Get current connection status"""
        return {
            "status": self.status.value,
            "host": self.connection_config.host,
            "port": self.connection_config.port,
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "retry_count": self.connection_retry_count,
            "message_handlers": list(self.message_handlers.keys()),
            "acknowledgment_handlers": len(self.acknowledgment_handlers)
        }

# Example usage and testing
if __name__ == "__main__":
    # Configuration
    config = {
        'connection': {
            'host': 'swift-gateway.kore.korenet.cloud',
            'port': 443,
            'username': 'KORE_VAULT_001',
            'password': 'secure_password',
            'certificate_path': '/path/to/cert.pem',
            'private_key_path': '/path/to/private.key',
            'ca_cert_path': '/path/to/ca.pem',
            'connection_timeout': 30,
            'read_timeout': 60,
            'max_retries': 3,
            'retry_delay': 5
        }
    }
    
    async def main():
        # Initialize connector
        connector = SWIFTAllianceConnector(config)
        
        # Register message handlers
        async def handle_mt910(message_data):
            print(f"Received MT910: {message_data}")
        
        connector.register_message_handler("MT910", handle_mt910)
        
        # Connect
        if await connector.connect():
            print("Connected to SWIFT Alliance Gateway")
            
            # Send test message
            test_message = SWIFTMessage(
                message_type="MT103",
                sender_bic="KOREUS33XXX",
                receiver_bic="HSBCHKHHXXX",
                message_content="Test message content",
                uetr="550e8400-e29b-41d4-a716-446655440000"
            )
            
            success = await connector.send_message(test_message)
            print(f"Message sent: {success}")
            
            # Keep connection alive
            await asyncio.sleep(60)
            
            # Disconnect
            await connector.disconnect()
        else:
            print("Failed to connect to SWIFT Alliance Gateway")
    
    # Run example
    asyncio.run(main())
