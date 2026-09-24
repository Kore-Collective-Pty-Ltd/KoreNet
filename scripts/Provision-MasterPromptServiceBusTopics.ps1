#Requires -Version 7.0
<#
.SYNOPSIS
  Create master-prompt Service Bus topics on korenet-servicebus via the Admin SDK.
  Uses namespace SAS (not ARM) to avoid Azure MFA policy on entity create.
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'korenet-servicebus',
    [string]$ResourceGroup = 'korenetprod',
    [string]$ConnectionString = $env:SERVICEBUS_CONNECTION_STRING
)

$ErrorActionPreference = 'Stop'

$topics = @(
    'korenet.authority.invalidated',
    'korenet.authority.registered',
    'korenet.authority.systems-bound',
    'korenet.ledger.convergence-completed',
    'korenet.notifications.completed',
    'korenet.organogram.distributed',
    'korenet.golive-notice.issued',
    'korenet.sentinel-enforcement.completed',
    'korenet.sentinel.trigger-detected',
    'korenet.sentinel.escalated',
    'korenet.master-prompt.completed',
    'korenet.legacy-authority.revoked',
    'korenet.single-source-of-truth.promoted'
)

if ([string]::IsNullOrWhiteSpace($ConnectionString)) {
    $secretB64 = kubectl get secret korenet-secrets -n default -o jsonpath='{.data.azure-servicebus-connection-string}' 2>$null
    if (-not [string]::IsNullOrWhiteSpace($secretB64)) {
        $ConnectionString = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($secretB64))
    }
}

if ([string]::IsNullOrWhiteSpace($ConnectionString)) {
    $ConnectionString = az servicebus namespace authorization-rule keys list `
        --resource-group $ResourceGroup `
        --namespace-name $Namespace `
        --name RootManageSharedAccessKey `
        --query primaryConnectionString -o tsv 2>$null
}

if ([string]::IsNullOrWhiteSpace($ConnectionString)) {
    throw 'Could not resolve Service Bus connection string (set SERVICEBUS_CONNECTION_STRING or ensure korenet-secrets / az keys access).'
}

$proj = Join-Path $env:TEMP 'KorenetMasterPromptTopicAdmin'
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
'@ | Set-Content (Join-Path $proj 'KorenetMasterPromptTopicAdmin.csproj')

@'
using Azure;
using Azure.Messaging.ServiceBus;
using Azure.Messaging.ServiceBus.Administration;

var conn = Environment.GetEnvironmentVariable("SB_CONN")!;
var topics = Environment.GetEnvironmentVariable("SB_TOPICS")!
    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

var admin = new ServiceBusAdministrationClient(conn);
var created = 0;
var existing = 0;

foreach (var topicName in topics)
{
    if (await admin.TopicExistsAsync(topicName))
    {
        Console.WriteLine($"EXISTS {topicName}");
        existing++;
        continue;
    }

    try
    {
        await admin.CreateTopicAsync(new CreateTopicOptions(topicName)
        {
            DefaultMessageTimeToLive = TimeSpan.FromDays(14),
            RequiresDuplicateDetection = true,
            DuplicateDetectionHistoryTimeWindow = TimeSpan.FromMinutes(10),
            MaxSizeInMegabytes = 1024,
            SupportOrdering = true
        });
        Console.WriteLine($"CREATED {topicName}");
        created++;
    }
    catch (Exception ex) when (
        ex is RequestFailedException { Status: 409 }
        || ex is ServiceBusException { Reason: ServiceBusFailureReason.MessagingEntityAlreadyExists }
        || ex.InnerException is RequestFailedException { Status: 409 })
    {
        Console.WriteLine($"EXISTS {topicName} (conflict)");
        existing++;
    }
}

Console.WriteLine($"Done. created={created} existing={existing} total={topics.Length}");
'@ | Set-Content (Join-Path $proj 'Program.cs')

Remove-Item -Recurse -Force (Join-Path $proj 'bin'), (Join-Path $proj 'obj') -ErrorAction SilentlyContinue

$env:SB_CONN = $ConnectionString
$env:SB_TOPICS = ($topics -join ',')
Push-Location $proj
try {
    dotnet run -v q
    if ($LASTEXITCODE -ne 0) { throw "dotnet run failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
    Remove-Item Env:SB_CONN -ErrorAction SilentlyContinue
    Remove-Item Env:SB_TOPICS -ErrorAction SilentlyContinue
}

Write-Host 'Verifying topics via az...'
foreach ($t in $topics) {
    $show = az servicebus topic show --namespace-name $Namespace --resource-group $ResourceGroup --name $t -o tsv --query name 2>$null
    if ($LASTEXITCODE -eq 0) { Write-Host "OK $t" } else { Write-Host "FAIL $t" }
}
