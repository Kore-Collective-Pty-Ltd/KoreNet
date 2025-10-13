# KoreOps ControlCenter Infrastructure

**Version:** 2.4.0  
**Author:** Livinci Labs / KoreOps Engineering  
**Environment:** Production

## Overview

KoreOps ControlCenter is a comprehensive super administrative console for managing sovereign and institutional financial operations within the KoreNet ecosystem. This infrastructure provides orchestration, validation, monitoring, cross-module integration, and advanced deployment capabilities for enterprise-grade financial systems.

## Features

### Core Capabilities
- **Multi-Module Orchestration**: Coordinate operations across ControlCenter, Sentinel, PayLockX, and KoreVault
- **Real-Time Validation & Monitoring**: Health checks, integrity validation, and system metrics
- **Cross-Module Integration**: Seamless integration between all KoreNet components
- **Advanced Deployment**: Blue-green, canary, and rolling deployments with automatic rollback
- **Auto-Repair System**: Automated DLL repair, integrity verification, and service recovery
- **Comprehensive Auditing**: Complete audit trails with JSON and text logging

### System Components

1. **ControlCenter DLL** (`controlcenter.dll`)
   - Core module for vault management, payment processing, and compliance
   - SHA256 integrity verification
   - Synchronized across KoreOps and KoreVault

2. **Orchestration Engine** (`orchestration_engine.py`)
   - Multi-module workflow coordination
   - Dependency resolution
   - Event-driven architecture

3. **Validation Monitor** (`validation_monitor.py`)
   - Remote endpoint health checks
   - Local component validation
   - System metrics collection

4. **Cross-Module Integration** (`cross_module_integration.py`)
   - Integration flows (vault creation, signature workflow, payment processing)
   - HMAC signature authentication
   - Integration logging

5. **Advanced Deployment** (`advanced_deployment.py`)
   - Multiple deployment strategies
   - Snapshot management
   - Rollback capabilities

6. **Auto-Repair System** (`auto_repair.py`)
   - 8-step automated repair sequence
   - Integrity verification
   - Service management

## Installation

### Prerequisites
- Python 3.12+
- Azure CLI (for production deployments)
- Access to KoreNet infrastructure

### Setup

```bash
# Clone or navigate to KoreOps directory
cd /home/ubuntu/repos/KoreOps

# Install dependencies
pip3 install requests --user

# Make CLI executable
chmod +x koreops

# Run initial system test
./koreops test
```

## Usage

### Unified CLI Interface

The `koreops` command provides unified access to all system operations:

```bash
# Display help
./koreops --help

# Run full system test
./koreops test

# Orchestration operations
./koreops orchestration init           # Initialize system
./koreops orchestration status         # Show orchestration status

# Validation and monitoring
./koreops validation health            # Run health checks
./koreops validation integrity         # Validate system integrity
./koreops validation metrics           # Show system metrics

# Integration testing
./koreops integration test             # Test all integrations
./koreops integration flow --flow-name vault_sync    # Run specific flow

# Deployment operations
./koreops deployment deploy --module controlcenter --version 2.4.0 --strategy direct
./koreops deployment rollback --snapshot pre_deploy_1234567890
./koreops deployment list --list-type deployments

# Service management
./koreops services restart             # Restart all services
./koreops services status              # Show service status

# Audit logging
./koreops audit show --count 20        # Show recent audit logs
./koreops audit log --message "System check complete"

# Auto-repair
./koreops repair                       # Run auto-repair sequence
```

### Individual Tools

#### Auto-Repair
```bash
python3 /home/ubuntu/repos/KoreOps/core/auto_repair.py
```

#### Module Registry
```bash
python3 /home/ubuntu/repos/KoreOps/core/koreopsctl list
python3 /home/ubuntu/repos/KoreOps/core/koreopsctl register --module <name> --path <path> --auto
```

#### Service Management
```bash
python3 /home/ubuntu/repos/KoreOps/core/service_manager.py status
python3 /home/ubuntu/repos/KoreOps/core/service_manager.py restart
```

#### Audit Logs
```bash
python3 /home/ubuntu/repos/KoreOps/core/audit_logger.py show 10
```

## Architecture

### Directory Structure

```
KoreOps/
├── koreops                     # Unified CLI interface
├── bin/
│   ├── controlcenter.dll       # Main DLL module
│   ├── controlcenter.hash      # SHA256 integrity hash
│   └── koreopsctl              # Module registry tool (symlink)
├── core/
│   ├── orchestration_engine.py         # Multi-module orchestration
│   ├── validation_monitor.py           # Health checks & monitoring
│   ├── cross_module_integration.py     # Integration framework
│   ├── advanced_deployment.py          # Deployment system
│   ├── auto_repair.py                  # Auto-repair orchestrator
│   ├── controlcenter_build.py          # DLL build script
│   ├── koreopsctl                      # Module registry tool
│   ├── service_manager.py              # Service management
│   └── audit_logger.py                 # Audit logging system
├── modules/
│   ├── registry.json           # Module registry
│   └── service_status.json     # Service status tracking
├── state/
│   └── orchestration_state.json    # Orchestration state
├── logs/
│   ├── repair.log              # Text audit log
│   ├── audit.json              # JSON audit trail
│   ├── integration.log         # Integration events
│   └── repair_status.json      # Repair execution status
├── metrics/
│   ├── health_report_*.json    # Health check reports
│   ├── latest_health_report.json   # Latest health report
│   └── system_metrics.json     # System metrics
├── deployments/
│   └── [snapshots and deployment records]
└── README.md                   # This file
```

### Integration Map

```
ControlCenter
    ├── Sentinel Service (Event workflows, signature requests)
    ├── PayLockX Engine (Vault engine, transactions)
    └── KoreVault Master (Vault storage, crypto custody)
```

### Deployment Strategies

1. **Direct Deployment**
   - Immediate activation
   - Fast deployment
   - Best for low-traffic systems

2. **Blue-Green Deployment**
   - Zero downtime
   - Instant rollback
   - Full traffic switch

3. **Canary Deployment**
   - Gradual rollout (10%, 25%, 50%, 75%, 100%)
   - Metric monitoring at each stage
   - Risk mitigation

4. **Rolling Deployment**
   - Sequential instance updates
   - Always available
   - Balanced approach

## Monitoring

### Health Checks

The system performs automated health checks on:

- **Remote Endpoints**:
  - ControlCenter API (`controlcenter-backend.azurewebsites.net`)
  - Sentinel API (`sentinelapi.korenet.cloud`)
  - PayLockX Engine (`paylockx.korenet.cloud`)

- **Local Components**:
  - ControlCenter DLL (file existence, integrity)
  - KoreVault Modules (directory structure)
  - Orchestration State (workflow status)

### Metrics Tracked

- Total health checks executed
- Successful vs. failed checks
- System uptime percentage
- Average API response time
- Module initialization status
- Integration health

### Audit Trail

All operations are logged with:
- Timestamp (UTC)
- Event type
- Source/target modules
- Metadata
- Results

Logs are stored in both JSON and plain text formats for easy querying and analysis.

## Integration Flows

### Vault Creation Flow
```
ControlCenter → PayLockX → KoreVault
```
1. Vault created in ControlCenter
2. Vault initialized in PayLockX engine
3. Vault data synced to KoreVault modules

### Signature Workflow
```
ControlCenter → Sentinel → PayLockX
```
1. Signature request created in ControlCenter
2. Workflow triggered in Sentinel
3. Transaction authorized in PayLockX

### Payment Processing
```
ControlCenter → PayLockX → Sentinel
```
1. Payment initiated in ControlCenter
2. Payment executed via PayLockX
3. Payment audited in Sentinel

### Vault Sync
```
PayLockX → KoreVault
```
1. Vault data exported from PayLockX
2. Data imported to KoreVault modules

## Deployment

### Creating a Snapshot

```python
from advanced_deployment import DeploymentManager

manager = DeploymentManager()
snapshot = manager.create_deployment_snapshot("pre_upgrade_snapshot")
```

### Deploying a Module

```python
config = {
    "name": "controlcenter",
    "version": "2.4.0",
    "build_command": "python3 /home/ubuntu/repos/KoreOps/core/controlcenter_build.py"
}

await manager.deploy_module(config, strategy="blue_green")
```

### Rolling Back

```python
await manager.rollback_to_snapshot("pre_upgrade_snapshot")
```

## Troubleshooting

### DLL Integrity Failure

```bash
# Run auto-repair to rebuild and verify
./koreops repair
```

### Service Connectivity Issues

```bash
# Check health status
./koreops validation health

# Restart services
./koreops services restart
```

### Integration Failures

```bash
# Test all integrations
./koreops integration test

# Test specific flow
./koreops integration flow --flow-name vault_sync
```

### Deployment Rollback

```bash
# List available snapshots
./koreops deployment list --list-type snapshots

# Rollback to specific snapshot
./koreops deployment rollback --snapshot pre_deploy_1234567890
```

## Security

- **SHA256 Integrity Verification**: All DLLs are verified against stored hashes
- **HMAC Signatures**: Cross-module requests use HMAC authentication
- **Audit Logging**: Complete audit trail of all operations
- **Rollback Capability**: Automated rollback on deployment failures
- **7-Layer Sovereignty Stack**: Integration with KoreNet's security layers

## API Endpoints

### ControlCenter
- Status: `GET /`
- Dashboard: `GET /api/v1/admin/dashboard`
- Vaults: `GET /api/v1/admin/vault/grouped`
- Create Vault: `POST /api/v1/admin/vaults/create`

### Sentinel
- Health: `GET /health`
- Events: `GET /api/v1/events`
- Signatures: `GET /api/v1/signatures`
- Workflows: `GET /api/v1/workflows`

### PayLockX
- Health: `GET /api/health`
- Status: `GET /api/system/status`
- Vaults: `GET /api/vaults`
- Transactions: `GET /api/transactions`

## Development

### Adding New Modules

1. Create module configuration in `orchestration_engine.py`
2. Add integration endpoints in `cross_module_integration.py`
3. Configure health checks in `validation_monitor.py`
4. Update integration flows as needed
5. Test with `./koreops integration test`

### Adding New Deployment Strategies

1. Implement strategy in `advanced_deployment.py`
2. Add to `deployment_strategies` dictionary
3. Create deployment method
4. Test with `./koreops deployment deploy --strategy <name>`

## Production Deployment

### Prerequisites

1. Azure access configured
2. Service principal authentication
3. Access to Azure Key Vault (koreconfigsa)
4. Kubernetes cluster access (akskoreneet)

### Deployment Steps

```bash
# 1. Run full system validation
./koreops validation health
./koreops validation integrity

# 2. Create pre-deployment snapshot
./koreops deployment deploy --module controlcenter --version 2.4.0 --strategy blue_green

# 3. Monitor deployment
./koreops validation metrics

# 4. Verify integrations
./koreops integration test

# 5. Check audit logs
./koreops audit show --count 50
```

## Support

For issues, questions, or support:
- Email: bryan@korenet.cloud
- Repository: /home/ubuntu/repos/KoreOps
- Documentation: /home/ubuntu/repos/KoreOps/README.md

## Version History

### 2.4.0 (2025-10-13)
- Added orchestration engine with multi-module coordination
- Implemented validation and monitoring system
- Added cross-module integration framework
- Implemented advanced deployment with rollback
- Created unified CLI interface
- Enhanced audit logging

### 2.3.8 (2025-10-13)
- Initial ControlCenter DLL build system
- Auto-repair functionality
- Basic module registry
- Service management
- SHA256 integrity verification

## License

Proprietary - Livinci Labs / KoreOps Engineering  
All rights reserved.
