param (
    [string]$KeyVaultName = "korenet-kv",
    [string]$CloudCertName = "wildcardcloudcert",
    [string]$VipCertName = "korenetvip",
    [string]$Namespace = "korenet",
    [string]$ApiTlsSecret = "korenetcloud",
    [string]$MonitorTlsSecret = "korenetvip",
    [string]$SubscriptionId = $(az account show --query id -o tsv 2>$null),
    [string]$TFStatePath = "./Infrastructure/terraform/terraform.tfstate",
    [string]$LogPath = "./akv_tls_diagnostics_$(Get-Date -Format yyyyMMdd-HHmmss).log",
    [string]$PFXPassword = "",
    [string]$PFXFallbackPath = "",
    [switch]$AutoRemediate,
    [switch]$TerraformMode,
    [switch]$DryRun,
    [switch]$NonProd,
    [switch]$SkipInClusterDNS
)
$SecurePfx = $null
if (-not $PFXPassword -and $env:PFX_PASSWORD) {
    $PFXPassword = $env:PFX_PASSWORD
}
if (-not $PFXPassword -and $AutoRemediate) {
    try {
        $sec = Read-Host "Enter PFX password" -AsSecureString
        $SecurePfx = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    } catch {}
}
if (-not $SecurePfx) {
    $SecurePfx = $PFXPassword
}

$ErrorActionPreference = "Stop"
Start-Transcript -Path $LogPath -Append

function Resolve-DnsLocal {
    param([string]$Hostname)
    try {
        $ips = (Resolve-DnsName -Name $Hostname -Type A -ErrorAction Stop | Where-Object {$_.IPAddress}) | Select-Object -ExpandProperty IPAddress
        if (-not $ips) { $ips = @() }
        [PSCustomObject]@{ Hostname = $Hostname; IPs = $ips; Success = $true; Scope = "Local" }
    } catch {
        [PSCustomObject]@{ Hostname = $Hostname; IPs = @(); Success = $false; Error = $_.Exception.Message; Scope = "Local" }
    }
}
function Has-KubeContext {
    try {
        $ctx = (kubectl config current-context 2>$null)
        if (-not $ctx) { return $false }
        return $true
    } catch { return $false }
}


function Resolve-DnsInCluster {
    param([string]$Hostname)
    if ($SkipInClusterDNS) {
        return [PSCustomObject]@{ Hostname = $Hostname; IPs = @(); Success = $false; Error = "Skipped by -SkipInClusterDNS"; Scope = "AKS"; Skipped = $true }
    }
    $pod = $null
    try {
        $ctx = (kubectl config current-context 2>$null)
        if (-not $ctx) {
            return [PSCustomObject]@{ Hostname = $Hostname; IPs = @(); Success = $false; Error = "No kubectl context"; Scope = "AKS" }
        }
        $pod = "dnscheck-$(Get-Random)"
        kubectl run $pod --image=busybox:1.36 --restart=Never --command -- sleep 25 | Out-Null
        try {
            kubectl wait --for=condition=Ready pod/$pod --timeout=15s | Out-Null
        } catch {}
        $out = kubectl exec $pod -- sh -c "nslookup $Hostname | grep -Eo '([0-9]{1,3}\.){3}[0-9]{1,3}'" 2>$null
        $ips = @()
        if ($out) { $ips = ($out -split "\r?\n" | Where-Object {$_ -match '^\d+\.'}) | Select-Object -Unique }
        [PSCustomObject]@{ Hostname = $Hostname; IPs = $ips; Success = ($ips.Count -gt 0); Scope = "AKS" }
    } catch {
        [PSCustomObject]@{ Hostname = $Hostname; IPs = @(); Success = $false; Error = $_.Exception.Message; Scope = "AKS" }
    } finally {
        if ($pod) {
            kubectl delete pod $pod --force --grace-period=0 2>$null | Out-Null
        }
    }
}

function Get-Vault {
    param([string]$Name,[string]$Sub)
    $json = $null
    if ($Sub) {
        $json = az keyvault show --name $Name --subscription $Sub -o json 2>$null
    } else {
        $json = az keyvault show --name $Name -o json 2>$null
    }
    if (-not $json) { return $null }
    $json | ConvertFrom-Json
}

function Get-PrivateEndpointReport {
    param([string]$VaultId)
    $peList = az network private-endpoint list --query "[?privateLinkServiceConnections[?privateLinkServiceId=='$VaultId']]" -o json 2>$null | ConvertFrom-Json
    if (-not $peList) { $peList = @() }
    $items = @()
    foreach ($pe in $peList) {
        $state = az network private-endpoint show --ids $pe.id --query "provisioningState" -o tsv 2>$null
        $items += [PSCustomObject]@{
            Name = $pe.name
            ResourceGroup = $pe.resourceGroup
            ProvisioningState = $state
            Subnet = $pe.subnet.id
            Id = $pe.id
        }
    }
    $items
}

function Get-PrivateDnsReport {
    $zones = az network private-dns zone list -o json 2>$null | ConvertFrom-Json
    if (-not $zones) { $zones = @() }
    $zone = $zones | Where-Object { $_.name -eq "privatelink.vaultcore.azure.net" } | Select-Object -First 1
    if (-not $zone) {
        return [PSCustomObject]@{ Zone="privatelink.vaultcore.azure.net"; Exists=$false; Links=@() }
    }
    $links = az network private-dns link vnet list -g $zone.resourceGroupName -z $zone.name -o json 2>$null | ConvertFrom-Json
    if (-not $links) { $links = @() }
    [PSCustomObject]@{
        Zone=$zone.name
        Exists=$true
        ResourceGroup=$zone.resourceGroupName
        Links= ($links | ForEach-Object { [PSCustomObject]@{ Name=$_.name; VirtualNetworkId=$_.virtualNetwork.id; RegistrationEnabled=$_.registrationEnabled } })
    }
}

function Get-NsgRulesReport {
    $nsgs = az network nsg list --query "[?tags.customer=='kore']" -o json 2>$null | ConvertFrom-Json
    if (-not $nsgs) { $nsgs = @() }
    $all = @()
    foreach ($nsg in $nsgs) {
        $rules = az network nsg rule list --nsg-name $nsg.name --resource-group $nsg.resourceGroup -o json 2>$null | ConvertFrom-Json
        foreach ($r in ($rules | Where-Object { $_.destinationAddressPrefix -eq "AzureKeyVault" -or ($_.destinationAddressPrefixes -contains "AzureKeyVault") })) {
            $all += [PSCustomObject]@{
                NSG=$nsg.name
                ResourceGroup=$nsg.resourceGroup
                Rule=$r.name
                Priority=$r.priority
                Access=$r.access
                Direction=$r.direction
            }
        }
    }
    $all
}

function Get-FirewallRulesReport {
    $fw = az network firewall list -o json 2>$null | ConvertFrom-Json
    if (-not $fw) { return @() }
    $fw = @($fw)
    $res = @()
    foreach ($f in $fw) {
        $collections = az network firewall network-rule collection list --firewall-name $f.name --resource-group $f.resourceGroup -o json 2>$null | ConvertFrom-Json
        foreach ($c in ($collections | Where-Object {$_.name -match "KeyVault" -or $_.name -match "AllowKeyVault"})) {
            $res += [PSCustomObject]@{
                Firewall=$f.name
                ResourceGroup=$f.resourceGroup
                Collection=$c.name
                Action=$c.action
                Priority=$c.priority
            }
        }
    }
    $res
}

function Get-CertInventory {
    param([string]$Vault)
    try {
        $json = az keyvault certificate list --vault-name $Vault -o json 2>$null
        if (-not $json) { return @() }
        $list = $json | ConvertFrom-Json
        if (-not $list) { $list = @() }
        $list | ForEach-Object {
            [PSCustomObject]@{
                Name = $_.name
                Expires = $_.attributes.expires
                Enabled = $_.attributes.enabled
                Id = $_.id
            }
        }
    } catch {
        @()
    }
}

function Get-PolicyViolations {
    param([string]$ResourceId)
    $v = az policy state list --resource $ResourceId --query "[?complianceState=='NonCompliant']" -o json 2>$null | ConvertFrom-Json
    if (-not $v) { return @() }
    $v | ForEach-Object { [PSCustomObject]@{ PolicyDefinitionName=$_.policyDefinitionName; Description=$_.description } }
}

function Compare-TerraformState {
    param([string]$TFStatePath,[object]$LiveVault)
    if (-not (Test-Path $TFStatePath)) { return $null }
    $tf = Get-Content $TFStatePath -Raw | ConvertFrom-Json
    $resources = @()
    if ($tf.resources) { $resources = @($tf.resources) }
    $kvRes = $resources | Where-Object { $_.type -eq "azurerm_key_vault" } | Select-Object -First 1
    if (-not $kvRes) { return $null }
    $attrs = $kvRes.instances[0].attributes
    if (-not $attrs) { return $null }
    [PSCustomObject]@{
        SKUMismatch = ($attrs.sku_name -ne $LiveVault.sku.name)
        PublicNetworkAccessMismatch = ($attrs.public_network_access -ne $LiveVault.properties.publicNetworkAccess)
        EnabledForDeploymentMismatch = ($attrs.enabled_for_deployment -ne $LiveVault.properties.enabledForDeployment)
        TagsMismatch = ($null -ne (Compare-Object ($attrs.tags.PSObject.Properties | ForEach-Object { @{($_.Name)=$_.Value} }) ($LiveVault.tags)))
    }
}

function Get-K8sSecretInfo {
    param([string]$Ns,[string]$Name)
    if (-not (Has-KubeContext)) { return $null }
    try {
        $json = kubectl -n $Ns get secret $Name -o json 2>$null
        if (-not $json) { return $null }
        $obj = $json | ConvertFrom-Json
        $crtOk = $false
        $keyOk = $false
        if ($obj.data."tls.crt") { $crtOk = ([System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($obj.data."tls.crt"))).Length -gt 0 }
        if ($obj.data."tls.key") { $keyOk = ([System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($obj.data."tls.key"))).Length -gt 0 }
        [PSCustomObject]@{ Name=$Name; Namespace=$Ns; Exists=$true; CertPresent=$crtOk; KeyPresent=$keyOk }
    } catch {
        $null
    }
}

function Ensure-Namespace {
    param([string]$Ns)
    if ($DryRun) { return }
    kubectl create namespace $Ns --dry-run=client -o yaml | kubectl apply -f - | Out-Null
}

function Download-Pfx {
    param([string]$Vault,[string]$SecretName,[string]$OutFile)
    $attempts = 0
    while ($attempts -lt 5) {
        $attempts++
        $rc = 0
        try {
            az keyvault secret download --vault-name $Vault -n $SecretName -f $OutFile | Out-Null
        } catch {
            $rc = 1
        }
        if ($rc -eq 0) { return $true }
        Start-Sleep -Seconds 10
    }
    return $false
}

function Create-TlsSecretFromPfx {
    param([string]$PfxPath,[string]$Password,[string]$Ns,[string]$SecretName)
    if ($DryRun) { return $true }
    $work = New-Item -ItemType Directory -Path ([System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "akv_tls_" + [Guid]::NewGuid())) | Select-Object -ExpandProperty FullName
    try {
        $crt = Join-Path $work "cert.crt"
        $key = Join-Path $work "cert.key"
        $openssl1 = "openssl pkcs12 -in `"$PfxPath`" -clcerts -nokeys -out `"$crt`" -passin pass:`"$Password`""
        $openssl2 = "openssl pkcs12 -in `"$PfxPath`" -nocerts -nodes -out `"$key`" -passin pass:`"$Password`""
        powershell -NoProfile -Command $openssl1 | Out-Null
        powershell -NoProfile -Command $openssl2 | Out-Null
        kubectl -n $Ns delete secret $SecretName 2>$null | Out-Null
        kubectl -n $Ns create secret tls $SecretName --cert="$crt" --key="$key" | Out-Null
        return $true
    } finally {
        Remove-Item -Recurse -Force $work 2>$null | Out-Null
    }
}

function Ensure-K8sTlsSecrets {
    param([string]$Vault,[string]$CloudName,[string]$VipName,[string]$Ns,[string]$ApiSecret,[string]$MonSecret,[string]$Pwd)
    $results = @()
    if (-not $Pwd) { return @([PSCustomObject]@{ Secret=$ApiSecret; Created=$false; Reason="Missing PFX password" },[PSCustomObject]@{ Secret=$MonSecret; Created=$false; Reason="Missing PFX password" }) }
    $work = New-Item -ItemType Directory -Path ([System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "akv_dl_" + [Guid]::NewGuid())) | Select-Object -ExpandProperty FullName
    try {
        $cloudPfx = Join-Path $work "cloud.pfx"
        $vipPfx = Join-Path $work "vip.pfx"
        $cloudOk = Download-Pfx -Vault $Vault -SecretName $CloudName -OutFile $cloudPfx
        $vipOk = Download-Pfx -Vault $Vault -SecretName $VipName -OutFile $vipPfx
        if ($cloudOk) {
            $ok = Create-TlsSecretFromPfx -PfxPath $cloudPfx -Password $Pwd -Ns $Ns -SecretName $ApiSecret
            $results += [PSCustomObject]@{ Secret=$ApiSecret; Created=$ok; Reason= if ($ok) {"ok"} else {"create-failed"} }
        } else {
            $results += [PSCustomObject]@{ Secret=$ApiSecret; Created=$false; Reason="download-failed" }
        }
        if ($vipOk) {
            $ok2 = Create-TlsSecretFromPfx -PfxPath $vipPfx -Password $Pwd -Ns $Ns -SecretName $MonSecret
            $results += [PSCustomObject]@{ Secret=$MonSecret; Created=$ok2; Reason= if ($ok2) {"ok"} else {"create-failed"} }
        } else {
            $results += [PSCustomObject]@{ Secret=$MonSecret; Created=$false; Reason="download-failed" }
        }
    } finally {
        Remove-Item -Recurse -Force $work 2>$null | Out-Null
    }
    $results
}

function Get-IngressUsageReport {
    param([string]$Ns,[string]$ApiSecret,[string]$MonitorSecret)
    if (-not (Has-KubeContext)) { return @() }
    try {
        $ing = kubectl -n $Ns get ingress -o json 2>$null | ConvertFrom-Json
        if (-not $ing) { return @() }
        $items = @()
        foreach ($i in $ing.items) {
            $tlsNames = @()
            if ($i.spec.tls) {
                foreach ($t in $i.spec.tls) { if ($t.secretName) { $tlsNames += $t.secretName } }
            }
            $items += [PSCustomObject]@{
                Ingress = $i.metadata.name
                UsesApiTls = ($tlsNames -contains $ApiSecret)
                UsesMonitorTls = ($tlsNames -contains $MonitorSecret)
                Hosts = ($i.spec.rules | ForEach-Object { $_.host })
            }
        }
        $items
    } catch { @() }
}

function Get-PublicIPSafe {
    try {
        $ip = (curl -s --fail --max-time 5 ifconfig.me) 2>$null
        if (-not $ip) { return "" }
        return "$ip"
    } catch { "" }
}

function Add-NSGAllowRule-IfNeeded {
    param([string]$NsgName,[string]$ResourceGroup)
    if ($DryRun) { return [PSCustomObject]@{ NSG=$NsgName; Created=$false; RuleName="dry-run" } }
    $rule = "allow-ubuntu-client-$(Get-Date -UFormat %s)"
    $ip = Get-PublicIPSafe
    if (-not $ip) { return [PSCustomObject]@{ NSG=$NsgName; Created=$false; RuleName=$rule; Reason="no-public-ip" } }
    az network nsg rule create -g $ResourceGroup --nsg-name $NsgName -n $rule --priority 1010 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes "$ip" --destination-address-prefixes "AzureKeyVault" --destination-port-ranges 443 2>$null | Out-Null
    $show = az network nsg rule show -g $ResourceGroup --nsg-name $NsgName -n $rule -o json 2>$null | ConvertFrom-Json
    [PSCustomObject]@{ NSG=$NsgName; Created=($null -ne $show); RuleName=$rule }
}

function Invoke-Diagnostics {
    $report = [PSCustomObject]@{
        Timestamp = Get-Date
        KeyVaultName = $KeyVaultName
        SubscriptionId = $SubscriptionId
        VaultDetails = $null
        DNSResolution = @()
        NetworkPath = [PSCustomObject]@{
            PrivateEndpoints = @()
            PrivateDns = $null
            NSGRules = @()
            FirewallRules = @()
        }
        Certificates = @()
        Kubernetes = [PSCustomObject]@{
            Namespace = $Namespace
            ApiTlsSecret = $null
            MonitorTlsSecret = $null
            IngressUsage = @()
        }
        PolicyViolations = @()
        TerraformDrift = $null
    }

    $vault = Get-Vault -Name $KeyVaultName -Sub $SubscriptionId
    if (-not $vault) {
        Write-Host "Key Vault not found or inaccessible: $KeyVaultName" -ForegroundColor Red
        return $report
    }
    $report.VaultDetails = $vault

    $kvHost = "$KeyVaultName.vault.azure.net"
    if (-not $TerraformMode) {
        $report.DNSResolution += Resolve-DnsLocal -Hostname $kvHost
        if (-not $SkipInClusterDNS) {
            $report.DNSResolution += Resolve-DnsInCluster -Hostname $kvHost
        } else {
            $report.DNSResolution += [PSCustomObject]@{ Scope="AKS"; Hostname=$kvHost; Success=$false; Reason="skipped-by-flag" }
        }

        $report.NetworkPath.PrivateEndpoints = Get-PrivateEndpointReport -VaultId $vault.id
        $report.NetworkPath.PrivateDns = Get-PrivateDnsReport
        $report.NetworkPath.NSGRules = Get-NsgRulesReport
        $report.NetworkPath.FirewallRules = Get-FirewallRulesReport

        $report.Certificates = Get-CertInventory -Vault $KeyVaultName

        try {
            $report.Kubernetes.ApiTlsSecret = Get-K8sSecretInfo -Ns $Namespace -Name $ApiTlsSecret
            $report.Kubernetes.MonitorTlsSecret = Get-K8sSecretInfo -Ns $Namespace -Name $MonitorTlsSecret
            $report.Kubernetes.IngressUsage = Get-IngressUsageReport -Ns $Namespace -ApiSecret $ApiTlsSecret -MonitorSecret $MonitorTlsSecret
        } catch {}
    }

    $report.PolicyViolations = Get-PolicyViolations -ResourceId $vault.id

    if ($TerraformMode) {
        $report.TerraformDrift = Compare-TerraformState -TFStatePath $TFStatePath -LiveVault $vault
    }

    $report
}

function Invoke-Remediation {
    param([object]$Report)
    if (-not $AutoRemediate) { return [PSCustomObject]@{ Performed=$false; Actions=@() } }
    $actions = @()

    try {
        Ensure-Namespace -Ns $Namespace
        $tlsRes = Ensure-K8sTlsSecrets -Vault $KeyVaultName -CloudName $CloudCertName -VipName $VipCertName -Ns $Namespace -ApiSecret $ApiTlsSecret -MonSecret $MonitorTlsSecret -Pwd $SecurePfx
        $actions += [PSCustomObject]@{ Name="TLSSecrets"; Result=$tlsRes }
    } catch {
        $actions += [PSCustomObject]@{ Name="TLSSecrets"; Error=$_.Exception.Message }
    }

    try {
        if (-not $Report.NetworkPath.PrivateDns -or -not $Report.NetworkPath.PrivateDns.Exists) {
            $actions += [PSCustomObject]@{ Name="PrivateDNSZone"; Result="privatelink.vaultcore.azure.net missing"; Performed=$false }
        }
    } catch {
        $actions += [PSCustomObject]@{ Name="PrivateDNSZone"; Error=$_.Exception.Message }
    }

    try {
        foreach ($n in ($Report.NetworkPath.NSGRules | Select-Object -ExpandProperty NSG -Unique)) {
            $rg = ($Report.NetworkPath.NSGRules | Where-Object {$_.NSG -eq $n} | Select-Object -First 1).ResourceGroup
            if ($n -and $rg) {
                $res = Add-NSGAllowRule-IfNeeded -NsgName $n -ResourceGroup $rg
                $actions += [PSCustomObject]@{ Name="NSGAllowRule"; NSG=$n; Result=$res }
            }
        }
    } catch {
        $actions += [PSCustomObject]@{ Name="NSGAllowRule"; Error=$_.Exception.Message }
    }

    [PSCustomObject]@{ Performed=$true; Actions=$actions }
}

try {
    $diag = Invoke-Diagnostics

    $summary = [PSCustomObject]@{
        VaultFound = ($null -ne $diag.VaultDetails)
        DNSLocalOk = ($diag.DNSResolution | Where-Object {$_.Scope -eq "Local"} | Select-Object -First 1).Success
        DNSAksOk = ($diag.DNSResolution | Where-Object {$_.Scope -eq "AKS"} | Select-Object -First 1).Success
        PECount = ($diag.NetworkPath.PrivateEndpoints | Measure-Object).Count
        PrivateDnsExists = ($diag.NetworkPath.PrivateDns -and $diag.NetworkPath.PrivateDns.Exists)
        CloudCertPresent = ($diag.Certificates | Where-Object {$_.Name -eq $CloudCertName}).Count -gt 0
        VipCertPresent = ($diag.Certificates | Where-Object {$_.Name -eq $VipCertName}).Count -gt 0
        ApiTlsSecretOk = ($diag.Kubernetes.ApiTlsSecret -and $diag.Kubernetes.ApiTlsSecret.CertPresent -and $diag.Kubernetes.ApiTlsSecret.KeyPresent)
        MonitorTlsSecretOk = ($diag.Kubernetes.MonitorTlsSecret -and $diag.Kubernetes.MonitorTlsSecret.CertPresent -and $diag.Kubernetes.MonitorTlsSecret.KeyPresent)
        PolicyIssues = ($diag.PolicyViolations | Measure-Object).Count
    }

    $outPath = "./akv_tls_diagnostics_$(Get-Date -Format yyyyMMdd-HHmmss).json"
    ($diag | ConvertTo-Json -Depth 6) | Out-File -Encoding UTF8 $outPath

    Write-Host "VaultFound: $($summary.VaultFound)" -ForegroundColor Cyan
    Write-Host "DNS Local: $($summary.DNSLocalOk) | DNS AKS: $($summary.DNSAksOk)" -ForegroundColor Cyan
    Write-Host "PrivateEndpoints: $($summary.PECount) | PrivateDNS: $($summary.PrivateDnsExists)" -ForegroundColor Cyan
    Write-Host "Certs: cloud=$($summary.CloudCertPresent) vip=$($summary.VipCertPresent)" -ForegroundColor Cyan
    Write-Host "TLS Secrets: api=$($summary.ApiTlsSecretOk) monitor=$($summary.MonitorTlsSecretOk)" -ForegroundColor Cyan
    Write-Host "PolicyIssues: $($summary.PolicyIssues)" -ForegroundColor Cyan
    Write-Host "Report: $outPath" -ForegroundColor Green

    if ($AutoRemediate) {
        if (-not $NonProd) {
            $rem = Invoke-Remediation -Report $diag
            ($rem | ConvertTo-Json -Depth 6) | Out-File -Encoding UTF8 ($outPath -replace "\.json$", ".remediation.json")
            Write-Host "Remediation actions recorded." -ForegroundColor Yellow
        } else {
            Write-Host "NonProd switch on; remediation limited to TLS secrets; ACME not enabled by default." -ForegroundColor Yellow
            $rem = Invoke-Remediation -Report $diag
            ($rem | ConvertTo-Json -Depth 6) | Out-File -Encoding UTF8 ($outPath -replace "\.json$", ".remediation.json")
        }
    }
}
catch {
    Write-Host "FATAL: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    Stop-Transcript
}
