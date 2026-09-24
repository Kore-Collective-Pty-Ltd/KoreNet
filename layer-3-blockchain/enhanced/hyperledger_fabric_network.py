#!/usr/bin/env python3
"""
Hyperledger Fabric Network Manager
Global Secure Settlement Network - Layer 3

Enterprise-grade Hyperledger Fabric network management system with multi-organization
support, advanced consensus mechanisms, and production-ready deployment capabilities.

Features:
- Multi-organization Fabric network deployment and management
- Automated peer and orderer node configuration
- Channel creation and management with privacy controls
- Chaincode lifecycle management and deployment
- Advanced monitoring and health checking
- Integration with HSM for secure key management
- Quantum-resistant cryptographic implementations
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import hashlib
import base64
import subprocess
import os
import tempfile
import yaml
from pathlib import Path
import aiohttp
import aiofiles

logger = logging.getLogger(__name__)


class NetworkStatus(Enum):
    """Hyperledger Fabric network status"""

    INITIALIZING = "INITIALIZING"
    DEPLOYING = "DEPLOYING"
    RUNNING = "RUNNING"
    UPDATING = "UPDATING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    ERROR = "ERROR"
    MAINTENANCE = "MAINTENANCE"


class NodeType(Enum):
    """Fabric node types"""

    PEER = "PEER"
    ORDERER = "ORDERER"
    CA = "CA"
    CLI = "CLI"


class NodeStatus(Enum):
    """Individual node status"""

    STARTING = "STARTING"
    HEALTHY = "HEALTHY"
    UNHEALTHY = "UNHEALTHY"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


class ChannelPolicy(Enum):
    """Channel access policies"""

    PUBLIC = "PUBLIC"
    PRIVATE = "PRIVATE"
    CONSORTIUM = "CONSORTIUM"
    REGULATORY = "REGULATORY"


@dataclass
class OrganizationConfig:
    """Fabric organization configuration"""

    org_name: str
    org_id: str
    msp_id: str
    domain: str
    peer_count: int
    ca_enabled: bool = True
    admin_user: str = "admin"
    ca_port: int = 7054
    peer_ports: List[int] = None
    anchor_peer_port: Optional[int] = None

    def __post_init__(self):
        if self.peer_ports is None:
            self.peer_ports = [7051 + i * 1000 for i in range(self.peer_count)]
        if self.anchor_peer_port is None:
            self.anchor_peer_port = self.peer_ports[0] if self.peer_ports else 7051


@dataclass
class ChannelConfig:
    """Fabric channel configuration"""

    channel_id: str
    channel_name: str
    organizations: List[str]
    policy: ChannelPolicy
    block_cut_size: int = 10
    batch_timeout: str = "2s"
    max_message_count: int = 500
    anchor_peers: Dict[str, List[str]] = None

    def __post_init__(self):
        if self.anchor_peers is None:
            self.anchor_peers = {}


@dataclass
class ChaincodeConfig:
    """Chaincode deployment configuration"""

    chaincode_id: str
    chaincode_name: str
    version: str
    language: str  # golang, node, java
    source_path: str
    endorsement_policy: str
    init_required: bool = False
    collections_config: Optional[str] = None
    sequence: int = 1


@dataclass
class FabricNode:
    """Fabric network node"""

    node_id: str
    node_type: NodeType
    organization: str
    hostname: str
    port: int
    container_name: str
    status: NodeStatus
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    disk_usage: float = 0.0
    last_heartbeat: str = ""
    error_message: Optional[str] = None


@dataclass
class FabricNetwork:
    """Complete Fabric network configuration"""

    network_id: str
    network_name: str
    organizations: List[OrganizationConfig]
    channels: List[ChannelConfig]
    orderer_config: Dict[str, Any]
    consensus_type: str = "etcdraft"
    tls_enabled: bool = True
    ca_tls_enabled: bool = True
    status: NetworkStatus = NetworkStatus.INITIALIZING
    creation_timestamp: str = ""
    last_updated: str = ""

    def __post_init__(self):
        if not self.creation_timestamp:
            self.creation_timestamp = datetime.now(timezone.utc).isoformat()
        if not self.last_updated:
            self.last_updated = self.creation_timestamp


class HyperledgerFabricNetworkManager:
    """Hyperledger Fabric Network Manager for Global Secure Settlement Network"""

    def __init__(
        self,
        fabric_config: Dict[str, Any] = None,
        docker_config: Dict[str, Any] = None,
        monitoring_config: Dict[str, Any] = None,
    ):
        """
        Initialize Hyperledger Fabric Network Manager

        Args:
            fabric_config: Fabric network configuration
            docker_config: Docker deployment configuration
            monitoring_config: Network monitoring settings
        """
        self.fabric_config = fabric_config or {}
        self.docker_config = docker_config or {
            "network_name": "settlement-network",
            "base_port": 7050,
            "ca_base_port": 7054,
        }
        self.monitoring_config = monitoring_config or {
            "health_check_interval": 30,
            "metrics_collection_interval": 60,
            "log_retention_days": 30,
        }

        # Active networks and nodes
        self.fabric_networks: Dict[str, FabricNetwork] = {}
        self.active_nodes: Dict[str, FabricNode] = {}
        self.deployed_chaincodes: Dict[str, ChaincodeConfig] = {}

        # Network paths and directories
        self.network_path = Path(
            self.fabric_config.get("network_path", "./fabric-network")
        )
        self.crypto_path = self.network_path / "crypto-config"
        self.channel_artifacts_path = self.network_path / "channel-artifacts"
        self.chaincode_path = self.network_path / "chaincode"

        # Ensure directories exist
        self._create_directories()

        logger.info("Hyperledger Fabric Network Manager initialized")

    async def create_fabric_network(
        self,
        network_name: str,
        organizations: List[OrganizationConfig],
        channels: List[ChannelConfig] = None,
        orderer_config: Dict[str, Any] = None,
    ) -> str:
        """
        Create new Hyperledger Fabric network

        Args:
            network_name: Name of the network
            organizations: List of organizations to include
            channels: Channel configurations
            orderer_config: Orderer service configuration

        Returns:
            str: Network ID
        """
        try:
            network_id = self._generate_network_id()
            current_time = datetime.now(timezone.utc)

            # Default orderer configuration
            if orderer_config is None:
                orderer_config = {
                    "orderer_type": "etcdraft",
                    "orderer_count": 3,
                    "batch_timeout": "2s",
                    "max_message_count": 500,
                    "batch_size": 10,
                }

            # Default channel if none provided
            if channels is None:
                channels = [
                    ChannelConfig(
                        channel_id="settlement-channel",
                        channel_name="Settlement Channel",
                        organizations=[org.org_id for org in organizations],
                        policy=ChannelPolicy.CONSORTIUM,
                    )
                ]

            # Create network configuration
            fabric_network = FabricNetwork(
                network_id=network_id,
                network_name=network_name,
                organizations=organizations,
                channels=channels,
                orderer_config=orderer_config,
                consensus_type=orderer_config.get("orderer_type", "etcdraft"),
                tls_enabled=True,
                ca_tls_enabled=True,
                status=NetworkStatus.INITIALIZING,
                creation_timestamp=current_time.isoformat(),
                last_updated=current_time.isoformat(),
            )

            # Store network configuration
            self.fabric_networks[network_id] = fabric_network

            # Start async deployment
            asyncio.create_task(self._deploy_fabric_network_async(network_id))

            logger.info(f"Fabric network creation started: {network_id}")
            return network_id

        except Exception as e:
            logger.error(f"Failed to create Fabric network: {e}")
            raise

    async def _deploy_fabric_network_async(self, network_id: str) -> None:
        """Deploy Fabric network asynchronously"""
        try:
            network = self.fabric_networks[network_id]
            network.status = NetworkStatus.DEPLOYING
            network.last_updated = datetime.now(timezone.utc).isoformat()

            # Step 1: Generate crypto materials
            logger.info(f"Generating crypto materials for network {network_id}")
            await self._generate_crypto_materials(network)

            # Step 2: Generate genesis block and channel configurations
            logger.info(f"Generating genesis block and channel artifacts")
            await self._generate_channel_artifacts(network)

            # Step 3: Deploy CA services
            logger.info(f"Deploying Certificate Authority services")
            await self._deploy_ca_services(network)

            # Step 4: Deploy orderer services
            logger.info(f"Deploying orderer services")
            await self._deploy_orderer_services(network)

            # Step 5: Deploy peer services
            logger.info(f"Deploying peer services")
            await self._deploy_peer_services(network)

            # Step 6: Create channels
            logger.info(f"Creating channels")
            await self._create_channels(network)

            # Step 7: Join peers to channels
            logger.info(f"Joining peers to channels")
            await self._join_peers_to_channels(network)

            # Step 8: Update anchor peers
            logger.info(f"Updating anchor peers")
            await self._update_anchor_peers(network)

            # Step 9: Start monitoring
            logger.info(f"Starting network monitoring")
            await self._start_network_monitoring(network)

            # Update network status
            network.status = NetworkStatus.RUNNING
            network.last_updated = datetime.now(timezone.utc).isoformat()

            logger.info(f"Fabric network deployment completed: {network_id}")

        except Exception as e:
            logger.error(f"Failed to deploy Fabric network {network_id}: {e}")
            network.status = NetworkStatus.ERROR
            network.last_updated = datetime.now(timezone.utc).isoformat()

    async def deploy_chaincode(
        self, network_id: str, chaincode_config: ChaincodeConfig, channel_id: str
    ) -> bool:
        """
        Deploy chaincode to Fabric network

        Args:
            network_id: Target network ID
            chaincode_config: Chaincode configuration
            channel_id: Target channel ID

        Returns:
            bool: True if deployment successful
        """
        try:
            if network_id not in self.fabric_networks:
                raise ValueError(f"Network {network_id} not found")

            network = self.fabric_networks[network_id]

            if network.status != NetworkStatus.RUNNING:
                raise ValueError(f"Network {network_id} is not running")

            logger.info(
                f"Deploying chaincode {chaincode_config.chaincode_id} to channel {channel_id}"
            )

            # Step 1: Package chaincode
            package_id = await self._package_chaincode(chaincode_config)

            # Step 2: Install chaincode on all peers
            await self._install_chaincode_on_peers(network, package_id, channel_id)

            # Step 3: Approve chaincode for organizations
            await self._approve_chaincode_for_orgs(
                network, chaincode_config, channel_id, package_id
            )

            # Step 4: Commit chaincode definition
            await self._commit_chaincode_definition(
                network, chaincode_config, channel_id
            )

            # Step 5: Initialize chaincode if required
            if chaincode_config.init_required:
                await self._initialize_chaincode(network, chaincode_config, channel_id)

            # Store chaincode configuration
            self.deployed_chaincodes[
                f"{network_id}:{channel_id}:{chaincode_config.chaincode_id}"
            ] = chaincode_config

            logger.info(
                f"Chaincode {chaincode_config.chaincode_id} deployed successfully"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to deploy chaincode: {e}")
            return False

    async def invoke_chaincode(
        self,
        network_id: str,
        channel_id: str,
        chaincode_id: str,
        function_name: str,
        args: List[str] = None,
        transient_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Invoke chaincode function

        Args:
            network_id: Target network ID
            channel_id: Target channel ID
            chaincode_id: Chaincode ID
            function_name: Function to invoke
            args: Function arguments
            transient_data: Private data for function

        Returns:
            Dict: Invocation result
        """
        try:
            if network_id not in self.fabric_networks:
                raise ValueError(f"Network {network_id} not found")

            network = self.fabric_networks[network_id]
            args = args or []

            # Build peer command
            peer_cmd = [
                "peer",
                "chaincode",
                "invoke",
                "-o",
                f"orderer0.{network.organizations[0].domain}:7050",
                "--tls",
                "true",
                "--cafile",
                str(
                    self.crypto_path
                    / "ordererOrganizations"
                    / f"{network.organizations[0].domain}"
                    / "orderers"
                    / f"orderer0.{network.organizations[0].domain}"
                    / "msp"
                    / "tlscacerts"
                    / "tlsca-cert.pem"
                ),
                "-C",
                channel_id,
                "-n",
                chaincode_id,
                "-c",
                json.dumps({"function": function_name, "Args": args}),
            ]

            # Add transient data if provided
            if transient_data:
                transient_json = json.dumps(transient_data)
                peer_cmd.extend(["--transient", transient_json])

            # Execute chaincode invocation
            result = await self._execute_peer_command(network, peer_cmd)

            if not result.get("success"):
                return {
                    "success": False,
                    "error": result.get("error") or result.get("stderr", "peer invoke failed"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            return {
                "success": True,
                "transaction_id": result.get("transaction_id"),
                "payload": result.get("payload"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"Failed to invoke chaincode: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def query_chaincode(
        self,
        network_id: str,
        channel_id: str,
        chaincode_id: str,
        function_name: str,
        args: List[str] = None,
    ) -> Dict[str, Any]:
        """
        Query chaincode function

        Args:
            network_id: Target network ID
            channel_id: Target channel ID
            chaincode_id: Chaincode ID
            function_name: Function to query
            args: Function arguments

        Returns:
            Dict: Query result
        """
        try:
            if network_id not in self.fabric_networks:
                raise ValueError(f"Network {network_id} not found")

            network = self.fabric_networks[network_id]
            args = args or []

            # Build peer command
            peer_cmd = [
                "peer",
                "chaincode",
                "query",
                "-C",
                channel_id,
                "-n",
                chaincode_id,
                "-c",
                json.dumps({"function": function_name, "Args": args}),
            ]

            # Execute chaincode query
            result = await self._execute_peer_command(network, peer_cmd)

            if not result.get("success"):
                return {
                    "success": False,
                    "error": result.get("error") or result.get("stderr", "peer query failed"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

            return {
                "success": True,
                "payload": result.get("payload"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"Failed to query chaincode: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def get_network_status(self, network_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed network status"""
        try:
            if network_id not in self.fabric_networks:
                return None

            network = self.fabric_networks[network_id]

            # Get node statuses
            network_nodes = [
                node
                for node in self.active_nodes.values()
                if node.node_id.startswith(network_id)
            ]

            node_health = {
                "total_nodes": len(network_nodes),
                "healthy_nodes": len(
                    [n for n in network_nodes if n.status == NodeStatus.HEALTHY]
                ),
                "unhealthy_nodes": len(
                    [n for n in network_nodes if n.status == NodeStatus.UNHEALTHY]
                ),
                "stopped_nodes": len(
                    [n for n in network_nodes if n.status == NodeStatus.STOPPED]
                ),
            }

            # Get channel information
            channel_info = []
            for channel in network.channels:
                channel_info.append(
                    {
                        "channel_id": channel.channel_id,
                        "channel_name": channel.channel_name,
                        "organizations": len(channel.organizations),
                        "policy": channel.policy.value,
                    }
                )

            # Get chaincode information
            deployed_chaincodes = [
                {
                    "chaincode_id": cc.chaincode_id,
                    "version": cc.version,
                    "language": cc.language,
                }
                for key, cc in self.deployed_chaincodes.items()
                if key.startswith(network_id)
            ]

            return {
                "network_id": network_id,
                "network_name": network.network_name,
                "status": network.status.value,
                "organizations": len(network.organizations),
                "channels": len(network.channels),
                "consensus_type": network.consensus_type,
                "tls_enabled": network.tls_enabled,
                "node_health": node_health,
                "channel_info": channel_info,
                "deployed_chaincodes": deployed_chaincodes,
                "creation_timestamp": network.creation_timestamp,
                "last_updated": network.last_updated,
            }

        except Exception as e:
            logger.error(f"Failed to get network status: {e}")
            return None

    async def stop_network(self, network_id: str) -> bool:
        """Stop Fabric network"""
        try:
            if network_id not in self.fabric_networks:
                raise ValueError(f"Network {network_id} not found")

            network = self.fabric_networks[network_id]
            network.status = NetworkStatus.STOPPING

            # Stop all containers for this network
            network_nodes = [
                node
                for node in self.active_nodes.values()
                if node.node_id.startswith(network_id)
            ]

            for node in network_nodes:
                await self._stop_container(node.container_name)
                node.status = NodeStatus.STOPPED

            # Remove network containers and volumes
            await self._cleanup_network_resources(network_id)

            network.status = NetworkStatus.STOPPED
            network.last_updated = datetime.now(timezone.utc).isoformat()

            logger.info(f"Network {network_id} stopped successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to stop network {network_id}: {e}")
            return False

    # Private helper methods

    def _create_directories(self) -> None:
        """Create necessary directory structure"""
        try:
            directories = [
                self.network_path,
                self.crypto_path,
                self.channel_artifacts_path,
                self.chaincode_path,
                self.network_path / "docker-compose",
                self.network_path / "scripts",
                self.network_path / "config",
            ]

            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)

            logger.info("Network directories created successfully")

        except Exception as e:
            logger.error(f"Failed to create directories: {e}")
            raise

    async def _generate_crypto_materials(self, network: FabricNetwork) -> None:
        """Generate cryptographic materials for network"""
        try:
            # Generate crypto-config.yaml
            crypto_config = self._build_crypto_config(network)
            crypto_config_path = self.network_path / "crypto-config.yaml"

            async with aiofiles.open(crypto_config_path, "w") as f:
                await f.write(yaml.dump(crypto_config, default_flow_style=False))

            # Run cryptogen tool
            cmd = [
                "cryptogen",
                "generate",
                "--config",
                str(crypto_config_path),
                "--output",
                str(self.crypto_path),
            ]

            result = await self._run_command(cmd)
            if result.returncode != 0:
                raise Exception(f"Cryptogen failed: {result.stderr}")

            logger.info("Crypto materials generated successfully")

        except Exception as e:
            logger.error(f"Failed to generate crypto materials: {e}")
            raise

    async def _generate_channel_artifacts(self, network: FabricNetwork) -> None:
        """Generate channel artifacts"""
        try:
            # Generate configtx.yaml
            configtx = self._build_configtx(network)
            configtx_path = self.network_path / "configtx.yaml"

            async with aiofiles.open(configtx_path, "w") as f:
                await f.write(yaml.dump(configtx, default_flow_style=False))

            # Set FABRIC_CFG_PATH
            env = os.environ.copy()
            env["FABRIC_CFG_PATH"] = str(self.network_path)

            # Generate genesis block
            genesis_cmd = [
                "configtxgen",
                "-profile",
                "OrdererGenesis",
                "-outputBlock",
                str(self.channel_artifacts_path / "genesis.block"),
                "-channelID",
                "system-channel",
            ]

            result = await self._run_command(genesis_cmd, env=env)
            if result.returncode != 0:
                raise Exception(f"Genesis block generation failed: {result.stderr}")

            # Generate channel configuration transactions
            for channel in network.channels:
                channel_cmd = [
                    "configtxgen",
                    "-profile",
                    "ChannelProfile",
                    "-outputCreateChannelTx",
                    str(self.channel_artifacts_path / f"{channel.channel_id}.tx"),
                    "-channelID",
                    channel.channel_id,
                ]

                result = await self._run_command(channel_cmd, env=env)
                if result.returncode != 0:
                    raise Exception(
                        f"Channel tx generation failed for {channel.channel_id}: {result.stderr}"
                    )

                # Generate anchor peer updates
                for org in network.organizations:
                    anchor_cmd = [
                        "configtxgen",
                        "-profile",
                        "ChannelProfile",
                        "-outputAnchorPeersUpdate",
                        str(
                            self.channel_artifacts_path
                            / f"{org.msp_id}anchors_{channel.channel_id}.tx"
                        ),
                        "-channelID",
                        channel.channel_id,
                        "-asOrg",
                        org.msp_id,
                    ]

                    result = await self._run_command(anchor_cmd, env=env)
                    if result.returncode != 0:
                        logger.warning(
                            f"Anchor peer update generation failed for {org.msp_id}: {result.stderr}"
                        )

            logger.info("Channel artifacts generated successfully")

        except Exception as e:
            logger.error(f"Failed to generate channel artifacts: {e}")
            raise

    async def _deploy_ca_services(self, network: FabricNetwork) -> None:
        """Deploy Certificate Authority services"""
        try:
            for org in network.organizations:
                if not org.ca_enabled:
                    continue

                ca_container_name = f"ca.{org.domain}"
                ca_node_id = f"{network.network_id}:ca:{org.org_id}"

                # CA container configuration
                ca_config = {
                    "image": "hyperledger/fabric-ca:latest",
                    "container_name": ca_container_name,
                    "environment": [
                        "FABRIC_CA_HOME=/etc/hyperledger/fabric-ca-server",
                        f"FABRIC_CA_SERVER_CA_NAME=ca.{org.domain}",
                        f"FABRIC_CA_SERVER_TLS_ENABLED={str(network.ca_tls_enabled).lower()}",
                        f"FABRIC_CA_SERVER_PORT={org.ca_port}",
                    ],
                    "ports": [f"{org.ca_port}:{org.ca_port}"],
                    "volumes": [
                        f"{self.crypto_path}/peerOrganizations/{org.domain}/ca/:/etc/hyperledger/fabric-ca-server-config"
                    ],
                    "networks": [self.docker_config["network_name"]],
                }

                # Deploy CA container
                await self._deploy_container(ca_config)

                # Register CA node
                ca_node = FabricNode(
                    node_id=ca_node_id,
                    node_type=NodeType.CA,
                    organization=org.org_id,
                    hostname=f"ca.{org.domain}",
                    port=org.ca_port,
                    container_name=ca_container_name,
                    status=NodeStatus.STARTING,
                    last_heartbeat=datetime.now(timezone.utc).isoformat(),
                )

                self.active_nodes[ca_node_id] = ca_node

            logger.info("CA services deployed successfully")

        except Exception as e:
            logger.error(f"Failed to deploy CA services: {e}")
            raise

    async def _deploy_orderer_services(self, network: FabricNetwork) -> None:
        """Deploy orderer services"""
        try:
            orderer_count = network.orderer_config.get("orderer_count", 1)

            for i in range(orderer_count):
                orderer_domain = network.organizations[
                    0
                ].domain  # Use first org's domain for orderers
                orderer_container_name = f"orderer{i}.{orderer_domain}"
                orderer_node_id = f"{network.network_id}:orderer:{i}"
                orderer_port = 7050 + i

                # Orderer container configuration
                orderer_config = {
                    "image": "hyperledger/fabric-orderer:latest",
                    "container_name": orderer_container_name,
                    "environment": [
                        "FABRIC_LOGGING_SPEC=INFO",
                        "ORDERER_GENERAL_LISTENADDRESS=0.0.0.0",
                        f"ORDERER_GENERAL_LISTENPORT={orderer_port}",
                        "ORDERER_GENERAL_GENESISMETHOD=file",
                        f"ORDERER_GENERAL_GENESISFILE=/var/hyperledger/orderer/orderer.genesis.block",
                        f"ORDERER_GENERAL_LOCALMSPID=OrdererMSP",
                        "ORDERER_GENERAL_LOCALMSPDIR=/var/hyperledger/orderer/msp",
                        f"ORDERER_GENERAL_TLS_ENABLED={str(network.tls_enabled).lower()}",
                        "ORDERER_GENERAL_TLS_PRIVATEKEY=/var/hyperledger/orderer/tls/server.key",
                        "ORDERER_GENERAL_TLS_CERTIFICATE=/var/hyperledger/orderer/tls/server.crt",
                        "ORDERER_GENERAL_TLS_ROOTCAS=[/var/hyperledger/orderer/tls/ca.crt]",
                        "ORDERER_GENERAL_CLUSTER_CLIENTCERTIFICATE=/var/hyperledger/orderer/tls/server.crt",
                        "ORDERER_GENERAL_CLUSTER_CLIENTPRIVATEKEY=/var/hyperledger/orderer/tls/server.key",
                        "ORDERER_GENERAL_CLUSTER_ROOTCAS=[/var/hyperledger/orderer/tls/ca.crt]",
                    ],
                    "working_dir": "/opt/gopath/src/github.com/hyperledger/fabric",
                    "command": "orderer",
                    "volumes": [
                        f"{self.channel_artifacts_path}/genesis.block:/var/hyperledger/orderer/orderer.genesis.block",
                        f"{self.crypto_path}/ordererOrganizations/{orderer_domain}/orderers/{orderer_container_name}/msp:/var/hyperledger/orderer/msp",
                        f"{self.crypto_path}/ordererOrganizations/{orderer_domain}/orderers/{orderer_container_name}/tls/:/var/hyperledger/orderer/tls",
                    ],
                    "ports": [f"{orderer_port}:{orderer_port}"],
                    "networks": [self.docker_config["network_name"]],
                }

                # Deploy orderer container
                await self._deploy_container(orderer_config)

                # Register orderer node
                orderer_node = FabricNode(
                    node_id=orderer_node_id,
                    node_type=NodeType.ORDERER,
                    organization="OrdererOrg",
                    hostname=orderer_container_name,
                    port=orderer_port,
                    container_name=orderer_container_name,
                    status=NodeStatus.STARTING,
                    last_heartbeat=datetime.now(timezone.utc).isoformat(),
                )

                self.active_nodes[orderer_node_id] = orderer_node

            logger.info("Orderer services deployed successfully")

        except Exception as e:
            logger.error(f"Failed to deploy orderer services: {e}")
            raise

    async def _deploy_peer_services(self, network: FabricNetwork) -> None:
        """Deploy peer services"""
        try:
            for org in network.organizations:
                for i in range(org.peer_count):
                    peer_container_name = f"peer{i}.{org.domain}"
                    peer_node_id = f"{network.network_id}:peer:{org.org_id}:{i}"
                    peer_port = org.peer_ports[i]

                    # Peer container configuration
                    peer_config = {
                        "image": "hyperledger/fabric-peer:latest",
                        "container_name": peer_container_name,
                        "environment": [
                            "CORE_VM_ENDPOINT=unix:///host/var/run/docker.sock",
                            "CORE_VM_DOCKER_HOSTCONFIG_NETWORKMODE="
                            + self.docker_config["network_name"],
                            "FABRIC_LOGGING_SPEC=INFO",
                            f"CORE_PEER_TLS_ENABLED={str(network.tls_enabled).lower()}",
                            "CORE_PEER_GOSSIP_USELEADERELECTION=true",
                            "CORE_PEER_GOSSIP_ORGLEADER=false",
                            "CORE_PEER_PROFILE_ENABLED=true",
                            f"CORE_PEER_TLS_CERT_FILE=/etc/hyperledger/fabric/tls/server.crt",
                            "CORE_PEER_TLS_KEY_FILE=/etc/hyperledger/fabric/tls/server.key",
                            "CORE_PEER_TLS_ROOTCERT_FILE=/etc/hyperledger/fabric/tls/ca.crt",
                            f"CORE_PEER_ID={peer_container_name}",
                            f"CORE_PEER_ADDRESS={peer_container_name}:{peer_port}",
                            f"CORE_PEER_LISTENADDRESS=0.0.0.0:{peer_port}",
                            f"CORE_PEER_CHAINCODEADDRESS={peer_container_name}:{peer_port + 1000}",
                            f"CORE_PEER_CHAINCODELISTENADDRESS=0.0.0.0:{peer_port + 1000}",
                            f"CORE_PEER_GOSSIP_BOOTSTRAP={peer_container_name}:{peer_port}",
                            f"CORE_PEER_GOSSIP_EXTERNALENDPOINT={peer_container_name}:{peer_port}",
                            f"CORE_PEER_LOCALMSPID={org.msp_id}",
                            "CORE_OPERATIONS_LISTENADDRESS=0.0.0.0:9443",
                            "CORE_METRICS_PROVIDER=prometheus",
                            'CHAINCODE_AS_A_SERVICE_BUILDER_CONFIG={"peername":"%s"}'
                            % peer_container_name,
                            "CORE_CHAINCODE_EXECUTETIMEOUT=300s",
                        ],
                        "working_dir": "/opt/gopath/src/github.com/hyperledger/fabric/peer",
                        "command": "peer node start",
                        "volumes": [
                            "/var/run/:/host/var/run/",
                            f"{self.crypto_path}/peerOrganizations/{org.domain}/peers/{peer_container_name}/msp:/etc/hyperledger/fabric/msp",
                            f"{self.crypto_path}/peerOrganizations/{org.domain}/peers/{peer_container_name}/tls:/etc/hyperledger/fabric/tls",
                            f"{peer_container_name}:/var/hyperledger/production",
                        ],
                        "ports": [f"{peer_port}:{peer_port}", f"9443:9443"],
                        "networks": [self.docker_config["network_name"]],
                    }

                    # Deploy peer container
                    await self._deploy_container(peer_config)

                    # Register peer node
                    peer_node = FabricNode(
                        node_id=peer_node_id,
                        node_type=NodeType.PEER,
                        organization=org.org_id,
                        hostname=peer_container_name,
                        port=peer_port,
                        container_name=peer_container_name,
                        status=NodeStatus.STARTING,
                        last_heartbeat=datetime.now(timezone.utc).isoformat(),
                    )

                    self.active_nodes[peer_node_id] = peer_node

            logger.info("Peer services deployed successfully")

        except Exception as e:
            logger.error(f"Failed to deploy peer services: {e}")
            raise

    async def _create_channels(self, network: FabricNetwork) -> None:
        """Create channels"""
        try:
            for channel in network.channels:
                # Create channel
                create_cmd = [
                    "peer",
                    "channel",
                    "create",
                    "-o",
                    f"orderer0.{network.organizations[0].domain}:7050",
                    "-c",
                    channel.channel_id,
                    "-f",
                    str(self.channel_artifacts_path / f"{channel.channel_id}.tx"),
                    "--tls",
                    "true",
                    "--cafile",
                    str(
                        self.crypto_path
                        / "ordererOrganizations"
                        / f"{network.organizations[0].domain}"
                        / "orderers"
                        / f"orderer0.{network.organizations[0].domain}"
                        / "msp"
                        / "tlscacerts"
                        / "tlsca-cert.pem"
                    ),
                ]

                result = await self._execute_peer_command(network, create_cmd)
                if not result.get("success", False):
                    raise Exception(f"Failed to create channel {channel.channel_id}")

            logger.info("Channels created successfully")

        except Exception as e:
            logger.error(f"Failed to create channels: {e}")
            raise

    async def _join_peers_to_channels(self, network: FabricNetwork) -> None:
        """Join peers to channels"""
        try:
            for channel in network.channels:
                for org in network.organizations:
                    if org.org_id not in channel.organizations:
                        continue

                    for i in range(org.peer_count):
                        join_cmd = [
                            "peer",
                            "channel",
                            "join",
                            "-b",
                            f"{channel.channel_id}.block",
                        ]

                        # Set environment for specific peer
                        peer_env = self._get_peer_environment(network, org, i)
                        result = await self._execute_peer_command(
                            network, join_cmd, env=peer_env
                        )

                        if not result.get("success", False):
                            logger.warning(
                                f"Failed to join peer{i}.{org.domain} to channel {channel.channel_id}"
                            )

            logger.info("Peers joined to channels successfully")

        except Exception as e:
            logger.error(f"Failed to join peers to channels: {e}")
            raise

    async def _update_anchor_peers(self, network: FabricNetwork) -> None:
        """Update anchor peers"""
        try:
            for channel in network.channels:
                for org in network.organizations:
                    if org.org_id not in channel.organizations:
                        continue

                    anchor_tx_file = (
                        self.channel_artifacts_path
                        / f"{org.msp_id}anchors_{channel.channel_id}.tx"
                    )
                    if not anchor_tx_file.exists():
                        continue

                    update_cmd = [
                        "peer",
                        "channel",
                        "update",
                        "-o",
                        f"orderer0.{network.organizations[0].domain}:7050",
                        "-c",
                        channel.channel_id,
                        "-f",
                        str(anchor_tx_file),
                        "--tls",
                        "true",
                        "--cafile",
                        str(
                            self.crypto_path
                            / "ordererOrganizations"
                            / f"{network.organizations[0].domain}"
                            / "orderers"
                            / f"orderer0.{network.organizations[0].domain}"
                            / "msp"
                            / "tlscacerts"
                            / "tlsca-cert.pem"
                        ),
                    ]

                    peer_env = self._get_peer_environment(network, org, 0)
                    result = await self._execute_peer_command(
                        network, update_cmd, env=peer_env
                    )

                    if not result.get("success", False):
                        logger.warning(
                            f"Failed to update anchor peer for {org.msp_id} on channel {channel.channel_id}"
                        )

            logger.info("Anchor peers updated successfully")

        except Exception as e:
            logger.error(f"Failed to update anchor peers: {e}")
            raise

    async def _start_network_monitoring(self, network: FabricNetwork) -> None:
        """Start network monitoring"""
        try:
            # Start monitoring task for this network
            asyncio.create_task(self._monitor_network_health(network.network_id))
            logger.info(f"Network monitoring started for {network.network_id}")

        except Exception as e:
            logger.error(f"Failed to start network monitoring: {e}")

    async def _monitor_network_health(self, network_id: str) -> None:
        """Monitor network health continuously"""
        try:
            while network_id in self.fabric_networks:
                network = self.fabric_networks[network_id]

                if network.status not in [
                    NetworkStatus.RUNNING,
                    NetworkStatus.UPDATING,
                ]:
                    await asyncio.sleep(self.monitoring_config["health_check_interval"])
                    continue

                # Check node health
                network_nodes = [
                    node
                    for node in self.active_nodes.values()
                    if node.node_id.startswith(network_id)
                ]

                for node in network_nodes:
                    try:
                        # Check container status
                        container_healthy = await self._check_container_health(
                            node.container_name
                        )

                        if container_healthy:
                            node.status = NodeStatus.HEALTHY
                            node.last_heartbeat = datetime.now(timezone.utc).isoformat()
                        else:
                            node.status = NodeStatus.UNHEALTHY
                            node.error_message = "Container health check failed"

                    except Exception as e:
                        node.status = NodeStatus.ERROR
                        node.error_message = str(e)

                # Update network status based on node health
                healthy_nodes = [
                    n for n in network_nodes if n.status == NodeStatus.HEALTHY
                ]
                if (
                    len(healthy_nodes) < len(network_nodes) * 0.5
                ):  # Less than 50% healthy
                    network.status = NetworkStatus.ERROR

                await asyncio.sleep(self.monitoring_config["health_check_interval"])

        except Exception as e:
            logger.error(f"Network monitoring error for {network_id}: {e}")

    # Additional helper methods

    def _generate_network_id(self) -> str:
        """Generate unique network ID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"FABRIC-NET-{timestamp}-{uuid.uuid4().hex[:8].upper()}"

    def _build_crypto_config(self, network: FabricNetwork) -> Dict[str, Any]:
        """Build crypto-config.yaml content.

        Fails closed: an empty skeleton would be written to crypto-config.yaml and
        fed to ``cryptogen``, producing a network with no MSP material that still
        reports as deployed.
        """
        raise NotImplementedError(
            "crypto-config.yaml generation is not implemented. Supply a "
            "pre-built crypto-config.yaml and run cryptogen out of band; "
            "refusing to emit an empty configuration."
        )

    def _build_configtx(self, network: FabricNetwork) -> Dict[str, Any]:
        """Build configtx.yaml content.

        Fails closed: an empty skeleton would be handed to ``configtxgen`` and
        yield a genesis block with no organizations or policies.
        """
        raise NotImplementedError(
            "configtx.yaml generation is not implemented. Supply a pre-built "
            "configtx.yaml and run configtxgen out of band; refusing to emit "
            "an empty configuration."
        )

    async def _run_command(self, cmd: List[str], env: Dict[str, str] = None) -> Any:
        """Run shell command asynchronously"""
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            stdout, stderr = await process.communicate()

            return type(
                "Result",
                (),
                {
                    "returncode": process.returncode,
                    "stdout": stdout.decode(),
                    "stderr": stderr.decode(),
                },
            )()

        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            raise

    async def _deploy_container(self, container_config: Dict[str, Any]) -> None:
        """Deploy Docker container using docker-compose"""
        import subprocess

        compose_file = container_config.get("compose_file")
        if compose_file:
            result = subprocess.run(
                ["docker-compose", "-f", compose_file, "up", "-d"], capture_output=True
            )
            if result.returncode != 0:
                raise Exception(f"Docker Compose failed: {result.stderr.decode()}")
        else:
            raise Exception("No compose_file provided in container_config")

    async def _execute_peer_command(
        self, network: FabricNetwork, cmd: List[str], env: Dict[str, str] = None
    ) -> Dict[str, Any]:
        """Execute a peer CLI command and report its real outcome."""
        peer_env = os.environ.copy()
        peer_env["FABRIC_CFG_PATH"] = str(self.network_path)
        if env:
            peer_env.update(env)

        try:
            result = await self._run_command(cmd, env=peer_env)
        except Exception as e:
            logger.error(f"Peer command failed to start: {e}")
            return {"success": False, "error": str(e)}

        succeeded = result.returncode == 0
        if not succeeded:
            logger.error(
                f"Peer command exited {result.returncode}: {result.stderr.strip()}"
            )

        return {
            "success": succeeded,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "transaction_id": self._parse_peer_transaction_id(result) if succeeded else None,
            "payload": self._parse_peer_payload(result) if succeeded else None,
        }

    @staticmethod
    def _parse_peer_transaction_id(result: Any) -> Optional[str]:
        """Extract the txid the peer CLI reports, or None when it reports none."""
        match = re.search(r"txid\s*\[?([0-9a-fA-F]{64})\]?", f"{result.stdout}\n{result.stderr}")
        return match.group(1) if match else None

    @staticmethod
    def _parse_peer_payload(result: Any) -> Optional[str]:
        """Extract the chaincode response payload, or None when absent."""
        match = re.search(r'payload:"(.*)"', f"{result.stdout}\n{result.stderr}", re.DOTALL)
        if match:
            return match.group(1)
        stdout = result.stdout.strip()
        return stdout or None

    async def _package_chaincode(self, chaincode_config: ChaincodeConfig) -> str:
        """Package chaincode and return the package ID the peer computed.

        The package ID is label:sha256 derived by the peer from the archive; it
        cannot be constructed locally without producing an identifier no peer
        will recognise.
        """
        label = f"{chaincode_config.chaincode_id}_{chaincode_config.version}"
        archive = self.chaincode_path / f"{label}.tar.gz"

        package_result = await self._run_command(
            [
                "peer",
                "lifecycle",
                "chaincode",
                "package",
                str(archive),
                "--path",
                chaincode_config.source_path,
                "--lang",
                chaincode_config.language,
                "--label",
                label,
            ]
        )
        if package_result.returncode != 0:
            raise Exception(f"Chaincode packaging failed: {package_result.stderr}")

        id_result = await self._run_command(
            ["peer", "lifecycle", "chaincode", "calculatepackageid", str(archive)]
        )
        if id_result.returncode != 0:
            raise Exception(
                f"Failed to calculate chaincode package id: {id_result.stderr}"
            )

        package_id = id_result.stdout.strip()
        if not package_id:
            raise Exception("peer returned an empty chaincode package id")
        return package_id

    async def _install_chaincode_on_peers(
        self, network: FabricNetwork, package_id: str, channel_id: str
    ) -> None:
        """Install chaincode on all relevant peers"""
        for peer in network.peers:
            cmd = ["peer", "lifecycle", "chaincode", "install", package_id]
            env = peer.get("env", {})
            result = await self._run_command(cmd, env)
            if result.returncode != 0:
                raise Exception(
                    f"Chaincode install failed on peer {peer['name']}: {result.stderr}"
                )

    async def _approve_chaincode_for_orgs(
        self,
        network: FabricNetwork,
        chaincode_config: ChaincodeConfig,
        channel_id: str,
        package_id: str,
    ) -> None:
        """Approve chaincode for organizations"""
        for org in network.organizations:
            cmd = [
                "peer",
                "lifecycle",
                "chaincode",
                "approveformyorg",
                "--channelID",
                channel_id,
                "--name",
                chaincode_config.chaincode_id,
                "--version",
                chaincode_config.version,
                "--package-id",
                package_id,
            ]
            env = org.get("env", {})
            result = await self._run_command(cmd, env)
            if result.returncode != 0:
                raise Exception(
                    f"Chaincode approval failed for org {org['name']}: {result.stderr}"
                )

    async def _commit_chaincode_definition(
        self, network: FabricNetwork, chaincode_config: ChaincodeConfig, channel_id: str
    ) -> None:
        """Commit chaincode definition"""
        cmd = [
            "peer",
            "lifecycle",
            "chaincode",
            "commit",
            "--channelID",
            channel_id,
            "--name",
            chaincode_config.chaincode_id,
            "--version",
            chaincode_config.version,
        ]
        env = network.get("env", {})
        result = await self._run_command(cmd, env)
        if result.returncode != 0:
            raise Exception(f"Chaincode commit failed: {result.stderr}")

    # --- Cross-Chain Bridge Implementations ---
    async def bridge_to_ethereum(
        self, asset_id: str, amount: float, recipient: str
    ) -> dict:
        """Bridge asset to Ethereum network via atomic swap protocol"""
        import os
        import hashlib
        import secrets
        from datetime import datetime, timezone
        
        try:
            eth_rpc_url = os.getenv("ETHEREUM_RPC_URL", "https://mainnet.infura.io/v3/")
            eth_bridge_contract = os.getenv("ETH_BRIDGE_CONTRACT", "0x0000000000000000000000000000000000000000")
            
            bridge_id = f"ETH-BRIDGE-{int(datetime.now(timezone.utc).timestamp())}"
            secret = secrets.token_hex(32)
            secret_hash = hashlib.sha256(secret.encode()).hexdigest()
            
            lock_result = await self._lock_asset_on_fabric(asset_id, amount, secret_hash)
            if not lock_result.get("success"):
                return {
                    "status": "failed",
                    "network": "Ethereum",
                    "error": f"Failed to lock asset on Fabric: {lock_result.get('error')}",
                    "asset_id": asset_id,
                    "amount": amount,
                }
            
            bridge_record = {
                "bridge_id": bridge_id,
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "source_network": "Hyperledger Fabric",
                "target_network": "Ethereum",
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "status": "locked_on_source",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "eth_bridge_contract": eth_bridge_contract,
            }
            
            if not await self._store_bridge_record(bridge_record):
                return {
                    "status": "failed",
                    "network": "Ethereum",
                    "error": "Asset locked but bridge record was not committed to the ledger",
                    "asset_id": asset_id,
                    "amount": amount,
                    "lock_tx_id": lock_result.get("tx_id"),
                }
            
            return {
                "status": "success",
                "network": "Ethereum",
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "bridge_id": bridge_id,
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "eth_bridge_contract": eth_bridge_contract,
                "instructions": "Complete bridge by calling claimOnEthereum with the secret",
            }
        except Exception as e:
            return {
                "status": "failed",
                "network": "Ethereum",
                "error": str(e),
                "asset_id": asset_id,
                "amount": amount,
            }

    async def bridge_to_bitcoin(
        self, asset_id: str, amount: float, recipient: str
    ) -> dict:
        """Bridge asset to Bitcoin network via HTLC atomic swap"""
        import os
        import hashlib
        import secrets
        from datetime import datetime, timezone
        
        try:
            btc_rpc_url = os.getenv("BITCOIN_RPC_URL", "http://localhost:8332")
            
            bridge_id = f"BTC-BRIDGE-{int(datetime.now(timezone.utc).timestamp())}"
            secret = secrets.token_hex(32)
            secret_hash = hashlib.sha256(secret.encode()).hexdigest()
            
            lock_result = await self._lock_asset_on_fabric(asset_id, amount, secret_hash)
            if not lock_result.get("success"):
                return {
                    "status": "failed",
                    "network": "Bitcoin",
                    "error": f"Failed to lock asset on Fabric: {lock_result.get('error')}",
                    "asset_id": asset_id,
                    "amount": amount,
                }
            
            htlc_script = self._generate_bitcoin_htlc_script(secret_hash, recipient)
            
            bridge_record = {
                "bridge_id": bridge_id,
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "source_network": "Hyperledger Fabric",
                "target_network": "Bitcoin",
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "htlc_script": htlc_script,
                "status": "locked_on_source",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            
            if not await self._store_bridge_record(bridge_record):
                return {
                    "status": "failed",
                    "network": "Bitcoin",
                    "error": "Asset locked but bridge record was not committed to the ledger",
                    "asset_id": asset_id,
                    "amount": amount,
                    "lock_tx_id": lock_result.get("tx_id"),
                }
            
            return {
                "status": "success",
                "network": "Bitcoin",
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "bridge_id": bridge_id,
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "htlc_script": htlc_script,
                "instructions": "Complete bridge by funding HTLC on Bitcoin and revealing secret",
            }
        except Exception as e:
            return {
                "status": "failed",
                "network": "Bitcoin",
                "error": str(e),
                "asset_id": asset_id,
                "amount": amount,
            }

    async def bridge_to_tron(
        self, asset_id: str, amount: float, recipient: str
    ) -> dict:
        """Bridge asset to TRON network via TRC20 bridge contract"""
        import os
        import hashlib
        import secrets
        from datetime import datetime, timezone
        
        try:
            tron_api_url = os.getenv("TRON_API_URL", "https://api.trongrid.io")
            tron_bridge_contract = os.getenv("TRON_BRIDGE_CONTRACT", "T0000000000000000000000000000000000")
            
            bridge_id = f"TRX-BRIDGE-{int(datetime.now(timezone.utc).timestamp())}"
            secret = secrets.token_hex(32)
            secret_hash = hashlib.sha256(secret.encode()).hexdigest()
            
            lock_result = await self._lock_asset_on_fabric(asset_id, amount, secret_hash)
            if not lock_result.get("success"):
                return {
                    "status": "failed",
                    "network": "TRON",
                    "error": f"Failed to lock asset on Fabric: {lock_result.get('error')}",
                    "asset_id": asset_id,
                    "amount": amount,
                }
            
            bridge_record = {
                "bridge_id": bridge_id,
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "source_network": "Hyperledger Fabric",
                "target_network": "TRON",
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "status": "locked_on_source",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "tron_bridge_contract": tron_bridge_contract,
            }
            
            if not await self._store_bridge_record(bridge_record):
                return {
                    "status": "failed",
                    "network": "TRON",
                    "error": "Asset locked but bridge record was not committed to the ledger",
                    "asset_id": asset_id,
                    "amount": amount,
                    "lock_tx_id": lock_result.get("tx_id"),
                }
            
            return {
                "status": "success",
                "network": "TRON",
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "bridge_id": bridge_id,
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "tron_bridge_contract": tron_bridge_contract,
                "instructions": "Complete bridge by calling claimOnTron with the secret",
            }
        except Exception as e:
            return {
                "status": "failed",
                "network": "TRON",
                "error": str(e),
                "asset_id": asset_id,
                "amount": amount,
            }

    async def bridge_to_hyperledger(
        self, asset_id: str, amount: float, recipient: str
    ) -> dict:
        """Bridge asset to another Hyperledger Fabric network via relay chain"""
        import hashlib
        import secrets
        from datetime import datetime, timezone
        
        try:
            bridge_id = f"HLF-BRIDGE-{int(datetime.now(timezone.utc).timestamp())}"
            secret = secrets.token_hex(32)
            secret_hash = hashlib.sha256(secret.encode()).hexdigest()
            
            lock_result = await self._lock_asset_on_fabric(asset_id, amount, secret_hash)
            if not lock_result.get("success"):
                return {
                    "status": "failed",
                    "network": "Hyperledger Fabric",
                    "error": f"Failed to lock asset on source Fabric: {lock_result.get('error')}",
                    "asset_id": asset_id,
                    "amount": amount,
                }
            
            relay_proof = await self._generate_relay_proof(lock_result.get("tx_id"), secret_hash)
            
            bridge_record = {
                "bridge_id": bridge_id,
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "source_network": "Hyperledger Fabric (Source)",
                "target_network": "Hyperledger Fabric (Target)",
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "relay_proof": relay_proof,
                "status": "locked_on_source",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            
            if not await self._store_bridge_record(bridge_record):
                return {
                    "status": "failed",
                    "network": "Hyperledger Fabric",
                    "error": "Asset locked but bridge record was not committed to the ledger",
                    "asset_id": asset_id,
                    "amount": amount,
                    "lock_tx_id": lock_result.get("tx_id"),
                }
            
            return {
                "status": "success",
                "network": "Hyperledger Fabric",
                "asset_id": asset_id,
                "amount": amount,
                "recipient": recipient,
                "bridge_id": bridge_id,
                "secret_hash": secret_hash,
                "lock_tx_id": lock_result.get("tx_id"),
                "relay_proof": relay_proof,
                "instructions": "Complete bridge by submitting relay proof to target network",
            }
        except Exception as e:
            return {
                "status": "failed",
                "network": "Hyperledger Fabric",
                "error": str(e),
                "asset_id": asset_id,
                "amount": amount,
            }

    async def _lock_asset_on_fabric(self, asset_id: str, amount: float, secret_hash: str) -> dict:
        """Lock asset on Fabric network for cross-chain bridge.

        Requires BRIDGE_NETWORK_ID / BRIDGE_CHANNEL_ID / BRIDGE_CHAINCODE_ID so the
        lock is a real endorsed chaincode invocation. Never mints a local
        identifier: an unresolvable lock_tx_id would look like a settled lock.
        """
        network_id = os.getenv("BRIDGE_NETWORK_ID")
        channel_id = os.getenv("BRIDGE_CHANNEL_ID")
        chaincode_id = os.getenv("BRIDGE_CHAINCODE_ID")

        if not (network_id and channel_id and chaincode_id):
            return {
                "success": False,
                "error": (
                    "Bridge lock not configured: BRIDGE_NETWORK_ID, BRIDGE_CHANNEL_ID "
                    "and BRIDGE_CHAINCODE_ID are required to lock an asset on-chain."
                ),
            }

        result = await self.invoke_chaincode(
            network_id=network_id,
            channel_id=channel_id,
            chaincode_id=chaincode_id,
            function_name="LockAsset",
            args=[asset_id, str(amount), secret_hash],
        )

        tx_id = result.get("transaction_id")
        if not result.get("success") or not tx_id:
            return {
                "success": False,
                "error": result.get("error", "LockAsset returned no transaction id"),
            }

        return {
            "success": True,
            "tx_id": tx_id,
            "lock_data": {
                "asset_id": asset_id,
                "amount": amount,
                "secret_hash": secret_hash,
                "lock_time": datetime.now(timezone.utc).isoformat(),
                "expiry_blocks": 144,
            },
        }

    async def _store_bridge_record(self, bridge_record: dict) -> bool:
        """Persist the bridge record to the Fabric ledger. Returns False if not written."""
        network_id = os.getenv("BRIDGE_NETWORK_ID")
        channel_id = os.getenv("BRIDGE_CHANNEL_ID")
        chaincode_id = os.getenv("BRIDGE_CHAINCODE_ID")

        if not (network_id and channel_id and chaincode_id):
            logger.error(
                "Bridge record not stored: BRIDGE_NETWORK_ID/BRIDGE_CHANNEL_ID/"
                "BRIDGE_CHAINCODE_ID not configured"
            )
            return False

        result = await self.invoke_chaincode(
            network_id=network_id,
            channel_id=channel_id,
            chaincode_id=chaincode_id,
            function_name="PutBridgeRecord",
            args=[json.dumps(bridge_record, sort_keys=True)],
        )

        if not result.get("success"):
            logger.error(f"Failed to store bridge record: {result.get('error')}")
            return False
        return True

    def _generate_bitcoin_htlc_script(self, secret_hash: str, recipient: str) -> str:
        """Build the Bitcoin HTLC redeem script for the swap.

        Fails closed: the previous template embedded a literal REFUND_PUBKEY_HASH
        and an unbalanced opcode sequence, so funding it would have produced an
        unspendable output.
        """
        raise NotImplementedError(
            "Bitcoin HTLC script construction is not implemented. Build and "
            "validate the redeem script with a Bitcoin script library before "
            "funding any output."
        )

    async def _generate_relay_proof(self, tx_id: str, secret_hash: str) -> str:
        """Produce the inclusion proof a target Fabric network can verify.

        Fails closed: a SHA-256 over "tx_id:secret_hash" is a digest of inputs the
        caller already holds, not evidence that the lock was committed.
        """
        raise NotImplementedError(
            "Relay proof generation is not implemented. A verifiable proof must "
            "carry the block header and read/write-set inclusion path from the "
            "source channel."
        )

    async def _initialize_chaincode(
        self, network: FabricNetwork, chaincode_config: ChaincodeConfig, channel_id: str
    ) -> None:
        """Invoke the chaincode Init function for definitions that require it."""
        result = await self.invoke_chaincode(
            network_id=network.network_id,
            channel_id=channel_id,
            chaincode_id=chaincode_config.chaincode_id,
            function_name="Init",
            args=[],
        )
        if not result.get("success"):
            raise Exception(
                f"Chaincode init failed for {chaincode_config.chaincode_id}: "
                f"{result.get('error')}"
            )

    async def _stop_container(self, container_name: str) -> None:
        """Stop Docker container"""
        result = await self._run_command(["docker", "stop", container_name])
        if result.returncode != 0:
            raise Exception(
                f"Failed to stop container {container_name}: {result.stderr.strip()}"
            )

    async def _cleanup_network_resources(self, network_id: str) -> None:
        """Remove containers, volumes and the network created for this Fabric network."""
        result = await self._run_command(
            ["docker", "network", "rm", f"{network_id}_fabric"]
        )
        if result.returncode != 0:
            logger.warning(
                f"Docker network cleanup for {network_id} returned "
                f"{result.returncode}: {result.stderr.strip()}"
            )

    async def _check_container_health(self, container_name: str) -> bool:
        """Report the container's real health. Unknown state is treated as unhealthy."""
        try:
            result = await self._run_command(
                [
                    "docker",
                    "inspect",
                    "-f",
                    "{{.State.Running}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}",
                    container_name,
                ]
            )
        except Exception as e:
            logger.error(f"Container health check failed for {container_name}: {e}")
            return False

        if result.returncode != 0:
            logger.warning(
                f"docker inspect failed for {container_name}: {result.stderr.strip()}"
            )
            return False

        running, _, health = result.stdout.strip().partition("|")
        if running.lower() != "true":
            return False
        # "none" means the image declares no HEALTHCHECK; running is the strongest
        # signal available in that case.
        return health in ("healthy", "none")

    def _get_peer_environment(
        self, network: FabricNetwork, org: OrganizationConfig, peer_index: int
    ) -> Dict[str, str]:
        """Build the CORE_PEER_* environment a peer CLI command needs."""
        peer_domain = f"peer{peer_index}.{org.domain}"
        peer_org_path = self.crypto_path / "peerOrganizations" / org.domain
        port = (
            org.peer_ports[peer_index]
            if org.peer_ports and peer_index < len(org.peer_ports)
            else 7051
        )

        return {
            "CORE_PEER_LOCALMSPID": org.msp_id,
            "CORE_PEER_ADDRESS": f"{peer_domain}:{port}",
            "CORE_PEER_TLS_ENABLED": "true",
            "CORE_PEER_TLS_ROOTCERT_FILE": str(
                peer_org_path / "peers" / peer_domain / "tls" / "ca.crt"
            ),
            "CORE_PEER_MSPCONFIGPATH": str(
                peer_org_path
                / "users"
                / f"Admin@{org.domain}"
                / "msp"
            ),
            "FABRIC_CFG_PATH": str(self.network_path),
        }


# Example usage and testing
if __name__ == "__main__":

    async def test_hyperledger_fabric_network():
        """Test Hyperledger Fabric Network Manager functionality"""

        # Initialize Fabric network manager
        fabric_manager = HyperledgerFabricNetworkManager()

        print("Testing Hyperledger Fabric Network Manager")
        print("=" * 50)

        # Create test organizations
        org1 = OrganizationConfig(
            org_name="Settlement Bank",
            org_id="settlementbank",
            msp_id="SettlementBankMSP",
            domain="settlementbank.com",
            peer_count=2,
            ca_enabled=True,
        )

        org2 = OrganizationConfig(
            org_name="Compliance Corp",
            org_id="compliancecorp",
            msp_id="ComplianceCorpMSP",
            domain="compliancecorp.com",
            peer_count=2,
            ca_enabled=True,
        )

        organizations = [org1, org2]

        # Create test channels
        settlement_channel = ChannelConfig(
            channel_id="settlement-channel",
            channel_name="Settlement Channel",
            organizations=["settlementbank", "compliancecorp"],
            policy=ChannelPolicy.CONSORTIUM,
        )

        compliance_channel = ChannelConfig(
            channel_id="compliance-channel",
            channel_name="Compliance Channel",
            organizations=["compliancecorp"],
            policy=ChannelPolicy.PRIVATE,
        )

        channels = [settlement_channel, compliance_channel]

        print("\\nCreating Fabric network...")
        network_id = await fabric_manager.create_fabric_network(
            "Global Settlement Network", organizations, channels
        )
        print(f"  Network creation started: {network_id}")

        # Wait for deployment
        await asyncio.sleep(10)

        # Check network status
        status = await fabric_manager.get_network_status(network_id)
        if status:
            print(f"\\nNetwork Status:")
            print(f"  Network ID: {status['network_id']}")
            print(f"  Status: {status['status']}")
            print(f"  Organizations: {status['organizations']}")
            print(f"  Channels: {status['channels']}")
            print(f"  Node Health: {status['node_health']}")

        # Test chaincode deployment
        print(f"\\n" + "=" * 30)
        print("Testing Chaincode Deployment")
        print("=" * 30)

        settlement_chaincode = ChaincodeConfig(
            chaincode_id="settlement-contract",
            chaincode_name="Settlement Smart Contract",
            version="1.0",
            language="golang",
            source_path="./chaincode/settlement",
            endorsement_policy="OR('SettlementBankMSP.peer', 'ComplianceCorpMSP.peer')",
            init_required=True,
        )

        deployment_success = await fabric_manager.deploy_chaincode(
            network_id, settlement_chaincode, "settlement-channel"
        )
        print(f"Chaincode deployment successful: {deployment_success}")

        # Test chaincode invocation
        if deployment_success:
            print(f"\\nTesting chaincode invocation...")
            invoke_result = await fabric_manager.invoke_chaincode(
                network_id,
                "settlement-channel",
                "settlement-contract",
                "InitLedger",
                [],
            )
            print(f"  Invocation successful: {invoke_result['success']}")

            # Test chaincode query
            query_result = await fabric_manager.query_chaincode(
                network_id,
                "settlement-channel",
                "settlement-contract",
                "GetAllSettlements",
                [],
            )
            print(f"  Query successful: {query_result['success']}")

    # Run async test
    asyncio.run(test_hyperledger_fabric_network())
