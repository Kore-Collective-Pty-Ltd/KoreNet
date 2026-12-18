// KoreNet Sovereign Cloud — Azure Cache for Redis (short-term memory backend).
@description('Region for the cache.')
param location string
@description('Redis name (globally unique).')
param redisName string
@description('Environment tag.')
param environment string

resource redis 'Microsoft.Cache/redis@2023-08-01' = {
  name: redisName
  location: location
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    sku: { name: 'Standard', family: 'C', capacity: 1 }
    enableNonSslPort: false // TLS only
    minimumTlsVersion: '1.2'
    redisConfiguration: { 'maxmemory-policy': 'volatile-lru' }
    publicNetworkAccess: 'Enabled'
  }
}

output redisId string = redis.id
output redisHostName string = redis.properties.hostName
