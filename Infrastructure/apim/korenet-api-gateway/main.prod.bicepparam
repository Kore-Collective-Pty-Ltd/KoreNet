using './main.bicep'

param location = 'eastus'
param apiManagementName = 'apim-korenet-prod'
param publisherName = 'KoreNet Operations'
param publisherEmail = 'bryan@korenet.cloud'
param skuName = 'StandardV2'
param skuCapacity = 1

// Initial deployment uses the existing ingress hostname while APIM remains on
// its azure-api.net gateway. Before api.korenet.cloud DNS cutover, provision a
// separate origin hostname and update this value to prevent a routing loop.
param unifiedBackendUrl = 'https://api-origin.korenet.cloud'
param apiPath = 'korenet'
param apiVersion = 'v1'
param v13BackendUrl = 'https://v13api.korenet.cloud'
param v13ApiPath = 'v13'

param openIdConfigurationUrl = 'https://auth.korenet.cloud/.well-known/openid-configuration'
param jwtAudience = 'korenet-fleet'
param jwtIssuer = 'https://auth.korenet.cloud'
param rateLimitCalls = 300
param rateLimitRenewalPeriod = 60
param dotnetRuntimeVersion = '10.0'
param pythonRuntimeVersion = '3.11'
param appInsightsSubscriptionId = '5ebb02ce-71f3-409b-91d3-e33bd7352b03'
param appInsightsResourceGroupName = 'KoreNet'
param appInsightsName = 'korenetai'
param diagnosticSamplingPercentage = 25

// APIM on-error managed-identity relay into KoreNet.API
// (api/v1/gateway/error-relay -> korenet-infrastructure-errors).
param errorRelayUrl = 'https://mcp-eventbus-relay.korenet.cloud/error-relay'
param errorRelayTokenResource = 'api://korenet-fleet'

// Custom domains (Phase 5): cert PFX secrets live in koreconfigsa; APIM MI
// holds Key Vault Secrets User + Certificate User on that vault.
param gatewayCustomDomain = 'gateway.korenet.cloud'
param apiCustomDomain = 'api.korenet.cloud'
param gatewayCustomDomainCertSecretId = 'https://koreconfigsa.vault.azure.net/secrets/apim-gateway-korenet-cloud-cert'
param apiCustomDomainCertSecretId = 'https://koreconfigsa.vault.azure.net/secrets/apim-wildcard-korenet-cloud-cert'
