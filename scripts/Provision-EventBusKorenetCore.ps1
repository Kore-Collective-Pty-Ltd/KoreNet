#Requires -Version 7.0
<#
.SYNOPSIS
  Create korenet-events topic, teams-integration subscription, and teams-cases queue via Service Bus SDK.
  Uses namespace SAS key (avoids Azure ARM MFA policy on entity create).
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'korenet-servicebus',
    [string]$ResourceGroup = 'korenetprod'
)

$ErrorActionPreference = 'Stop'

$conn = $env:SERVICEBUS_CONNECTION_STRING
if ([string]::IsNullOrWhiteSpace($conn)) {
    $conn = az servicebus namespace authorization-rule keys list `
        --resource-group $ResourceGroup `
        --namespace-name $Namespace `
        --name RootManageSharedAccessKey `
        --query primaryConnectionString -o tsv
}
if ([string]::IsNullOrWhiteSpace($conn)) { throw 'Could not resolve Service Bus connection string' }

$proj = Join-Path $env:TEMP 'KorenetEventBusAdmin'
New-Item -ItemType Directory -Force -Path $proj | Out-Null
@'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Azure.Messaging.ServiceBus" Version="7.18.2" />
  </ItemGroup>
</Project>
'@ | Set-Content (Join-Path $proj 'KorenetEventBusAdmin.csproj')

@'
using Azure.Messaging.ServiceBus.Administration;

var conn = Environment.GetEnvironmentVariable("SB_CONN")!;
var admin = new ServiceBusAdministrationClient(conn);

const string topicName = "korenet-events";
const string subName = "teams-integration";
const string queueName = "teams-cases";

if (!await admin.TopicExistsAsync(topicName))
{
    await admin.CreateTopicAsync(new CreateTopicOptions(topicName)
    {
        DefaultMessageTimeToLive = TimeSpan.FromDays(14),
        RequiresDuplicateDetection = false,
        MaxSizeInMegabytes = 1024,
        SupportOrdering = true
    });
    Console.WriteLine($"Created topic: {topicName}");
}
else
{
    Console.WriteLine($"Exists topic: {topicName}");
}

if (!await admin.SubscriptionExistsAsync(topicName, subName))
{
    await admin.CreateSubscriptionAsync(new CreateSubscriptionOptions(topicName, subName)
    {
        DefaultMessageTimeToLive = TimeSpan.FromDays(14),
        MaxDeliveryCount = 10,
        LockDuration = TimeSpan.FromMinutes(5)
    });
    Console.WriteLine($"Created subscription: {topicName}/{subName}");
}
else
{
    Console.WriteLine($"Exists subscription: {topicName}/{subName}");
}

if (!await admin.QueueExistsAsync(queueName))
{
    await admin.CreateQueueAsync(new CreateQueueOptions(queueName)
    {
        DefaultMessageTimeToLive = TimeSpan.FromDays(14),
        MaxDeliveryCount = 10,
        LockDuration = TimeSpan.FromMinutes(5)
    });
    Console.WriteLine($"Created queue: {queueName}");
}
else
{
    Console.WriteLine($"Exists queue: {queueName}");
}

Console.WriteLine("EventBus core provisioning complete.");
'@ | Set-Content (Join-Path $proj 'Program.cs')

$env:SB_CONN = $conn
Push-Location $proj
try {
    dotnet run -v q
    if ($LASTEXITCODE -ne 0) { throw "dotnet run failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
