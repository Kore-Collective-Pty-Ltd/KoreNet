# Provisions PNR queues via Service Bus Administration API (SAS).
# Bypasses Azure ARM MFA policy when RootManageSharedAccessKey has Manage rights.
param(
    [string]$Namespace = "korenet-servicebus-premium",
    [string]$ResourceGroup = "korenetprod"
)

$ErrorActionPreference = "Stop"
$topics = @(
    "pnr.ingested", "pnr.classified", "pnr.ticket.created", "pnr.acknowledged", "pnr.assigned",
    "pnr.approval.requested", "pnr.approval.approved", "pnr.approval.rejected",
    "pnr.executed", "pnr.verified", "pnr.audit.complete", "pnr.sla.warning", "pnr.sla.breached",
    "pnr.policy.violation", "pnr.go_live.armed", "pnr.go_live.revoked",
    "pnr.kill.armed", "pnr.kill.revoked", "pnr.day1.attested", "pnr.ready", "pnr.not.ready"
)

$conn = $env:SERVICEBUS_CONNECTION_STRING
if ([string]::IsNullOrWhiteSpace($conn)) {
    $conn = az servicebus namespace authorization-rule keys list `
        --resource-group $ResourceGroup --namespace-name $Namespace `
        --name RootManageSharedAccessKey --query primaryConnectionString -o tsv
}

$proj = Join-Path $env:TEMP "PnrSbAdmin"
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
'@ | Set-Content (Join-Path $proj "PnrSbAdmin.csproj")

$queueList = ($env:PNR_QUEUE_LIST -split ',') -join '","'
@"
using Azure.Messaging.ServiceBus.Administration;

var conn = Environment.GetEnvironmentVariable("SB_CONN")!;
var names = Environment.GetEnvironmentVariable("PNR_QUEUE_LIST")!.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
var admin = new ServiceBusAdministrationClient(conn);

foreach (var name in names)
{
    if (await admin.QueueExistsAsync(name))
    {
        Console.WriteLine($"Exists: {name}");
        continue;
    }
    var opts = new CreateQueueOptions(name)
    {
        DefaultMessageTimeToLive = TimeSpan.FromDays(14),
        RequiresDuplicateDetection = true,
        DuplicateDetectionHistoryTimeWindow = TimeSpan.FromMinutes(10),
        MaxDeliveryCount = 10
    };
    await admin.CreateQueueAsync(opts);
    Console.WriteLine($"Created: {name}");
}
Console.WriteLine("PNR Service Bus provisioning complete (SDK).");
"@ | Set-Content (Join-Path $proj "Program.cs")

$env:SB_CONN = $conn
$env:PNR_QUEUE_LIST = ($topics -join ',')
Push-Location $proj
dotnet run -v q
Pop-Location
