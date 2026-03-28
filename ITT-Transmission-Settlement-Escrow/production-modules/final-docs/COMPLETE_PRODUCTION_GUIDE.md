# KoreNet ITT System - Complete Production Deployment Guide

## Architecture Overview

**System Name**: korenet-vault-to-swift  
**Version**: 77777.7.7  
**Environment**: Production  
**Description**: Production-grade integration between KoreNet Vault and SWIFTNet (Alliance Access / gpi) including HSM signing, compliance screening, monitoring, and acknowledgement handling.

## System Architecture

```mermaid
flowchart TD
  subgraph KoreNet_Cluster
    KV[KoreVault Transaction Layer]
    ISO[ISO 20022 / MT Generator]
    COMP[Compliance / Screening]
    HSM[HSM Signature Module]
    ADP[SWIFT Integration Adapter]
    GPI[gpi Tracker & ACK Handler]
    OBS[Observability Stack]
  end

  subgraph SWIFTNet_Infrastructure
    SAA[Alliance Access SAA]
    SNL[SWIFTNet Link SNL]
    SWIFT[SWIFTNet Messaging Hub]
  end

  subgraph External_Services
    COMP_PROV[Compliance Providers]
    SWIFT_REF[SWIFTRef]
    GPI_API[gpi Tracker API]
  end

  KV --> ISO
  ISO --> COMP
  COMP --> COMP_PROV
  COMP -- pass --> HSM
  HSM --> ADP
  ADP --> SAA
  SAA --> SNL
  SNL --> SWIFT
  SWIFT --> GPI_API
  GPI_API --> GPI
  GPI --> KV
  ADP --> SWIFT_REF
  
  KV --> OBS
  ADP --> OBS
  COMP --> OBS
  HSM --> OBS
```

## Component Specifications

### 1. KoreVault Transaction Layer
- **Type**: Service
- **Responsibilities**:
  - Originate transactions
  - Maintain ULL ledger entries
  - Orchestration triggers
  - Generate canonical UETR
  - Idempotency and retry handling

### 2. ISO 20022 / MT Generator
- **Type**: Service
- **Responsibilities**:
  - Construct pacs.008 / mt103 / mt202 / mt900 / mt910 messages
  - Validate messages against SWIFT/MX schemas
  - Maintain message templates

### 3. Compliance / Screening Engine
- **Type**: Service
- **Responsibilities**:
  - Sanctions screening (OFAC, EU, UN, local lists)
  - AML rule engine
  - KYC enrichment (SWIFTRef, internal KYC)
  - Risk scoring and escalation

### 4. HSM Signature Module
- **Type**: Hardware/Service
- **Responsibilities**:
  - Secure key storage (HSM)
  - PKI signing (SWIFT PKI profile)
  - Cryptographic operations per SWIFT requirements
  - No raw private key export

### 5. SWIFT Integration Adapter
- **Type**: Service
- **Responsibilities**:
  - Interface to Alliance Gateway (SAA) / Alliance Access
  - Support FileAct, InterAct, and gpi tracker integration
  - Manage RMA and connectivity
  - Wrap/unwrap FileAct envelopes

### 6. gpi Tracker & ACK Handler
- **Type**: Service
- **Responsibilities**:
  - Poll/receive gpi statuses
  - Correlate UETR to internal transactions
  - Parse and attach MT900/MT910 acknowledgements
  - Update settlement lifecycle in KoreVault

### 7. SWIFTNet Gateway (Alliance Access)
- **Type**: External
- **Responsibilities**:
  - Certified SWIFT endpoint (FileAct/InterAct)
  - RMA management
  - Secure message transport

### 8. Observability Stack
- **Type**: Stack
- **Responsibilities**:
  - Prometheus / Grafana
  - AppInsights / Azure Monitor
  - Event Grid for event-driven alerts
  - Emit metrics for latency, sign_time, screening_time, delivery_status

## SWIFTNet Integration Architecture

### Network Topology

```
┌─────────────────────────────────────────────────────────────────┐
│                        DMZ Zone                                 │
│  ┌─────────────────┐    ┌─────────────────┐                    │
│  │ Alliance Gateway│    │ SWIFTNet Link   │                    │
│  │                 │    │ (SNL)           │                    │
│  │ - Route traffic │    │ - PKI Auth      │                    │
│  │ - Load balance  │    │ - Encryption    │                    │
│  └─────────────────┘    └─────────────────┘                    │
└─────────────────────────────────────────────────────────────────┘
                                │
                                │ SWIFT IP VPN
                                │
┌─────────────────────────────────────────────────────────────────┐
│                      Internal Zone                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌──────────────┐│
│  │ Alliance Access │    │ HSM Module      │    │ Back Office  ││
│  │ (SAA)           │    │                 │    │ Systems      ││
│  │ - Message mgmt  │    │ - Key storage   │    │ - Core Bank  ││
│  │ - Validation    │    │ - Signing       │    │ - Treasury   ││
│  │ - Queuing       │    │ - PKI ops       │    │ - Compliance ││
│  └─────────────────┘    └─────────────────┘    └──────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

### Security Layers
- **Authentication**: PKI-based authentication using SWIFT-issued certificates
- **Encryption**: End-to-end encryption over SWIFTNet IP network
- **Integrity**: Digital signatures validated by the HSM
- **Non-Repudiation**: SWIFT signatures ensure message authenticity and traceability

## Message Flow

### Complete Transaction Lifecycle

1. **Transaction Creation**: KoreVault creates transaction with UETR
2. **Message Generation**: ISO Generator constructs pacs.008/MT103
3. **Compliance Screening**: Compliance engine screens against sanctions/AML
4. **HSM Signing**: Message signed using HSM with SWIFT PKI
5. **SWIFT Transmission**: Adapter sends via SAA → SNL → SWIFTNet
6. **gpi Tracking**: gpi Tracker monitors status updates
7. **Settlement Confirmation**: MT900/MT910 acknowledgements processed
8. **Ledger Update**: KoreVault updates ULL and notifies clients

### Example Message Flow (MT103/pacs.008)

```
1. Transaction created in KoreVault (UETR: 550e8400-e29b-41d4-a716-446655440000)
2. ISO Generator constructs pacs.008 with fields mapped from KoreVault transaction
3. Message passed to Compliance engine — sanctions/KYC screens executed
4. On pass, signed by HSM (returns signature token / key reference)
5. SWIFT Adapter wraps the signed payload into FileAct envelope and transmits to Alliance Gateway
6. SWIFTNet returns status or stores message; gpi Tracker updates settlement status and ACKs (MT900/MT910)
7. KoreVault reconciles and updates ULL ledger and notifies frontend/clients
```

## Deployment Architecture

### Infrastructure Components

#### 1. Kubernetes Cluster (EKS)
- **Node Groups**: 
  - Signing Gateway: t3.medium (2-10 nodes)
  - Oracle Relayer: t3.small (2-5 nodes)
  - Compliance Engine: t3.large (2-8 nodes)
- **Auto-scaling**: CPU/Memory based with scheduled scaling
- **Network Policies**: Strict ingress/egress controls

#### 2. AWS CloudHSM
- **HSM Type**: hsm1.medium (2 instances for HA)
- **Key Management**: SWIFT PKI profile keys
- **Backup**: Automated key backup and rotation
- **Access Control**: M-of-N admin controls

#### 3. Database Layer
- **Primary**: PostgreSQL (RDS Multi-AZ)
- **Backup**: Automated daily backups with 7-day retention
- **Encryption**: KMS encryption at rest and in transit
- **Monitoring**: Performance Insights and CloudWatch

#### 4. Message Queue
- **Apache Kafka**: For event streaming and message queuing
- **Topics**: 
  - `transactions.created`
  - `messages.signed`
  - `settlements.confirmed`
  - `compliance.screened`

#### 5. Monitoring Stack
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and visualization
- **AlertManager**: Alert routing and notification
- **Jaeger**: Distributed tracing
- **ELK Stack**: Log aggregation and analysis

## Security Implementation

### HSM Security
- **FIPS 140-2 Level 3**: Hardware security module compliance
- **Key Isolation**: Private keys never leave HSM
- **PKCS#11 Interface**: Standard cryptographic interface
- **Audit Logging**: All cryptographic operations logged

### Network Security
- **mTLS**: Mutual TLS for all internal communications
- **VPC Isolation**: Private subnets for all components
- **Security Groups**: Restrictive ingress/egress rules
- **WAF**: Web Application Firewall for external endpoints

### Data Protection
- **Encryption at Rest**: KMS encryption for all persistent storage
- **Encryption in Transit**: TLS 1.3 for all communications
- **PII Protection**: No sensitive data in logs
- **Audit Trails**: Immutable audit logs with blockchain anchoring

## Compliance and Regulatory

### SWIFT Compliance
- **Message Standards**: ISO 15022 (MT) and ISO 20022 (MX)
- **PKI Profile**: SWIFT PKI certificate management
- **RMA Management**: Relationship Management Application
- **gpi Integration**: Global Payments Innovation tracking

### Regulatory Requirements
- **AML/KYC**: Real-time sanctions screening
- **Audit Logging**: 7-year retention for audit trails
- **Data Residency**: Regional data storage compliance
- **Incident Response**: Automated incident detection and response

## Deployment Checklist

### Pre-Deployment
- [ ] Obtain SWIFT connectivity (Alliance Access credentials / Service Bureau contract)
- [ ] Provision HSM and generate SWIFT PKI keys
- [ ] Subscribe to SWIFTRef for BIC and reference data
- [ ] Wire-up Compliance provider APIs and test screening rules
- [ ] Implement schema-based validation for MT/MX
- [ ] Configure monitoring: Prometheus scrape endpoints, Grafana dashboards
- [ ] Implement automated tests: schema tests, end-to-end staging via service bureau
- [ ] Enable secure logging, key rotation, and audit trails

### Infrastructure Deployment
- [ ] Deploy Terraform infrastructure (VPC, EKS, CloudHSM, RDS)
- [ ] Configure Kubernetes cluster with proper RBAC
- [ ] Deploy Helm charts for all services
- [ ] Configure network policies and security groups
- [ ] Set up monitoring and alerting

### Service Deployment
- [ ] Deploy Signing Gateway with HSM integration
- [ ] Deploy Oracle Relayer with settlement processing
- [ ] Deploy ISO 20022 validation service
- [ ] Deploy Compliance screening engine
- [ ] Deploy gpi Tracker service
- [ ] Configure message queues and event streaming

### Testing and Validation
- [ ] Unit tests for all components
- [ ] Integration tests with HSM simulator
- [ ] End-to-end tests with SWIFT test environment
- [ ] Performance testing under load
- [ ] Security penetration testing
- [ ] Disaster recovery testing

## Monitoring and Observability

### Key Metrics
- **Message Latency**: End-to-end message processing time
- **Signing Performance**: HSM signing operations per second
- **Compliance Screening**: Screening time and hit rates
- **Settlement Success**: Settlement confirmation rates
- **System Health**: Service availability and error rates

### Alerting Rules
- **Critical**: Service down, HSM failure, signing errors
- **Warning**: High latency, screening delays, queue backlogs
- **Info**: Successful operations, status changes

### Dashboards
- **System Overview**: High-level system health and performance
- **Message Flow**: Transaction lifecycle and status tracking
- **Security**: HSM operations and security events
- **Compliance**: Screening results and compliance metrics
- **Infrastructure**: Resource utilization and capacity planning

## Operational Procedures

### Daily Operations
- [ ] Monitor system health and performance metrics
- [ ] Review compliance screening results
- [ ] Check HSM status and key health
- [ ] Verify message processing rates
- [ ] Review audit logs for anomalies

### Weekly Operations
- [ ] Review capacity and scaling requirements
- [ ] Update compliance screening rules
- [ ] Test disaster recovery procedures
- [ ] Review security logs and incidents
- [ ] Update documentation and runbooks

### Monthly Operations
- [ ] Key rotation and HSM maintenance
- [ ] Compliance reporting and audits
- [ ] Performance optimization review
- [ ] Security assessment and updates
- [ ] Business continuity testing

## Troubleshooting Guide

### Common Issues

#### HSM Connectivity Issues
- **Symptoms**: Signing failures, HSM timeout errors
- **Diagnosis**: Check HSM network connectivity and certificate validity
- **Resolution**: Restart HSM services, verify PKI certificates

#### Message Validation Failures
- **Symptoms**: ISO 20022 validation errors, schema mismatches
- **Diagnosis**: Check message format and field validation
- **Resolution**: Update message templates, fix field mappings

#### Compliance Screening Delays
- **Symptoms**: Slow screening response times, timeouts
- **Diagnosis**: Check compliance provider API status
- **Resolution**: Implement caching, add retry logic

#### Settlement Reconciliation Issues
- **Symptoms**: Missing settlements, UETR mismatches
- **Diagnosis**: Check gpi Tracker integration and message parsing
- **Resolution**: Verify UETR mapping, check message correlation

### Emergency Procedures

#### HSM Failure
1. Activate backup HSM instance
2. Update key references in configuration
3. Restart signing services
4. Verify message signing functionality

#### SWIFT Connectivity Loss
1. Check network connectivity to SWIFTNet
2. Verify SAA and SNL status
3. Activate disaster recovery site if needed
4. Notify operations team and stakeholders

#### Data Corruption
1. Stop affected services
2. Restore from latest backup
3. Verify data integrity
4. Restart services with monitoring

## Performance Optimization

### Scaling Strategies
- **Horizontal Scaling**: Add more service instances
- **Vertical Scaling**: Increase instance sizes
- **Caching**: Implement Redis for frequently accessed data
- **Database Optimization**: Query optimization and indexing

### Capacity Planning
- **Message Volume**: Plan for peak transaction volumes
- **Storage Requirements**: Estimate audit log and message storage
- **Network Bandwidth**: Calculate SWIFT message traffic
- **Compute Resources**: Size instances for expected load

## Cost Optimization

### Resource Optimization
- **Spot Instances**: Use spot instances for non-critical workloads
- **Scheduled Scaling**: Scale down during off-peak hours
- **Storage Tiering**: Use appropriate storage classes
- **Reserved Instances**: Commit to reserved capacity for stable workloads

### Monitoring Costs
- **CloudWatch**: Monitor and optimize logging costs
- **Data Transfer**: Minimize cross-region data transfer
- **Storage Lifecycle**: Implement automated data lifecycle policies

## Support and Maintenance

### Support Contacts
- **Level 1**: Operations team (24/7)
- **Level 2**: Engineering team (business hours)
- **Level 3**: Architecture team (escalation)
- **Vendor Support**: SWIFT, HSM vendor, cloud provider

### Maintenance Windows
- **Planned Maintenance**: Monthly, 4-hour windows
- **Emergency Maintenance**: As needed with stakeholder notification
- **Security Updates**: Weekly security patch deployment
- **Feature Updates**: Quarterly feature releases

## Conclusion

This comprehensive production deployment guide provides the complete framework for deploying and operating the KoreNet ITT system in a production environment. The system integrates seamlessly with SWIFTNet infrastructure while maintaining the highest standards of security, compliance, and operational excellence.

The architecture supports high-volume transaction processing with real-time compliance screening, secure HSM-based signing, and comprehensive monitoring and observability. All components are designed for high availability, scalability, and maintainability.

For additional support or questions, please refer to the individual component documentation or contact the KoreNet operations team.

---

**Document Version**: 1.0  
**Last Updated**: January 19, 2025  
**Next Review**: April 19, 2025  
**Maintained By**: KoreNet Operations Team
