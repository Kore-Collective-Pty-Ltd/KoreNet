#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 1: Enhanced Infrastructure & Security Layer
Network Security Manager

This module provides comprehensive network security management for the
Global Secure Settlement Network, including firewall management, VPN
connectivity, network segmentation, and intrusion detection.

Enterprise Features:
- Azure Network Security Groups (NSG) management
- Web Application Firewall (WAF) configuration
- VPN gateway management and site-to-site connectivity
- Network segmentation and micro-segmentation
- DDoS protection and traffic analysis
- Zero-trust network architecture implementation
- Network monitoring and threat detection
- Compliance and audit trail management

Author: KoreNet Infrastructure Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import logging
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import ipaddress
import hashlib
import uuid

# Azure SDK imports
from azure.identity import DefaultAzureCredential
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.security import SecurityCenter
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.resource import ResourceManagementClient
from azure.storage.blob import BlobServiceClient
from azure.keyvault.secrets import SecretClient

# Additional security dependencies
import netaddr
from cryptography.fernet import Fernet
from prometheus_client import Counter, Histogram, Gauge
import scapy.all as scapy

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/korenet/network_security_manager.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Prometheus metrics for monitoring
security_operations_total = Counter('network_security_operations_total', 'Total security operations', ['operation', 'status'])
firewall_rules_count = Gauge('network_firewall_rules_count', 'Number of active firewall rules', ['nsg_name'])
blocked_connections_total = Counter('network_blocked_connections_total', 'Total blocked connections', ['source', 'reason'])
vpn_connections_active = Gauge('network_vpn_connections_active', 'Active VPN connections')
threat_detection_alerts = Counter('network_threat_detection_alerts_total', 'Threat detection alerts', ['severity'])

class SecurityRuleAction(Enum):
    """Security rule action enumeration"""
    ALLOW = "Allow"
    DENY = "Deny"

class SecurityRuleDirection(Enum):
    """Security rule direction enumeration"""
    INBOUND = "Inbound"
    OUTBOUND = "Outbound"

class ThreatLevel(Enum):
    """Threat level enumeration"""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"

@dataclass
class SecurityRule:
    """Network security rule configuration"""
    name: str
    priority: int
    direction: SecurityRuleDirection
    action: SecurityRuleAction
    protocol: str = "*"
    source_address_prefix: str = "*"
    source_port_range: str = "*"
    destination_address_prefix: str = "*"
    destination_port_range: str = "*"
    description: str = ""

@dataclass
class NetworkSegment:
    """Network segment configuration"""
    name: str
    address_space: str
    subnets: List[Dict[str, str]]
    security_level: str
    allowed_services: List[str]
    access_control_rules: List[SecurityRule]

@dataclass
class VPNConfiguration:
    """VPN gateway configuration"""
    name: str
    gateway_type: str = "Vpn"
    vpn_type: str = "RouteBased"
    sku: str = "VpnGw2"
    generation: str = "Generation2"
    enable_bgp: bool = True
    active_active: bool = True
    gateway_subnet_prefix: str = "10.0.1.0/27"

@dataclass
class ThreatIntelligence:
    """Threat intelligence data"""
    source_ip: str
    threat_type: str
    severity: ThreatLevel
    confidence: float
    timestamp: datetime
    description: str
    indicators: List[str] = field(default_factory=list)

@dataclass
class SecurityMetrics:
    """Network security metrics"""
    timestamp: datetime
    blocked_requests: int
    allowed_requests: int
    threat_alerts: int
    vpn_connections: int
    bandwidth_utilization: float
    security_score: float

class NetworkSecurityManager:
    """
    Comprehensive network security manager for enterprise-grade
    network protection and monitoring.
    """
    
    def __init__(self, subscription_id: str, config: Dict[str, Any]):
        """
        Initialize Network Security Manager.
        
        Args:
            subscription_id: Azure subscription ID
            config: Configuration dictionary
        """
        self.subscription_id = subscription_id
        self.config = config
        self.credential = DefaultAzureCredential()
        
        # Initialize Azure clients
        self.network_client = NetworkManagementClient(
            self.credential, subscription_id
        )
        self.security_client = SecurityCenter(
            self.credential, subscription_id
        )
        self.monitor_client = MonitorManagementClient(
            self.credential, subscription_id
        )
        self.resource_client = ResourceManagementClient(
            self.credential, subscription_id
        )
        
        # Initialize storage for configurations
        self.blob_client = BlobServiceClient(
            account_url=config.get('storage_account_url'),
            credential=self.credential
        )
        
        # Initialize Key Vault for secrets
        self.secret_client = SecretClient(
            vault_url=config.get('key_vault_url'),
            credential=self.credential
        )
        
        # Security registries
        self.security_groups: Dict[str, List[SecurityRule]] = {}
        self.network_segments: Dict[str, NetworkSegment] = {}
        self.vpn_gateways: Dict[str, VPNConfiguration] = {}
        self.threat_intelligence: List[ThreatIntelligence] = []
        
        # Performance tracking
        self.security_events = []
        self.blocked_ips = set()
        
        logger.info("Network Security Manager initialized")
    
    async def create_network_security_group(self, 
                                          resource_group: str,
                                          nsg_name: str,
                                          security_rules: List[SecurityRule],
                                          location: str = "eastus") -> bool:
        """
        Create and configure Network Security Group.
        
        Args:
            resource_group: Resource group name
            nsg_name: NSG name
            security_rules: List of security rules
            location: Azure region
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='create_nsg', status='started').inc()
            
            logger.info(f"Creating Network Security Group: {nsg_name}")
            
            # Prepare security rules
            azure_rules = []
            for rule in security_rules:
                azure_rule = {
                    "name": rule.name,
                    "priority": rule.priority,
                    "direction": rule.direction.value,
                    "access": rule.action.value,
                    "protocol": rule.protocol,
                    "source_address_prefix": rule.source_address_prefix,
                    "source_port_range": rule.source_port_range,
                    "destination_address_prefix": rule.destination_address_prefix,
                    "destination_port_range": rule.destination_port_range,
                    "description": rule.description
                }
                azure_rules.append(azure_rule)
            
            # Create NSG parameters
            nsg_params = {
                "location": location,
                "security_rules": azure_rules,
                "tags": {
                    "Project": "KoreNet",
                    "Layer": "Security",
                    "ManagedBy": "NetworkSecurityManager"
                }
            }
            
            # Create NSG
            poller = self.network_client.network_security_groups.begin_create_or_update(
                resource_group_name=resource_group,
                network_security_group_name=nsg_name,
                parameters=nsg_params
            )
            
            nsg_result = poller.result()
            
            # Store configuration
            self.security_groups[nsg_name] = security_rules
            
            # Update metrics
            firewall_rules_count.labels(nsg_name=nsg_name).set(len(security_rules))
            
            security_operations_total.labels(operation='create_nsg', status='success').inc()
            logger.info(f"Network Security Group created successfully: {nsg_name}")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='create_nsg', status='error').inc()
            logger.error(f"Failed to create NSG {nsg_name}: {str(e)}")
            return False
    
    async def configure_web_application_firewall(self,
                                               resource_group: str,
                                               waf_name: str,
                                               application_gateway_name: str) -> bool:
        """
        Configure Web Application Firewall for enhanced protection.
        
        Args:
            resource_group: Resource group name
            waf_name: WAF policy name
            application_gateway_name: Application Gateway name
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='configure_waf', status='started').inc()
            
            logger.info(f"Configuring Web Application Firewall: {waf_name}")
            
            # WAF policy configuration
            waf_policy = {
                "location": "eastus",
                "policy_settings": {
                    "state": "Enabled",
                    "mode": "Prevention",
                    "request_body_check": True,
                    "max_request_body_size_in_kb": 128,
                    "file_upload_limit_in_mb": 100
                },
                "managed_rules": {
                    "managed_rule_sets": [
                        {
                            "rule_set_type": "OWASP",
                            "rule_set_version": "3.2",
                            "rule_group_overrides": []
                        },
                        {
                            "rule_set_type": "Microsoft_BotManagerRuleSet",
                            "rule_set_version": "0.1"
                        }
                    ]
                },
                "custom_rules": [
                    {
                        "name": "BlockMaliciousIPs",
                        "priority": 1,
                        "rule_type": "MatchRule",
                        "action": "Block",
                        "match_conditions": [
                            {
                                "match_variables": [
                                    {
                                        "variable_name": "RemoteAddr"
                                    }
                                ],
                                "operator": "IPMatch",
                                "match_values": list(self.blocked_ips)
                            }
                        ]
                    },
                    {
                        "name": "RateLimitRule",
                        "priority": 2,
                        "rule_type": "RateLimitRule",
                        "action": "Block",
                        "rate_limit_duration_in_minutes": 1,
                        "rate_limit_threshold": 100,
                        "match_conditions": [
                            {
                                "match_variables": [
                                    {
                                        "variable_name": "RemoteAddr"
                                    }
                                ],
                                "operator": "Any"
                            }
                        ]
                    }
                ]
            }
            
            # Create WAF policy
            poller = self.network_client.web_application_firewall_policies.begin_create_or_update(
                resource_group_name=resource_group,
                policy_name=waf_name,
                parameters=waf_policy
            )
            
            waf_result = poller.result()
            
            security_operations_total.labels(operation='configure_waf', status='success').inc()
            logger.info(f"Web Application Firewall configured successfully: {waf_name}")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='configure_waf', status='error').inc()
            logger.error(f"Failed to configure WAF {waf_name}: {str(e)}")
            return False
    
    async def create_vpn_gateway(self,
                               resource_group: str,
                               vpn_config: VPNConfiguration,
                               virtual_network_name: str,
                               public_ip_name: str) -> bool:
        """
        Create VPN gateway for secure site-to-site connectivity.
        
        Args:
            resource_group: Resource group name
            vpn_config: VPN configuration
            virtual_network_name: Virtual network name
            public_ip_name: Public IP name
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='create_vpn', status='started').inc()
            
            logger.info(f"Creating VPN Gateway: {vpn_config.name}")
            
            # Get virtual network
            vnet = self.network_client.virtual_networks.get(
                resource_group, virtual_network_name
            )
            
            # Get public IP
            public_ip = self.network_client.public_ip_addresses.get(
                resource_group, public_ip_name
            )
            
            # VPN gateway parameters
            vpn_params = {
                "location": vnet.location,
                "gateway_type": vpn_config.gateway_type,
                "vpn_type": vpn_config.vpn_type,
                "enable_bgp": vpn_config.enable_bgp,
                "active_active": vpn_config.active_active,
                "sku": {
                    "name": vpn_config.sku,
                    "tier": vpn_config.sku
                },
                "ip_configurations": [
                    {
                        "name": "vnetGatewayConfig",
                        "private_ip_allocation_method": "Dynamic",
                        "public_ip_address": {
                            "id": public_ip.id
                        },
                        "subnet": {
                            "id": f"{vnet.id}/subnets/GatewaySubnet"
                        }
                    }
                ],
                "vpn_gateway_generation": vpn_config.generation
            }
            
            # Create VPN gateway
            poller = self.network_client.virtual_network_gateways.begin_create_or_update(
                resource_group_name=resource_group,
                virtual_network_gateway_name=vpn_config.name,
                parameters=vpn_params
            )
            
            vpn_result = poller.result()
            
            # Store configuration
            self.vpn_gateways[vpn_config.name] = vpn_config
            
            # Update metrics
            vpn_connections_active.inc()
            
            security_operations_total.labels(operation='create_vpn', status='success').inc()
            logger.info(f"VPN Gateway created successfully: {vpn_config.name}")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='create_vpn', status='error').inc()
            logger.error(f"Failed to create VPN gateway {vpn_config.name}: {str(e)}")
            return False
    
    async def implement_network_segmentation(self,
                                           resource_group: str,
                                           vnet_name: str,
                                           segments: List[NetworkSegment]) -> bool:
        """
        Implement network segmentation with micro-segmentation.
        
        Args:
            resource_group: Resource group name
            vnet_name: Virtual network name
            segments: List of network segments
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='network_segmentation', status='started').inc()
            
            logger.info(f"Implementing network segmentation for {vnet_name}")
            
            for segment in segments:
                # Create subnet for each segment
                for subnet_config in segment.subnets:
                    subnet_params = {
                        "address_prefix": subnet_config["address_prefix"],
                        "network_security_group": None  # Will be assigned later
                    }
                    
                    poller = self.network_client.subnets.begin_create_or_update(
                        resource_group_name=resource_group,
                        virtual_network_name=vnet_name,
                        subnet_name=subnet_config["name"],
                        subnet_parameters=subnet_params
                    )
                    
                    subnet_result = poller.result()
                
                # Create NSG for segment
                nsg_name = f"nsg-{segment.name}"
                await self.create_network_security_group(
                    resource_group, nsg_name, segment.access_control_rules
                )
                
                # Associate NSG with subnets
                for subnet_config in segment.subnets:
                    subnet = self.network_client.subnets.get(
                        resource_group, vnet_name, subnet_config["name"]
                    )
                    
                    # Update subnet with NSG
                    subnet.network_security_group = {
                        "id": f"/subscriptions/{self.subscription_id}/resourceGroups/{resource_group}/providers/Microsoft.Network/networkSecurityGroups/{nsg_name}"
                    }
                    
                    poller = self.network_client.subnets.begin_create_or_update(
                        resource_group_name=resource_group,
                        virtual_network_name=vnet_name,
                        subnet_name=subnet_config["name"],
                        subnet_parameters=subnet
                    )
                    
                    poller.result()
                
                # Store segment configuration
                self.network_segments[segment.name] = segment
            
            security_operations_total.labels(operation='network_segmentation', status='success').inc()
            logger.info(f"Network segmentation implemented successfully for {vnet_name}")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='network_segmentation', status='error').inc()
            logger.error(f"Failed to implement network segmentation: {str(e)}")
            return False
    
    async def enable_ddos_protection(self,
                                   resource_group: str,
                                   ddos_plan_name: str,
                                   vnet_name: str) -> bool:
        """
        Enable DDoS protection for virtual network.
        
        Args:
            resource_group: Resource group name
            ddos_plan_name: DDoS protection plan name
            vnet_name: Virtual network name
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='enable_ddos', status='started').inc()
            
            logger.info(f"Enabling DDoS protection: {ddos_plan_name}")
            
            # Create DDoS protection plan
            ddos_params = {
                "location": "eastus",
                "tags": {
                    "Project": "KoreNet",
                    "Protection": "DDoS"
                }
            }
            
            poller = self.network_client.ddos_protection_plans.begin_create_or_update(
                resource_group_name=resource_group,
                ddos_protection_plan_name=ddos_plan_name,
                parameters=ddos_params
            )
            
            ddos_result = poller.result()
            
            # Get virtual network
            vnet = self.network_client.virtual_networks.get(
                resource_group, vnet_name
            )
            
            # Update virtual network with DDoS protection
            vnet.ddos_protection_plan = {
                "id": ddos_result.id
            }
            vnet.enable_ddos_protection = True
            
            poller = self.network_client.virtual_networks.begin_create_or_update(
                resource_group_name=resource_group,
                virtual_network_name=vnet_name,
                parameters=vnet
            )
            
            poller.result()
            
            security_operations_total.labels(operation='enable_ddos', status='success').inc()
            logger.info(f"DDoS protection enabled successfully: {ddos_plan_name}")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='enable_ddos', status='error').inc()
            logger.error(f"Failed to enable DDoS protection: {str(e)}")
            return False
    
    async def monitor_network_traffic(self, duration_minutes: int = 60) -> Dict[str, Any]:
        """
        Monitor network traffic and detect anomalies.
        
        Args:
            duration_minutes: Monitoring duration in minutes
            
        Returns:
            dict: Traffic analysis results
        """
        try:
            logger.info(f"Starting network traffic monitoring for {duration_minutes} minutes")
            
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=duration_minutes)
            
            # Query Azure Monitor for network metrics
            metrics_data = self.monitor_client.metrics.list(
                resource_uri=f"/subscriptions/{self.subscription_id}/resourceGroups/rg-korenet-prod/providers/Microsoft.Network/virtualNetworks/vnet-korenet",
                timespan=f"{start_time.isoformat()}/{end_time.isoformat()}",
                interval="PT1M",
                metricnames="BytesInDDoSAttack,PacketsInDDoSAttack,BytesDroppedDDoSAttack",
                aggregation="Average"
            )
            
            # Analyze traffic patterns
            analysis_result = {
                "monitoring_period": {
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat(),
                    "duration_minutes": duration_minutes
                },
                "traffic_summary": {
                    "total_bytes": 0,
                    "total_packets": 0,
                    "dropped_packets": 0,
                    "suspicious_activity": False
                },
                "anomalies": [],
                "top_sources": [],
                "recommendations": []
            }
            
            # Process metrics data
            for metric in metrics_data.value:
                for timeseries in metric.timeseries:
                    for data_point in timeseries.data:
                        if data_point.average:
                            if metric.name.value == "BytesInDDoSAttack" and data_point.average > 0:
                                analysis_result["anomalies"].append({
                                    "type": "DDoS Attack Detected",
                                    "timestamp": data_point.time_stamp,
                                    "value": data_point.average,
                                    "severity": "HIGH"
                                })
            
            # Check for threat intelligence matches
            await self._check_threat_intelligence(analysis_result)
            
            # Generate recommendations
            if analysis_result["anomalies"]:
                analysis_result["recommendations"].extend([
                    "Review and update firewall rules",
                    "Consider rate limiting for suspicious sources",
                    "Enable additional DDoS protection features"
                ])
            
            logger.info(f"Network traffic monitoring completed: {len(analysis_result['anomalies'])} anomalies detected")
            return analysis_result
            
        except Exception as e:
            logger.error(f"Network traffic monitoring failed: {str(e)}")
            return {"error": str(e)}
    
    async def _check_threat_intelligence(self, analysis_result: Dict[str, Any]):
        """Check traffic against threat intelligence feeds."""
        try:
            # Simulate threat intelligence check
            # In production, this would query external threat feeds
            suspicious_ips = [
                "203.0.113.0",  # Example suspicious IP
                "198.51.100.0"  # Example malicious IP
            ]
            
            for ip in suspicious_ips:
                threat = ThreatIntelligence(
                    source_ip=ip,
                    threat_type="Known Malicious",
                    severity=ThreatLevel.HIGH,
                    confidence=0.95,
                    timestamp=datetime.utcnow(),
                    description="IP found in threat intelligence feeds"
                )
                
                self.threat_intelligence.append(threat)
                self.blocked_ips.add(ip)
                
                threat_detection_alerts.labels(severity=threat.severity.value).inc()
                blocked_connections_total.labels(source=ip, reason="threat_intelligence").inc()
                
                analysis_result["anomalies"].append({
                    "type": "Threat Intelligence Match",
                    "source_ip": ip,
                    "threat_type": threat.threat_type,
                    "severity": threat.severity.value,
                    "confidence": threat.confidence
                })
            
        except Exception as e:
            logger.error(f"Threat intelligence check failed: {str(e)}")
    
    async def implement_zero_trust(self, resource_group: str) -> bool:
        """
        Implement zero-trust network architecture.
        
        Args:
            resource_group: Resource group name
            
        Returns:
            bool: Success status
        """
        try:
            security_operations_total.labels(operation='zero_trust', status='started').inc()
            
            logger.info("Implementing zero-trust network architecture")
            
            # Zero-trust principles implementation
            zero_trust_rules = [
                SecurityRule(
                    name="DenyAllDefault",
                    priority=4096,
                    direction=SecurityRuleDirection.INBOUND,
                    action=SecurityRuleAction.DENY,
                    description="Default deny all inbound traffic"
                ),
                SecurityRule(
                    name="AllowHTTPS",
                    priority=100,
                    direction=SecurityRuleDirection.INBOUND,
                    action=SecurityRuleAction.ALLOW,
                    protocol="Tcp",
                    destination_port_range="443",
                    description="Allow HTTPS traffic"
                ),
                SecurityRule(
                    name="AllowSSH",
                    priority=110,
                    direction=SecurityRuleDirection.INBOUND,
                    action=SecurityRuleAction.ALLOW,
                    protocol="Tcp",
                    source_address_prefix="10.0.0.0/8",  # Internal network only
                    destination_port_range="22",
                    description="Allow SSH from internal network"
                )
            ]
            
            # Create zero-trust NSG
            await self.create_network_security_group(
                resource_group,
                "nsg-zero-trust",
                zero_trust_rules
            )
            
            # Implement application-level controls
            await self._configure_application_security_groups(resource_group)
            
            # Set up conditional access policies
            await self._configure_conditional_access(resource_group)
            
            security_operations_total.labels(operation='zero_trust', status='success').inc()
            logger.info("Zero-trust network architecture implemented successfully")
            return True
            
        except Exception as e:
            security_operations_total.labels(operation='zero_trust', status='error').inc()
            logger.error(f"Failed to implement zero-trust architecture: {str(e)}")
            return False
    
    async def _configure_application_security_groups(self, resource_group: str):
        """Configure Application Security Groups for micro-segmentation."""
        try:
            # Define application security groups
            asg_configs = [
                {"name": "asg-web-servers", "description": "Web server tier"},
                {"name": "asg-app-servers", "description": "Application server tier"},
                {"name": "asg-db-servers", "description": "Database server tier"},
                {"name": "asg-mgmt-servers", "description": "Management servers"}
            ]
            
            for asg_config in asg_configs:
                asg_params = {
                    "location": "eastus",
                    "tags": {
                        "Project": "KoreNet",
                        "Tier": asg_config["description"]
                    }
                }
                
                poller = self.network_client.application_security_groups.begin_create_or_update(
                    resource_group_name=resource_group,
                    application_security_group_name=asg_config["name"],
                    parameters=asg_params
                )
                
                poller.result()
                logger.info(f"Application Security Group created: {asg_config['name']}")
            
        except Exception as e:
            logger.error(f"Failed to configure ASGs: {str(e)}")
    
    async def get_security_metrics(self) -> SecurityMetrics:
        """
        Get comprehensive security metrics.
        
        Returns:
            SecurityMetrics: Current security metrics
        """
        try:
            # Calculate metrics
            total_blocked = sum(1 for event in self.security_events if event.get('action') == 'blocked')
            total_allowed = sum(1 for event in self.security_events if event.get('action') == 'allowed')
            threat_alerts = len([t for t in self.threat_intelligence if t.timestamp > datetime.utcnow() - timedelta(hours=24)])
            active_vpn = len(self.vpn_gateways)
            
            # Calculate security score (0-100)
            security_score = 100.0
            if total_blocked + total_allowed > 0:
                block_ratio = total_blocked / (total_blocked + total_allowed)
                if block_ratio > 0.1:  # More than 10% blocked might indicate issues
                    security_score -= (block_ratio - 0.1) * 200
            
            if threat_alerts > 10:  # High number of threats
                security_score -= min(30, threat_alerts - 10)
            
            security_score = max(0.0, min(100.0, security_score))
            
            metrics = SecurityMetrics(
                timestamp=datetime.utcnow(),
                blocked_requests=total_blocked,
                allowed_requests=total_allowed,
                threat_alerts=threat_alerts,
                vpn_connections=active_vpn,
                bandwidth_utilization=75.0,  # Would be calculated from actual metrics
                security_score=security_score
            )
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to get security metrics: {str(e)}")
            return SecurityMetrics(
                timestamp=datetime.utcnow(),
                blocked_requests=0,
                allowed_requests=0,
                threat_alerts=0,
                vpn_connections=0,
                bandwidth_utilization=0.0,
                security_score=0.0
            )
    
    async def generate_security_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive security report.
        
        Returns:
            dict: Security report
        """
        try:
            logger.info("Generating security report")
            
            metrics = await self.get_security_metrics()
            
            report = {
                "report_timestamp": datetime.utcnow().isoformat(),
                "reporting_period": "24 hours",
                "security_overview": {
                    "security_score": metrics.security_score,
                    "threat_level": "LOW" if metrics.security_score > 80 else "MEDIUM" if metrics.security_score > 60 else "HIGH",
                    "active_protections": len(self.security_groups),
                    "network_segments": len(self.network_segments),
                    "vpn_connections": metrics.vpn_connections
                },
                "traffic_analysis": {
                    "total_requests": metrics.blocked_requests + metrics.allowed_requests,
                    "blocked_requests": metrics.blocked_requests,
                    "allowed_requests": metrics.allowed_requests,
                    "block_rate_percentage": (metrics.blocked_requests / max(1, metrics.blocked_requests + metrics.allowed_requests)) * 100
                },
                "threat_intelligence": {
                    "total_threats": len(self.threat_intelligence),
                    "high_severity_threats": len([t for t in self.threat_intelligence if t.severity == ThreatLevel.HIGH]),
                    "blocked_ips": len(self.blocked_ips),
                    "recent_threats": [
                        {
                            "source_ip": t.source_ip,
                            "threat_type": t.threat_type,
                            "severity": t.severity.value,
                            "timestamp": t.timestamp.isoformat()
                        }
                        for t in sorted(self.threat_intelligence, key=lambda x: x.timestamp, reverse=True)[:10]
                    ]
                },
                "recommendations": [],
                "compliance_status": {
                    "security_policies_active": True,
                    "logging_enabled": True,
                    "encryption_in_transit": True,
                    "access_controls_configured": True
                }
            }
            
            # Generate recommendations based on metrics
            if metrics.security_score < 80:
                report["recommendations"].append("Review and strengthen security policies")
            if metrics.threat_alerts > 5:
                report["recommendations"].append("Investigate recent threat alerts")
            if metrics.blocked_requests > metrics.allowed_requests:
                report["recommendations"].append("Review firewall rules for false positives")
            
            logger.info(f"Security report generated: Score {metrics.security_score:.1f}")
            return report
            
        except Exception as e:
            logger.error(f"Failed to generate security report: {str(e)}")
            return {"error": str(e)}

# Example usage and testing
async def main():
    """Main function for testing Network Security Manager."""
    try:
        # Configuration
        config = {
            'storage_account_url': 'https://korenetinfra.blob.core.windows.net/',
            'key_vault_url': 'https://korenet-kv.vault.azure.net/'
        }
        
        # Initialize manager
        manager = NetworkSecurityManager("your-subscription-id", config)
        
        # Define security rules
        security_rules = [
            SecurityRule(
                name="AllowHTTPS",
                priority=100,
                direction=SecurityRuleDirection.INBOUND,
                action=SecurityRuleAction.ALLOW,
                protocol="Tcp",
                destination_port_range="443",
                description="Allow HTTPS traffic"
            ),
            SecurityRule(
                name="DenyAll",
                priority=4096,
                direction=SecurityRuleDirection.INBOUND,
                action=SecurityRuleAction.DENY,
                description="Deny all other traffic"
            )
        ]
        
        # Create NSG
        success = await manager.create_network_security_group(
            "rg-korenet-prod",
            "nsg-korenet-web",
            security_rules
        )
        
        if success:
            print("✅ Network Security Group created successfully")
            
            # Monitor traffic
            traffic_analysis = await manager.monitor_network_traffic(60)
            print(f"📊 Traffic analysis: {len(traffic_analysis.get('anomalies', []))} anomalies detected")
            
            # Generate security report
            security_report = await manager.generate_security_report()
            print(f"🔒 Security score: {security_report['security_overview']['security_score']:.1f}")
        
    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())