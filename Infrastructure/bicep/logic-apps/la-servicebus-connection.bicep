@description('Shared Service Bus API connection for KoreNet Logic Apps')
param location string = resourceGroup().location
param connectionName string = 'korenet-servicebus-connection'

@secure()
param serviceBusConnectionString string

resource serviceBusConnection 'Microsoft.Web/connections@2016-06-01' = {
  name: connectionName
  location: location
  properties: {
    displayName: 'KoreNet Service Bus Connection'
    api: {
      id: subscriptionResourceId('Microsoft.Web/locations/managedApis', location, 'servicebus')
    }
    parameterValues: {
      connectionString: serviceBusConnectionString
    }
  }
}

output connectionId string = serviceBusConnection.id
output connectionName string = serviceBusConnection.name
output apiId string = subscriptionResourceId('Microsoft.Web/locations/managedApis', location, 'servicebus')
