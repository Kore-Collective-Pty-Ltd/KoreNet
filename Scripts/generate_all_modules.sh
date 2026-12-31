#!/bin/bash

REPO_ROOT="${KORENET_REPO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." 2>/dev/null && pwd || echo .)}"
set -e


VERSION="7.7.7"
REGISTRY="korenetsacr.azurecr.io"

echo "======================================================================"
echo "KoreNet Enterprise Module Generator v${VERSION}"
echo "======================================================================"

declare -A MODULES=(
    ["KoreVault"]="financial"
    ["KoreVaultDAO"]="financial"
    ["KoreSettlement"]="financial"
    ["Treasury"]="financial"
    ["KorePay"]="financial"
    ["PaymentReconciliation"]="financial"
    ["KCSA"]="financial"
    ["UCC"]="financial"
    ["Escrow"]="financial"
    ["LICK"]="financial"
    ["CardProcessor"]="financial"
    ["CardTokenVault"]="financial"
    ["LiquidityCard"]="financial"
    ["OnOffRamp"]="financial"
    ["FX"]="financial"
    ["UFG"]="financial"
    ["ULL"]="financial"

    ["KoreMesh"]="infrastructure"
    ["KoreLedger"]="infrastructure"
    ["KoreRouter"]="infrastructure"
    ["KoreTunnel"]="infrastructure"
    ["KoreGuard"]="infrastructure"
    ["KoreID"]="infrastructure"
    ["KoreValues"]="infrastructure"
    ["KorePulse"]="infrastructure"
    ["KoreDoctor"]="infrastructure"
    ["KoreNation"]="infrastructure"

    ["BitcoinService"]="blockchain"
    ["BlockchainMonitor"]="blockchain"
    ["KoreBridge"]="blockchain"
    ["KoreOracle"]="blockchain"
    ["Stablecoin"]="blockchain"
    ["Tokenization"]="blockchain"
    ["CryptoHostService"]="blockchain"

    ["Enterprise.Orchestration"]="orchestration"

    ["Sentinel.Persona"]="ai-persona"
    ["SniffSniff"]="ai-persona"
    ["Hummingbird"]="ai-persona"

    ["KoreAI.Integration"]="ai-integration"
    ["DevinAI.Integration"]="ai-integration"
    ["NvidiaAIFoundry.Integration"]="ai-integration"

    ["MicrosoftFabric.Integration"]="cloud-integration"
    ["AzureEventGrid.Integration"]="cloud-integration"
    ["SignalR.Integration"]="cloud-integration"

    ["Morrison"]="remainder"
)

create_module() {
    local module=$1
    local category=$2
    local module_dir="${module}.Module"
    local module_name=$(echo $module | tr '[:upper:]' '[:lower:]' | sed 's/\./-/g')

    echo "Creating module: $module_dir (category: $category)"

    mkdir -p "$module_dir/Services"
    mkdir -p "$module_dir/Protos"
    mkdir -p "$module_dir/Models"
    mkdir -p "$module_dir/Controllers"

    cat > "$module_dir/${module}.Module.csproj" <<EOF
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net9.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <RootNamespace>${module}.Module</RootNamespace>
  </PropertyGroup>

  <ItemGroup>
    <PackageReference Include="Grpc.AspNetCore" Version="2.67.0" />
    <PackageReference Include="Microsoft.AspNetCore.OpenApi" Version="9.0.0" />
    <PackageReference Include="Swashbuckle.AspNetCore" Version="7.2.0" />
    <PackageReference Include="Azure.Identity" Version="1.13.1" />
    <PackageReference Include="Azure.Security.KeyVault.Secrets" Version="4.8.0" />
    <PackageReference Include="OpenTelemetry.Exporter.OpenTelemetryProtocol" Version="1.10.0" />
    <PackageReference Include="OpenTelemetry.Extensions.Hosting" Version="1.10.0" />
    <PackageReference Include="OpenTelemetry.Instrumentation.AspNetCore" Version="1.10.0" />
  </ItemGroup>

  <ItemGroup>
    <ProjectReference Include="../Common.Fabric/Common.Fabric.csproj" />
  </ItemGroup>

  <ItemGroup>
    <Protobuf Include="Protos/*.proto" GrpcServices="Server" />
  </ItemGroup>
</Project>
EOF

    cat > "$module_dir/Program.cs" <<EOF
using ${module}.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add module services
builder.Services.AddScoped<I${module}Service, ${module}Service>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<${module}GrpcService>();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "${module}", version = "${VERSION}" }));

app.Run();
EOF

    cat > "$module_dir/Services/I${module}Service.cs" <<EOF
namespace ${module}.Module.Services;

public interface I${module}Service
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
}

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);
EOF

    cat > "$module_dir/Services/${module}Service.cs" <<EOF
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace ${module}.Module.Services;

public class ${module}Service : I${module}Service
{
    private readonly ILogger<${module}Service> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public ${module}Service(
        ILogger<${module}Service> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("${module}.ProcessAsync", new { request.Operation }, LogLevel.Information);

        try
        {
            // Process operation
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "$category",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("${module}.Operation", new { request.Operation, Success = true });

            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("${module}.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "${VERSION}", DateTime.UtcNow));
    }
}
EOF

    cat > "$module_dir/Services/${module}GrpcService.cs" <<EOF
using Grpc.Core;

namespace ${module}.Module.Services;

public class ${module}GrpcService : ${module}Service.${module}ServiceBase
{
    private readonly I${module}Service _service;

    public ${module}GrpcService(I${module}Service service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }
}
EOF

    cat > "$module_dir/Protos/${module_name}.proto" <<EOF
syntax = "proto3";

option csharp_namespace = "${module}.Module";

package ${module_name};

service ${module}Service {
  rpc GetHealth (HealthRequest) returns (HealthResponse);
}

message HealthRequest {}

message HealthResponse {
  bool is_healthy = 1;
  string version = 2;
  string timestamp = 3;
}
EOF

    cat > "$module_dir/Dockerfile" <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["${module_dir}/${module}.Module.csproj", "${module_dir}/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "${module_dir}/${module}.Module.csproj"
COPY . .
WORKDIR "/src/${module_dir}"
RUN dotnet build "${module}.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "${module}.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=$category
ENTRYPOINT ["dotnet", "${module}.Module.dll"]
EOF

    create_helm_chart "$module" "$module_name" "$category"

    echo "✓ Module $module created successfully"
}

create_helm_chart() {
    local module=$1
    local module_name=$2
    local category=$3
    local chart_dir="Infrastructure/helm/korenet-umbrella/charts/$module_name"

    mkdir -p "$chart_dir/templates"

    cat > "$chart_dir/Chart.yaml" <<EOF
apiVersion: v2
name: $module_name
description: $module Module - Military-Grade Enterprise Integration
type: application
version: $VERSION
appVersion: "$VERSION"
category: $category
EOF

    cat > "$chart_dir/values.yaml" <<EOF
enabled: true
replicaCount: 1

image:
  repository: $REGISTRY/$module_name
  tag: "$VERSION"
  pullPolicy: Always

service:
  type: ClusterIP
  http:
    port: 80
    targetPort: 8080
  grpc:
    port: 50051
    targetPort: 50051

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
  hosts:
    - host: $module_name.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - $module_name.korenet.cloud

env:
  - name: ASPNETCORE_ENVIRONMENT
    value: "Production"
  - name: ORCHESTRATION_LEVEL
    value: "Military"
  - name: CATEGORY
    value: "$category"
  - name: SENTINEL_ENABLED
    value: "true"
  - name: SNIFFSNIFF_ENABLED
    value: "true"
  - name: HUMMINGBIRD_ENABLED
    value: "true"
  - name: KOREAI_ENABLED
    value: "true"
  - name: DEVINAI_ENABLED
    value: "true"
  - name: MICROSOFT_FABRIC_ENABLED
    value: "true"
  - name: EVENTGRID_ENABLED
    value: "true"
  - name: SIGNALR_ENABLED
    value: "true"
  - name: NVIDIA_FOUNDRY_PROJECT
    value: "nvidia"

resources:
  limits:
    cpu: 1000m
    memory: 1Gi
  requests:
    cpu: 100m
    memory: 256Mi
EOF

    cat > "$chart_dir/templates/deployment.yaml" <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
    orchestration: military
    category: {{ .Values.category | default "general" }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      {{- include "chart.selectorLabels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "chart.selectorLabels" . | nindent 8 }}
        orchestration: military
        personas: enabled
    spec:
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: http
          containerPort: 8080
          protocol: TCP
        - name: grpc
          containerPort: 50051
          protocol: TCP
        env:
          {{- toYaml .Values.env | nindent 10 }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        livenessProbe:
          httpGet:
            path: /health
            port: http
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: http
          initialDelaySeconds: 5
          periodSeconds: 5
EOF

    cat > "$chart_dir/templates/service.yaml" <<'EOF'
apiVersion: v1
kind: Service
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
  - port: {{ .Values.service.http.port }}
    targetPort: http
    protocol: TCP
    name: http
  - port: {{ .Values.service.grpc.port }}
    targetPort: grpc
    protocol: TCP
    name: grpc
  selector:
    {{- include "chart.selectorLabels" . | nindent 4 }}
EOF

    cat > "$chart_dir/templates/ingress.yaml" <<'EOF'
{{- if .Values.ingress.enabled -}}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
  {{- with .Values.ingress.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
spec:
  ingressClassName: {{ .Values.ingress.className }}
  {{- if .Values.ingress.tls }}
  tls:
    {{- range .Values.ingress.tls }}
    - hosts:
        {{- range .hosts }}
        - {{ . | quote }}
        {{- end }}
      secretName: {{ .secretName }}
    {{- end }}
  {{- end }}
  rules:
    {{- range .Values.ingress.hosts }}
    - host: {{ .host | quote }}
      http:
        paths:
          {{- range .paths }}
          - path: {{ .path }}
            pathType: {{ .pathType }}
            backend:
              service:
                name: {{ include "chart.fullname" $ }}
                port:
                  number: {{ $.Values.service.http.port }}
          {{- end }}
    {{- end }}
{{- end }}
EOF

    cat > "$chart_dir/templates/_helpers.tpl" <<'EOF'
{{- define "chart.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chart.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- printf "%s" $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}

{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.name" . }}
{{ include "chart.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
EOF
}

echo "Generating all modules..."
for module in "${!MODULES[@]}"; do
    category="${MODULES[$module]}"
    create_module "$module" "$category"
done

echo ""
echo "======================================================================"
echo "✓ All modules generated successfully!"
echo "======================================================================"
echo "Next steps:"
echo "1. Build all images: cd "$REPO_ROOT" && find . -name 'Dockerfile' -exec dirname {} \; | xargs -P 20 -I {} docker build -t $REGISTRY/{}:$VERSION {}"
echo "2. Push all images: docker images $REGISTRY --format '{{.Repository}}:{{.Tag}}' | xargs -P 20 -I {} docker push {}"
echo "3. Deploy with Helm: helm upgrade --install korenet-enterprise ./Infrastructure/helm/korenet-umbrella"
echo "======================================================================"
