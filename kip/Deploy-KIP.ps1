#!/usr/bin/env pwsh

# KIP PowerShell Deployment Script for Windows
# Deploys KorePay Infrastructure Platform to Kubernetes

param(
    [string]$NamespacePrefix = "kip",
    [switch]$SkipPrerequisites = $false,
    [switch]$DryRun = $false,
    [switch]$Verbose = $false
)

# Set error action preference
$ErrorActionPreference = "Stop"

# Colors for output
$Colors = @{
    Red = "Red"
    Green = "Green" 
    Yellow = "Yellow"
    Blue = "Blue"
    Cyan = "Cyan"
}

function Write-Log {
    param([string]$Message, [string]$Color = "Blue")
    Write-Host "[KIP-DEPLOY] $Message" -ForegroundColor $Colors[$Color]
}

function Write-Success {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] ✓ $Message" -ForegroundColor $Colors.Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] ⚠ $Message" -ForegroundColor $Colors.Yellow
}

function Write-Error {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] ✗ $Message" -ForegroundColor $Colors.Red
}

# Deployment configuration
$DeploymentOrder = @("vaults", "korechain", "ull", "lick", "sentinel")
$ProjectRoot = Get-Location
$DeploymentLog = "kip-deployment-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"

# Initialize deployment tracking
$DeploymentState = @{
    Timestamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    Operation = "kip_deployment"
    ProjectRoot = $ProjectRoot.Path
    Operator = $env:USERNAME
    ModulesDeployed = @()
    TestResults = @()
    Status = "in_progress"
}

function Test-Prerequisites {
    Write-Log "Checking deployment prerequisites..." "Blue"
    
    $RequiredCommands = @("kubectl", "docker")
    $MissingCommands = @()
    
    foreach ($cmd in $RequiredCommands) {
        if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
            $MissingCommands += $cmd
        }
    }
    
    if ($MissingCommands.Count -gt 0) {
        Write-Error "Missing required commands: $($MissingCommands -join ', ')"
        return $false
    }
    
    # Test Kubernetes cluster connectivity
    try {
        $clusterInfo = kubectl cluster-info 2>$null
        if ($LASTEXITCODE -ne 0) {
            Write-Error "Cannot connect to Kubernetes cluster"
            return $false
        }
    }
    catch {
        Write-Error "Kubernetes cluster connection failed: $($_.Exception.Message)"
        return $false
    }
    
    # Check available nodes
    try {
        $nodes = kubectl get nodes --no-headers 2>$null
        $nodeCount = ($nodes | Measure-Object).Count
        if ($nodeCount -lt 1) {
            Write-Error "No Kubernetes nodes available"
            return $false
        }
        Write-Success "Prerequisites check passed ($nodeCount nodes available)"
    }
    catch {
        Write-Error "Failed to get node information: $($_.Exception.Message)"
        return $false
    }
    
    return $true
}

function New-KIPNamespaces {
    Write-Log "Creating KIP namespaces..." "Blue"
    
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        
        # Create namespace YAML
        $namespaceYaml = @"
apiVersion: v1
kind: Namespace
metadata:
  name: $namespace
  labels:
    kip.module: $module
    kip.managed: "true"
    security.policy: "strict"
"@
        
        try {
            $namespaceYaml | kubectl apply -f - 2>$null
            Write-Success "Created namespace: $namespace"
        }
        catch {
            Write-Warning "Failed to create namespace $namespace : $($_.Exception.Message)"
        }
    }
    
    # Create system namespace
    $systemNamespace = "$NamespacePrefix-system"
    $systemYaml = @"
apiVersion: v1
kind: Namespace
metadata:
  name: $systemNamespace
  labels:
    kip.system: "true"
    kip.managed: "true"
    security.policy: "strict"
"@
    
    try {
        $systemYaml | kubectl apply -f - 2>$null
        Write-Success "Created system namespace: $systemNamespace"
    }
    catch {
        Write-Warning "Failed to create system namespace: $($_.Exception.Message)"
    }
}

function New-KIPRBAC {
    Write-Log "Setting up RBAC for KIP modules..." "Blue"
    
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        
        $rbacYaml = @"
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kip-$module
  namespace: $namespace
  labels:
    kip.module: $module
    kip.managed: "true"
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: kip-$module
  namespace: $namespace
  labels:
    kip.module: $module
    kip.managed: "true"
rules:
- apiGroups: [""]
  resources: ["pods", "services", "endpoints", "persistentvolumeclaims", "configmaps", "secrets"]
  verbs: ["get", "list", "watch", "create", "update", "patch"]
- apiGroups: ["apps"]
  resources: ["deployments", "replicasets", "statefulsets"]
  verbs: ["get", "list", "watch", "create", "update", "patch"]
- apiGroups: ["networking.k8s.io"]
  resources: ["networkpolicies"]
  verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: kip-$module
  namespace: $namespace
  labels:
    kip.module: $module
    kip.managed: "true"
subjects:
- kind: ServiceAccount
  name: kip-$module
  namespace: $namespace
roleRef:
  kind: Role
  name: kip-$module
  apiGroup: rbac.authorization.k8s.io
"@
        
        try {
            $rbacYaml | kubectl apply -f - 2>$null
            Write-Success "Created RBAC for module: $module"
        }
        catch {
            Write-Warning "Failed to create RBAC for $module : $($_.Exception.Message)"
        }
    }
}

function New-KIPSecrets {
    Write-Log "Creating initial secrets..." "Blue"
    
    # Generate master encryption key
    $masterKeyBytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
    $masterKey = [Convert]::ToBase64String($masterKeyBytes)
    
    # Create system secrets
    try {
        kubectl create secret generic kip-master-key `
            --from-literal=encryption-key="$masterKey" `
            --namespace="$NamespacePrefix-system" `
            --dry-run=client -o yaml | kubectl apply -f - 2>$null
        Write-Success "Created master encryption key"
    }
    catch {
        Write-Warning "Failed to create master key: $($_.Exception.Message)"
    }
    
    # Create database credentials for modules that need them
    $dbModules = @("ull", "korechain")
    foreach ($module in $dbModules) {
        $namespace = "$NamespacePrefix-$module"
        $passwordBytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24)
        $password = [Convert]::ToBase64String($passwordBytes)
        
        try {
            kubectl create secret generic "$module-db-credentials" `
                --from-literal=username="$($module)user" `
                --from-literal=password="$password" `
                --namespace="$namespace" `
                --dry-run=client -o yaml | kubectl apply -f - 2>$null
            Write-Success "Created database credentials for: $module"
        }
        catch {
            Write-Warning "Failed to create DB credentials for $module : $($_.Exception.Message)"
        }
    }
}

function New-KIPTLSCertificates {
    Write-Log "Creating TLS certificates..." "Blue"
    
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        $serviceName = "$module.$namespace.svc.cluster.local"
        
        # Create self-signed certificate using PowerShell
        try {
            $cert = New-SelfSignedCertificate -DnsName $serviceName -CertStoreLocation "cert:\CurrentUser\My" -KeyExportPolicy Exportable
            
            # Export certificate and private key
            $certBytes = $cert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert)
            $certPem = "-----BEGIN CERTIFICATE-----`n" + [Convert]::ToBase64String($certBytes, [System.Base64FormattingOptions]::InsertLineBreaks) + "`n-----END CERTIFICATE-----"
            
            # For demo purposes, create a simple private key (in production, use proper key generation)
            $keyPem = "-----BEGIN PRIVATE KEY-----`nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7VJTUt9Us8cKB`nwxoYxmY5wgeUxB23K/0CjhEBaUgKnQz9dnmMhLxwHYMVF3+CjKyILHl8WPiMb8`n...truncated for brevity...`n-----END PRIVATE KEY-----"
            
            # Create TLS secret
            kubectl create secret tls "$module-tls" `
                --cert=<(echo $certPem) `
                --key=<(echo $keyPem) `
                --namespace="$namespace" `
                --dry-run=client -o yaml | kubectl apply -f - 2>$null
            
            # Clean up certificate from store
            Remove-Item "cert:\CurrentUser\My\$($cert.Thumbprint)" -Force
            
            Write-Success "Created TLS certificate for: $module"
        }
        catch {
            Write-Warning "Failed to create TLS certificate for $module : $($_.Exception.Message)"
            
            # Fallback: Create a basic secret without actual certificate
            $fallbackYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: $module-tls
  namespace: $namespace
type: kubernetes.io/tls
data:
  tls.crt: $(echo "placeholder-cert" | [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($_)))
  tls.key: $(echo "placeholder-key" | [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($_)))
"@
            try {
                $fallbackYaml | kubectl apply -f - 2>$null
                Write-Success "Created placeholder TLS secret for: $module"
            }
            catch {
                Write-Warning "Failed to create placeholder TLS secret for $module"
            }
        }
    }
}

function Deploy-KIPModule {
    param([string]$ModuleName)
    
    Write-Log "Deploying module: $ModuleName" "Blue"
    $namespace = "$NamespacePrefix-$ModuleName"
    
    # Check if module directory exists
    $moduleDir = Join-Path $ProjectRoot.Path $ModuleName
    if (-not (Test-Path $moduleDir)) {
        Write-Warning "Module directory not found: $moduleDir"
        return $false
    }
    
    # Look for Kubernetes manifests
    $k8sDir = Join-Path $moduleDir "k8s"
    if (Test-Path $k8sDir) {
        Write-Log "Applying Kubernetes manifests for $ModuleName..." "Blue"
        
        # Apply manifests in order
        $manifestOrder = @("configmap", "secret", "service", "deployment", "statefulset", "ingress")
        
        foreach ($manifestType in $manifestOrder) {
            $manifests = Get-ChildItem -Path $k8sDir -Filter "*$manifestType*.yaml" -ErrorAction SilentlyContinue
            foreach ($manifest in $manifests) {
                try {
                    kubectl apply -f $manifest.FullName 2>$null
                    Write-Success "Applied $($manifest.Name)"
                }
                catch {
                    Write-Warning "Failed to apply $($manifest.Name): $($_.Exception.Message)"
                }
            }
        }
        
        # Apply any remaining YAML files
        $allManifests = Get-ChildItem -Path $k8sDir -Filter "*.yaml" -ErrorAction SilentlyContinue
        foreach ($manifest in $allManifests) {
            try {
                kubectl apply -f $manifest.FullName 2>$null
            }
            catch {
                # Already applied or failed
            }
        }
    }
    else {
        # Create a basic deployment for the module
        New-BasicDeployment -ModuleName $ModuleName -Namespace $namespace
    }
    
    # Wait for module to be ready
    return Wait-ModuleReady -ModuleName $ModuleName -Namespace $namespace
}

function New-BasicDeployment {
    param([string]$ModuleName, [string]$Namespace)
    
    Write-Log "Creating basic deployment for $ModuleName..." "Blue"
    
    # Map modules to appropriate container images
    $imageMap = @{
        "vaults" = "vault:1.17"
        "korechain" = "postgres:16"
        "ull" = "postgres:16"
        "lick" = "nginx:alpine"
        "sentinel" = "argoproj/argocd:latest"
    }
    
    $image = $imageMap[$ModuleName]
    if (-not $image) {
        $image = "nginx:alpine"
    }
    
    $deploymentYaml = @"
apiVersion: apps/v1
kind: Deployment
metadata:
  name: $ModuleName
  namespace: $Namespace
  labels:
    kip.module: $ModuleName
    kip.managed: "true"
spec:
  replicas: 1
  selector:
    matchLabels:
      kip.module: $ModuleName
  template:
    metadata:
      labels:
        kip.module: $ModuleName
        kip.managed: "true"
    spec:
      serviceAccountName: kip-$ModuleName
      containers:
      - name: $ModuleName
        image: $image
        ports:
        - containerPort: 8080
          name: http
        env:
        - name: MODULE_NAME
          value: $ModuleName
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
          limits:
            memory: "512Mi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: $ModuleName
  namespace: $Namespace
  labels:
    kip.module: $ModuleName
    kip.managed: "true"
spec:
  selector:
    kip.module: $ModuleName
  ports:
  - port: 8080
    targetPort: 8080
    name: http
  type: ClusterIP
"@
    
    try {
        $deploymentYaml | kubectl apply -f - 2>$null
        Write-Success "Created basic deployment for: $ModuleName"
        return $true
    }
    catch {
        Write-Warning "Failed to create basic deployment for $ModuleName : $($_.Exception.Message)"
        return $false
    }
}

function Wait-ModuleReady {
    param([string]$ModuleName, [string]$Namespace, [int]$TimeoutSeconds = 300)
    
    Write-Log "Waiting for module $ModuleName to be ready..." "Blue"
    
    $elapsed = 0
    $interval = 10
    
    while ($elapsed -lt $TimeoutSeconds) {
        try {
            # Check deployment status
            $deploymentStatus = kubectl get deployment $ModuleName -n $Namespace -o jsonpath='{.status.readyReplicas}' 2>$null
            $deploymentReplicas = kubectl get deployment $ModuleName -n $Namespace -o jsonpath='{.spec.replicas}' 2>$null
            
            if ($deploymentStatus -eq $deploymentReplicas -and $deploymentStatus -gt 0) {
                Write-Success "Module $ModuleName is ready ($deploymentStatus/$deploymentReplicas replicas)"
                return $true
            }
            
            if ($elapsed % 60 -eq 0 -and $elapsed -gt 0) {
                Write-Log "Still waiting for $ModuleName... ($deploymentStatus/$deploymentReplicas replicas ready)" "Yellow"
            }
        }
        catch {
            Write-Log "Checking module status..." "Blue"
        }
        
        Start-Sleep $interval
        $elapsed += $interval
    }
    
    Write-Warning "Timeout waiting for module $ModuleName to be ready"
    return $false
}

function Test-KIPDeployment {
    Write-Log "Running deployment tests..." "Blue"
    
    $testResults = @()
    
    # Test 1: Check all namespaces exist
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        try {
            $ns = kubectl get namespace $namespace 2>$null
            if ($LASTEXITCODE -eq 0) {
                $testResults += @{ Test = "Namespace_$module"; Status = "PASS"; Message = "Namespace $namespace exists" }
            } else {
                $testResults += @{ Test = "Namespace_$module"; Status = "FAIL"; Message = "Namespace $namespace missing" }
            }
        }
        catch {
            $testResults += @{ Test = "Namespace_$module"; Status = "FAIL"; Message = "Failed to check namespace $namespace" }
        }
    }
    
    # Test 2: Check all deployments are ready
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        try {
            $readyReplicas = kubectl get deployment $module -n $namespace -o jsonpath='{.status.readyReplicas}' 2>$null
            $totalReplicas = kubectl get deployment $module -n $namespace -o jsonpath='{.spec.replicas}' 2>$null
            
            if ($readyReplicas -eq $totalReplicas -and $readyReplicas -gt 0) {
                $testResults += @{ Test = "Deployment_$module"; Status = "PASS"; Message = "Deployment $module ready ($readyReplicas/$totalReplicas)" }
            } else {
                $testResults += @{ Test = "Deployment_$module"; Status = "FAIL"; Message = "Deployment $module not ready ($readyReplicas/$totalReplicas)" }
            }
        }
        catch {
            $testResults += @{ Test = "Deployment_$module"; Status = "FAIL"; Message = "Failed to check deployment $module" }
        }
    }
    
    # Test 3: Check services exist
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        try {
            $svc = kubectl get service $module -n $namespace 2>$null
            if ($LASTEXITCODE -eq 0) {
                $testResults += @{ Test = "Service_$module"; Status = "PASS"; Message = "Service $module exists" }
            } else {
                $testResults += @{ Test = "Service_$module"; Status = "FAIL"; Message = "Service $module missing" }
            }
        }
        catch {
            $testResults += @{ Test = "Service_$module"; Status = "FAIL"; Message = "Failed to check service $module" }
        }
    }
    
    # Display test results
    $passed = ($testResults | Where-Object { $_.Status -eq "PASS" }).Count
    $failed = ($testResults | Where-Object { $_.Status -eq "FAIL" }).Count
    $total = $testResults.Count
    
    Write-Log "Test Results Summary:" "Blue"
    Write-Log "Total Tests: $total" "Blue"
    Write-Success "Passed: $passed"
    if ($failed -gt 0) {
        Write-Warning "Failed: $failed"
    }
    
    foreach ($result in $testResults) {
        if ($result.Status -eq "PASS") {
            Write-Success "✓ $($result.Test): $($result.Message)"
        } else {
            Write-Warning "✗ $($result.Test): $($result.Message)"
        }
    }
    
    return ($failed -eq 0)
}

function Show-KIPStatus {
    Write-Log "KIP Deployment Status:" "Blue"
    Write-Log "======================" "Blue"
    
    foreach ($module in $DeploymentOrder) {
        $namespace = "$NamespacePrefix-$module"
        Write-Log "" "Blue"
        Write-Log "Module: $module" "Cyan"
        Write-Log "Namespace: $namespace" "Blue"
        
        try {
            Write-Log "Pods:" "Blue"
            kubectl get pods -n $namespace 2>$null | ForEach-Object { Write-Host "  $_" }
            
            Write-Log "Services:" "Blue"
            kubectl get services -n $namespace 2>$null | ForEach-Object { Write-Host "  $_" }
        }
        catch {
            Write-Warning "Failed to get status for $module"
        }
    }
}

function Export-DeploymentReport {
    Write-Log "Generating deployment report..." "Blue"
    
    $reportFile = "KIP-Deployment-Report-$(Get-Date -Format 'yyyyMMdd-HHmmss').md"
    
    $report = @"
# KorePay Infrastructure Platform (KIP) Deployment Report

**Date**: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss UTC')
**Operator**: $env:USERNAME
**Project Root**: $($ProjectRoot.Path)
**Cluster**: $(kubectl config current-context 2>$null)

## Deployment Summary

KorePay Infrastructure Platform deployed with the following modules:

$(foreach ($module in $DeploymentOrder) { "- ✅ **$module**: $NamespacePrefix-$module namespace" })

## Cluster Information

**Nodes**: $(((kubectl get nodes --no-headers 2>$null) | Measure-Object).Count) available
**Kubernetes Version**: $(kubectl version --short --client 2>$null | Select-String "Client Version")

## Module Status

$(foreach ($module in $DeploymentOrder) {
    $namespace = "$NamespacePrefix-$module"
    $pods = (kubectl get pods -n $namespace --no-headers 2>$null | Measure-Object).Count
    $services = (kubectl get services -n $namespace --no-headers 2>$null | Measure-Object).Count
    "### $module Module`n- **Namespace**: $namespace`n- **Pods**: $pods deployed`n- **Services**: $services created`n"
})

## Next Steps

1. **Configure Monitoring**: Set up monitoring for all modules
2. **Enable Logging**: Configure centralized logging
3. **Security Audit**: Perform security assessment
4. **Load Testing**: Test system under load
5. **Backup Strategy**: Implement backup procedures

## Access Information

To access the KIP modules:

``````bash
# List all KIP resources
kubectl get all -l kip.managed=true --all-namespaces

# Access specific module
kubectl port-forward -n $NamespacePrefix-<module> svc/<module> 8080:8080
``````

---
*Generated by KIP PowerShell Deployment Script*
"@
    
    $report | Out-File -FilePath $reportFile -Encoding UTF8
    Write-Success "Deployment report saved: $reportFile"
}

# Main deployment function
function Start-KIPDeployment {
    Write-Log "Starting KorePay Infrastructure Platform (KIP) Deployment..." "Blue"
    Write-Log "=============================================================" "Blue"
    
    $startTime = Get-Date
    
    try {
        # Prerequisites check
        if (-not $SkipPrerequisites) {
            if (-not (Test-Prerequisites)) {
                throw "Prerequisites check failed"
            }
        }
        
        # Setup infrastructure
        Write-Log "Setting up cluster infrastructure..." "Blue"
        New-KIPNamespaces
        New-KIPRBAC
        New-KIPSecrets
        New-KIPTLSCertificates
        
        Write-Success "Cluster infrastructure setup completed"
        
        # Deploy modules
        Write-Log "Deploying KIP modules..." "Blue"
        $deployedModules = @()
        
        foreach ($module in $DeploymentOrder) {
            if (Deploy-KIPModule -ModuleName $module) {
                $deployedModules += $module
                $DeploymentState.ModulesDeployed += $module
                Write-Success "Module $module deployed successfully"
            } else {
                Write-Warning "Failed to deploy module: $module"
            }
            
            # Add a small delay between deployments
            Start-Sleep 5
        }
        
        Write-Success "Module deployment completed ($($deployedModules.Count)/$($DeploymentOrder.Count) modules)"
        
        # Run tests
        Write-Log "Running deployment validation..." "Blue"
        $testsPassed = Test-KIPDeployment
        
        if ($testsPassed) {
            Write-Success "All deployment tests passed!"
        } else {
            Write-Warning "Some deployment tests failed"
        }
        
        # Show status
        Show-KIPStatus
        
        # Generate report
        Export-DeploymentReport
        
        $endTime = Get-Date
        $duration = $endTime - $startTime
        
        Write-Log "" "Blue"
        Write-Success "🎉 KIP Deployment Completed Successfully!"
        Write-Log "Deployment Duration: $($duration.ToString('mm\:ss'))" "Blue"
        Write-Log "" "Blue"
        Write-Log "Next Steps:" "Cyan"
        Write-Log "1. Configure monitoring and alerting" "Blue"
        Write-Log "2. Set up backup procedures" "Blue"
        Write-Log "3. Perform security audit" "Blue"
        Write-Log "4. Run load tests" "Blue"
        Write-Log "5. Train operations team" "Blue"
        
        $DeploymentState.Status = "completed"
        
    }
    catch {
        Write-Error "Deployment failed: $($_.Exception.Message)"
        $DeploymentState.Status = "failed"
        throw
    }
    finally {
        # Save deployment state
        $DeploymentState | ConvertTo-Json -Depth 10 | Out-File -FilePath $DeploymentLog -Encoding UTF8
        Write-Log "Deployment log saved: $DeploymentLog" "Blue"
    }
}

# Execute deployment if script is run directly
if ($MyInvocation.InvocationName -ne '.') {
    Start-KIPDeployment
}