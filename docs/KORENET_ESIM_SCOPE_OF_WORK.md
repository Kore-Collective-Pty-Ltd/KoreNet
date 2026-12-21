# KoreNet eSIM Integration - Scope of Work

## Document Information
- **Version**: 2.0.0
- **Date**: July 3, 2026
- **Status**: Final
- **Classification**: Confidential
- **Author**: Kore Collective Pty Ltd

---

## Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [Project Objectives](#2-project-objectives)
3. [Scope Definition](#3-scope-definition)
4. [Technical Architecture](#4-technical-architecture)
5. [Integration Requirements](#5-integration-requirements)
6. [Security Framework](#6-security-framework)
7. [Compliance & Regulatory](#7-compliance--regulatory)
8. [Deliverables](#8-deliverables)
9. [Timeline & Milestones](#9-timeline--milestones)
10. [Resource Requirements](#10-resource-requirements)
11. [Risk Assessment](#11-risk-assessment)
12. [Acceptance Criteria](#12-acceptance-criteria)

---

## 1. Executive Summary

This Scope of Work defines the integration of eSIM (embedded Subscriber Identity Module) technology into the KoreNet Omega Ultra payment gateway and settlement system. The eSIM integration will enable secure, global connectivity for KoreNet-enabled devices, payment terminals, and IoT infrastructure, supporting the system's military-sovereign omniversal universal payment capabilities.

The eSIM module will provide always-on connectivity for KoreNet's distributed financial infrastructure, enabling real-time transaction processing, secure device authentication, and seamless global roaming across 190+ countries without physical SIM card management.

A key differentiator of the KoreNet eSIM layer is **satellite-augmented connectivity**: devices not reachable via terrestrial carrier networks can fall back to LEO/GEO satellite links, enabling **geo-positioned video streams** (operational surveillance, device attestation video, and site verification) and **encrypted satellite video calls** between KoreNet operators and field devices. This capability is managed through the Quantum Satellite Mesh agent and integrates with the SM-DS event notification path.

### 1.1 Key Benefits
- **Global Connectivity**: Seamless roaming across 600+ carrier networks worldwide
- **Enhanced Security**: Hardware-based secure element for cryptographic operations
- **Remote Provisioning**: Over-the-air (OTA) profile management and updates
- **Cost Optimization**: Dynamic carrier selection based on location and pricing
- **Operational Efficiency**: Elimination of physical SIM logistics and management
- **Device Authentication**: Strong device identity for KoreID integration
- **Satellite Video Feeds**: Geo-positioned video streams from field devices via LEO/GEO satellite fallback
- **Satellite Video Calls**: End-to-end encrypted video calls between KoreNet operators and satellite-connected devices

---

## 2. Project Objectives

### 2.1 Primary Objectives

1. **Integrate eSIM Connectivity Layer**: Implement eSIM management platform (SM-DP+, SM-DS) integration with KoreNet infrastructure for device connectivity management.

2. **Enable Secure Device Authentication**: Leverage eSIM secure element for device-level authentication within the KoreID identity framework.

3. **Support Payment Terminal Connectivity**: Provide reliable, secure connectivity for KoreNet payment terminals and point-of-sale devices globally.

4. **Implement IoT Device Management**: Enable connectivity management for KoreNet IoT sensors, oracles, and monitoring devices.

5. **Ensure Regulatory Compliance**: Meet telecommunications and financial services regulatory requirements across target jurisdictions.

6. **Enable Satellite Video**: Deliver geo-positioned video streaming and encrypted satellite video calls for KoreNet field operations via the Quantum Satellite Mesh, with eSIM-based device authentication on both endpoints.

### 2.2 Secondary Objectives

1. **Optimize Connectivity Costs**: Implement intelligent carrier selection and data plan optimization.
2. **Enable Offline Resilience**: Support store-and-forward capabilities during connectivity interruptions.
3. **Integrate with KorePulse Monitoring**: Provide real-time connectivity health metrics and alerting.
4. **Support Multi-IMSI Profiles**: Enable multiple carrier profiles per device for redundancy.

---

## 3. Scope Definition

### 3.1 In-Scope

#### 3.1.1 eSIM Management Platform
- SM-DP+ (Subscription Manager Data Preparation) integration
- SM-DS (Subscription Manager Discovery Server) integration
- Remote SIM Provisioning (RSP) implementation per GSMA SGP.22 specification
- Profile lifecycle management (download, enable, disable, delete)
- Bulk provisioning capabilities for fleet deployment

#### 3.1.2 Device Integration
- KoreNet payment terminal eSIM integration
- IoT device connectivity module
- Mobile application eSIM support (iOS/Android)
- Hardware security module (HSM) integration for eSIM operations

#### 3.1.3 Connectivity Services
- Global data connectivity across 190+ countries
- Multi-carrier aggregation and failover
- **Satellite Fallback Connectivity**: LEO/GEO satellite link activation when terrestrial carriers are unavailable (Starlink / Iridium / Inmarsat)
- Private APN configuration for secure KoreNet traffic
- Quality of Service (QoS) management — prioritising video and payment traffic
- Real-time usage monitoring and alerting

#### 3.1.4 Satellite Video Services
- **Geo-Positioned Video Streams**: Live H.264/H.265 video feed from GPS-tagged field devices, routed through the Quantum Satellite Mesh and viewable in the eSIM Management Portal
- **Satellite Video Calls**: WebRTC-over-satellite encrypted video calls between KoreNet Ops and field devices, with DTLS-SRTP media encryption and LICK-signed signalling
- **Video Metadata Anchoring**: GPS coordinates, EID, timestamp, and KoreID embedded in each video segment as signed metadata for chain-of-custody evidence
- **Video Archive**: Encrypted video stored in Azure Blob Storage with immutable retention policy; accessible via The Scribe agent audit trail
- **Bandwidth Adaptation**: Adaptive bitrate (ABR) streaming to accommodate satellite link variability (32 kbps – 10 Mbps)

#### 3.1.4 Security Integration
- eSIM-based device authentication for KoreID
- Secure element cryptographic operations
- Certificate management and rotation
- Tamper detection and response

#### 3.1.5 Management & Operations
- Web-based eSIM management portal
- API integration with KoreNet.API
- Automated provisioning workflows
- Usage analytics and reporting
- Billing integration

#### 3.1.6 Augmented Reality (AR) Layer
- **AR Field Overlay**: Real-time AR annotations projected onto satellite video streams — device EID, KoreID, connectivity tier, LICK signature status, and sovereign passport validity rendered as spatial overlays on the field device's video feed
- **AR Device Inspection**: Point a KoreNet-enabled device camera at another device to surface eSIM profile state, certificate expiry, connectivity metrics, and passport validity in an AR head-up display (HUD)
- **AR Operator Console**: Operators managing field devices via satellite video call receive live AR overlays showing geofencing boundaries, payment terminal status, and KoreNet settlement alerts anchored to real-world coordinates
- **AR Navigation & Waypoints**: Geo-positioned AR waypoints derived from KoreNet GPS metadata, surfaced in compatible AR headsets (Meta Quest / HoloLens 2 / Apple Vision Pro) for field technician guidance
- **WebXR API**: AR experiences accessible from any WebXR-compatible browser; no proprietary client required
- **AR Signature Verification**: LICK-signed AR frames — each rendered AR overlay is signed with the viewing agent's LICK key so any tampering of the AR stream is detectable

### 3.2 Out-of-Scope

- Physical SIM card management and logistics
- Voice and SMS services (data-only implementation)
- Consumer eSIM retail distribution
- Carrier network infrastructure deployment
- Custom carrier agreement negotiations (will use existing aggregator partnerships)

---

## 4. Technical Architecture

### 4.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         KoreNet eSIM Integration Layer                       │
├─────────────────────────────────────────────────────────────────────────────┤
│  Application Layer                                                           │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┬─────────────────┐ │
│  │eSIM Portal │Device Mgmt  │Provisioning │Analytics    │Billing          │ │
│  │Dashboard   │Console      │Workflows    │Dashboard    │Integration      │ │
│  └─────────────┴─────────────┴─────────────┴─────────────┴─────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│  Service Layer                                                               │
│  ┌─────────────────────┬─────────────────────┬─────────────────────────────┐ │
│  │eSIM.Module          │Connectivity.Module  │DeviceAuth.Module            │ │
│  │- Profile Management │- Carrier Selection  │- KoreID Integration         │ │
│  │- RSP Operations     │- APN Configuration  │- Certificate Management     │ │
│  │- Lifecycle Events   │- QoS Management     │- Secure Element Operations  │ │
│  └─────────────────────┴─────────────────────┴─────────────────────────────┘ │
│  ┌─────────────────────┬─────────────────────┬─────────────────────────────┐ │
│  │SatelliteVideo.Module│VideoCall.Module     │QuantumSatelliteMesh         │ │
│  │- Geo-pos. Streams   │- WebRTC Signalling  │- LEO/GEO Link Management    │ │
│  │- Video Archive      │- DTLS-SRTP Media    │- Satellite Fallback Routing │ │
│  │- Metadata Signing   │- ABR Adaptation     │- Out-of-band Relay          │ │
│  └─────────────────────┴─────────────────────┴─────────────────────────────┘ │
│  ┌─────────────────────┬─────────────────────┬─────────────────────────────┐ │
│  │AR.Module            │DeviceInspect.Module │PassportAR.Module            │ │
│  │- WebXR Overlays     │- Camera EID Scan    │- Passport HUD Display       │ │
│  │- LICK-signed Frames │- Profile AR Scan    │- LICK Signature Verify AR   │ │
│  │- Geo AR Waypoints   │- Cert Expiry Alerts │- Sovereignty Tier Overlay   │ │
│  └─────────────────────┴─────────────────────┴─────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│  Integration Layer                                                           │
│  ┌─────────────────────┬─────────────────────┬─────────────────────────────┐ │
│  │SM-DP+ Connector     │SM-DS Connector      │Carrier API Gateway          │ │
│  │(GSMA SGP.22)        │(GSMA SGP.22)        │(Multi-Carrier Aggregation)  │ │
│  └─────────────────────┴─────────────────────┴─────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│  Infrastructure Layer                                                        │
│  ┌─────────────────────┬─────────────────────┬─────────────────────────────┐ │
│  │Azure IoT Hub        │Private APN          │HSM Integration              │ │
│  │(Device Registry)    │(Secure Tunnel)      │(Key Management)             │ │
│  └─────────────────────┴─────────────────────┴─────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Component Specifications

#### 4.2.1 eSIM.Module
```csharp
namespace KoreNet.eSIM.Module
{
    public interface IeSIMService
    {
        // Profile Management
        Task<ProfileResult> DownloadProfileAsync(string eid, string activationCode, CancellationToken ct = default);
        Task<bool> EnableProfileAsync(string eid, string iccid, CancellationToken ct = default);
        Task<bool> DisableProfileAsync(string eid, string iccid, CancellationToken ct = default);
        Task<bool> DeleteProfileAsync(string eid, string iccid, CancellationToken ct = default);
        Task<List<Profile>> GetProfilesAsync(string eid, CancellationToken ct = default);
        
        // Device Operations
        Task<DeviceInfo> GetDeviceInfoAsync(string eid, CancellationToken ct = default);
        Task<bool> ResetDeviceAsync(string eid, CancellationToken ct = default);
        Task<ConnectivityStatus> GetConnectivityStatusAsync(string eid, CancellationToken ct = default);
        
        // Bulk Operations
        Task<BulkResult> BulkProvisionAsync(List<ProvisioningRequest> requests, CancellationToken ct = default);
        Task<BulkResult> BulkUpdateProfilesAsync(List<string> eids, ProfileUpdate update, CancellationToken ct = default);
    }
}
```

#### 4.2.2 Connectivity.Module
```csharp
namespace KoreNet.Connectivity.Module
{
    public interface IConnectivityService
    {
        // Carrier Management
        Task<List<Carrier>> GetAvailableCarriersAsync(string countryCode);
        Task<Carrier> SelectOptimalCarrierAsync(string eid, CarrierSelectionCriteria criteria);
        Task<bool> SwitchCarrierAsync(string eid, string carrierId);
        
        // APN Configuration
        Task<APNConfig> GetAPNConfigAsync(string eid);
        Task<bool> UpdateAPNConfigAsync(string eid, APNConfig config);
        
        // Usage & Monitoring
        Task<UsageMetrics> GetUsageMetricsAsync(string eid, DateRange range);
        Task<List<ConnectivityEvent>> GetConnectivityEventsAsync(string eid, DateRange range);
        Task<bool> SetUsageAlertAsync(string eid, UsageAlert alert);
    }
}
```

#### 4.2.3 DeviceAuth.Module
```csharp
namespace KoreNet.DeviceAuth.Module
{
    public interface IDeviceAuthService
    {
        // Device Authentication
        Task<AuthResult> AuthenticateDeviceAsync(string eid, AuthChallenge challenge);
        Task<bool> ValidateDeviceCertificateAsync(string eid, X509Certificate2 cert);
        Task<KoreID> GetDeviceKoreIDAsync(string eid);
        
        // Certificate Management
        Task<X509Certificate2> IssueCertificateAsync(string eid, CertificateRequest request);
        Task<bool> RevokeCertificateAsync(string eid, string serialNumber);
        Task<bool> RotateCertificateAsync(string eid);
        
        // Secure Element Operations
        Task<byte[]> SignDataAsync(string eid, byte[] data, SigningAlgorithm algorithm);
        Task<bool> VerifySignatureAsync(string eid, byte[] data, byte[] signature);
        Task<byte[]> EncryptDataAsync(string eid, byte[] data);
        Task<byte[]> DecryptDataAsync(string eid, byte[] encryptedData);
    }
}
```

### 4.3 Data Models

#### 4.3.1 eSIM Profile Entity
```csharp
public class eSIMProfile
{
    public string Id { get; set; }
    public string EID { get; set; }  // eUICC Identifier (32 hex characters)
    public string ICCID { get; set; }  // Integrated Circuit Card ID
    public string IMSI { get; set; }  // International Mobile Subscriber Identity
    public string MSISDN { get; set; }  // Mobile Station International Subscriber Directory Number
    public string CarrierId { get; set; }
    public string CarrierName { get; set; }
    public ProfileState State { get; set; }  // Downloaded, Enabled, Disabled
    public DateTime ProvisionedAt { get; set; }
    public DateTime? ActivatedAt { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public string KoreID { get; set; }  // Linked KoreNet identity
    public Dictionary<string, string> Metadata { get; set; }
}

public enum ProfileState
{
    Pending,
    Downloaded,
    Enabled,
    Disabled,
    Deleted,
    Error
}
```

#### 4.3.2 Connectivity Status Entity
```csharp
public class ConnectivityStatus
{
    public string EID { get; set; }
    public ConnectionState State { get; set; }
    public string CurrentCarrier { get; set; }
    public string NetworkType { get; set; }  // 4G, 5G, LTE-M, NB-IoT
    public int SignalStrength { get; set; }  // dBm
    public string IPAddress { get; set; }
    public string APN { get; set; }
    public GeoLocation Location { get; set; }
    public DateTime LastSeen { get; set; }
    public UsageMetrics CurrentPeriodUsage { get; set; }
}

public enum ConnectionState
{
    Connected,
    Disconnected,
    Roaming,
    Limited,
    NoService
}
```

### 4.4 API Specifications

#### 4.4.1 eSIM Management API
```yaml
openapi: 3.0.0
info:
  title: KoreNet eSIM Management API
  version: 1.0.0
  description: API for managing eSIM profiles and connectivity

paths:
  /api/v1/esim/profiles:
    post:
      summary: Provision new eSIM profile
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                eid:
                  type: string
                  pattern: "^[0-9A-F]{32}$"
                carrierId:
                  type: string
                koreId:
                  type: string
                metadata:
                  type: object
      responses:
        '201':
          description: Profile provisioned successfully
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/eSIMProfile'

  /api/v1/esim/profiles/{eid}:
    get:
      summary: Get eSIM profiles for device
      parameters:
        - name: eid
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: List of profiles
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/eSIMProfile'

  /api/v1/esim/profiles/{eid}/{iccid}/enable:
    post:
      summary: Enable eSIM profile
      parameters:
        - name: eid
          in: path
          required: true
          schema:
            type: string
        - name: iccid
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Profile enabled successfully

  /api/v1/esim/connectivity/{eid}/status:
    get:
      summary: Get device connectivity status
      parameters:
        - name: eid
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Connectivity status
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ConnectivityStatus'

  /api/v1/esim/connectivity/{eid}/usage:
    get:
      summary: Get device usage metrics
      parameters:
        - name: eid
          in: path
          required: true
          schema:
            type: string
        - name: startDate
          in: query
          schema:
            type: string
            format: date
        - name: endDate
          in: query
          schema:
            type: string
            format: date
      responses:
        '200':
          description: Usage metrics
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/UsageMetrics'
```

### 4.5 gRPC Service Definitions

```protobuf
syntax = "proto3";

package korenet.esim;

service eSIMService {
  // Profile Management
  rpc ProvisionProfile(ProvisionProfileRequest) returns (ProvisionProfileResponse);
  rpc EnableProfile(ProfileOperationRequest) returns (ProfileOperationResponse);
  rpc DisableProfile(ProfileOperationRequest) returns (ProfileOperationResponse);
  rpc DeleteProfile(ProfileOperationRequest) returns (ProfileOperationResponse);
  rpc GetProfiles(GetProfilesRequest) returns (GetProfilesResponse);
  
  // Connectivity
  rpc GetConnectivityStatus(ConnectivityStatusRequest) returns (ConnectivityStatusResponse);
  rpc SwitchCarrier(SwitchCarrierRequest) returns (SwitchCarrierResponse);
  rpc GetUsageMetrics(UsageMetricsRequest) returns (UsageMetricsResponse);
  
  // Device Authentication
  rpc AuthenticateDevice(DeviceAuthRequest) returns (DeviceAuthResponse);
  rpc SignData(SignDataRequest) returns (SignDataResponse);
  
  // Streaming
  rpc StreamConnectivityEvents(StreamEventsRequest) returns (stream ConnectivityEvent);
}

message ProvisionProfileRequest {
  string eid = 1;
  string carrier_id = 2;
  string kore_id = 3;
  map<string, string> metadata = 4;
}

message ProvisionProfileResponse {
  bool success = 1;
  eSIMProfile profile = 2;
  string error_message = 3;
}

message eSIMProfile {
  string id = 1;
  string eid = 2;
  string iccid = 3;
  string imsi = 4;
  string carrier_id = 5;
  string carrier_name = 6;
  ProfileState state = 7;
  string provisioned_at = 8;
  string activated_at = 9;
  string kore_id = 10;
}

enum ProfileState {
  PROFILE_STATE_UNSPECIFIED = 0;
  PROFILE_STATE_PENDING = 1;
  PROFILE_STATE_DOWNLOADED = 2;
  PROFILE_STATE_ENABLED = 3;
  PROFILE_STATE_DISABLED = 4;
  PROFILE_STATE_DELETED = 5;
  PROFILE_STATE_ERROR = 6;
}

message ConnectivityStatusResponse {
  string eid = 1;
  ConnectionState state = 2;
  string current_carrier = 3;
  string network_type = 4;
  int32 signal_strength = 5;
  string ip_address = 6;
  string apn = 7;
  GeoLocation location = 8;
  string last_seen = 9;
}

enum ConnectionState {
  CONNECTION_STATE_UNSPECIFIED = 0;
  CONNECTION_STATE_CONNECTED = 1;
  CONNECTION_STATE_DISCONNECTED = 2;
  CONNECTION_STATE_ROAMING = 3;
  CONNECTION_STATE_LIMITED = 4;
  CONNECTION_STATE_NO_SERVICE = 5;
}

message GeoLocation {
  double latitude = 1;
  double longitude = 2;
  string country_code = 3;
  string region = 4;
}
```

---

## 5. Integration Requirements

### 5.1 KoreNet Core Integration

#### 5.1.1 KoreID Integration
- Link eSIM EID to KoreID for device identity management
- Enable device-level authentication using eSIM secure element
- Support certificate-based mutual TLS authentication
- Integrate with existing KoreID credential management

#### 5.1.2 KorePulse Integration
- Report eSIM connectivity metrics to KorePulse monitoring
- Enable real-time alerting for connectivity issues
- Support adaptive polling frequency based on device activity
- Integrate with existing health check infrastructure

#### 5.1.3 Fabric.Data Integration
- Store eSIM profile data in FabricDbContext
- Implement repository pattern for eSIM entities
- Support audit logging for all eSIM operations
- Enable data replication for high availability

#### 5.1.4 KoreNet.API Integration
- Expose eSIM management endpoints through API gateway
- Implement LICK authentication for all eSIM operations (HMAC-SHA256, `X-Kore-LICK-Signature` header, key in Key Vault)
- Emit structured JSON logs with `correlationId`, `severity`, `timestamp`, `source` on every operation
- Route all errors to mapped Service Bus topics: `korenet-infrastructure-errors` (connectivity), `korenet-vault-errors` (secure element/key ops)
- Support rate limiting and DDoS protection
- Enable webhook callbacks for eSIM events via `korenet-esim-events` topic
- All money-adjacent operations require runbook confirmation phrase + PNR preflight (fail-closed)

### 5.2 External System Integration

#### 5.2.1 SM-DP+ Integration (GSMA SGP.22)
- Implement ES2+ interface for profile download
- Support ES9+ interface for local profile management
- Enable secure channel establishment (SCP03)
- Implement profile metadata handling

#### 5.2.2 SM-DS Integration (GSMA SGP.22)
- Implement ES15 interface for event registration
- Support profile discovery and routing
- Enable multi-SM-DP+ support
- Implement event notification handling

#### 5.2.3 Carrier API Integration
- Integrate with carrier connectivity management APIs
- Support real-time usage data retrieval
- Enable APN configuration management
- Implement carrier-specific feature support

### 5.3 Hardware Integration

#### 5.3.1 eUICC Requirements
- Support GSMA SGP.22 v2.2+ compliant eUICCs
- Enable EID-based device identification
- Support multiple profile storage (minimum 5 profiles)
- Require Common Criteria EAL4+ certification

#### 5.3.2 Payment Terminal Integration
- Integrate with existing KoreNet payment terminal firmware
- Support eSIM module initialization and management
- Enable secure boot with eSIM attestation
- Implement connectivity failover logic

#### 5.3.3 IoT Device Integration
- Support low-power IoT connectivity (LTE-M, NB-IoT)
- Enable power-efficient profile switching
- Implement store-and-forward for offline operation
- Support remote device management

---

## 6. Security Framework

### 6.1 Authentication & Authorization

#### 6.1.1 Device Authentication
- eSIM-based device identity verification
- Certificate-based mutual TLS authentication
- Integration with KoreID for unified identity management
- Support for device attestation

#### 6.1.2 API Authentication
- LICK signature authentication for all eSIM API calls
- JWT token validation with eSIM device claims
- Role-based access control for management operations
- Multi-factor authentication for administrative functions

### 6.2 Data Protection

#### 6.2.1 Encryption Requirements
- TLS 1.3 for all API communications
- AES-256 encryption for stored eSIM credentials
- Secure channel (SCP03) for eUICC communications
- End-to-end encryption for profile data

#### 6.2.2 Key Management
- HSM-based key storage for eSIM operations (Azure Dedicated HSM, `korenetprod` resource group)
- All secrets via Azure Key Vault (`koreconfigsa`) — never in code, manifests, or env vars
- Workload Identity / DefaultAzureCredential in-cluster; no `az login --username/--password`
- Automated key rotation policies with lifecycle event notifications
- Secure key backup and recovery procedures

### 6.3 Secure Element Operations

#### 6.3.1 Cryptographic Operations
- RSA-2048/4096 for key encapsulation
- ECDSA P-256/P-384 for digital signatures
- AES-128/256 for symmetric encryption
- SHA-256/384 for hashing operations

#### 6.3.2 Tamper Protection
- Tamper detection and response mechanisms
- Secure boot chain verification
- Runtime integrity monitoring
- Automatic profile disabling on tamper detection

### 6.4 Audit & Compliance

#### 6.4.1 Audit Logging
- Log all eSIM provisioning operations
- Track profile lifecycle events
- Record connectivity state changes
- Maintain authentication attempt logs

#### 6.4.2 Compliance Reporting
- Generate regulatory compliance reports
- Support audit trail export
- Enable forensic investigation capabilities
- Maintain data retention per regulatory requirements

---

## 7. Compliance & Regulatory

### 7.1 Telecommunications Regulations

| Jurisdiction | Regulation | Requirement | Status |
|--------------|------------|-------------|--------|
| Global | GSMA SGP.22 | eSIM RSP specification compliance | Required |
| Global | GSMA SGP.02 | M2M eSIM specification (if applicable) | Required |
| EU | eIDAS | Electronic identification standards | Required |
| US | FCC Part 15 | Radio frequency device regulations | Required |
| South Africa | ICASA | Telecommunications licensing | Required |
| UAE | TRA | Telecommunications regulatory compliance | Required |

### 7.2 Financial Services Regulations

| Jurisdiction | Regulation | Requirement | Status |
|--------------|------------|-------------|--------|
| Global | PCI DSS | Payment card industry data security | Required |
| EU | PSD2 | Strong customer authentication | Required |
| South Africa | SARB | Reserve bank compliance | Required |
| UAE | CBUAE | Central bank regulations | Required |
| Global | FATF | AML/CFT requirements | Required |

### 7.3 Data Protection Regulations

| Jurisdiction | Regulation | Requirement | Status |
|--------------|------------|-------------|--------|
| EU | GDPR | Data protection and privacy | Required |
| South Africa | POPIA | Protection of personal information | Required |
| UAE | PDPL | Personal data protection law | Required |
| US | CCPA | California consumer privacy | Required |

---

## 8. Deliverables

### 8.1 Software Deliverables

| ID | Deliverable | Description | Format |
|----|-------------|-------------|--------|
| D1 | eSIM.Module | Core eSIM management service | .NET 10 Module |
| D2 | Connectivity.Module | Carrier connectivity management | .NET 10 Module |
| D3 | DeviceAuth.Module | Device authentication service | .NET 10 Module |
| D4 | SatelliteVideo.Module | Geo-positioned video streaming service | .NET 10 Module |
| D5 | VideoCall.Module | WebRTC-over-satellite video call service | .NET 10 / TypeScript |
| D6 | AR.Module | Augmented reality overlay engine (WebXR, LICK-signed frames) | TypeScript / WebXR |
| D7 | DeviceInspect.Module | AR device inspection via camera EID scan | TypeScript / WebXR |
| D8 | PassportAR.Module | Sovereign passport HUD + AR signature verification | TypeScript / WebXR |
| D6 | eSIM Management Portal | Web-based administration UI incl. live video viewer + AR console | React/TypeScript |
| D7 | eSIM gRPC Services | gRPC service implementations | Protobuf/C# |
| D8 | eSIM REST API | RESTful API endpoints | OpenAPI 3.0 |
| D9 | Database Migrations | Entity Framework migrations | SQL/EF Core |
| D10 | Helm Charts | Kubernetes deployment charts | YAML |

### 8.2 Documentation Deliverables

| ID | Deliverable | Description | Format |
|----|-------------|-------------|--------|
| D11 | Technical Specification | Detailed technical documentation | Markdown |
| D12 | API Documentation | OpenAPI/Swagger documentation | YAML/HTML |
| D13 | Integration Guide | Third-party integration guide incl. satellite providers | Markdown |
| D14 | Operations Runbook | Operational procedures incl. satellite video ops | Markdown |
| D15 | Security Assessment | Security review documentation | PDF |
| D16 | Compliance Matrix | Regulatory compliance mapping | XLSX |

### 8.3 Testing Deliverables

| ID | Deliverable | Description | Format |
|----|-------------|-------------|--------|
| D17 | Unit Tests | Module unit test suites | xUnit/C# |
| D18 | Integration Tests | End-to-end integration tests incl. satellite video | xUnit/C# |
| D19 | Load Tests | Performance and load testing incl. video throughput | k6/Artillery |
| D20 | Security Tests | Penetration testing results | PDF |
| D21 | Test Reports | Test execution reports | HTML/PDF |

---

## 9. Timeline & Milestones

### 9.1 Project Phases

#### Phase 1: Foundation (Weeks 1-4)
- Project kickoff and requirements finalization
- Architecture design and review
- Development environment setup
- SM-DP+/SM-DS vendor selection and onboarding

#### Phase 2: Core Development (Weeks 5-12)
- eSIM.Module implementation (.NET 10, C# 13)
- Connectivity.Module implementation including satellite fallback routing
- DeviceAuth.Module implementation
- SatelliteVideo.Module — geo-positioned stream ingestion, metadata signing, Azure Blob archive
- VideoCall.Module — WebRTC signalling server, DTLS-SRTP, TURN/STUN over satellite APN
- **AR.Module** — WebXR overlay engine, LICK-signed AR frames, geo waypoints
- **DeviceInspect.Module** — camera-based EID scan, profile + passport AR display
- **PassportAR.Module** — sovereign passport HUD, sovereignty tier overlay
- Database schema and migrations (Entity Framework Core 10)
- gRPC service implementation
- EventBus integration (Azure Service Bus topics: `korenet-esim-events`, `korenet-device-events`)

#### Phase 3: Integration (Weeks 13-18)
- SM-DP+ integration and testing
- SM-DS integration and testing
- Carrier API integration
- **Satellite provider integration** (Starlink Business API / Iridium SBD gateway / Inmarsat Fleet One)
- **Quantum Satellite Mesh agent wiring** — LEO/GEO fallback trigger, video stream routing
- KoreNet core system integration
- KoreID integration

#### Phase 4: Testing & Validation (Weeks 19-22)
- Unit and integration testing
- Security testing and penetration testing
- Performance and load testing
- Compliance validation
- User acceptance testing

#### Phase 5: Deployment & Launch (Weeks 23-26)
- Staging environment deployment
- Production environment preparation
- Pilot deployment with limited devices
- Full production rollout
- Post-launch monitoring and support

### 9.2 Milestone Schedule

| Milestone | Description | Target Date | Dependencies |
|-----------|-------------|-------------|--------------|
| M1 | Project Kickoff | Week 1 | Contract signed |
| M2 | Architecture Approved | Week 3 | Design review |
| M3 | Development Environment Ready | Week 4 | Infrastructure |
| M4 | Core Modules Complete | Week 12 | Development |
| M5 | Integration Complete | Week 18 | External APIs |
| M6 | Testing Complete | Week 22 | All modules |
| M7 | Production Ready | Week 24 | Testing passed |
| M8 | Go-Live | Week 26 | Approval |

---

## 10. Resource Requirements

### 10.1 Team Composition

| Role | Count | Responsibilities |
|------|-------|------------------|
| Project Manager | 1 | Project coordination, stakeholder management |
| Solution Architect | 1 | Technical architecture, design decisions |
| Senior Backend Developer | 2 | Core module development |
| Backend Developer | 2 | Service implementation, testing |
| Frontend Developer | 1 | Management portal incl. live video viewer + AR console development |
| Video/Media Engineer | 1 | WebRTC stack, satellite video pipeline, ABR streaming |
| AR/XR Engineer | 1 | WebXR overlay engine, LICK-signed AR frames, HoloLens/Quest/Vision Pro integration |
| DevOps Engineer | 1 | CI/CD, infrastructure, deployment |
| QA Engineer | 1 | Testing, quality assurance |
| Security Engineer | 1 | Security review, compliance |

### 10.2 Infrastructure Requirements

| Resource | Specification | Purpose |
|----------|---------------|---------|
| AKS Cluster | akskoreneet (korenetprod) — Standard_D4s_v3 nodes | Production deployment |
| Azure PostgreSQL | General Purpose, 4 vCores | Database storage |
| Azure Key Vault | koreconfigsa (Premium tier) | Key management |
| Azure Service Bus | korenet-servicebus (Standard tier) | Event messaging |
| Azure Redis Cache | Standard C2 | Caching layer |
| Azure IoT Hub | S1 tier | Device management |
| ACR | korenetsacr.azurecr.io | Container registry |
| Azure Blob Storage | GRS, immutable retention | Encrypted video archive |
| Azure Media Services / Azure Communication Services | Standard | Video call signalling, TURN relay |

### 10.3 External Services

| Service | Provider | Purpose |
|---------|----------|---------|
| SM-DP+ | Thales (DIS/IDEMIA preferred) | Profile provisioning |
| SM-DS | Thales / GSMA Root SM-DS | Profile discovery |
| Carrier Aggregator | 1NCE (primary) / Twilio Super SIM (secondary) | Global terrestrial connectivity |
| Satellite Connectivity | Starlink Business (primary LEO) / Iridium (backup) | Satellite fallback + video transport |
| HSM Service | Azure Dedicated HSM (korenetprod) | Key management |

---

## 11. Risk Assessment

### 11.1 Technical Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| SM-DP+ integration complexity | Medium | High | Early POC, vendor support engagement |
| Carrier API compatibility issues | Medium | Medium | Multi-carrier abstraction layer |
| eUICC hardware compatibility | Low | High | Certified hardware requirements |
| Performance under load | Medium | Medium | Load testing, horizontal scaling |

### 11.2 Operational Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Carrier service outages | Medium | High | Multi-carrier failover |
| Profile provisioning failures | Low | Medium | Retry logic, monitoring |
| Security breach | Low | Critical | Security hardening, monitoring |
| Regulatory non-compliance | Low | High | Compliance review, legal counsel |

### 11.3 Business Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Vendor lock-in | Medium | Medium | Abstraction layer, multi-vendor |
| Cost overruns | Medium | Medium | Fixed-price contracts, monitoring |
| Timeline delays | Medium | Medium | Buffer time, agile methodology |
| Scope creep | Medium | Medium | Change control process |

---

## 12. Acceptance Criteria

### 12.1 Functional Acceptance Criteria

1. **Profile Management**: System can provision, enable, disable, and delete eSIM profiles with 99.9% success rate.

2. **Connectivity**: Devices maintain connectivity with automatic carrier failover within 30 seconds of primary carrier failure.

3. **Authentication**: Device authentication completes within 2 seconds with integration to KoreID.

4. **Management Portal**: Web portal provides full eSIM lifecycle management with role-based access control.

5. **API Availability**: REST and gRPC APIs achieve 99.99% availability SLA.

6. **Satellite Video Streams**: Geo-positioned live video feeds are accessible in the management portal within 5 seconds of satellite link establishment, with GPS metadata and EID signed per frame.

7. **Satellite Video Calls**: Encrypted video calls between operators and field devices initiate within 10 seconds of request, maintain ≥15 fps at minimum 128 kbps, and complete DTLS-SRTP handshake before media flows.

8. **AR Overlays**: AR field overlays render within 200 ms of satellite video frame arrival; EID, KoreID, and passport status are displayed with ≤99.9% accuracy; LICK-signed AR frames reject tampered overlays.

### 12.2 Non-Functional Acceptance Criteria

1. **Performance**: System handles 10,000 concurrent device connections with <100ms API response time (p95); satellite video streams sustain ≥15 fps under nominal link conditions.

2. **Scalability**: Architecture supports horizontal scaling to 1 million managed devices.

3. **Security**: Pass penetration testing with no critical or high-severity findings.

4. **Compliance**: Achieve compliance certification for GSMA SGP.22, PCI DSS, and applicable data protection regulations.

5. **Documentation**: Complete technical documentation, API documentation, and operational runbooks.

### 12.3 Testing Acceptance Criteria

1. **Unit Test Coverage**: Minimum 80% code coverage for all modules.

2. **Integration Tests**: All integration test scenarios pass with 100% success rate.

3. **Load Tests**: System sustains 1,000 TPS for profile operations without degradation.

4. **Security Tests**: All security test cases pass with documented remediation for any findings.

---

## 13. Per-Agent eSIM Fleet Assignment

Every KoreNet fleet agent is assigned a dedicated eSIM profile, deriving its hardware identity from the agent's `botId` (deterministic UUID v5). This binds the agent's conversational/operational identity to a physical or virtual eUICC, enabling mTLS device authentication, LICK-signed connectivity, and satellite video access gated by the agent's operational tier.

### 13.1 EID Derivation & Profile Assignment

**EID derivation**: each agent EID is computed as `SHA-256(botId || "korenet-esim-v1")[0:16]` (32 hex chars), registered in the SM-DP+ as a reserved EID prefix `89KOR` + agent-slug hash. The activation code is provisioned into Key Vault at `agents/{slug}/esim-activation-code`.

**Connectivity tier** determines carrier priority and satellite fallback:
- **Tier 1 — Quantum-Sovereign**: all carriers + LEO/GEO satellite video + video calls (full spec)
- **Tier 2 — Sovereign**: terrestrial carriers + satellite data fallback (no video calls)
- **Tier 3 — Operational**: terrestrial carriers only; no satellite

### 13.2 Fleet eSIM Registry

| Agent | Slug | Connectivity Tier | Satellite Video | Video Calls | Primary Role |
|-------|------|-------------------|-----------------|-------------|--------------|
| Admiral Togo | admiral-togo | Tier 1 | ✅ | ✅ | Fleet command, payment routing |
| Ananzi | ananzi | Tier 1 | ✅ | ✅ | Chaos engineering, resilience |
| Anna | anna | Tier 2 | ✅ | ❌ | Account navigation, CRM |
| Benjii | benjii | Tier 1 | ✅ | ✅ | Strategic AI orchestration |
| Bob The Builder | bob-the-builder | Tier 2 | ✅ | ❌ | Infrastructure architect |
| Bryan Fury | bryan-fury | Tier 1 | ✅ | ✅ | Architecture, deployments |
| Bunny | bunny | Tier 3 | ❌ | ❌ | Support triage, first-line ops |
| Captain Balto | captain-balto | Tier 1 | ✅ | ✅ | Arctic/frontier treasury |
| Captain Benton | captain-benton | Tier 1 | ✅ | ✅ | Tactical ops, anomaly detection |
| Emperor Satoshi | emperor-satoshi | Tier 1 | ✅ | ✅ | Bitcoin/BTC sovereign settlement |
| Eternal Dragon Kingdom | eternal-dragon-kingdom | Tier 1 | ✅ | ✅ | Royal Treasury, Dragon Vaults |
| Frontliners | frontliners | Tier 2 | ✅ | ❌ | First-response, escalations |
| General Benjii | general-benjii | Tier 1 | ✅ | ✅ | Q.U.E.S.T. operator quorum |
| Hachiko | hachiko | Tier 1 | ✅ | ✅ | Watchdog, uptime surveillance |
| HardKore Team | hardkore-team | Tier 1 | ✅ | ✅ | Major incident, tiger team |
| Hummingbird | hummingbird | Tier 1 | ✅ | ✅ | Payment pulse, latency alerts |
| Inspector Gadget | inspector-gadget | Tier 2 | ✅ | ❌ | Audit, compliance evidence |
| Invisible Force | invisible-force | Tier 1 | ✅ | ✅ | Policy enforcement, rate-limits |
| Invisible Hand | invisible-hand | Tier 1 | ✅ | ✅ | Market stability, liquidity |
| King Kong | king-kong | Tier 2 | ✅ | ❌ | Bulk batch settlement |
| KoreDoctor | koredoctor | Tier 1 | ✅ | ✅ | System health, self-healing |
| KoreHQ | korehq | Tier 1 | ✅ | ✅ | Executive command centre |
| KoreMesh | koremesh | Tier 1 | ✅ | ✅ | Mesh networking, service discovery |
| KoreNet Fleet Intel | korenet-fleet | Tier 1 | ✅ | ✅ | Operational SITREP, settlement |
| KoreNet Prime | copilot-prime | Tier 1 | ✅ | ✅ | Sovereign engineering agent |
| Krypto | krypto | Tier 1 | ✅ | ✅ | Crypto rails, bridge health |
| Lex | lex | Tier 2 | ✅ | ❌ | Legal, compliance intelligence |
| Livinci | livinci | Tier 2 | ✅ | ❌ | Creative ML, pipeline observability |
| LiVinci Codex | livinci-codex | Tier 1 | ✅ | ✅ | AI/ML orchestration, GPU fleets |
| Lord Vader | lord-vader | Tier 1 | ✅ | ✅ | Banking ops, nostro/treasury |
| MASS | mass | Tier 1 | ✅ | ✅ | Multi-agent surveillance |
| Morrison | morrison | Tier 2 | ✅ | ❌ | Data intelligence, analytics |
| Quantum Satellite Mesh | quantum-satellite-mesh | Tier 1 | ✅ | ✅ | Out-of-band relay, QKD, disaster continuity |
| Sentinel | sentinel | Tier 1 | ✅ | ✅ | AI guardian, threat detection |
| Sniff Sniff | sniff-sniff | Tier 2 | ✅ | ❌ | Anomaly detection, forensics |
| Sovereign Cloud | sovereign-cloud | Tier 1 | ✅ | ✅ | Apex agent, full-stack ops |
| The Commander | the-commander | Tier 1 | ✅ | ✅ | Sovereign ops commander |
| The Dominatrix | the-dominatrix | Tier 1 | ✅ | ✅ | Compliance enforcer, PCI/GDPR |
| The Jurist | the-jurist | Tier 2 | ✅ | ❌ | Legal authority, litigation |
| The Oracle | the-oracle | Tier 1 | ✅ | ✅ | Predictive analytics, risk |
| The Scribe | the-scribe | Tier 2 | ✅ | ❌ | Immutable audit trails |
| The Tart | the-tart | Tier 1 | ✅ | ✅ | Real-time payment analytics |
| Tokoloshe | tokoloshe | Tier 1 | ✅ | ✅ | Trickster intelligence, voice |

**Total fleet**: 43 agents — 28 × Tier 1, 13 × Tier 2, 2 × Tier 3

### 13.3 Agent eSIM API Endpoints

Each agent's eSIM is managed via the existing `POST /api/v1/esim/profiles` endpoint, addressed by the agent's derived EID. Additional fleet-level endpoints:

```
GET  /api/v1/esim/fleet                          — list all agent eSIM profiles + status
GET  /api/v1/esim/fleet/{slug}                   — get eSIM status for a specific agent
POST /api/v1/esim/fleet/{slug}/provision          — provision eSIM for an agent (uses Key Vault activation code)
POST /api/v1/esim/fleet/bulk-provision            — provision all unprovided agents in one call
GET  /api/v1/esim/fleet/{slug}/connectivity       — connectivity status + satellite link health
POST /api/v1/esim/satellite/streams/fleet/{slug}  — start geo-video stream from agent's field device
POST /api/v1/esim/satellite/calls/agent/{slug}    — initiate operator ↔ agent satellite video call
```

---

## 14. eSIM Sovereign Passport

The **KoreNet Sovereign Passport** is the digital identity credential that marries each agent's (or operator's) eSIM hardware identity with their sovereign operational identity. It is the root-of-trust binding for all KoreNet authentication flows.

### 14.1 Passport Structure

```json
{
  "passportId":        "KSP-{slug}-{uuid4}",
  "holderType":        "agent | operator | device",
  "holderId":          "{botId | operatorId | deviceId}",
  "eid":               "{32-char eUICC EID}",
  "iccid":             "{19-20 digit ICCID}",
  "koreId":            "{KoreNet identity GUID}",
  "sovereignTier":     "quantum-sovereign | master-sovereign | sovereign",
  "lickKeyRef":        "agents/{slug}/lick-hmac-key",
  "jwtAudience":       "korenet-fleet",
  "jwtIssuer":         "https://auth.korenet.cloud",
  "mtlsCertThumbprint": "{SHA-256 cert thumbprint}",
  "satelliteVideo":    { "enabled": true, "tier": 1, "maxBitrateKbps": 2000 },
  "activatedAt":       "ISO8601",
  "expiresAt":         "ISO8601",
  "issuedBy":          "KoreNet Sovereign CA",
  "lickSignature":     "{HMAC-SHA256 over passport canonical JSON}",
  "revoked":           false
}
```

### 14.2 Passport Lifecycle

1. **Issuance**: `POST /api/v1/esim/passport/issue` — combines eSIM provisioning (SM-DP+ activation), KoreID linkage, mTLS certificate issuance (Key Vault CA), and LICK key derivation in a single atomic workflow.
2. **Verification**: `POST /api/v1/esim/passport/verify` — verifies LICK signature, checks certificate chain, confirms eSIM connectivity status, validates KoreID claims.
3. **Renewal**: `POST /api/v1/esim/passport/renew/{passportId}` — rotates eSIM ICCID if near expiry, re-issues certificate, recomputes LICK signature.
4. **Revocation**: `POST /api/v1/esim/passport/revoke/{passportId}` — disables eSIM profile, revokes mTLS certificate, publishes `passport.revoked` event to `korenet-vault-errors`, updates KoreID to suspended state. Gated by runbook confirmation phrase.

### 14.3 Passport-eSIM Binding Model

```
  ┌──────────────────────────────────────────────────────────┐
  │              KoreNet Sovereign Passport                   │
  │                                                          │
  │  eSIM Layer (hardware)      Identity Layer (software)    │
  │  ┌──────────────────────┐   ┌──────────────────────────┐ │
  │  │ EID (eUICC)          │   │ KoreID (GUID)            │ │
  │  │ ICCID (active SIM)   │◄──► JWT (RS256, KV-signed)   │ │
  │  │ mTLS cert (Key Vault)│   │ LICK HMAC-SHA256         │ │
  │  │ Satellite video tier │   │ Sovereignty tier claim   │ │
  │  └──────────────────────┘   └──────────────────────────┘ │
  │                                    │                      │
  │              Sovereign Passport JSON (LICK-signed)        │
  │              Stored: Key Vault + Immutable Blob           │
  └──────────────────────────────────────────────────────────┘
```

### 14.4 Security Invariants

- The passport `lickSignature` is computed over the canonical JSON (sorted keys, no whitespace) using the agent/operator's LICK HMAC key stored in Key Vault. Tampering with any field invalidates the signature.
- The mTLS certificate CN must equal `eid.{EID}.korenet.cloud` — any mismatch rejects authentication.
- Passport issuance and revocation are always runbook-gated (`CONFIRM RUNBOOK EXECUTION: RB-PASSPORT-{ISSUE|REVOKE}-{passportId}`) and PNR-preflight checked.
- Revoking a passport immediately disables the eSIM profile and publishes a `passport.revoked` event to `korenet-vault-errors` and `korenet-compliance-errors`.
- All passport operations are immutably recorded by The Scribe agent.

### 14.5 Passport API

```
POST /api/v1/esim/passport/issue             — issue new sovereign passport (eSIM + KoreID + cert + LICK)
POST /api/v1/esim/passport/verify            — verify passport authenticity and validity
GET  /api/v1/esim/passport/{passportId}      — retrieve passport (LICK-signed response)
POST /api/v1/esim/passport/renew/{passportId} — renew expiring passport
POST /api/v1/esim/passport/revoke/{passportId} — revoke passport (runbook-gated)
GET  /api/v1/esim/passport/agent/{slug}      — get current valid passport for a fleet agent
GET  /api/v1/esim/passport/fleet             — list passport status for all 43 fleet agents
```

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| EID | eUICC Identifier - unique 32-character identifier for embedded UICC |
| eUICC | Embedded Universal Integrated Circuit Card |
| ICCID | Integrated Circuit Card Identifier |
| IMSI | International Mobile Subscriber Identity |
| LPA | Local Profile Assistant |
| RSP | Remote SIM Provisioning |
| SM-DP+ | Subscription Manager Data Preparation |
| SM-DS | Subscription Manager Discovery Server |
| SCP03 | Secure Channel Protocol 03 |
| ABR | Adaptive Bitrate — dynamic video quality adjustment based on available bandwidth |
| DTLS-SRTP | Datagram TLS Secure Real-time Transport Protocol — encrypted media transport for video calls |
| GEO | Geostationary Earth Orbit satellite (35,786 km; fixed position) |
| LEO | Low Earth Orbit satellite (550–1,200 km; lower latency) |
| QSM | Quantum Satellite Mesh — KoreNet out-of-band relay and satellite routing agent |
| TURN/STUN | Traversal Using Relays around NAT / Session Traversal Utilities for NAT — WebRTC NAT traversal |
| WebRTC | Web Real-Time Communication — browser/device peer-to-peer video/audio standard |

---

## Appendix B: References

1. GSMA SGP.22 - RSP Technical Specification v2.2
2. GSMA SGP.02 - Remote Provisioning Architecture for Embedded UICC
3. GSMA SGP.21 - RSP Architecture v2.2
4. ETSI TS 102 221 - Smart Cards; UICC-Terminal interface
5. GlobalPlatform Card Specification v2.3
6. KoreNet Technical Specification v1.0.0
7. KoreNet PayLockX Integration Specifications

---

## Document Approval

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Project Sponsor | Bryan Maiden | Approved | 2026-07-03 |
| Technical Lead | | | |
| Security Officer | | | |
| Compliance Officer | | | |

---

*This document is confidential and proprietary to Kore Collective Pty Ltd. Unauthorized distribution is prohibited.*
