# KoreNet workstation VPN over satellite

## Scope

This pilot adds an Azure point-to-site gateway for a workstation on a satellite ISP or terrestrial connection. The workstation initiates OpenVPN and authenticates through the approved KoreNet Entra application. Azure assigns a private address dynamically from the approved pool. The gateway's public IP accepts VPN connections. Public internet traffic continues to use the workstation's existing ISP route.

```mermaid
flowchart LR
  W["Workstation"] --> I["Satellite or terrestrial ISP"]
  I --> G["KoreNet VPN gateway"]
  G --> S["Approved staging service"]
```

Use an isolated staging VNet with a dedicated GatewaySubnet and an approved test service. The gateway does not apply per-service authorization. Confirm that NSGs or the approved firewall default to denying the VPN pool, then allow the precise destination and port for the pilot service. Check peering, routes, and effective firewall rules for accidental reachability to other environments. Keep separate application-level authorization. The template configures no gateway route advertisements beyond Azure's native behavior, and existing peering or routing can affect what clients receive.

## Deployment

1. Confirm the staging subscription, region, available gateway SKU, unused GatewaySubnet, tenant and application audience, Log Analytics workspace, and IPAM allocation. Check the client pool against all reachable networks and the pilot workstation LAN, including the satellite router's subnet. Use a dedicated pilot resource group where possible.
2. Verify the pilot user's corporate identity. Apply the tenant's approved Azure VPN Client targeting, MFA and device policy, and separately assign the pilot service role. Confirm the assigned account can authenticate and an unassigned test account is denied before distributing the profile.
3. Create an ARM parameters file locally with the approved values for the deployment. In the authenticated staging context, run the commands below and review the plan through the existing infrastructure approval process.

```bash
az deployment group validate --resource-group "$KORENET_PILOT_RG" --template-file gateway.json --parameters @pilot.parameters.json
az deployment group what-if --resource-group "$KORENET_PILOT_RG" --template-file gateway.json --parameters @pilot.parameters.json
az deployment group create --resource-group "$KORENET_PILOT_RG" --template-file gateway.json --parameters @pilot.parameters.json
```

4. Generate the Azure VPN Client profile from the deployed gateway. Confirm that it includes the approved private DNS configuration and routes, check return routing, and provide the profile through the device-management or service-desk channel.

## Workstation handoff

KoreNet IT supplies the approved Azure VPN Client, the gateway-generated profile, the approved corporate sign-in account, one private verification URL, and a support contact. On the workstation, connect to satellite Wi-Fi or Ethernet, import the issued profile, select Connect, and complete Entra MFA. Open the verification URL. Record the assigned private VPN IP from the connection details if requested by IT. Never send passwords, MFA codes, or keys to the support desk.

If the site owner requires a fixed public source IP for an allowlist, obtain their approval and provision a separate managed egress path. Confirm the observed source address in the destination owner's logs. If the old address was blocked, obtain the block reason and coordinate remediation with the service owner before switching addresses. If the issue is the ISP-assigned WAN address, request reassignment from the ISP.

## Acceptance and rollback

- Capture Entra and gateway connection evidence, the assigned private IP, DNS resolution, positive access to the designated test service, negative access to a denied staging destination, and unchanged internet routing.
- Test an ISP uplink change, reconnect after source IP changes, and repeated recovery under loss or latency. Record reconnect time and whether sessions resume. Record results from emulated links separately from the real satellite terminal test. Watch P2S logs for connection and disconnect events.
- To roll back, revoke the pilot user's VPN and service assignments and disconnect the active session. Remove the managed client profile. If retiring the pilot, remove the gateway diagnostics, gateway, and dedicated public IP after checking dependencies. Preserve the existing VNet and workspace.
- A fixed, unattended Node Desk needs a separate site-router pilot. Confirm the CPE model, ISP CGNAT behavior, site tunnel protocol, and dual-WAN policy before implementing site-level failover. Validate route failover, failback, and private DNS on both uplinks.

Microsoft references: [Entra VPN configuration](https://learn.microsoft.com/en-us/azure/vpn-gateway/point-to-site-entra-gateway) and [Gateway diagnostics](https://learn.microsoft.com/en-us/azure/vpn-gateway/troubleshoot-vpn-with-azure-diagnostics).
