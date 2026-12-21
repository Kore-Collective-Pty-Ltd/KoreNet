// =============================================================================
// servicebus-consumer-receiver-roles.bicep
// -----------------------------------------------------------------------------
// Durable "Azure Service Bus Data Receiver" role assignments on the
// korenet-servicebus-premium namespace for the consumer workload identities that must
// LISTEN (receive) — not just SEND — on the fleet Service Bus.
//
// WHY THIS EXISTS
//   Several consumer identities historically held only "Azure Service Bus Data
//   Sender" on korenet-servicebus-premium (or Receiver only on the stale
//   korenet-bond-servicebus namespace). With Sender-but-not-Receiver, producers
//   could publish but every consumer failed with:
//       "Unauthorized access. 'Listen' claim(s) are required ..."
//   which flooded korenet-api's MessageBus processors (gbcc-*, pnr.*) and left
//   event-driven consumers (incl. the chain that emits korenet-teams-events,
//   breaking Teams notifications) dead. The live fix was granting Data Receiver;
//   this module makes that grant reproducible so it does not regress on the next
//   infra reconcile.
//
// SCOPE
//   Namespace-scoped (least privilege) — Receiver on the whole
//   korenet-servicebus-premium namespace, matching the Sender grants these identities
//   already hold. Idempotent: role-assignment names are deterministic GUIDs, so
//   re-deploying is a no-op if the assignment already exists.
//
// APPLY (idempotent; safe to re-run)
//   az deployment group create \
//     --resource-group korenetprod \
//     --template-file infra/bicep/servicebus-consumer-receiver-roles.bicep \
//     --parameters serviceBusNamespaceName=korenet-servicebus-premium
//
//   The default consumerPrincipalIds are the two identities remediated live on
//   2026-07-17 (korenet-deploy + mcp-eventbus). Override the array to extend the
//   grant to additional consumer identities as they are discovered.
// =============================================================================

targetScope = 'resourceGroup'

@description('Name of the existing Service Bus namespace the consumers listen on.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('''AAD principal (object) IDs of the workload identities that must
receive/listen on the namespace. Defaults to the identities remediated live on
2026-07-17: korenet-deploy (main app + gbcc + approvals) and mcp-eventbus.''')
param consumerPrincipalIds array = [
  // korenet-deploy workload identity (client-id 806affba-91cf-427b-b5bd-2442e24b4961)
  '19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1'
  // mcp-eventbus workload identity (client-id dce02050-1b3a-4ae8-a38c-ede7a9c3a33d)
  'ae94bf14-03c8-40d9-ad82-8c3cbb2b310f'
]

@description('Principal type for the role assignments. Workload identities are ServicePrincipals.')
@allowed([
  'ServicePrincipal'
  'User'
  'Group'
])
param principalType string = 'ServicePrincipal'

// Azure built-in role: "Azure Service Bus Data Receiver"
var serviceBusDataReceiverRoleId = '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0'

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource receiverRoleAssignments 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for principalId in consumerPrincipalIds: {
    name: guid(serviceBusNamespace.id, principalId, serviceBusDataReceiverRoleId)
    scope: serviceBusNamespace
    properties: {
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataReceiverRoleId)
      principalId: principalId
      principalType: principalType
      description: 'Data Receiver so this consumer identity can Listen on ${serviceBusNamespaceName} (fixes "Listen claim required"; see servicebus-consumer-receiver-roles.bicep).'
    }
  }
]

@description('The namespace the Receiver grants were applied to.')
output serviceBusNamespace string = serviceBusNamespace.name

@description('Deterministic role-assignment names created (one per consumer principal).')
output roleAssignmentNames array = [
  for (principalId, i) in consumerPrincipalIds: guid(serviceBusNamespace.id, principalId, serviceBusDataReceiverRoleId)
]
