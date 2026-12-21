# Publishes pnr.go_live.armed via Azure Service Bus SDK (data plane).
# Uses existing korenet.events queue when dedicated pnr.* queues are not yet provisioned.
param(
    [string]$ConnectionString = $env:SERVICEBUS_CONNECTION_STRING,
    [string]$QueueName = "pnr.go_live.armed",
    [string]$AttestationPath = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ConnectionString)) {
    $ConnectionString = az servicebus namespace authorization-rule keys list `
        --resource-group korenetprod --namespace-name korenet-servicebus-premium `
        --name RootManageSharedAccessKey --query primaryConnectionString -o tsv
}

$repoRoot = Split-Path $PSScriptRoot -Parent
if (-not $AttestationPath) {
    $latest = Get-ChildItem (Join-Path $repoRoot "artifacts\pnr_go_live\PNR_GO_LIVE_ARMED_*.json") |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) { throw "No attestation artifact found. Run arm-pnr-go-live.ps1 first." }
    $AttestationPath = $latest.FullName
}

$attestation = Get-Content $AttestationPath -Raw | ConvertFrom-Json
$messageId = $attestation.armingId

$body = @{
    MessageId = $messageId
    EventType = "pnr.go_live.armed"
    CorrelationId = $attestation.correlationId
    CausationId = $attestation.causationId
    TenantId = $attestation.tenantId
    Payload = $attestation
    EmittedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
    RoutingHint = "pnr.go_live.armed"
} | ConvertTo-Json -Depth 10 -Compress

$proj = Join-Path $env:TEMP "PnrSbPublish"
New-Item -ItemType Directory -Force -Path $proj | Out-Null
@'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Azure.Messaging.ServiceBus" Version="7.18.2" />
  </ItemGroup>
</Project>
'@ | Set-Content (Join-Path $proj "PnrSbPublish.csproj")

$prog = @'
using Azure.Messaging.ServiceBus;

var conn = Environment.GetEnvironmentVariable("SB_CONN")!;
var queue = Environment.GetEnvironmentVariable("SB_QUEUE")!;
var body = Environment.GetEnvironmentVariable("SB_BODY")!;
var subject = Environment.GetEnvironmentVariable("SB_SUBJECT")!;

await using var client = new ServiceBusClient(conn);
await using var sender = client.CreateSender(queue);
var msg = new ServiceBusMessage(body)
{
    Subject = subject,
    ContentType = "application/json",
    MessageId = Environment.GetEnvironmentVariable("SB_MSGID")!
};
msg.ApplicationProperties["eventType"] = "pnr.go_live.armed";
msg.ApplicationProperties["correlationId"] = Environment.GetEnvironmentVariable("SB_CORR")!;
msg.ApplicationProperties["causationId"] = Environment.GetEnvironmentVariable("SB_CAUS")!;
msg.ApplicationProperties["tenantId"] = Environment.GetEnvironmentVariable("SB_TENANT")!;
await sender.SendMessageAsync(msg);
Console.WriteLine($"Published to queue={queue} subject={subject} messageId={msg.MessageId}");
'@
Set-Content (Join-Path $proj "Program.cs") $prog

$env:SB_CONN = $ConnectionString
$env:SB_QUEUE = $QueueName
$env:SB_BODY = $body
$env:SB_SUBJECT = "pnr.go_live.armed"
$env:SB_MSGID = $messageId
$env:SB_CORR = $attestation.correlationId
$env:SB_CAUS = $attestation.causationId
$env:SB_TENANT = $attestation.tenantId

Push-Location $proj
dotnet run -v q
Pop-Location

Write-Host "PNR go-live event published to $QueueName (routing: pnr.go_live.armed)"
