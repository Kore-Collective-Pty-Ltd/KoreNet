targetScope = 'resourceGroup'

type ApimSku = 'Developer' | 'BasicV2' | 'StandardV2' | 'PremiumV2'

@description('Azure region for API Management.')
param location string = resourceGroup().location

@description('Globally unique API Management service name.')
param apiManagementName string

@description('Publisher display name shown by API Management.')
param publisherName string = 'KoreNet Operations'

@description('Publisher email shown by API Management.')
param publisherEmail string

@description('API Management SKU. StandardV2 is the production default.')
param skuName ApimSku = 'StandardV2'

@minValue(1)
@description('API Management capacity units.')
param skuCapacity int = 1

@description('HTTPS origin for the existing KoreNet.API .NET/YARP unified gateway. Do not set this to the APIM custom hostname after DNS cutover.')
@minLength(9)
param unifiedBackendUrl string

@description('Public API base path before the version segment.')
param apiPath string = 'korenet'

@description('Published API version.')
param apiVersion string = 'v1'

@description('HTTPS origin for the existing KoreNet v13 API service.')
@minLength(9)
param v13BackendUrl string = 'https://v13api.korenet.cloud'

@description('Public APIM path for the v13 API.')
param v13ApiPath string = 'v13'

@description('OpenID Connect metadata endpoint for KoreNet JWT validation.')
param openIdConfigurationUrl string = 'https://auth.korenet.cloud/.well-known/openid-configuration'

@description('Required JWT audience.')
param jwtAudience string = 'korenet-fleet'

@description('Required JWT issuer.')
param jwtIssuer string = 'https://auth.korenet.cloud'

@description('Requests allowed per caller during each renewal period.')
param rateLimitCalls int = 300

@description('Rate-limit renewal period in seconds.')
param rateLimitRenewalPeriod int = 60

@description('Pinned .NET runtime version exposed as gateway metadata.')
param dotnetRuntimeVersion string = '10.0'

@description('Pinned Python runtime version exposed as gateway metadata.')
param pythonRuntimeVersion string = '3.11'

@description('HTTPS URL of the KoreNet.API gateway error-relay endpoint that receives APIM on-error events.')
param errorRelayUrl string = 'https://mcp-eventbus-relay.korenet.cloud/error-relay'

@description('AAD resource identifier the APIM managed identity requests a token for when calling the error relay.')
param errorRelayTokenResource string = 'api://korenet-fleet'

@description('Subscription containing the existing Application Insights resource.')
param appInsightsSubscriptionId string = subscription().subscriptionId

@description('Resource group containing the existing Application Insights resource.')
param appInsightsResourceGroupName string

@description('Existing Application Insights resource used for APIM diagnostics.')
param appInsightsName string

@minValue(0)
@maxValue(100)
@description('Percentage of APIM requests sampled into Application Insights.')
param diagnosticSamplingPercentage int = 25

var normalizedBackendUrl = endsWith(unifiedBackendUrl, '/')
  ? substring(unifiedBackendUrl, 0, length(unifiedBackendUrl) - 1)
  : unifiedBackendUrl

var normalizedV13BackendUrl = endsWith(v13BackendUrl, '/')
  ? substring(v13BackendUrl, 0, length(v13BackendUrl) - 1)
  : v13BackendUrl

var operationMethods = [
  'GET'
  'POST'
  'PUT'
  'PATCH'
  'DELETE'
  'OPTIONS'
  'HEAD'
]

var ecosystemCatalog = loadJsonContent('../../../config/fleet/apim-api-catalog.v1.json')
var ecosystemApis = ecosystemCatalog.ecosystemApis
var ecosystemGetOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'GET'
}]
var ecosystemPostOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'POST'
}]
var ecosystemPutOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'PUT'
}]
var ecosystemPatchOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'PATCH'
}]
var ecosystemDeleteOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'DELETE'
}]
var ecosystemOptionsOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'OPTIONS'
}]
var ecosystemHeadOperations = [for (api, apiIndex) in ecosystemApis: {
  apiIndex: apiIndex
  method: 'HEAD'
}]
var ecosystemOperationMatrix = concat(
  ecosystemGetOperations,
  ecosystemPostOperations,
  ecosystemPutOperations,
  ecosystemPatchOperations,
  ecosystemDeleteOperations,
  ecosystemOptionsOperations,
  ecosystemHeadOperations
)

var apiPolicyXml = '''
<policies>
  <inbound>
    <base />
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <choose>
      <when condition="@(context.Request.Method == &quot;GET&quot; &amp;&amp; (context.Request.Url.Path.EndsWith(&quot;/health&quot;) || context.Request.Url.Path.EndsWith(&quot;/healthz&quot;) || context.Request.Url.Path.EndsWith(&quot;/readyz&quot;)))">
        <rate-limit-by-key calls="{{korenet-rate-limit-calls}}" renewal-period="{{korenet-rate-limit-renewal-period}}" counter-key="@(context.Request.IpAddress)" />
      </when>
      <otherwise>
        <validate-jwt header-name="Authorization" failed-validation-httpcode="401" failed-validation-error-message="Unauthorized" require-expiration-time="true" require-scheme="Bearer" require-signed-tokens="true" output-token-variable-name="jwt">
          <issuer-signing-keys><key id="korenet-jwt-rs256" n="qhK5T_5t40y3cB6X9Mm8nQ6TGGDwEB4yVt6bTQRff7GuZVIwZ_wxVmIKTLNfKUXxJktldyLsVDRl4NDVS5wg5-l8veAsKj6AJFZR6_krKbRM0eFfN-MHQ_jHac74rzgwyRR5atg48iEU-uxttj1BulYhvkv_8YRhwSTUn94CdytSCsj9PsItvvGoUNn2M120_yJEzHj7MvHUVZSmCQApJnCBgTOvbBEtWSYpHL0A1U7khZlJdyJojOQ_C61o5GSlxEaoyMyO2QNk-FWx0Vbuo4YhY496A8YfmyweL_js8WmODwTtM6VsUAsVXQKpRbf16LS7bNwAUDuA83gaQp9VWQ" e="AQAB"/></issuer-signing-keys>
          <audiences>
            <audience>{{korenet-jwt-audience}}</audience>
          </audiences>
          <issuers>
            <issuer>{{korenet-jwt-issuer}}</issuer>
          </issuers>
        </validate-jwt>
        <rate-limit-by-key calls="{{korenet-rate-limit-calls}}" renewal-period="{{korenet-rate-limit-renewal-period}}" counter-key="@(((Jwt)context.Variables.GetValueOrDefault&lt;Jwt&gt;(&quot;jwt&quot;))?.Subject ?? context.Request.IpAddress)" />
      </otherwise>
    </choose>
    <set-backend-service base-url="{{korenet-unified-backend-url}}" />
    <set-header name="X-Forwarded-Proto" exists-action="override">
      <value>https</value>
    </set-header>
  </inbound>
  <backend>
    <forward-request timeout="120" />
  </backend>
  <outbound>
    <base />
    <set-header name="X-KoreNet-API-Version" exists-action="override">
      <value>v1</value>
    </set-header>
    <set-header name="X-KoreNet-DotNet-Runtime" exists-action="override">
      <value>{{korenet-dotnet-runtime-version}}</value>
    </set-header>
    <set-header name="X-KoreNet-Python-Runtime" exists-action="override">
      <value>{{korenet-python-runtime-version}}</value>
    </set-header>
  </outbound>
  <on-error>
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <set-header name="X-KoreNet-Gateway-Error" exists-action="override">
      <value>true</value>
    </set-header>
    <send-request response-variable-name="gatewayErrorRelayResponse">
      <set-url>{{korenet-error-relay-url}}</set-url>
      <set-method>POST</set-method>
      <set-header name="Content-Type" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-header name="Accept" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-body>@{
        var lastError = context.LastError;
        var relayPayload = new Newtonsoft.Json.Linq.JObject();
        relayPayload["correlationId"] = context.RequestId.ToString();
        relayPayload["timestampUtc"] = DateTime.UtcNow.ToString("o");
        relayPayload["source"] = "apim";
        relayPayload["apiId"] = context.Api != null ? context.Api.Id : null;
        relayPayload["operationId"] = context.Operation != null ? context.Operation.Id : null;
        relayPayload["productId"] = context.Product != null ? context.Product.Id : null;
        relayPayload["statusCode"] = context.Response != null ? context.Response.StatusCode.ToString() : null;
        if (lastError != null)
        {
          var errorDetail = new Newtonsoft.Json.Linq.JObject();
          errorDetail["source"] = lastError.Source;
          errorDetail["reason"] = lastError.Reason;
          errorDetail["message"] = lastError.Message;
          errorDetail["scope"] = lastError.Scope;
          relayPayload["lastError"] = errorDetail;
        }
        return relayPayload.ToString(Newtonsoft.Json.Formatting.None);
      }</set-body>
      <authentication-managed-identity resource="{{korenet-error-relay-token-resource}}" />
    </send-request>
  </on-error>
</policies>
'''

var v13ApiPolicyXml = '''
<policies>
  <inbound>
    <base />
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <validate-jwt header-name="Authorization" failed-validation-httpcode="401" failed-validation-error-message="Unauthorized" require-expiration-time="true" require-scheme="Bearer" require-signed-tokens="true" output-token-variable-name="jwt">
      <issuer-signing-keys><key id="korenet-jwt-rs256" n="qhK5T_5t40y3cB6X9Mm8nQ6TGGDwEB4yVt6bTQRff7GuZVIwZ_wxVmIKTLNfKUXxJktldyLsVDRl4NDVS5wg5-l8veAsKj6AJFZR6_krKbRM0eFfN-MHQ_jHac74rzgwyRR5atg48iEU-uxttj1BulYhvkv_8YRhwSTUn94CdytSCsj9PsItvvGoUNn2M120_yJEzHj7MvHUVZSmCQApJnCBgTOvbBEtWSYpHL0A1U7khZlJdyJojOQ_C61o5GSlxEaoyMyO2QNk-FWx0Vbuo4YhY496A8YfmyweL_js8WmODwTtM6VsUAsVXQKpRbf16LS7bNwAUDuA83gaQp9VWQ" e="AQAB"/></issuer-signing-keys>
      <audiences>
        <audience>{{korenet-jwt-audience}}</audience>
      </audiences>
      <issuers>
        <issuer>{{korenet-jwt-issuer}}</issuer>
      </issuers>
    </validate-jwt>
    <rate-limit-by-key calls="{{korenet-rate-limit-calls}}" renewal-period="{{korenet-rate-limit-renewal-period}}" counter-key="@(((Jwt)context.Variables.GetValueOrDefault&lt;Jwt&gt;(&quot;jwt&quot;))?.Subject ?? context.Request.IpAddress)" />
    <set-backend-service base-url="{{korenet-v13-backend-url}}" />
    <rewrite-uri template="@(&quot;/api/v13&quot; + context.Request.Url.Path.Substring(context.Api.Path.Length + 1))" copy-unmatched-params="true" />
    <set-header name="X-Forwarded-Proto" exists-action="override">
      <value>https</value>
    </set-header>
  </inbound>
  <backend>
    <forward-request timeout="120" />
  </backend>
  <outbound>
    <base />
    <set-header name="X-KoreNet-API-Version" exists-action="override">
      <value>v13</value>
    </set-header>
    <set-header name="X-KoreNet-Python-Runtime" exists-action="override">
      <value>{{korenet-python-runtime-version}}</value>
    </set-header>
  </outbound>
  <on-error>
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <set-header name="X-KoreNet-Gateway-Error" exists-action="override">
      <value>true</value>
    </set-header>
    <send-request response-variable-name="gatewayErrorRelayResponse">
      <set-url>{{korenet-error-relay-url}}</set-url>
      <set-method>POST</set-method>
      <set-header name="Content-Type" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-header name="Accept" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-body>@{
        var lastError = context.LastError;
        var relayPayload = new Newtonsoft.Json.Linq.JObject();
        relayPayload["correlationId"] = context.RequestId.ToString();
        relayPayload["timestampUtc"] = DateTime.UtcNow.ToString("o");
        relayPayload["source"] = "apim";
        relayPayload["apiId"] = context.Api != null ? context.Api.Id : null;
        relayPayload["operationId"] = context.Operation != null ? context.Operation.Id : null;
        relayPayload["productId"] = context.Product != null ? context.Product.Id : null;
        relayPayload["statusCode"] = context.Response != null ? context.Response.StatusCode.ToString() : null;
        if (lastError != null)
        {
          var errorDetail = new Newtonsoft.Json.Linq.JObject();
          errorDetail["source"] = lastError.Source;
          errorDetail["reason"] = lastError.Reason;
          errorDetail["message"] = lastError.Message;
          errorDetail["scope"] = lastError.Scope;
          relayPayload["lastError"] = errorDetail;
        }
        return relayPayload.ToString(Newtonsoft.Json.Formatting.None);
      }</set-body>
      <authentication-managed-identity resource="{{korenet-error-relay-token-resource}}" />
    </send-request>
  </on-error>
</policies>
'''

var ecosystemApiPolicyXml = '''
<policies>
  <inbound>
    <base />
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <validate-jwt header-name="Authorization" failed-validation-httpcode="401" failed-validation-error-message="Unauthorized" require-expiration-time="true" require-scheme="Bearer" require-signed-tokens="true" output-token-variable-name="jwt">
      <issuer-signing-keys><key id="korenet-jwt-rs256" n="qhK5T_5t40y3cB6X9Mm8nQ6TGGDwEB4yVt6bTQRff7GuZVIwZ_wxVmIKTLNfKUXxJktldyLsVDRl4NDVS5wg5-l8veAsKj6AJFZR6_krKbRM0eFfN-MHQ_jHac74rzgwyRR5atg48iEU-uxttj1BulYhvkv_8YRhwSTUn94CdytSCsj9PsItvvGoUNn2M120_yJEzHj7MvHUVZSmCQApJnCBgTOvbBEtWSYpHL0A1U7khZlJdyJojOQ_C61o5GSlxEaoyMyO2QNk-FWx0Vbuo4YhY496A8YfmyweL_js8WmODwTtM6VsUAsVXQKpRbf16LS7bNwAUDuA83gaQp9VWQ" e="AQAB"/></issuer-signing-keys>
      <audiences>
        <audience>{{korenet-jwt-audience}}</audience>
      </audiences>
      <issuers>
        <issuer>{{korenet-jwt-issuer}}</issuer>
      </issuers>
    </validate-jwt>
    <rate-limit-by-key calls="{{korenet-rate-limit-calls}}" renewal-period="{{korenet-rate-limit-renewal-period}}" counter-key="@(((Jwt)context.Variables.GetValueOrDefault&lt;Jwt&gt;(&quot;jwt&quot;))?.Subject ?? context.Request.IpAddress)" />
    <set-header name="X-Forwarded-Proto" exists-action="override">
      <value>https</value>
    </set-header>
  </inbound>
  <backend>
    <forward-request timeout="120" />
  </backend>
  <outbound>
    <base />
    <set-header name="X-KoreNet-API-Version" exists-action="override">
      <value>catalog-v1</value>
    </set-header>
  </outbound>
  <on-error>
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <set-header name="X-KoreNet-Gateway-Error" exists-action="override">
      <value>true</value>
    </set-header>
    <send-request response-variable-name="gatewayErrorRelayResponse">
      <set-url>{{korenet-error-relay-url}}</set-url>
      <set-method>POST</set-method>
      <set-header name="Content-Type" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-header name="Accept" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-body>@{
        var lastError = context.LastError;
        var relayPayload = new Newtonsoft.Json.Linq.JObject();
        relayPayload["correlationId"] = context.RequestId.ToString();
        relayPayload["timestampUtc"] = DateTime.UtcNow.ToString("o");
        relayPayload["source"] = "apim";
        relayPayload["apiId"] = context.Api != null ? context.Api.Id : null;
        relayPayload["operationId"] = context.Operation != null ? context.Operation.Id : null;
        relayPayload["productId"] = context.Product != null ? context.Product.Id : null;
        relayPayload["statusCode"] = context.Response != null ? context.Response.StatusCode.ToString() : null;
        if (lastError != null)
        {
          var errorDetail = new Newtonsoft.Json.Linq.JObject();
          errorDetail["source"] = lastError.Source;
          errorDetail["reason"] = lastError.Reason;
          errorDetail["message"] = lastError.Message;
          errorDetail["scope"] = lastError.Scope;
          relayPayload["lastError"] = errorDetail;
        }
        return relayPayload.ToString(Newtonsoft.Json.Formatting.None);
      }</set-body>
      <authentication-managed-identity resource="{{korenet-error-relay-token-resource}}" />
    </send-request>
  </on-error>
</policies>
'''

var partnerPassThroughPolicyXml = '''
<policies>
  <inbound>
    <base />
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <rewrite-uri template="@(context.Request.Url.Path == &quot;/&quot; ? context.Api.Path : context.Api.Path + context.Request.Url.Path)" copy-unmatched-params="true" />
    <set-header name="Host" exists-action="override">
      <value>korenet-apim.azure-api.net</value>
    </set-header>
    <set-header name="X-Forwarded-Proto" exists-action="override">
      <value>https</value>
    </set-header>
  </inbound>
  <backend>
    <forward-request timeout="120" />
  </backend>
  <outbound>
    <base />
    <set-header name="X-KoreNet-API-Version" exists-action="override">
      <value>partner-passthrough</value>
    </set-header>
    <set-header name="X-KoreNet-Python-Runtime" exists-action="override">
      <value>{{korenet-python-runtime-version}}</value>
    </set-header>
  </outbound>
  <on-error>
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <set-header name="X-KoreNet-Gateway-Error" exists-action="override">
      <value>true</value>
    </set-header>
    <send-request response-variable-name="gatewayErrorRelayResponse">
      <set-url>{{korenet-error-relay-url}}</set-url>
      <set-method>POST</set-method>
      <set-header name="Content-Type" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-header name="Accept" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-body>@{
        var lastError = context.LastError;
        var relayPayload = new Newtonsoft.Json.Linq.JObject();
        relayPayload["correlationId"] = context.RequestId.ToString();
        relayPayload["timestampUtc"] = DateTime.UtcNow.ToString("o");
        relayPayload["source"] = "apim";
        relayPayload["apiId"] = context.Api != null ? context.Api.Id : null;
        relayPayload["operationId"] = context.Operation != null ? context.Operation.Id : null;
        relayPayload["productId"] = context.Product != null ? context.Product.Id : null;
        relayPayload["statusCode"] = context.Response != null ? context.Response.StatusCode.ToString() : null;
        if (lastError != null)
        {
          var errorDetail = new Newtonsoft.Json.Linq.JObject();
          errorDetail["source"] = lastError.Source;
          errorDetail["reason"] = lastError.Reason;
          errorDetail["message"] = lastError.Message;
          errorDetail["scope"] = lastError.Scope;
          relayPayload["lastError"] = errorDetail;
        }
        return relayPayload.ToString(Newtonsoft.Json.Formatting.None);
      }</set-body>
      <authentication-managed-identity resource="{{korenet-error-relay-token-resource}}" />
    </send-request>
  </on-error>
</policies>
'''

resource apiManagement 'Microsoft.ApiManagement/service@2024-05-01' = {
  name: apiManagementName
  location: location
  tags: {
    'korenet.runbookId': 'RB-DEPLOY-001'
    'korenet.deploymentName': 'rb-deploy-001-apim'
  }
  sku: {
    name: skuName
    capacity: skuCapacity
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    publisherEmail: publisherEmail
    publisherName: publisherName
    publicNetworkAccess: 'Enabled'
    virtualNetworkType: 'None'
    disableGateway: false
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  scope: resourceGroup(appInsightsSubscriptionId, appInsightsResourceGroupName)
  name: appInsightsName
}

resource appInsightsLogger 'Microsoft.ApiManagement/service/loggers@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-application-insights'
  properties: {
    credentials: {
      instrumentationKey: appInsights.properties.InstrumentationKey
    }
    description: 'KoreNet APIM diagnostics routed to the approved Application Insights resource.'
    isBuffered: true
    loggerType: 'applicationInsights'
    resourceId: appInsights.id
  }
}

resource backendUrl 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-unified-backend-url'
  properties: {
    displayName: 'korenet-unified-backend-url'
    secret: false
    tags: [
      'routing'
      'korenet'
    ]
    value: normalizedBackendUrl
  }
}

resource v13Backend 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-v13-backend-url'
  properties: {
    displayName: 'korenet-v13-backend-url'
    secret: false
    tags: [
      'routing'
      'v13'
    ]
    value: normalizedV13BackendUrl
  }
}

resource dotnetVersion 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-dotnet-runtime-version'
  properties: {
    displayName: 'korenet-dotnet-runtime-version'
    secret: false
    tags: [
      'runtime'
      'dotnet'
    ]
    value: dotnetRuntimeVersion
  }
}

resource pythonVersion 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-python-runtime-version'
  properties: {
    displayName: 'korenet-python-runtime-version'
    secret: false
    tags: [
      'runtime'
      'python'
    ]
    value: pythonRuntimeVersion
  }
}

resource openIdConfiguration 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-openid-configuration-url'
  properties: {
    displayName: 'korenet-openid-configuration-url'
    secret: false
    tags: [
      'authentication'
    ]
    value: openIdConfigurationUrl
  }
}

resource audience 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-jwt-audience'
  properties: {
    displayName: 'korenet-jwt-audience'
    secret: false
    tags: [
      'authentication'
    ]
    value: jwtAudience
  }
}

resource issuer 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-jwt-issuer'
  properties: {
    displayName: 'korenet-jwt-issuer'
    secret: false
    tags: [
      'authentication'
    ]
    value: jwtIssuer
  }
}

resource rateLimitCallCount 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-rate-limit-calls'
  properties: {
    displayName: 'korenet-rate-limit-calls'
    secret: false
    tags: [
      'rate-limit'
    ]
    value: string(rateLimitCalls)
  }
}

resource rateLimitPeriod 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-rate-limit-renewal-period'
  properties: {
    displayName: 'korenet-rate-limit-renewal-period'
    secret: false
    tags: [
      'rate-limit'
    ]
    value: string(rateLimitRenewalPeriod)
  }
}

resource errorRelayUrlValue 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-error-relay-url'
  properties: {
    displayName: 'korenet-error-relay-url'
    secret: false
    tags: [
      'observability'
      'korenet'
    ]
    value: errorRelayUrl
  }
}

resource errorRelayTokenResourceValue 'Microsoft.ApiManagement/service/namedValues@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-error-relay-token-resource'
  properties: {
    displayName: 'korenet-error-relay-token-resource'
    secret: false
    tags: [
      'authentication'
      'observability'
    ]
    value: errorRelayTokenResource
  }
}

resource versionSet 'Microsoft.ApiManagement/service/apiVersionSets@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-unified-api'
  properties: {
    displayName: 'KoreNet Unified API'
    description: 'Version set for the .NET gateway and its FastAPI fallback routes.'
    versioningScheme: 'Segment'
  }
}

resource unifiedApi 'Microsoft.ApiManagement/service/apis@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-unified-${apiVersion}'
  properties: {
    apiRevision: '1'
    apiRevisionDescription: 'Initial APIM front door over the existing .NET/YARP unified gateway.'
    apiType: 'http'
    apiVersion: apiVersion
    apiVersionDescription: 'KoreNet unified API ${apiVersion}'
    apiVersionSetId: versionSet.id
    description: 'Governed APIM front door. .NET controllers resolve first; unmatched routes fall through YARP to FastAPI.'
    displayName: 'KoreNet Unified API ${apiVersion}'
    path: apiPath
    protocols: [
      'https'
    ]
    serviceUrl: normalizedBackendUrl
    subscriptionRequired: false
  }
}

resource wildcardOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01' = [for method in operationMethods: {
  parent: unifiedApi
  name: 'wildcard-${toLower(method)}'
  properties: {
    displayName: 'Wildcard ${method}'
    description: 'Pass-through ${method} operation for the unified .NET/YARP and FastAPI route surface.'
    method: method
    urlTemplate: '/*'
  }
}]

resource apiPolicy 'Microsoft.ApiManagement/service/apis/policies@2024-05-01' = {
  parent: unifiedApi
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: apiPolicyXml
  }
  dependsOn: [
    backendUrl
    dotnetVersion
    pythonVersion
    openIdConfiguration
    audience
    issuer
    rateLimitCallCount
    rateLimitPeriod
    errorRelayUrlValue
    errorRelayTokenResourceValue
    wildcardOperations
  ]
}

resource apiDiagnostic 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01' = {
  parent: unifiedApi
  name: 'applicationinsights'
  properties: {
    alwaysLog: 'allErrors'
    backend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-Gateway-Error'
        ]
      }
    }
    frontend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-API-Version'
          'X-KoreNet-DotNet-Runtime'
          'X-KoreNet-Python-Runtime'
        ]
      }
    }
    httpCorrelationProtocol: 'W3C'
    logClientIp: false
    loggerId: appInsightsLogger.id
    metrics: true
    operationNameFormat: 'Name'
    sampling: {
      percentage: diagnosticSamplingPercentage
      samplingType: 'fixed'
    }
    verbosity: 'information'
  }
}

resource v13Api 'Microsoft.ApiManagement/service/apis@2024-05-01' = {
  parent: apiManagement
  name: 'korenet-v13'
  properties: {
    apiRevision: '1'
    apiRevisionDescription: 'Initial governed APIM surface for the existing v13 API.'
    apiType: 'http'
    description: 'KoreNet v13 bank registry and governed transaction-routing API. It never settles funds directly.'
    displayName: 'KoreNet v13 API'
    path: v13ApiPath
    protocols: [
      'https'
    ]
    serviceUrl: normalizedV13BackendUrl
    subscriptionRequired: false
  }
}

resource v13WildcardOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01' = [for method in operationMethods: {
  parent: v13Api
  name: 'wildcard-${toLower(method)}'
  properties: {
    displayName: 'Wildcard ${method}'
    description: 'Pass-through ${method} operation for the v13 API surface.'
    method: method
    urlTemplate: '/*'
  }
}]

resource v13ApiPolicy 'Microsoft.ApiManagement/service/apis/policies@2024-05-01' = {
  parent: v13Api
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: v13ApiPolicyXml
  }
  dependsOn: [
    v13Backend
    pythonVersion
    openIdConfiguration
    audience
    issuer
    rateLimitCallCount
    rateLimitPeriod
    errorRelayUrlValue
    errorRelayTokenResourceValue
    v13WildcardOperations
  ]
}

resource v13ApiDiagnostic 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01' = {
  parent: v13Api
  name: 'applicationinsights'
  properties: {
    alwaysLog: 'allErrors'
    backend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-Gateway-Error'
        ]
      }
    }
    frontend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-API-Version'
          'X-KoreNet-Python-Runtime'
        ]
      }
    }
    httpCorrelationProtocol: 'W3C'
    logClientIp: false
    loggerId: appInsightsLogger.id
    metrics: true
    operationNameFormat: 'Name'
    sampling: {
      percentage: diagnosticSamplingPercentage
      samplingType: 'fixed'
    }
    verbosity: 'information'
  }
}

resource catalogApis 'Microsoft.ApiManagement/service/apis@2024-05-01' = [for api in ecosystemApis: {
  parent: apiManagement
  name: api.id
  properties: {
    apiRevision: '1'
    apiRevisionDescription: 'Generated from config/fleet/apim-api-catalog.v1.json.'
    apiType: 'http'
    description: 'Catalog-governed ${api.domain} API. State-changing operations remain subject to downstream runbook and PNR controls.'
    displayName: api.displayName
    path: api.path
    protocols: [
      'https'
    ]
    serviceUrl: api.backendUrl
    subscriptionRequired: false
  }
}]

resource catalogOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01' = [for operation in ecosystemOperationMatrix: {
  parent: catalogApis[operation.apiIndex]
  name: 'wildcard-${toLower(operation.method)}'
  properties: {
    displayName: 'Wildcard ${operation.method}'
    description: 'Catalog pass-through ${operation.method} operation.'
    method: operation.method
    urlTemplate: '/*'
  }
}]

resource catalogPolicies 'Microsoft.ApiManagement/service/apis/policies@2024-05-01' = [for (api, apiIndex) in ecosystemApis: {
  parent: catalogApis[apiIndex]
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: ecosystemApiPolicyXml
  }
  dependsOn: [
    openIdConfiguration
    audience
    issuer
    rateLimitCallCount
    rateLimitPeriod
    errorRelayUrlValue
    errorRelayTokenResourceValue
    catalogOperations
  ]
}]

resource catalogDiagnostics 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01' = [for (api, apiIndex) in ecosystemApis: {
  parent: catalogApis[apiIndex]
  name: 'applicationinsights'
  properties: {
    alwaysLog: 'allErrors'
    backend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-Gateway-Error'
        ]
      }
    }
    frontend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-API-Version'
        ]
      }
    }
    httpCorrelationProtocol: 'W3C'
    logClientIp: false
    loggerId: appInsightsLogger.id
    metrics: true
    operationNameFormat: 'Name'
    sampling: {
      percentage: diagnosticSamplingPercentage
      samplingType: 'fixed'
    }
    verbosity: 'information'
  }
}]

var legacyPassThroughPolicyXml = '''
<policies>
  <inbound>
    <base />
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <rewrite-uri template="@(context.Request.Url.Path == &quot;/&quot; ? context.Api.Path : context.Api.Path + context.Request.Url.Path)" copy-unmatched-params="true" />
    <set-header name="Host" exists-action="override">
      <value>api.korenet.cloud</value>
    </set-header>
    <set-header name="X-Forwarded-Host" exists-action="override">
      <value>api.korenet.cloud</value>
    </set-header>
    <set-header name="X-Forwarded-Proto" exists-action="override">
      <value>https</value>
    </set-header>
  </inbound>
  <backend>
    <forward-request timeout="120" />
  </backend>
  <outbound>
    <base />
    <set-header name="X-KoreNet-API-Version" exists-action="override">
      <value>legacy-passthrough</value>
    </set-header>
    <set-header name="X-KoreNet-Python-Runtime" exists-action="override">
      <value>{{korenet-python-runtime-version}}</value>
    </set-header>
  </outbound>
  <on-error>
    <set-header name="X-Correlation-Id" exists-action="skip">
      <value>@(Guid.NewGuid().ToString())</value>
    </set-header>
    <set-header name="X-KoreNet-Gateway-Error" exists-action="override">
      <value>true</value>
    </set-header>
    <send-request response-variable-name="gatewayErrorRelayResponse">
      <set-url>{{korenet-error-relay-url}}</set-url>
      <set-method>POST</set-method>
      <set-header name="Content-Type" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-header name="Accept" exists-action="override">
        <value>application/json</value>
      </set-header>
      <set-body>@{
        var lastError = context.LastError;
        var relayPayload = new Newtonsoft.Json.Linq.JObject();
        relayPayload["correlationId"] = context.RequestId.ToString();
        relayPayload["timestampUtc"] = DateTime.UtcNow.ToString("o");
        relayPayload["source"] = "apim";
        relayPayload["apiId"] = context.Api != null ? context.Api.Id : null;
        relayPayload["operationId"] = context.Operation != null ? context.Operation.Id : null;
        relayPayload["productId"] = context.Product != null ? context.Product.Id : null;
        relayPayload["statusCode"] = context.Response != null ? context.Response.StatusCode.ToString() : null;
        if (lastError != null)
        {
          var errorDetail = new Newtonsoft.Json.Linq.JObject();
          errorDetail["source"] = lastError.Source;
          errorDetail["reason"] = lastError.Reason;
          errorDetail["message"] = lastError.Message;
          errorDetail["scope"] = lastError.Scope;
          relayPayload["lastError"] = errorDetail;
        }
        return relayPayload.ToString(Newtonsoft.Json.Formatting.None);
      }</set-body>
      <authentication-managed-identity resource="{{korenet-error-relay-token-resource}}" />
    </send-request>
  </on-error>
</policies>
'''

var partnerPassThroughBackendUrl = 'https://korenet-apim.azure-api.net'

var partnerPassThroughApis = [
  {
    id: 'partner-settlement-boundary'
    path: 'settlement'
    displayName: 'Settlement Boundary (partner pass-through to korenet-apim)'
  }
  {
    id: 'partner-sbc-connectivity'
    path: 'sbc-connectivity'
    displayName: 'Bank Gateway — KoreNet-Sovereign-Bank-Connectivity (partner pass-through to korenet-apim)'
  }
  {
    id: 'partner-echo'
    path: 'echo'
    displayName: 'Echo API (partner pass-through to korenet-apim)'
  }
]

var partnerOperationMatrix = [for i in range(0, length(partnerPassThroughApis) * length(operationMethods)): {
  apiIndex: i / length(operationMethods)
  method: operationMethods[i % length(operationMethods)]
}]

resource partnerApis 'Microsoft.ApiManagement/service/apis@2024-05-01' = [for api in partnerPassThroughApis: {
  parent: apiManagement
  name: api.id
  properties: {
    apiRevision: '1'
    apiRevisionDescription: 'M02 Phase 4 partner pass-through: proxies to korenet-apim so partner Ocp-Apim-Subscription-Key values, fleet JWT and LICK enforcement remain unchanged until native partner re-keying.'
    apiType: 'http'
    description: 'Partner-facing pass-through to korenet-apim during the M02 gateway.korenet.cloud cutover.'
    displayName: api.displayName
    path: api.path
    protocols: [
      'https'
    ]
    serviceUrl: partnerPassThroughBackendUrl
    subscriptionRequired: false
  }
}]

resource partnerOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01' = [for operation in partnerOperationMatrix: {
  parent: partnerApis[operation.apiIndex]
  name: 'wildcard-${toLower(operation.method)}'
  properties: {
    displayName: 'Wildcard ${operation.method}'
    description: 'Partner pass-through ${operation.method} operation.'
    method: operation.method
    urlTemplate: '/*'
  }
}]

resource partnerPolicies 'Microsoft.ApiManagement/service/apis/policies@2024-05-01' = [for (api, apiIndex) in partnerPassThroughApis: {
  parent: partnerApis[apiIndex]
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: partnerPassThroughPolicyXml
  }
  dependsOn: [
    pythonVersion
    errorRelayUrlValue
    errorRelayTokenResourceValue
    partnerOperations
  ]
}]

resource partnerDiagnostics 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01' = [for (api, apiIndex) in partnerPassThroughApis: {
  parent: partnerApis[apiIndex]
  name: 'applicationinsights'
  properties: {
    alwaysLog: 'allErrors'
    backend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-Gateway-Error'
        ]
      }
    }
    frontend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-API-Version'
        ]
      }
    }
    httpCorrelationProtocol: 'W3C'
    logClientIp: false
    loggerId: appInsightsLogger.id
    metrics: true
    operationNameFormat: 'Name'
    sampling: {
      percentage: diagnosticSamplingPercentage
      samplingType: 'fixed'
    }
    verbosity: 'information'
  }
}]

var legacyPassThroughApis = [
  {
    id: 'api-legacy'
    path: 'api'
    displayName: 'Legacy api.korenet.cloud surface (/api/* pass-through to api-origin)'
  }
  {
    id: 'api-health'
    path: 'health'
    displayName: 'Legacy health probes (/health, /health/live, /health/ready)'
  }
  {
    id: 'api-swagger'
    path: 'swagger'
    displayName: 'Legacy Swagger UI (/swagger*)'
  }
  {
    id: 'api-agent-config'
    path: 'agent-config.html'
    displayName: 'Agent config dashboard page'
  }
  {
    id: 'api-cards-dashboard'
    path: 'cards-dashboard.html'
    displayName: 'Cards dashboard page'
  }
  {
    id: 'api-eventbus-dashboard'
    path: 'eventbus-dashboard.html'
    displayName: 'EventBus dashboard page'
  }
  {
    id: 'api-overdrafts-dashboard'
    path: 'overdrafts-dashboard.html'
    displayName: 'Overdrafts dashboard page'
  }
  {
    id: 'api-payment-seal'
    path: 'payment-omega777-fnb-seal-r221'
    displayName: 'Omega777 FNB seal verification route'
  }
]

var legacyOperationMatrix = [for i in range(0, length(legacyPassThroughApis) * length(operationMethods)): {
  apiIndex: i / length(operationMethods)
  method: operationMethods[i % length(operationMethods)]
}]

resource legacyApis 'Microsoft.ApiManagement/service/apis@2024-05-01' = [for api in legacyPassThroughApis: {
  parent: apiManagement
  name: api.id
  properties: {
    apiRevision: '1'
    apiRevisionDescription: 'M02 Phase 5: preserves the api.korenet.cloud path surface on APIM during DNS cutover. Authentication remains enforced by the origin (korenet-api), matching pre-APIM behavior.'
    apiType: 'http'
    description: 'Legacy api.korenet.cloud pass-through to api-origin.korenet.cloud.'
    displayName: api.displayName
    path: api.path
    protocols: [
      'https'
    ]
    serviceUrl: 'https://api-origin.korenet.cloud'
    subscriptionRequired: false
  }
}]

resource legacyOperations 'Microsoft.ApiManagement/service/apis/operations@2024-05-01' = [for operation in legacyOperationMatrix: {
  parent: legacyApis[operation.apiIndex]
  name: 'wildcard-${toLower(operation.method)}'
  properties: {
    displayName: 'Wildcard ${operation.method}'
    description: 'Legacy pass-through ${operation.method} operation.'
    method: operation.method
    urlTemplate: '/*'
  }
}]

resource legacyPolicies 'Microsoft.ApiManagement/service/apis/policies@2024-05-01' = [for (api, apiIndex) in legacyPassThroughApis: {
  parent: legacyApis[apiIndex]
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: legacyPassThroughPolicyXml
  }
  dependsOn: [
    pythonVersion
    errorRelayUrlValue
    errorRelayTokenResourceValue
    legacyOperations
  ]
}]

resource legacyDiagnostics 'Microsoft.ApiManagement/service/apis/diagnostics@2024-05-01' = [for (api, apiIndex) in legacyPassThroughApis: {
  parent: legacyApis[apiIndex]
  name: 'applicationinsights'
  properties: {
    alwaysLog: 'allErrors'
    backend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-Gateway-Error'
        ]
      }
    }
    frontend: {
      request: {
        headers: [
          'X-Correlation-Id'
        ]
      }
      response: {
        headers: [
          'X-Correlation-Id'
          'X-KoreNet-API-Version'
        ]
      }
    }
    httpCorrelationProtocol: 'W3C'
    logClientIp: false
    loggerId: appInsightsLogger.id
    metrics: true
    operationNameFormat: 'Name'
    sampling: {
      percentage: diagnosticSamplingPercentage
      samplingType: 'fixed'
    }
    verbosity: 'information'
  }
}]

output apiManagementResourceId string = apiManagement.id
output gatewayUrl string = apiManagement.properties.gatewayUrl
output partnerPassThroughApiCount int = length(partnerPassThroughApis)
output legacyPassThroughApiCount int = length(legacyPassThroughApis)
output versionedApiPath string = '/${apiPath}/${apiVersion}'
output v13ApiPathOutput string = '/${v13ApiPath}'
output catalogApiCount int = length(ecosystemCatalog.apis)
output principalId string = apiManagement.identity.principalId
output diagnosticsResourceId string = appInsights.id
