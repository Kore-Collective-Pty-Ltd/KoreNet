# Patch port 80 onto services in default namespace that admin-portal expects on port 80
# korechain-api: currently 8080, add 80->8080
# korenet-posting: currently 8080, add 80->8080
# korenet-clearing-sa: currently 8091, add 80->8091
# compliance: currently 5013, add 80->5013

$patches = @(
    @{ svc = "korechain-api"; ns = "default"; currentPort = 8080 },
    @{ svc = "korenet-posting"; ns = "default"; currentPort = 8080 },
    @{ svc = "korenet-clearing-sa"; ns = "default"; currentPort = 8091 },
    @{ svc = "compliance"; ns = "default"; currentPort = 5013 }
)

foreach ($p in $patches) {
    $name = $p.svc
    $ns = $p.ns
    $target = $p.currentPort
    Write-Host "Getting current ports for ${name}..."
    $currentPorts = kubectl get svc $name -n $ns -o jsonpath="{.spec.ports}" 2>&1
    Write-Host "Current: $currentPorts"

    # Write patch file
    $patchFile = ".tmp\port80-patch-${name}.json"
    $patchContent = "{""spec"":{""ports"":[{""name"":""http"",""port"":80,""protocol"":""TCP"",""targetPort"":${target}},{""name"":""app"",""port"":${target},""protocol"":""TCP"",""targetPort"":${target}}]}}"
    Set-Content -Path $patchFile -Value $patchContent

    Write-Host "Patching ${name} to add port 80->$target ..."
    kubectl patch svc $name -n $ns --patch-file $patchFile 2>&1
}

Write-Host "Done patching port 80 onto services"
