// KoreNet Sovereign Cloud — data-residency enforcement.
// Assigns the built-in "Allowed locations" policy at resource-group scope so no
// resource can be created outside the approved sovereign regions.
@description('Approved regions for resource creation + data residency.')
param allowedLocations array
@description('Environment tag.')
param environment string

// Built-in policy: "Allowed locations" (deny resources outside the list).
var allowedLocationsPolicyId = subscriptionResourceId(
  'Microsoft.Authorization/policyDefinitions',
  'e56962a6-4747-49cd-b67b-bf8b01975c4c'
)

resource residency 'Microsoft.Authorization/policyAssignments@2022-06-01' = {
  name: 'korenet-data-residency'
  properties: {
    displayName: 'KoreNet data residency (${environment})'
    description: 'Deny creation of resources outside approved sovereign regions.'
    policyDefinitionId: allowedLocationsPolicyId
    enforcementMode: 'Default'
    parameters: {
      listOfAllowedLocations: { value: allowedLocations }
    }
  }
}

output assignmentId string = residency.id
